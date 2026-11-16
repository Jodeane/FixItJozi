"""Audit real catalog coverage and compiled messages; never count English filler."""
import argparse
import gettext
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.languages import LANGUAGE_OPTIONS
from tools.compile_translations import read_catalog
from tools.extract_messages import extract_messages


def audit():
    canonical = set(json.loads((ROOT / "locale/messages.json").read_text(encoding="utf-8")))
    actual = set(extract_messages())
    if canonical != actual:
        raise ValueError("Marked messages changed. Export and translate the updated keys before auditing.")
    report = {}
    for language in LANGUAGE_OPTIONS:
        code = language["code"]
        if code == "en":
            report[code] = {"name": language["name"], "translated": len(canonical), "total": len(canonical), "missing": 0, "status": "source"}
            continue
        directory = ROOT / "locale" / code
        source = directory / "LC_MESSAGES/django.po"
        catalog = read_catalog(source)
        declared = set(json.loads((directory / "omitted.json").read_text(encoding="utf-8"))) if (directory / "omitted.json").exists() else set()
        declared &= canonical  # Retired source strings do not affect current coverage.
        missing = canonical - catalog.keys()
        if missing != declared:
            raise ValueError(f"{code}: coverage differs from its documented English fallbacks.")
        with source.with_suffix(".mo").open("rb") as file:
            compiled = gettext.GNUTranslations(file)
        for message in canonical - missing:
            translated = catalog[message]
            if set(re.findall(r"%\([^)]+\)[a-z]", message)) != set(re.findall(r"%\([^)]+\)[a-z]", translated)):
                raise ValueError(f"{code}: changed placeholder in {message!r}")
            if compiled.gettext(message) != translated:
                raise ValueError(f"{code}: compiled catalog is stale")
        report[code] = {"name": language["name"], "translated": len(canonical) - len(missing),
            "total": len(canonical), "missing": len(missing), "status": "draft; fluent-speaker review pending"}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Update locale/coverage.json with measured coverage")
    args = parser.parse_args()
    report = audit()
    if args.write:
        (ROOT / "locale/coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for code, row in report.items():
        print(f'{code}: {row["translated"]}/{row["total"]} marked messages; {row["missing"]} English fallbacks')
