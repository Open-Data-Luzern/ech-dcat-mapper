"""Lookup tables, read from the CSV files at runtime."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent


def default_mappings_dir() -> Path:
    """Return the repository mapping folder in a source checkout, else the packaged copy."""
    source_tree = _PACKAGE_DIR.parents[1] / "mappings"
    if _PACKAGE_DIR.parent.name == "src" and source_tree.is_dir():
        return source_tree
    return _PACKAGE_DIR / "mappings"


def normalise_space(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _read(path: Path, columns: tuple[str, ...]) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = set(columns) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path.name}: missing column(s) {', '.join(sorted(missing))}")
        return [{key: (row[key] or "").strip() for key in columns} for row in reader]


def _index(path: Path, key: str, value: str) -> dict[str, str]:
    return {row[key]: row[value] for row in _read(path, (key, value)) if row[key] and row[value]}


def _default(path: Path, key: str, value: str) -> tuple[dict[str, str], str]:
    """Read a table with an 'is_default' column that must mark exactly one row."""
    rows = _read(path, (key, value, "is_default"))
    defaults = [row[value] for row in rows if row["is_default"].lower() == "true" and row[value]]
    if len(defaults) != 1:
        raise ValueError(f"{path.name}: exactly one row must have is_default = true")
    return {normalise_space(row[key]): row[value] for row in rows if row[value]}, defaults[0]


@dataclass(frozen=True)
class MappingTables:
    slugs: dict[str, str]  # lower-case owner e-mail -> organisation slug
    licenses: dict[str, str]  # useLimitation text -> licence URI
    default_license: str
    frequencies: dict[str, str]
    themes: dict[str, str]
    languages: dict[str, str]
    formats: dict[str, str]  # lower-case URL file extension -> EU file type URI
    page_format: str  # file type of a URL without file extension (is_default row)
    spatial: dict[str, str]  # area text -> IRI for dct:spatial

    @classmethod
    def load(cls, directory: str | Path | None = None) -> "MappingTables":
        base = Path(directory) if directory else default_mappings_dir()
        slugs: dict[str, str] = {}
        for row in _read(base / "organisation_slugs.csv", ("E-Mail", "Slug")):
            if row["E-Mail"]:
                slugs.setdefault(row["E-Mail"].lower(), row["Slug"])
        licenses, default_license = _default(base / "license_mapping.csv", "source_text", "license_uri")
        formats, page_format = _default(base / "format_mapping.csv", "url_extension", "file_type_uri")
        spatial = {
            normalise_space(area): iri
            for area, iri in _index(base / "spatial_mapping.csv", "area_text", "spatial_iri").items()
        }
        return cls(
            slugs=slugs,
            licenses=licenses,
            default_license=default_license,
            frequencies=_index(base / "frequency_mapping.csv", "iso_code", "eu_frequency_uri"),
            themes=_index(base / "theme_mapping.csv", "iso_topic_category", "eu_theme_uri"),
            languages=_index(base / "language_mapping.csv", "iso639_2_code", "eu_language_uri"),
            formats={extension.lower(): uri for extension, uri in formats.items() if extension},
            page_format=page_format,
            spatial=spatial,
        )
