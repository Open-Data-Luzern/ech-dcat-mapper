# CLAUDE.md

## Project

Python pipeline that maps eCH-0271 metadata XML (ISO 19115-3, che profile) to DCAT-AP CH 3.0.0.
It must work as a CLI tool and as an importable Python module (e.g. inside an Airflow DAG).

## Source of truth

Read these before writing code, in this order:

1. `docs/Aufgabenstellung Mapping eCH-0271 - DCAT.md` - task description and build expectations (section "Erwartung von Build").
2. `docs/Dokumentation Mapping eCH-0271 - DCAT.md` - complete mapping specification (German). Sections 1-8 and 12 are binding. Section 9 lists open points: do not invent decisions for them, flag them.
3. `docs/field_mappings.xlsx` - field list with decisions (columns J and K).
4. `mappings/*.csv` - lookup tables (license, frequency, theme, language, format, organisation slugs). Read them at runtime, never hard-code their contents. See `mappings/README.md`.
5. `metadata/ech0271/*.xml` - sample inputs, to be used in tests.
6. `docs/Claude-outputs/rdflib_examples.py` - untested sketch only. Verify it by running it.

## Stack

- Python, managed with `uv` (pyproject.toml, lockfile).
- `lxml` for XML, `rdflib` for RDF. Established libraries only.
- JSON-LD output is compact (`context=..., auto_compact=True`), with the `@context` from documentation section 1.1.
- Dataset and Distribution are blank-node placeholders (`BNode("dataset")`, `BNode("dist")`); no catalog node.

## Deliverables

- Pipeline usable as CLI and as module.
- Tests (pytest) using the sample XML files, including a check of the JSON-LD blank-node output.
- A simple Airflow DAG example that calls the module.
- `README.md` with usage.

## Conventions

- Code comments, docstrings and README files: English only.
- No emojis in README files or documentation.
- Only `@codeListValue` is evaluated; normalise `@codeList` as described in the documentation.
- Warnings (value not in a mapping table, missing URL/publisher) go to the log file and never abort the run.
- A faulty input file is skipped and logged with file name and reason; other files continue.
- Log file: `ech2dcat_<YYYY-MM-DD>_<HH-MM-SS>.log`.
- Output file name = input file name with the format extension (`.jsonld`, `.ttl`, `.rdf`).

## Rules for working in this repository

- Do not commit, push or open pull requests without asking first.
- If the specification is unclear or contradictory, ask before building; give examples from the sample metadata.
- Do not modify files in `docs/` or `mappings/` without asking; report suspected errors instead.
- Run the tests and the pipeline on both sample files before reporting the work as done.
