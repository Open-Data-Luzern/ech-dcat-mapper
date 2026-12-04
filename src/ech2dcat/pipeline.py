"""Transform a file or a folder of files and write the log file."""

from __future__ import annotations

import json
import logging
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterator

from rdflib import BNode, Graph

from .extract import InvalidInputError, extract_file
from .graph import CONTEXT, build_graph
from .tables import MappingTables

log = logging.getLogger("ech2dcat")


@dataclass
class RunResult:
    log_file: Path
    written: list[Path] = field(default_factory=list)
    skipped: dict[Path, str] = field(default_factory=dict)  # input file -> reason
    warnings: list[str] = field(default_factory=list)


class _Collector(logging.Handler):
    def __init__(self, messages: list[str]):
        super().__init__(logging.WARNING)
        self.messages = messages

    def emit(self, record: logging.LogRecord) -> None:
        if record.levelno == logging.WARNING:
            self.messages.append(record.getMessage())


@contextmanager
def _run_logging(log_file: Path, warnings: list[str]) -> Iterator[None]:
    """Attach the handlers of one run to the package logger and remove them afterwards."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    handlers = (file_handler, _Collector(warnings))
    thread = threading.get_ident()
    previous_level = log.level
    log.setLevel(logging.INFO)
    for handler in handlers:
        # keep parallel runs in other threads out of this run's log
        handler.addFilter(lambda record: record.thread == thread)
        log.addHandler(handler)
    try:
        yield
    finally:
        for handler in handlers:
            log.removeHandler(handler)
            handler.close()
        log.setLevel(previous_level)


def _jsonld(graph: Graph) -> str:
    return graph.serialize(format="json-ld", context=CONTEXT, auto_compact=True, indent=2)


def split_graph(graph: Graph) -> dict[str, Graph]:
    """Distribute the triples: the distribution node, and everything else (dataset part)."""
    parts = {"dataset": Graph(), "distribution": Graph()}
    for part in parts.values():
        for prefix, namespace in CONTEXT.items():
            part.bind(prefix, namespace, override=True, replace=True)
    for triple in graph:
        name = "distribution" if triple[0] == BNode("dist") else "dataset"
        parts[name].add(triple)
    return parts


def _split_jsonld(graph: Graph) -> str:
    """Compact JSON-LD of one part, without empty nodes for resources described elsewhere."""
    document = json.loads(_jsonld(graph))
    if "@graph" in document:
        # rdflib lists a referenced blank node without triples as {"@id": ...}
        document["@graph"] = [node for node in document["@graph"] if set(node) != {"@id"}]
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False)


def serialise(graph: Graph, ttl: bool = False, rdfxml: bool = False) -> dict[str, str]:
    """Return {file extension: content}. JSON-LD is always included."""
    result = {".jsonld": _jsonld(graph)}
    if ttl:
        result[".ttl"] = graph.serialize(format="turtle")
    if rdfxml:
        result[".rdf"] = graph.serialize(format="xml")
    return result


def _input_files(source: Path) -> list[Path]:
    if source.is_file():
        return [source]
    return sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() == ".xml")


def transform(
    input_path: str | Path,
    *,
    ttl: bool = False,
    rdfxml: bool = False,
    split: bool = False,
    output_dir: str | Path | None = None,
    log_file: str | Path | None = None,
    mappings_dir: str | Path | None = None,
) -> RunResult:
    """Transform an XML file, or all XML files of a folder, to DCAT.

    JSON-LD is always written; ``ttl`` and ``rdfxml`` add Turtle and RDF/XML.
    ``split`` also writes the dataset and the distribution to separate JSON-LD
    files in the subfolder ``split`` of the output folder.
    Output and log file go to ``output_dir``, by default the input folder.
    Faulty files are skipped and reported in the result and the log file.

    Raises FileNotFoundError if the input does not exist, and OSError or
    ValueError if a mapping table cannot be read.
    """
    started = datetime.now()
    source = Path(input_path)
    if not source.exists():
        raise FileNotFoundError(f"input not found: {source}")
    tables = MappingTables.load(mappings_dir)

    default_dir = source if source.is_dir() else source.parent
    target = Path(output_dir) if output_dir else default_dir
    target.mkdir(parents=True, exist_ok=True)
    log_path = (
        Path(log_file) if log_file else target / "logs" / f"ech2dcat_{started:%Y-%m-%d_%H-%M-%S}.log"
    )

    result = RunResult(log_file=log_path)
    with _run_logging(log_path, result.warnings):
        files = _input_files(source)
        if not files:
            log.warning("no XML files found in %s", source)
        for path in files:
            try:
                graph = build_graph(extract_file(path), tables)
                # serialise everything first so that a failure leaves no partial output
                outputs = serialise(graph, ttl=ttl, rdfxml=rdfxml)
                files_out = {f"{path.stem}{ext}": content for ext, content in outputs.items()}
                if split:
                    for name, part in split_graph(graph).items():
                        if len(part):  # a record without download URL has no distribution
                            files_out[f"split/{path.stem}_{name}.jsonld"] = _split_jsonld(part)
                for name, content in files_out.items():
                    destination = target / name
                    destination.parent.mkdir(exist_ok=True)
                    destination.write_text(content, encoding="utf-8")
                    result.written.append(destination)
                log.info("%s: written %s", path.name, ", ".join(files_out))
            except InvalidInputError as error:
                result.skipped[path] = str(error)
                log.error("%s: skipped: %s", path.name, error)
            except Exception as error:  # one file must never stop the run
                result.skipped[path] = f"{type(error).__name__}: {error}"
                log.error("%s: skipped: %s", path.name, result.skipped[path], exc_info=True)
        log.info(
            "run finished: %d file(s), %d skipped, %d warning(s)",
            len(files), len(result.skipped), len(result.warnings),
        )
    return result
