from pathlib import Path

import pytest

from ech2dcat import MappingTables

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "metadata" / "ech0271"
EMGE = SAMPLES / "EMGEZHRD_DS.xml"
BIEN = SAMPLES / "BIENSTAO_DS_formatiert.xml"


@pytest.fixture(scope="session")
def tables() -> MappingTables:
    return MappingTables.load(ROOT / "mappings")


@pytest.fixture
def variant(tmp_path):
    """Write a copy of a sample file with text replacements applied."""

    def make(*replacements: tuple[str, str], source: Path = EMGE, name: str = "variant.xml") -> Path:
        text = source.read_text(encoding="utf-8")
        for old, new in replacements:
            assert old in text, f"text not found in sample: {old}"
            text = text.replace(old, new)
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return make
