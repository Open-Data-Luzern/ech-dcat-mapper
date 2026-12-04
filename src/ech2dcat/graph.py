"""Build the DCAT graph for one extracted record."""

from __future__ import annotations

import logging
import re

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, FOAF, RDF, XSD

from .extract import InvalidInputError, Record, Texts
from .tables import MappingTables, normalise_space

log = logging.getLogger("ech2dcat")

VCARD = Namespace("http://www.w3.org/2006/vcard/ns#")

# Prefix-only context (documentation section 1.1)
CONTEXT = {
    "dcat": str(DCAT),
    "dcterms": str(DCTERMS),
    "foaf": str(FOAF),
    "vcard": str(VCARD),
    "xsd": str(XSD),
}

# Romansh is ignored on purpose (documentation section 6.4)
_IGNORED_LANGUAGES = {"roh"}

_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")
_URL_PATTERN = re.compile(r"https?://[^\s<>\"{}|\\^`]+")
_EMAIL_PATTERN = re.compile(r"[^\s<>\"{}|\\^`@]+@[^\s<>\"{}|\\^`@]+")
_TIME_ZONE = r"(Z|[+-]\d{2}:\d{2})?"
_DATE_TYPES = (
    (re.compile(rf"\d{{4}}-\d{{2}}-\d{{2}}{_TIME_ZONE}"), XSD.date),
    (re.compile(rf"\d{{4}}-\d{{2}}-\d{{2}}T\d{{2}}:\d{{2}}:\d{{2}}(\.\d+)?{_TIME_ZONE}"), XSD.dateTime),
    (re.compile(r"\d{4}-\d{2}"), XSD.gYearMonth),
    (re.compile(r"\d{4}"), XSD.gYear),
)


class _Builder:
    def __init__(self, record: Record):
        self.record = record
        self.graph = Graph()
        for prefix, namespace in CONTEXT.items():
            self.graph.bind(prefix, namespace, override=True, replace=True)

    def warn(self, message: str, *args: object) -> None:
        log.warning("%s: " + message, self.record.source, *args)

    def add(self, subject, predicate, obj) -> None:
        self.graph.add((subject, predicate, obj))

    def texts(self, subject, predicate, texts: Texts, field: str, required: bool = False) -> None:
        added = False
        for text, language in texts:
            try:
                literal = Literal(text, lang=language)
            except ValueError:
                self.warn("%s: invalid language tag %r", field, language)
                continue
            self.add(subject, predicate, literal)
            added = True
        if required and not added:
            self.warn("%s: no value found", field)

    def date(self, subject, predicate, value: str, field: str) -> None:
        for pattern, datatype in _DATE_TYPES:
            if pattern.fullmatch(value):
                # normalize=False keeps the lexical form of the source
                self.add(subject, predicate, Literal(value, datatype=datatype, normalize=False))
                return
        self.warn("%s: unsupported date value %r", field, value)

    def url(self, value: str, field: str) -> URIRef | None:
        if _URL_PATTERN.fullmatch(value):
            return URIRef(value)  # taken unchanged
        if value:
            self.warn("%s: invalid URL %r", field, value)
        return None

    def mailto(self, value: str, field: str) -> URIRef | None:
        if _EMAIL_PATTERN.fullmatch(value):
            return URIRef(f"mailto:{value}")
        if value:
            self.warn("%s: invalid e-mail address %r", field, value)
        return None

    def codes(self, subject, predicate, values: list[str], table: dict[str, str], field: str,
              single: bool = False) -> None:
        """Map code values through a lookup table; unknown values are logged and left out."""
        uris = []
        for value in values:
            if value in table:
                uris.append(URIRef(table[value]))
            else:
                self.warn("%s: value %r is not in the mapping table", field, value)
        if single and len(set(uris)) > 1:
            self.warn("%s: several values, using the first one", field)
            uris = uris[:1]
        for uri in uris:
            self.add(subject, predicate, uri)


def _identifier(record: Record, tables: MappingTables) -> str:
    """[dataset ID]@[organisation slug of the owner]."""
    if not _ID_PATTERN.fullmatch(record.dataset_id):
        raise InvalidInputError(
            f"dataset ID {record.dataset_id!r} (cit:alternateTitle) contains invalid characters"
        )
    email = record.owner.email.strip()
    slug = tables.slugs.get(email.lower())
    if not slug:
        raise InvalidInputError(f"no slug for owner e-mail {email!r} in organisation_slugs.csv")
    if not _ID_PATTERN.fullmatch(slug):
        raise InvalidInputError(f"slug {slug!r} for owner e-mail {email!r} contains invalid characters")
    return f"{record.dataset_id}@{slug}"


def _add_publisher(b: _Builder, dataset: BNode) -> None:
    publisher = b.record.publisher
    if publisher is None:
        b.warn("dct:publisher: no point of contact with role 'publisher'")
        return
    agent = b.url(publisher.url, "dct:publisher")
    if agent is None:
        b.warn("dct:publisher: no usable URL, using a blank node")
        agent = BNode()
    b.add(agent, RDF.type, FOAF.Agent)
    b.texts(agent, FOAF.name, publisher.names, "foaf:name", required=True)
    mailbox = b.mailto(publisher.email, "foaf:mbox")
    if mailbox is not None:
        b.add(agent, FOAF.mbox, mailbox)
    b.add(dataset, DCTERMS.publisher, agent)


def _add_contact_point(b: _Builder, dataset: BNode) -> None:
    owner = b.record.owner
    contact = BNode()
    b.add(contact, RDF.type, VCARD.Kind)
    b.texts(contact, VCARD.fn, owner.names, "vcard:fn", required=True)
    email = b.mailto(owner.email, "vcard:hasEmail")
    if email is not None:
        b.add(contact, VCARD.hasEmail, email)
    b.add(dataset, DCAT.contactPoint, contact)


def _add_conforms_to(b: _Builder, dataset: BNode) -> None:
    for value in b.record.reference_systems:
        match = re.fullmatch(r"EPSG:([0-9]+)", re.sub(r"\s", "", value))
        if match:
            uri = f"http://www.opengis.net/def/crs/EPSG/0/{match.group(1)}"
            b.add(dataset, DCTERMS.conformsTo, URIRef(uri))
        else:
            b.warn("dct:conformsTo: unsupported reference system %r", value)


def _add_spatial(b: _Builder, dataset: BNode, tables: MappingTables) -> None:
    """IRI from the spatial table, else the area text as a German literal."""
    for area in b.record.spatial:
        iri = tables.spatial.get(area)  # exact, case-sensitive comparison
        uri = b.url(iri, "dct:spatial") if iri else None
        if uri is not None:
            b.add(dataset, DCTERMS.spatial, uri)
        else:
            b.warn("dct:spatial: no IRI for value %r in spatial_mapping.csv", area)
            b.add(dataset, DCTERMS.spatial, Literal(area, lang="de"))


def _add_temporal(b: _Builder, dataset: BNode) -> None:
    for begin, end in b.record.temporal:
        period = BNode()
        b.add(period, RDF.type, DCTERMS.PeriodOfTime)
        if begin:
            b.date(period, DCAT.startDate, begin, "dct:temporal")
        if end:
            b.date(period, DCAT.endDate, end, "dct:temporal")
        if (period, DCAT.startDate, None) in b.graph or (period, DCAT.endDate, None) in b.graph:
            b.add(dataset, DCTERMS.temporal, period)
        else:
            b.graph.remove((period, None, None))


def _license(b: _Builder, tables: MappingTables) -> URIRef:
    """First useLimitation text found in the table, else the default licence."""
    for text in b.record.license_texts:
        uri = tables.licenses.get(normalise_space(text))
        if uri:
            return URIRef(uri)
    b.warn(
        "dct:license: no known licence text in %r, using the default",
        b.record.license_texts,
    )
    return URIRef(tables.default_license)


def _add_format(b: _Builder, distribution: BNode, url: str, tables: MappingTables) -> None:
    """File type from the extension of the last path segment of the URL (documentation 6.5)."""
    path = re.split(r"[?#]", url, maxsplit=1)[0].partition("://")[2].partition("/")[2]
    extension = path.rpartition("/")[2].rpartition(".")
    extension = extension[2].lower() if extension[1] else ""
    uri = tables.formats.get(extension) if extension else tables.page_format
    if uri:
        b.add(distribution, DCTERMS.format, URIRef(uri))
    else:
        b.warn("dct:format: file extension %r of URL %r is not in the mapping table", extension, url)


def _add_distribution(b: _Builder, dataset: BNode, tables: MappingTables) -> None:
    """Exactly one distribution; the shop URL is accessURL, downloadURL and landing page."""
    resource = b.record.download
    url = b.url(resource.url, "dcat:accessURL") if resource else None
    if url is None:
        b.warn("dcat:distribution: no usable WWW:DOWNLOAD-APP URL, no distribution written")
        return
    distribution = BNode("dist")  # placeholder, EntryScape assigns the address on import
    b.add(distribution, RDF.type, DCAT.Distribution)
    b.add(distribution, DCAT.accessURL, url)
    b.add(distribution, DCAT.downloadURL, url)
    b.texts(distribution, DCTERMS.title, resource.titles, "distribution dct:title")
    b.texts(distribution, DCTERMS.description, resource.descriptions, "distribution dct:description")
    _add_format(b, distribution, str(url), tables)
    b.add(distribution, DCTERMS.license, _license(b, tables))
    if b.record.version_date:
        b.date(distribution, DCTERMS.issued, b.record.version_date, "distribution dct:issued")
    b.add(dataset, DCAT.landingPage, url)
    b.add(dataset, DCAT.distribution, distribution)


def build_graph(record: Record, tables: MappingTables) -> Graph:
    """Return the DCAT graph. Raises InvalidInputError if the file has to be skipped."""
    identifier = _identifier(record, tables)
    b = _Builder(record)
    dataset = BNode("dataset")  # placeholder, EntryScape assigns the address on import
    b.add(dataset, RDF.type, DCAT.Dataset)
    b.add(dataset, DCTERMS.identifier, Literal(identifier))

    b.texts(dataset, DCTERMS.title, record.titles, "dct:title", required=True)
    b.texts(dataset, DCTERMS.description, record.descriptions, "dct:description", required=True)
    b.texts(dataset, DCAT.keyword, record.keywords, "dcat:keyword")
    _add_spatial(b, dataset, tables)

    if record.issued:
        b.date(dataset, DCTERMS.issued, record.issued, "dct:issued")
    else:
        b.warn("dct:issued: no citation date found")
    if record.version_date:
        b.date(dataset, DCTERMS.modified, record.version_date, "dct:modified")
    else:
        b.warn("dct:modified and distribution dct:issued: no cat:versionDate found")

    b.codes(dataset, DCAT.theme, record.topic_categories, tables.themes, "dcat:theme")
    b.codes(dataset, DCTERMS.accrualPeriodicity, record.frequencies, tables.frequencies,
            "dct:accrualPeriodicity", single=True)
    languages = [code for code in record.languages if code.lower() not in _IGNORED_LANGUAGES]
    b.codes(dataset, DCTERMS.language, languages, tables.languages, "dct:language")

    _add_publisher(b, dataset)
    _add_contact_point(b, dataset)
    _add_conforms_to(b, dataset)
    _add_temporal(b, dataset)
    for value in record.relations:
        relation = b.url(value, "dct:relation")
        if relation is not None:
            b.add(dataset, DCTERMS.relation, relation)
    _add_distribution(b, dataset, tables)
    return b.graph
