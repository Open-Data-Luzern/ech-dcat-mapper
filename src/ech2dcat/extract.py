"""Read the values needed for the DCAT mapping from one eCH-0271 XML file.

This module only extracts source values. Lookup tables are applied in
``ech2dcat.graph``. XPaths follow docs/field_mappings.xlsx; element names of the
che profile (``che:CHE_*``) are matched with wildcards.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from .tables import normalise_space

log = logging.getLogger("ech2dcat")

# Namespaces are taken from the root element of each file. These entries only
# cover prefixes that a file does not declare on its root element.
FALLBACK_NAMESPACES = {
    **{
        prefix: f"http://standards.iso.org/iso/19115/-3/{prefix}/1.0"
        for prefix in ("mri", "mrd", "mmi", "mcc", "mco", "mrs", "gco", "lan", "gex", "cat")
    },
    "mdb": "http://standards.iso.org/iso/19115/-3/mdb/2.0",
    "cit": "http://standards.iso.org/iso/19115/-3/cit/2.0",
    "mrc": "http://standards.iso.org/iso/19115/-3/mrc/2.0",
    "gfc": "http://standards.iso.org/iso/19110/gfc/1.1",
    "gml": "http://www.opengis.net/gml/3.2",
    "che": "http://geocat.ch/che",
}

DOWNLOAD_PROTOCOL = "WWW:DOWNLOAD-APP"
RELATION_PROTOCOLS = ("WWW:LINK", "CHTOPO:specialised-geoportal")
_ONLINE = (
    "mdb:distributionInfo/mrd:MD_Distribution/mrd:transferOptions"
    "/mrd:MD_DigitalTransferOptions/mrd:onLine/cit:CI_OnlineResource"
)

# A list of (text, language tag) pairs
Texts = list[tuple[str, str]]


class InvalidInputError(Exception):
    """The file cannot be processed and has to be skipped."""


@dataclass
class Party:
    names: Texts
    email: str
    url: str


@dataclass
class OnlineResource:
    url: str
    titles: Texts
    descriptions: Texts


@dataclass
class Record:
    source: str  # file name, used in log messages
    dataset_id: str  # Geopard ID from cit:alternateTitle
    owner: Party
    publisher: Party | None = None
    titles: Texts = field(default_factory=list)
    descriptions: Texts = field(default_factory=list)
    keywords: Texts = field(default_factory=list)
    spatial: list[str] = field(default_factory=list)  # area texts
    issued: str = ""
    version_date: str = ""
    topic_categories: list[str] = field(default_factory=list)
    frequencies: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    reference_systems: list[str] = field(default_factory=list)
    license_texts: list[str] = field(default_factory=list)
    temporal: list[tuple[str, str]] = field(default_factory=list)  # (begin, end)
    relations: list[str] = field(default_factory=list)
    download: OnlineResource | None = None


def fix_code_lists(root: etree._Element) -> None:
    """Add the missing colon in codeList attributes such as 'http//standards...'."""
    for element in root.iter(etree.Element):
        code_list = element.get("codeList")
        if code_list:
            fixed = re.sub(r"^(https?)//", r"\1://", code_list)
            if fixed != code_list:
                element.set("codeList", fixed)


class _Document:
    def __init__(self, path: Path):
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        try:
            self.root = etree.parse(str(path), parser).getroot()
        except etree.XMLSyntaxError as error:
            raise InvalidInputError(f"XML is not well-formed: {error}") from error
        fix_code_lists(self.root)
        declared = {prefix: uri for prefix, uri in self.root.nsmap.items() if prefix}
        self.namespaces = {**FALLBACK_NAMESPACES, **declared}

    def all(self, node: etree._Element, xpath: str) -> list:
        return node.xpath(xpath, namespaces=self.namespaces)

    def values(self, node: etree._Element, xpath: str) -> list[str]:
        """Non-empty, stripped strings of the text or attribute nodes found."""
        return [value.strip() for value in self.all(node, xpath) if value.strip()]

    def first(self, node: etree._Element, xpath: str) -> str:
        return next(iter(self.values(node, xpath)), "")

    def texts(self, node: etree._Element, xpath: str) -> Texts:
        """Language-tagged texts of all free text elements matching ``xpath``.

        The tag is derived from the locale ('#DE' becomes 'de'). A plain
        CharacterString without a localised counterpart is tagged 'de'.
        """
        result: Texts = []
        for element in self.all(node, xpath):
            localised: Texts = []
            for item in self.all(element, ".//lan:LocalisedCharacterString"):
                text = (item.text or "").strip()
                locale = item.get("locale", "").lstrip("#").lower() or "de"
                if text:
                    localised.append((text, locale))
            plain = self.first(element, "gco:CharacterString/text()")
            if plain and plain not in [t for t, _ in localised] and "de" not in [l for _, l in localised]:
                localised.append((plain, "de"))
            result.extend(pair for pair in localised if pair not in result)
        return result

    def party(self, responsibility: etree._Element) -> Party:
        organisation = "cit:CI_Responsibility/cit:party/*"
        return Party(
            names=self.texts(responsibility, f"{organisation}/cit:name"),
            email=self.first(responsibility, ".//cit:electronicMailAddress/gco:CharacterString/text()"),
            url=self.first(
                responsibility,
                f"{organisation}/cit:contactInfo/cit:CI_Contact/cit:onlineResource"
                "/cit:CI_OnlineResource/cit:linkage/gco:CharacterString/text()",
            ),
        )

    def contacts(self, identification: etree._Element, role: str) -> list[etree._Element]:
        return self.all(
            identification,
            "mri:pointOfContact[cit:CI_Responsibility/cit:role/cit:CI_RoleCode"
            f"/@codeListValue='{role}']",
        )

    def online_resource(self, element: etree._Element) -> OnlineResource:
        return OnlineResource(
            url=self.first(element, "cit:linkage/gco:CharacterString/text()"),
            titles=self.texts(element, "cit:name"),
            descriptions=self.texts(element, "cit:description"),
        )


def _join_by_language(*parts: Texts) -> Texts:
    """One text per language: the parts in the given order, separated by an empty line."""
    joined: dict[str, str] = {}
    for texts in parts:
        for text, language in texts:
            joined[language] = f"{joined[language]}\n\n{text}" if language in joined else text
    return [(text, language) for language, text in joined.items()]


def _dataset_id(doc: _Document, identification: etree._Element, name: str) -> str:
    """CharacterString of cit:alternateTitle; localised texts are not read."""
    elements = doc.all(
        identification,
        "mri:citation/cit:CI_Citation/cit:alternateTitle/gco:CharacterString",
    )
    if not elements:
        raise InvalidInputError("missing dataset ID (cit:alternateTitle/gco:CharacterString)")
    if len(elements) > 1:
        log.warning("%s: several cit:alternateTitle elements, using the first one", name)
    dataset_id = (elements[0].text or "").strip()
    if not dataset_id:
        raise InvalidInputError("empty dataset ID (cit:alternateTitle/gco:CharacterString)")
    return dataset_id


def extract_file(path: str | Path) -> Record:
    """Extract one file. Raises InvalidInputError if the file has to be skipped."""
    path = Path(path)
    doc = _Document(path)
    root = doc.root
    name = path.name

    identifications = doc.all(root, "mdb:identificationInfo/*")
    if not identifications:
        raise InvalidInputError("missing mdb:identificationInfo")
    ident = identifications[0]
    dataset_id = _dataset_id(doc, ident, name)

    owners = doc.contacts(ident, "owner")
    if not owners:
        raise InvalidInputError("missing point of contact with role 'owner'")
    if len(owners) > 1:
        log.warning("%s: several owner blocks, using the first one", name)
    owner = doc.party(owners[0])
    if not owner.email:
        raise InvalidInputError("owner has no e-mail address")

    record = Record(source=name, dataset_id=dataset_id, owner=owner)

    publishers = doc.contacts(ident, "publisher")
    if publishers:
        if len(publishers) > 1:
            log.warning("%s: several publisher blocks, using the first one", name)
        record.publisher = doc.party(publishers[0])

    citation = "mri:citation/cit:CI_Citation"
    record.titles = doc.texts(ident, f"{citation}/cit:title")
    # replaced in the tree, so that texts() strips the resulting spaces (documentation 4.1)
    for element in doc.all(ident, "mri:abstract//*|mri:purpose//*"):
        if element.text:
            element.text = element.text.replace("&nbsp;", " ")
    record.descriptions = _join_by_language(
        doc.texts(ident, "mri:abstract"), doc.texts(ident, "mri:purpose")
    )
    record.keywords = doc.texts(ident, "mri:descriptiveKeywords/mri:MD_Keywords/mri:keyword")
    # only the CharacterString is looked up in the spatial table
    areas = doc.values(
        ident, "mri:extent/gex:EX_Extent/gex:description/gco:CharacterString/text()"
    )
    record.spatial = [normalise_space(area) for area in areas]

    for date_type in ("publication", "creation", "revision"):
        record.issued = doc.first(
            ident,
            f"{citation}/cit:date/cit:CI_Date[cit:dateType/cit:CI_DateTypeCode"
            f"/@codeListValue='{date_type}']/cit:date/*/text()",
        )
        if record.issued:
            break

    # ISO 8601 strings sort chronologically
    record.version_date = max(
        doc.values(root, "mdb:contentInfo//gfc:FC_FeatureCatalogue/cat:versionDate/*/text()"),
        default="",
    )

    record.topic_categories = doc.values(ident, "mri:topicCategory/mri:MD_TopicCategoryCode/text()")
    record.frequencies = doc.values(
        ident,
        "mri:resourceMaintenance/*/mmi:maintenanceAndUpdateFrequency"
        "/mmi:MD_MaintenanceFrequencyCode/@codeListValue",
    )
    record.languages = doc.values(
        root, "mdb:defaultLocale/lan:PT_Locale/lan:language/lan:LanguageCode/@codeListValue"
    )
    record.reference_systems = doc.values(
        root,
        "mdb:referenceSystemInfo/mrs:MD_ReferenceSystem/mrs:referenceSystemIdentifier"
        "/mcc:MD_Identifier/mcc:code/gco:CharacterString/text()",
    )
    record.license_texts = [
        text
        for text, _ in doc.texts(ident, "mri:resourceConstraints/mco:MD_Constraints/mco:useLimitation")
    ]

    for period in doc.all(ident, "mri:extent//gex:temporalElement//gml:TimePeriod"):
        begin = doc.first(period, "gml:beginPosition/text()")
        end = doc.first(period, "gml:endPosition/text()")
        if begin or end:
            record.temporal.append((begin, end))

    downloads = []
    for element in doc.all(root, _ONLINE):
        protocol = doc.first(element, "cit:protocol/gco:CharacterString/text()")
        if protocol == DOWNLOAD_PROTOCOL:
            downloads.append(doc.online_resource(element))
        elif protocol in RELATION_PROTOCOLS:
            url = doc.first(element, "cit:linkage/gco:CharacterString/text()")
            if url:
                record.relations.append(url)
    if downloads:
        if len(downloads) > 1:
            log.warning("%s: several %s resources, using the first one", name, DOWNLOAD_PROTOCOL)
        record.download = downloads[0]

    if doc.all(ident, "mri:associatedResource"):
        log.warning(
            "%s: mri:associatedResource is present but not mapped "
            "(no rule for dcat:qualifiedRelation)",
            name,
        )
    return record
