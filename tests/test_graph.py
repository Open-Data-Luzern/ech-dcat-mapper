import csv
import logging

import pytest
from rdflib import BNode, Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, FOAF, RDF, XSD

from ech2dcat import InvalidInputError, MappingTables, build_graph, extract_file
from ech2dcat.graph import VCARD

from conftest import BIEN, EMGE, ROOT, SAMPLES

DATASET = BNode("dataset")
DIST = BNode("dist")
AUTHORITY = "http://publications.europa.eu/resource/authority/"
TERMS_BY = URIRef("https://opendata.swiss/terms-of-use#terms_by")
# expected content of mappings/spatial_mapping.csv; update when the table changes
EXPECTED_SPATIAL = {
    "Kanton Luzern": "https://ld.admin.ch/canton/3",
    "Schweiz": "https://ld.admin.ch/country/CHE",
}


@pytest.fixture
def build(tables, caplog):
    def run(path):
        caplog.set_level(logging.WARNING, logger="ech2dcat")
        return build_graph(extract_file(path), tables)

    return run


@pytest.mark.parametrize(
    "path, theme, frequency", [(EMGE, "ENVI", "AS_NEEDED"), (BIEN, "AGRI", "ANNUAL_2")]
)
def test_dataset_and_distribution(build, caplog, path, theme, frequency):
    graph = build(path)
    record = extract_file(path)
    shop = URIRef(record.download.url)
    value = lambda s, p: graph.value(s, p, any=False)  # fails if there are several values

    assert value(DATASET, RDF.type) == DCAT.Dataset
    assert str(value(DATASET, DCTERMS.identifier)) == f"{path.stem.removesuffix('_formatiert')}@buwd-lawa"
    assert value(DATASET, DCAT.theme) == URIRef(f"{AUTHORITY}data-theme/{theme}")
    assert value(DATASET, DCTERMS.accrualPeriodicity) == URIRef(f"{AUTHORITY}frequency/{frequency}")
    assert value(DATASET, DCTERMS.language) == URIRef(f"{AUTHORITY}language/DEU")
    assert value(DATASET, DCTERMS.conformsTo) == URIRef("http://www.opengis.net/def/crs/EPSG/0/2056")
    assert value(DATASET, DCTERMS.issued) == Literal(record.issued, datatype=XSD.date)
    assert value(DATASET, DCTERMS.modified) == Literal(record.version_date, datatype=XSD.date)
    assert value(DATASET, DCAT.landingPage) == shop
    assert value(DATASET, DCAT.distribution) == DIST
    assert value(DATASET, DCTERMS.creator) is None
    assert value(DATASET, DCTERMS.spatial) == URIRef(EXPECTED_SPATIAL["Kanton Luzern"])

    publisher = value(DATASET, DCTERMS.publisher)
    assert publisher == URIRef("https://geoportal.lu.ch/")
    assert value(publisher, RDF.type) == FOAF.Agent
    assert value(publisher, FOAF.mbox) == URIRef("mailto:geodaten@lu.ch")

    contact = value(DATASET, DCAT.contactPoint)
    assert value(contact, RDF.type) == VCARD.Kind
    assert value(contact, VCARD.hasEmail) == URIRef("mailto:lawa@lu.ch")

    assert value(DIST, DCAT.accessURL) == shop
    assert value(DIST, DCAT.downloadURL) == shop
    assert value(DIST, DCTERMS.format) == URIRef(f"{AUTHORITY}file-type/HTML")
    assert value(DIST, DCTERMS.license) == TERMS_BY
    assert value(DIST, DCTERMS.issued) == Literal(record.version_date, datatype=XSD.date)
    assert value(DIST, DCAT.mediaType) is None
    assert not list(graph.subjects(RDF.type, DCAT.Catalog))
    assert caplog.text == ""


def _rows(name):
    with (ROOT / "mappings" / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize(
    "file, attribute, key, uri, predicate",
    [
        ("theme_mapping.csv", "topic_categories", "iso_topic_category", "eu_theme_uri", DCAT.theme),
        ("frequency_mapping.csv", "frequencies", "iso_code", "eu_frequency_uri", DCTERMS.accrualPeriodicity),
        ("language_mapping.csv", "languages", "iso639_2_code", "eu_language_uri", DCTERMS.language),
    ],
)
def test_code_tables(tables, caplog, file, attribute, key, uri, predicate):
    record = extract_file(EMGE)
    for row in _rows(file):
        setattr(record, attribute, [row[key]])
        graph = build_graph(record, tables)
        assert list(graph.objects(DATASET, predicate)) == [URIRef(row[uri])]

    setattr(record, attribute, ["notInTable"])
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert not list(graph.objects(DATASET, predicate))
    assert "EMGEZHRD_DS.xml" in caplog.text and "notInTable" in caplog.text


@pytest.mark.parametrize("row", _rows("license_mapping.csv"), ids=lambda r: r["license_uri"])
def test_license_table(tables, row):
    record = extract_file(EMGE)
    record.license_texts = ["unrelated", "  " + row["source_text"].replace(" ", "  ")]
    graph = build_graph(record, tables)
    assert graph.value(DIST, DCTERMS.license) == URIRef(row["license_uri"])


@pytest.mark.parametrize("texts", [[], ["unrelated"]])
def test_license_default(tables, caplog, texts):
    record = extract_file(EMGE)
    record.license_texts = texts
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert graph.value(DIST, DCTERMS.license) == TERMS_BY
    assert "dct:license" in caplog.text


def test_spatial_table_content(tables):
    assert tables.spatial == EXPECTED_SPATIAL


@pytest.mark.parametrize("area, iri", EXPECTED_SPATIAL.items())
def test_spatial_table(tables, caplog, area, iri):
    record = extract_file(EMGE)
    record.spatial = [area]
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert list(graph.objects(DATASET, DCTERMS.spatial)) == [URIRef(iri)]
    assert caplog.text == ""


@pytest.mark.parametrize("area", ["Kanton Bern", "kanton luzern", "SCHWEIZ", "Kanton Luzern, Sursee"])
def test_spatial_without_entry_is_german_literal_with_warning(tables, caplog, area):
    record = extract_file(EMGE)
    record.spatial = [area]
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert list(graph.objects(DATASET, DCTERMS.spatial)) == [Literal(area, lang="de")]
    assert "EMGEZHRD_DS.xml: dct:spatial" in caplog.text and area in caplog.text


@pytest.mark.parametrize("replacement", ["<gco:CharacterString> </gco:CharacterString>", ""])
def test_empty_or_missing_spatial_is_left_out_silently(build, caplog, variant, replacement):
    graph = build(variant(("<gco:CharacterString>Kanton Luzern</gco:CharacterString>", replacement)))
    assert graph.value(DATASET, DCTERMS.spatial) is None
    assert caplog.text == ""


@pytest.mark.parametrize("code", ["roh", "ROH"])
def test_romansh_is_ignored_silently(tables, caplog, code):
    record = extract_file(EMGE)
    record.languages = [code, "ger"]
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert list(graph.objects(DATASET, DCTERMS.language)) == [URIRef(f"{AUTHORITY}language/DEU")]
    assert caplog.text == ""


def test_slug_lookup_ignores_case_and_space(tables):
    record = extract_file(EMGE)
    record.owner.email = "  LAWA@LU.CH "
    graph = build_graph(record, tables)
    assert str(graph.value(DATASET, DCTERMS.identifier)).endswith("@buwd-lawa")


EXPECTED_IDENTIFIERS = {
    "BIENSTAO_DS_formatiert.xml": "BIENSTAO_DS@buwd-lawa",
    "EINZBAUM_DS.xml": "EINZBAUM_DS@buwd-rawi",
    "EMGEZHRD_DS.xml": "EMGEZHRD_DS@buwd-lawa",
    "GWSXXXXX_COL.xml": "GWSXXXXX_COL@buwd-uwe",
    "ISARIPTA_DS.xml": "ISARIPTA_DS@buwd-vif",
    "LRIWALDX_DS.xml": "LRIWALDX_DS@buwd-lawa",
    "OMPXXXXX_COL.xml": "OMPXXXXX_COL@buwd-vif",
    "WEINTEST_DS.xml": None,  # no slug for the owner afg@lu.ch: file is skipped
}


def _formats(graph):
    return list(graph.objects(DIST, DCTERMS.format))


@pytest.mark.parametrize("name", [n for n, i in EXPECTED_IDENTIFIERS.items() if i])
def test_shop_url_of_every_sample_is_html(tables, name):
    graph = build_graph(extract_file(SAMPLES / name), tables)
    assert _formats(graph) == [URIRef(f"{AUTHORITY}file-type/HTML")]


@pytest.mark.parametrize(
    "url, code",
    [
        ("https://example.org", "HTML"),
        ("https://example.org/", "HTML"),
        ("https://example.org/produkt/meta/X_DS?file=a.gpkg#b.shp", "HTML"),
        ("https://example.org/v1.0/X_DS", "HTML"),
        ("https://example.org/index.html", "HTML"),
        ("https://example.org/data/x.shp", "SHP"),
        ("https://example.org/data/x.gpkg", "GPKG"),
        ("https://example.org/data/x.gdb", "GDB"),
        ("https://example.org/data/x.GPKG", "GPKG"),
        ("https://example.org/data/x.shp?token=abc.pdf&v=2", "SHP"),
        ("https://example.org/data/x.gpkg?download=true", "GPKG"),
        ("https://example.org/data/x.gdb#part", "GDB"),
    ],
)
def test_format_from_url(tables, caplog, url, code):
    record = extract_file(EMGE)
    record.download.url = url
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert _formats(graph) == [URIRef(f"{AUTHORITY}file-type/{code}")]
    assert caplog.text == ""


def test_unknown_extension_leaves_format_out_with_warning(tables, caplog):
    record = extract_file(EMGE)
    record.download.url = "https://example.org/data/x.pdf?v=1"
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert _formats(graph) == []
    assert graph.value(DIST, DCAT.accessURL) == URIRef(record.download.url)
    assert "EMGEZHRD_DS.xml: dct:format" in caplog.text and "'pdf'" in caplog.text


def test_distribution_format_of_the_source_is_not_read(build, variant):
    graph = build(variant(("OGC GeoPackage (.gpkg)", "Unknown format")))
    assert _formats(graph) == [URIRef(f"{AUTHORITY}file-type/HTML")]


@pytest.mark.parametrize("flags", [("false", "false"), ("true", "true")], ids=["none", "two"])
def test_format_table_needs_exactly_one_default(tmp_path, flags):
    for source in (ROOT / "mappings").glob("*.csv"):
        (tmp_path / source.name).write_bytes(source.read_bytes())
    (tmp_path / "format_mapping.csv").write_text(
        "source_label,file_type_code,file_type_uri,url_extension,is_default\n"
        f"a,A,https://example.org/A,a,{flags[0]}\n"
        f"b,B,https://example.org/B,b,{flags[1]}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="format_mapping.csv: exactly one row"):
        MappingTables.load(tmp_path)


def test_all_samples_have_an_expected_identifier():
    assert {path.name for path in SAMPLES.glob("*.xml")} == set(EXPECTED_IDENTIFIERS)


@pytest.mark.parametrize("name, identifier", EXPECTED_IDENTIFIERS.items())
def test_identifier_of_every_sample(tables, name, identifier):
    record = extract_file(SAMPLES / name)
    if identifier is None:
        assert record.dataset_id == "WEINTEST_DS"
        with pytest.raises(InvalidInputError, match="no slug"):
            build_graph(record, tables)
    else:
        graph = build_graph(record, tables)
        assert list(graph.objects(DATASET, DCTERMS.identifier)) == [Literal(identifier)]


@pytest.mark.parametrize("dataset_id", ["EMGE ZHRD", "EMGE.DS", "a@b", "Bäume_DS", "a/b"])
def test_invalid_dataset_id_skips_file(tables, variant, dataset_id):
    path = variant((
        "<gco:CharacterString>EMGEZHRD_DS</gco:CharacterString>",
        f"<gco:CharacterString>{dataset_id}</gco:CharacterString>",
    ))
    with pytest.raises(InvalidInputError, match="dataset ID .* invalid characters"):
        build_graph(extract_file(path), tables)


def test_unknown_owner_email_skips_file(tables):
    record = extract_file(EMGE)
    record.owner.email = "nobody@lu.ch"
    with pytest.raises(InvalidInputError, match="no slug"):
        build_graph(record, tables)


@pytest.mark.parametrize("slug", ["", "not valid!"])
def test_bad_slug_skips_file(tmp_path, slug):
    for source in (ROOT / "mappings").glob("*.csv"):
        (tmp_path / source.name).write_bytes(source.read_bytes())
    (tmp_path / "organisation_slugs.csv").write_text(
        f"Organisation,E-Mail,Slug\nx,lawa@lu.ch,{slug}\n", encoding="utf-8"
    )
    with pytest.raises(InvalidInputError, match="slug"):
        build_graph(extract_file(EMGE), MappingTables.load(tmp_path))


def test_publisher_without_url_is_blank_node(tables, caplog):
    record = extract_file(EMGE)
    record.publisher.url = ""
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    agent = graph.value(DATASET, DCTERMS.publisher)
    assert isinstance(agent, BNode)
    assert graph.value(agent, FOAF.name) is not None
    assert "dct:publisher" in caplog.text


def test_publisher_without_email_has_no_mbox_and_no_warning(tables, caplog):
    record = extract_file(EMGE)
    record.publisher.email = ""
    with caplog.at_level(logging.WARNING, logger="ech2dcat"):
        graph = build_graph(record, tables)
    assert not list(graph.objects(None, FOAF.mbox))
    assert caplog.text == ""


def test_missing_publisher_warns(build, caplog, variant):
    graph = build(variant(('codeListValue="publisher"', 'codeListValue="author"')))
    assert graph.value(DATASET, DCTERMS.publisher) is None
    assert "publisher" in caplog.text


def test_missing_download_url_warns(build, caplog, variant):
    graph = build(variant(("WWW:DOWNLOAD-APP", "https")))
    assert graph.value(DATASET, DCAT.distribution) is None
    assert graph.value(DATASET, DCAT.landingPage) is None
    assert "WWW:DOWNLOAD-APP" in caplog.text


def test_unsupported_reference_system_warns(build, caplog, variant):
    graph = build(variant(("EPSG:2056", "LV95")))
    assert graph.value(DATASET, DCTERMS.conformsTo) is None
    assert "LV95" in caplog.text


def test_relation_and_temporal_when_source_exists(build, variant):
    online = (
        "<mrd:onLine><cit:CI_OnlineResource>"
        "<cit:linkage><gco:CharacterString>https://example.org/info</gco:CharacterString></cit:linkage>"
        "<cit:protocol><gco:CharacterString>WWW:LINK</gco:CharacterString></cit:protocol>"
        "</cit:CI_OnlineResource></mrd:onLine></mrd:MD_DigitalTransferOptions>"
    )
    period = (
        "<gex:temporalElement><gex:EX_TemporalExtent><gex:extent><gml:TimePeriod>"
        "<gml:beginPosition>2020-01-01</gml:beginPosition><gml:endPosition>2021</gml:endPosition>"
        "</gml:TimePeriod></gex:extent></gex:EX_TemporalExtent></gex:temporalElement></gex:EX_Extent>"
    )
    graph = build(variant(
        ("</mrd:MD_DigitalTransferOptions>", online), ("</gex:EX_Extent>", period)
    ))
    assert graph.value(DATASET, DCTERMS.relation) == URIRef("https://example.org/info")
    node = graph.value(DATASET, DCTERMS.temporal)
    assert graph.value(node, RDF.type) == DCTERMS.PeriodOfTime
    assert graph.value(node, DCAT.startDate) == Literal("2020-01-01", datatype=XSD.date)
    assert graph.value(node, DCAT.endDate).datatype == XSD.gYear
