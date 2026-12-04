import logging

import pytest
from lxml import etree

from ech2dcat import InvalidInputError, extract_file
from ech2dcat.extract import fix_code_lists

from conftest import BIEN, EMGE, SAMPLES

ALTERNATE_TITLE = "<gco:CharacterString>EMGEZHRD_DS</gco:CharacterString>"

EXPECTED = {
    EMGE: {
        "dataset_id": "EMGEZHRD_DS",
        "title": "Erdmandelgras: Einzelherde",
        "issued": "2021-09-21",
        "version_date": "2025-09-03",
        "topic": "biota",
        "frequency": "asNeeded",
        "keywords": 9,
        "shop": "https://daten.geo.lu.ch/produkt/meta/EMGEZHRD_DS",
    },
    BIEN: {
        "dataset_id": "BIENSTAO_DS",
        "title": "Bienenstandorte",
        "issued": "2026-03-14",
        "version_date": "2026-05-22",
        "topic": "farming",
        "frequency": "biannually",
        "keywords": 5,
        "shop": "https://daten.geo.lu.ch/produkt/meta/BIENSTAO_DS",
    },
}


@pytest.mark.parametrize("path", [EMGE, BIEN], ids=lambda p: p.stem)
def test_sample_values(path):
    expected = EXPECTED[path]
    record = extract_file(path)

    assert record.dataset_id == expected["dataset_id"]
    assert record.titles == [(expected["title"], "de")]
    assert record.descriptions and record.descriptions[0][1] == "de"
    assert record.issued == expected["issued"]
    assert record.version_date == expected["version_date"]
    assert record.topic_categories == [expected["topic"]]
    # only the resource maintenance, not mdb:metadataMaintenance
    assert record.frequencies == [expected["frequency"]]
    assert len(record.keywords) == expected["keywords"]
    assert record.spatial == ["Kanton Luzern"]
    assert record.languages == ["ger"]
    assert record.reference_systems == ["EPSG:2056"]
    assert record.license_texts == [
        "öffentlich zugängliche Geobasisdaten",
        "Freie Nutzung. Quellenangabe ist Pflicht.",
    ]
    assert record.owner.email == "lawa@lu.ch"
    assert record.owner.names == [("Dienststelle Landwirtschaft und Wald (lawa)", "de")]
    assert record.publisher.email == "geodaten@lu.ch"
    assert record.publisher.url == "https://geoportal.lu.ch/"
    assert record.publisher.names == [("Kanton Luzern, Abteilung Geoinformation", "de")]
    assert record.download.url == expected["shop"]
    assert record.download.titles == [("Datenshop", "de")]
    assert record.download.descriptions == [("Produktansicht Geodatenshop", "de")]
    assert record.temporal == []
    assert record.relations == []


def test_code_list_colon_is_added():
    root = etree.parse(str(EMGE)).getroot()
    fix_code_lists(root)
    code_lists = [e.get("codeList") for e in root.iter(etree.Element) if e.get("codeList")]
    assert code_lists
    assert not [c for c in code_lists if c.startswith(("http//", "https//"))]


def test_additional_locale_becomes_additional_literal(variant):
    line = '<lan:LocalisedCharacterString locale="#DE">Erdmandelgras: Einzelherde</lan:LocalisedCharacterString>'
    french = '<lan:LocalisedCharacterString locale="#FR">Souchet comestible</lan:LocalisedCharacterString>'
    record = extract_file(variant((line, line + french)))
    assert record.titles == [("Erdmandelgras: Einzelherde", "de"), ("Souchet comestible", "fr")]


def test_plain_character_string_is_german(variant):
    path = variant(
        (
            "<gco:CharacterString>EPSG:2056</gco:CharacterString>",
            "<gco:CharacterString> EPSG:2056 </gco:CharacterString>",
        ),
        ('locale="#DE">Erdmandelgras: Einzelherde</lan:LocalisedCharacterString>', 'locale="#DE"/>'),
    )
    assert extract_file(path).titles == [("Erdmandelgras: Einzelherde", "de")]


def test_spatial_uses_normalised_character_string(variant):
    path = variant(
        (
            "<gco:CharacterString>Kanton Luzern</gco:CharacterString>",
            "<gco:CharacterString>  Kanton\n   Luzern </gco:CharacterString>",
        ),
        ('locale="#DE">Kanton Luzern<', 'locale="#FR">Canton de Lucerne<'),
    )
    assert extract_file(path).spatial == ["Kanton Luzern"]


@pytest.mark.parametrize(
    "replacement, reason",
    [
        (('codeListValue="owner"', 'codeListValue="author"'), "owner"),
        ((">lawa@lu.ch</gco:CharacterString>", "></gco:CharacterString>"), "e-mail"),
        (("</mdb:identificationInfo>", ""), "well-formed"),
    ],
)
def test_invalid_input(variant, replacement, reason):
    with pytest.raises(InvalidInputError, match=reason):
        extract_file(variant(replacement))


@pytest.mark.parametrize(
    "replacements",
    [
        [("cit:alternateTitle", "cit:otherTitle")],
        # only the localised text is left, which must not be used
        [(ALTERNATE_TITLE, "")],
    ],
    ids=["no element", "no CharacterString"],
)
def test_missing_dataset_id(variant, replacements):
    with pytest.raises(InvalidInputError, match="missing dataset ID"):
        extract_file(variant(*replacements))


@pytest.mark.parametrize(
    "element",
    ["<gco:CharacterString/>", "<gco:CharacterString>  \n </gco:CharacterString>"],
    ids=["empty", "whitespace"],
)
def test_empty_dataset_id(variant, element):
    with pytest.raises(InvalidInputError, match="empty dataset ID"):
        extract_file(variant((ALTERNATE_TITLE, element)))


def test_dataset_id_is_stripped_and_ignores_localised_text(variant):
    path = variant(
        (ALTERNATE_TITLE, "<gco:CharacterString>  EMGEZHRD_DS\n </gco:CharacterString>"),
        ('locale="#DE">EMGEZHRD_DS<', 'locale="#DE">OTHER<'),
    )
    assert extract_file(path).dataset_id == "EMGEZHRD_DS"


def test_metadata_identifier_is_not_needed(variant):
    path = variant(("mdb:metadataIdentifier>", "mdb:other>"))
    assert extract_file(path).dataset_id == "EMGEZHRD_DS"


def test_associated_resource_is_reported(variant, caplog):
    path = variant(("<mri:topicCategory>", "<mri:associatedResource/><mri:topicCategory>"))
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        extract_file(path)
    assert "associatedResource" in caplog.text


def _source_text(path, tag):
    root = etree.parse(str(path)).getroot()
    (text,) = root.xpath(
        f"*[local-name()='identificationInfo']/*/*[local-name()='{tag}']"
        "/*[local-name()='CharacterString']/text()"
    )
    return text.replace("&nbsp;", " ").strip()


def _with_texts(tmp_path, content, tag="purpose"):
    """Copy of a sample with mri:purpose (or ``tag``) removed (None) or its texts replaced."""
    tree = etree.parse(str(EMGE))
    (target,) = tree.getroot().xpath(f"//*[local-name()='identificationInfo']/*/*[local-name()='{tag}']")
    if content is None:
        target.getparent().remove(target)
    else:
        for element in target.iter(etree.Element):
            if element.tag.endswith("CharacterString"):
                element.text = content
    path = tmp_path / "variant.xml"
    tree.write(str(path), encoding="utf-8")
    return path


@pytest.mark.parametrize("name", ["ISARIPTA_DS.xml", "EMGEZHRD_DS.xml"])
def test_description_is_abstract_and_purpose(name):
    path = SAMPLES / name
    expected = f"{_source_text(path, 'abstract')}\n\n{_source_text(path, 'purpose')}"
    assert extract_file(path).descriptions == [(expected, "de")]


@pytest.mark.parametrize(
    "content", [None, "", "  \n\t ", " &nbsp; "], ids=["missing", "empty", "whitespace", "nbsp-only"]
)
def test_description_without_purpose_is_abstract(tmp_path, content):
    record = extract_file(_with_texts(tmp_path, content))
    assert record.descriptions == [(_source_text(EMGE, "abstract"), "de")]


@pytest.mark.parametrize("tag", ["abstract", "purpose"])
def test_nbsp_is_replaced_by_space_before_stripping(tmp_path, tag):
    other = "purpose" if tag == "abstract" else "abstract"
    # XML escaping on writing turns this into &amp;nbsp; as in the samples
    record = extract_file(_with_texts(tmp_path, "&nbsp;A&nbsp;B &amp; &lt;C&gt;&nbsp;", tag))
    parts = {tag: "A B &amp; &lt;C&gt;", other: _source_text(EMGE, other)}
    assert record.descriptions == [(f"{parts['abstract']}\n\n{parts['purpose']}", "de")]


def test_nbsp_is_kept_in_distribution_description(variant):
    path = variant(("Produktansicht Geodatenshop", "Produktansicht&amp;nbsp;Geodatenshop"))
    assert extract_file(path).download.descriptions == [("Produktansicht&nbsp;Geodatenshop", "de")]
