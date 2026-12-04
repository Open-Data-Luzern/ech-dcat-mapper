"""Command line interface."""

from __future__ import annotations

import argparse
import sys

from .pipeline import transform


_DESCRIPTION = """\
Map eCH-0271 metadata XML (ISO 19115-3, che profile) to DCAT-AP CH.

For every input file, a JSON-LD file (compact) is written. Turtle and RDF/XML
are optional. The output file has the name of the input file with the
extension of the format. A faulty file is skipped and logged, the other files
are still processed. Warnings and skipped files are written to a log file.
"""

_EPILOG = """\
examples:
  ech2dcat metadata/ech0271/EINZBAUM_DS.xml
  ech2dcat metadata/ech0271 --ttl --rdfxml --output-dir output
  ech2dcat metadata/ech0271 --split --output-dir output

exit codes:
  0  all files were written
  1  at least one file was skipped, or no file was found
  2  the run was not possible (input missing, mapping table unreadable,
     invalid arguments)
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ech2dcat",
        description=_DESCRIPTION,
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "input",
        metavar="INPUT",
        help="XML file, or folder: all *.xml files in it are processed (not recursive)",
    )
    parser.add_argument("--ttl", action="store_true", help="also write Turtle (.ttl)")
    parser.add_argument("--rdfxml", action="store_true", help="also write RDF/XML (.rdf)")
    parser.add_argument(
        "--split",
        action="store_true",
        help="also write dataset and distribution to separate JSON-LD files "
        "(<name>_dataset.jsonld, <name>_distribution.jsonld) in the subfolder 'split'",
    )
    parser.add_argument(
        "--output-dir", metavar="DIR", help="output folder (default: folder of the input)"
    )
    parser.add_argument(
        "--log-file",
        metavar="FILE",
        help="log file path (default: ech2dcat_<date>_<time>.log in the subfolder 'logs' of the output folder)",
    )
    parser.add_argument(
        "--mappings-dir", metavar="DIR", help="folder with the mapping CSV files"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Exit code 0: all files written, 1: files skipped or none found, 2: run not possible."""
    args = _parser().parse_args(argv)
    try:
        result = transform(
            args.input,
            ttl=args.ttl,
            rdfxml=args.rdfxml,
            split=args.split,
            output_dir=args.output_dir,
            log_file=args.log_file,
            mappings_dir=args.mappings_dir,
        )
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for path in result.written:
        print(path)
    for path, reason in result.skipped.items():
        print(f"skipped {path}: {reason}", file=sys.stderr)
    print(f"{len(result.warnings)} warning(s), log: {result.log_file}", file=sys.stderr)
    return 1 if result.skipped or not result.written else 0


if __name__ == "__main__":
    sys.exit(main())
