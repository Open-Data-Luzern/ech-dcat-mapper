# ech2dcat

Maps eCH-0271 metadata XML (ISO 19115-3, che profile) to DCAT-AP CH 3.0.0.
Usable as a command line tool and as a Python module.

The mapping rules are specified (in German) in
`docs/Dokumentation Mapping eCH-0271 - DCAT.md`.

## Installation

Requires Python 3.10 or later and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

To use the package in another environment, for example on Airflow workers:

```bash
uv build
pip install dist/ech2dcat-0.1.0-py3-none-any.whl
```

## Command line

```bash
uv run ech2dcat INPUT [--ttl] [--rdfxml] [--split] [--output-dir DIR] [--log-file FILE] [--mappings-dir DIR]
```

| Argument | Meaning |
|---|---|
| `INPUT` | One XML file, or a folder. Of a folder, all `*.xml` files are processed (not recursive) |
| `--ttl` | Also write Turtle (`.ttl`) |
| `--rdfxml` | Also write RDF/XML (`.rdf`) |
| `--split` | Also write the dataset and the distribution to two separate JSON-LD files in the subfolder `split` of the output folder (see Output) |
| `--output-dir` | Output folder. Default: the folder of the input |
| `--log-file` | Name and location of the log file |
| `--mappings-dir` | Folder with other mapping tables |

Example:

```bash
uv run ech2dcat metadata/ech0271 --ttl --rdfxml --output-dir output
```

| Exit code | Meaning |
|---|---|
| 0 | All files were written |
| 1 | At least one file was skipped, or no file was found |
| 2 | The run was not possible (input missing, mapping table unreadable, invalid arguments) |

## Python module

```python
from ech2dcat import transform

result = transform("metadata/ech0271", ttl=True, rdfxml=False, split=False, output_dir="output")

result.written   # list of output paths
result.skipped   # {input path: reason}
result.warnings  # warning messages
result.log_file  # path of the log file
```

To work with the RDF graph directly, without writing files:

```python
from ech2dcat import MappingTables, build_graph, extract_file

graph = build_graph(extract_file("file1.xml"), MappingTables.load())
```

Both calls raise `ech2dcat.InvalidInputError` for a file that cannot be processed.

## Output

* JSON-LD (`.jsonld`) is always written, in compact form with a prefix-only `@context`.
* Each input file results in one graph and one file per format, named like the input file.
  Existing files of the same name are overwritten.
* The dataset and the distribution are blank node placeholders (`_:dataset`, `_:dist`);
  EntryScape assigns the real addresses on import. The nodes are listed side by side in
  `@graph` and reference each other by `@id`.
* Blank node labels are kept in JSON-LD and RDF/XML. Turtle writes blank nodes without labels.
* There is no catalog node.

With `--split` (module: `split=True`) the files above are written as before, and two more
JSON-LD files are added in the subfolder `split` of the output folder. They hold the same
graph, split in two. Without `--split` no such files are written.

* `split/<name>_dataset.jsonld`: the dataset with the contact point and the publisher.
* `split/<name>_distribution.jsonld`: the distribution. A file with a single node has no
  `@graph`; the node's keys are next to `@context`.

A time period (`dct:temporal`) belongs to the dataset file. If there is no distribution
(no usable shop URL), only the dataset file is written; a distribution file of an earlier
run is not deleted.

Example: `EINZBAUM_DS.xml` gives `split/EINZBAUM_DS_dataset.jsonld` and
`split/EINZBAUM_DS_distribution.jsonld`. The dataset still refers to `_:dist` and the
distribution still has the id `_:dist`. Blank nodes are local to a file, so the two files
are not linked until the import replaces the placeholder with the real address.

`dct:description` of the dataset is the text of `mri:abstract`, followed by an empty line
and the text of `mri:purpose`, joined per language. A missing or empty `mri:purpose` leaves
the abstract unchanged. In these two texts the character sequence `&nbsp;` is replaced by a
space before surrounding whitespace is removed; other entities are kept.

`dct:spatial` is the IRI that `spatial_mapping.csv` assigns to the area description of
the dataset (whitespace normalised, case-sensitive). Without an entry, the text is written
as a German literal and a warning is logged.

`dct:format` of the distribution is derived from the shop URL (`cit:linkage`): the file
extension of the last path segment (query and fragment ignored, case-insensitive) is looked
up in the column `url_extension` of `format_mapping.csv`. A URL without extension gets the
row marked `is_default` (HTML). For an extension that is not in the table, a warning is
logged and `dct:format` is left out. `mrd:distributionFormat` is not read.

`dct:identifier` is `<dataset ID>@<slug>`, for example `EMGEZHRD_DS@buwd-lawa`. The
dataset ID is the `gco:CharacterString` of `cit:alternateTitle` (the Geopard ID), the slug
comes from `organisation_slugs.csv`. `mdb:metadataIdentifier` is not used.

## Log file and errors

Each run writes one log file, by default `ech2dcat_<YYYY-MM-DD>_<HH-MM-SS>.log` in the
subfolder `logs` of the output folder (created if needed).

Warnings never stop a run, for example a value that is not in a mapping table (the field
is left out; for `dct:spatial` the text is kept; the language code `roh` is ignored without
a warning), a missing publisher or a missing shop URL.

A file is skipped, and listed with the reason, if

* the XML is not well-formed,
* the identification block is missing,
* the dataset ID (`cit:alternateTitle`) is missing or empty,
* there is no owner contact, or the owner has no e-mail address,
* there is no slug for the owner e-mail address, or the slug or dataset ID contains
  characters other than `A-Za-z0-9_-`.

A skipped file produces no output; output of an earlier run is not deleted.

## Mapping tables

The CSV files in `mappings/` are read at the start of every run; see `mappings/README.md`.
In a source checkout the folder `mappings/` is used directly. A built wheel contains a
copy, so rebuild the package after changing a table, or pass `--mappings-dir`
(module: `mappings_dir=`).

A new organisation needs a row in `organisation_slugs.csv`, keyed by the e-mail address
of the owner. Without it, the files of that organisation are skipped. A new area needs a
row in `spatial_mapping.csv`.

## Not mapped

Apart from the fields excluded by the specification (section 7), `dcat:qualifiedRelation`
and `foaf:documentation` are not produced because no mapping rule is defined for them.
A warning is logged if a file contains `mri:associatedResource`.

## Airflow

`examples/airflow/ech2dcat_dag.py` is a DAG with one task that calls `transform`.
Install the package on the workers, copy the file to the DAG folder and set
`ECH2DCAT_INPUT_DIR` and `ECH2DCAT_OUTPUT_DIR`.

## Tests

```bash
uv run pytest
```
