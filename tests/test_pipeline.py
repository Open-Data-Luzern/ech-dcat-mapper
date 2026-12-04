import json
import re
import shutil

import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from ech2dcat import transform
from ech2dcat.cli import main
from ech2dcat.tables import default_mappings_dir

from conftest import BIEN, EMGE, ROOT


def test_default_writes_only_jsonld(tmp_path):
    result = transform(EMGE, output_dir=tmp_path)
    assert result.written == [tmp_path / "EMGEZHRD_DS.jsonld"]
    assert result.skipped == {} and result.warnings == []
    assert re.fullmatch(r"ech2dcat_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.log", result.log_file.name)
    assert result.log_file.parent == tmp_path / "logs" and result.log_file.exists()


def test_output_next_to_input(tmp_path):
    source = tmp_path / "file1.xml"
    shutil.copy(EMGE, source)
    result = transform(source)
    assert result.written == [tmp_path / "file1.jsonld"]
    assert result.log_file.parent == tmp_path / "logs"


@pytest.mark.parametrize("sample", [EMGE, BIEN], ids=lambda p: p.stem)
def test_three_formats_hold_the_same_graph(tmp_path, sample):
    result = transform(sample, ttl=True, rdfxml=True, output_dir=tmp_path)
    assert [p.suffix for p in result.written] == [".jsonld", ".ttl", ".rdf"]
    graphs = [
        Graph().parse(path, format=fmt)
        for path, fmt in zip(result.written, ("json-ld", "turtle", "xml"))
    ]
    assert len(graphs[0]) > 20
    assert isomorphic(graphs[0], graphs[1]) and isomorphic(graphs[0], graphs[2])


@pytest.mark.parametrize("sample", [EMGE, BIEN], ids=lambda p: p.stem)
def test_compact_jsonld_blank_node_placeholders(tmp_path, sample):
    result = transform(sample, output_dir=tmp_path)
    document = json.loads(result.written[0].read_text(encoding="utf-8"))

    assert set(document["@context"]) == {"dcat", "dcterms", "foaf", "vcard", "xsd"}
    nodes = {node["@id"]: node for node in document["@graph"]}
    dataset, dist = nodes["_:dataset"], nodes["_:dist"]
    assert dataset["@type"] == "dcat:Dataset"
    assert dist["@type"] == "dcat:Distribution"
    assert dataset["dcat:distribution"] == {"@id": "_:dist"}
    assert dataset["dcterms:title"]["@language"] == "de"
    # no own address for dataset or distribution, and no catalog
    types = [node["@type"] for node in document["@graph"]]
    assert types.count("dcat:Dataset") == types.count("dcat:Distribution") == 1
    assert "dcat:Catalog" not in types


def test_faulty_files_are_skipped_and_logged(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    shutil.copy(EMGE, source / "good.xml")
    (source / "broken.xml").write_text("<a><b></a>", encoding="utf-8")
    (source / "noslug.xml").write_text(
        EMGE.read_text(encoding="utf-8").replace("lawa@lu.ch", "x@lu.ch"), encoding="utf-8"
    )
    (source / "notes.txt").write_text("ignored", encoding="utf-8")
    log_file = tmp_path / "logs" / "run.log"

    result = transform(source, output_dir=tmp_path / "out", log_file=log_file)

    assert [p.name for p in result.written] == ["good.jsonld"]
    assert sorted(p.name for p in result.skipped) == ["broken.xml", "noslug.xml"]
    log_text = log_file.read_text(encoding="utf-8")
    assert re.search(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d+ ERROR broken.xml: skipped: XML", log_text, re.M)
    assert "noslug.xml: skipped: no slug" in log_text


def test_warnings_go_to_the_log_of_their_run_only(tmp_path, variant):
    odd = variant(('codeListValue="asNeeded"', 'codeListValue="sometimes"'))
    first = transform(odd, output_dir=tmp_path / "a")
    second = transform(EMGE, output_dir=tmp_path / "b")
    assert "variant.xml: dct:accrualPeriodicity" in first.log_file.read_text(encoding="utf-8")
    assert "WARNING" in first.log_file.read_text(encoding="utf-8")
    assert "sometimes" not in second.log_file.read_text(encoding="utf-8")
    assert len(first.warnings) == 1 and second.warnings == []


def _stable(path):
    """File content without the random blank node labels, which differ between runs."""
    return sorted(re.sub(r"_:N[0-9a-f]{32}", "_:N", path.read_text(encoding="utf-8")).splitlines())


def _unordered(value):
    """The order of several values of one property has no meaning in RDF."""
    if isinstance(value, dict):
        return {key: _unordered(item) for key, item in value.items()}
    if isinstance(value, list):
        return sorted((_unordered(item) for item in value), key=repr)
    return value


def test_without_split_there_is_no_split_folder(tmp_path):
    result = transform(EMGE, ttl=True, rdfxml=True, output_dir=tmp_path)
    assert not (tmp_path / "split").exists()
    assert all(path.parent == tmp_path for path in result.written)


@pytest.mark.parametrize("sample", [EMGE, BIEN], ids=lambda p: p.stem)
def test_split_writes_dataset_and_distribution(tmp_path, sample):
    out = tmp_path / "out"
    result = transform(sample, split=True, output_dir=out)

    dataset_file = out / "split" / f"{sample.stem}_dataset.jsonld"
    distribution_file = out / "split" / f"{sample.stem}_distribution.jsonld"
    assert result.written == [out / f"{sample.stem}.jsonld", dataset_file, distribution_file]
    assert sorted((out / "split").iterdir()) == [dataset_file, distribution_file]

    full, dataset, distribution = (
        json.loads(path.read_text(encoding="utf-8")) for path in result.written
    )
    assert dataset["@context"] == distribution["@context"] == full["@context"]

    nodes = {node["@id"]: node for node in dataset["@graph"]}
    types = [node["@type"] for node in nodes.values()]
    assert {"dcat:Dataset", "vcard:Kind", "foaf:Agent"} <= set(types)
    assert "dcat:Distribution" not in types
    assert len(nodes) == 3 and "_:dist" not in nodes
    assert nodes["_:dataset"]["dcat:distribution"] == {"@id": "_:dist"}
    assert nodes["_:dataset"]["dcat:contactPoint"]["@id"] in nodes
    assert nodes["_:dataset"]["dcterms:publisher"]["@id"] in nodes

    # a single node is written without @graph
    assert "@graph" not in distribution
    assert distribution["@id"] == "_:dist"
    assert distribution["@type"] == "dcat:Distribution"

    # the same graph, only distributed
    whole, first, second = (Graph().parse(path, format="json-ld") for path in result.written)
    assert len(first) + len(second) == len(whole)
    # separate parsing renames blank nodes, so compare the nodes as written
    full_nodes = {node["@id"]: node for node in full["@graph"]}
    distribution.pop("@context")
    assert _unordered({**nodes, "_:dist": distribution}) == _unordered(full_nodes)


def test_split_leaves_the_other_output_unchanged(tmp_path):
    plain = transform(EMGE, ttl=True, rdfxml=True, output_dir=tmp_path / "plain")
    split = transform(EMGE, ttl=True, rdfxml=True, split=True, output_dir=tmp_path / "split_run")
    assert [p.name for p in split.written[:3]] == [p.name for p in plain.written]
    for before, after, fmt in zip(plain.written, split.written, ("json-ld", "turtle", "xml")):
        assert before.parent.name == "plain" and after.parent.name == "split_run"
        assert isomorphic(Graph().parse(before, format=fmt), Graph().parse(after, format=fmt))
    assert _stable(plain.written[0]) == _stable(split.written[0])


def test_split_next_to_input(tmp_path):
    source = tmp_path / "file1.xml"
    shutil.copy(EMGE, source)
    transform(source, split=True)
    assert (tmp_path / "split" / "file1_dataset.jsonld").is_file()
    assert (tmp_path / "split" / "file1_distribution.jsonld").is_file()


def test_split_without_distribution_writes_only_the_dataset(tmp_path, variant):
    source = variant(("WWW:DOWNLOAD-APP", "WWW:OTHER"))
    result = transform(source, split=True, output_dir=tmp_path / "out")
    assert [p.name for p in result.written] == ["variant.jsonld", "variant_dataset.jsonld"]
    assert len(result.warnings) == 1 and "no distribution written" in result.warnings[0]


def test_cli_split(tmp_path):
    assert main([str(EMGE), "--split", "--output-dir", str(tmp_path)]) == 0
    assert len(list((tmp_path / "split").iterdir())) == 2


def _jsonld_dataset(path):
    document = json.loads(path.read_text(encoding="utf-8"))
    return next(node for node in document["@graph"] if node["@id"] == "_:dataset")


def test_spatial_without_entry_in_output_and_log(tmp_path, variant):
    source = variant(
        (
            "<gco:CharacterString>Kanton Luzern</gco:CharacterString>",
            "<gco:CharacterString>Kanton Bern</gco:CharacterString>",
        )
    )
    result = transform(source, output_dir=tmp_path / "out")

    assert result.skipped == {}
    dataset = _jsonld_dataset(result.written[0])
    assert dataset["dcterms:spatial"] == {"@language": "de", "@value": "Kanton Bern"}
    assert re.search(
        r"WARNING variant\.xml: dct:spatial: no IRI for value 'Kanton Bern' in spatial_mapping\.csv",
        result.log_file.read_text(encoding="utf-8"),
    )


@pytest.mark.parametrize(
    "element, reason",
    [
        ("", "missing dataset ID"),
        ("<gco:CharacterString> </gco:CharacterString>", "empty dataset ID"),
        ("<gco:CharacterString>not valid!</gco:CharacterString>", "contains invalid characters"),
    ],
    ids=["missing", "empty", "invalid"],
)
def test_bad_dataset_id_is_skipped_and_logged(tmp_path, variant, element, reason):
    source = variant(("<gco:CharacterString>EMGEZHRD_DS</gco:CharacterString>", element))
    result = transform(source, output_dir=tmp_path / "out")

    assert result.written == [] and list(result.skipped) == [source]
    assert re.search(
        rf"ERROR variant\.xml: skipped: .*{reason}", result.log_file.read_text(encoding="utf-8")
    )


def test_spatial_table_is_read_on_every_run(tmp_path):
    mappings = tmp_path / "mappings"
    shutil.copytree(default_mappings_dir(), mappings)
    table = mappings / "spatial_mapping.csv"

    def spatial(run):
        result = transform(EMGE, output_dir=tmp_path / run, mappings_dir=mappings)
        return _jsonld_dataset(result.written[0])["dcterms:spatial"]

    for run, iri in (("a", "https://example.org/area/1"), ("b", "https://example.org/area/2")):
        table.write_text(f"area_text,spatial_iri\nKanton Luzern,{iri}\n", encoding="utf-8")
        assert spatial(run) == {"@id": iri}

    table.write_text("area_text,spatial_iri\n", encoding="utf-8")
    assert spatial("c") == {"@language": "de", "@value": "Kanton Luzern"}


def test_source_checkout_uses_repository_mappings():
    assert default_mappings_dir() == ROOT / "mappings"


def test_missing_input(tmp_path):
    with pytest.raises(FileNotFoundError):
        transform(tmp_path / "nothing.xml")


def test_cli(tmp_path, capsys):
    source = tmp_path / "in"
    source.mkdir()
    for sample in (EMGE, BIEN):
        shutil.copy(sample, source)
    out = tmp_path / "out"
    assert main([str(source), "--ttl", "--rdfxml", "--output-dir", str(out),
                 "--log-file", str(tmp_path / "x.log")]) == 0
    assert len(list(out.iterdir())) == 6
    assert (tmp_path / "x.log").exists()
    assert main([str(tmp_path / "missing")]) == 2
    broken = tmp_path / "broken.xml"
    broken.write_text("<a>", encoding="utf-8")
    assert main([str(broken)]) == 1
    assert "skipped" in capsys.readouterr().err


def test_no_nbsp_in_any_sample_output(tmp_path):
    result = transform(ROOT / "metadata" / "ech0271", ttl=True, rdfxml=True, output_dir=tmp_path)
    assert result.written
    for path in result.written:
        assert "nbsp" not in path.read_text(encoding="utf-8"), path.name
