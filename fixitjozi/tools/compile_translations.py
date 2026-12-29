"""Compile local gettext catalogs without GNU gettext or extra dependencies.

Run from any directory: python tools/compile_translations.py
"""

import ast
from pathlib import Path
import struct


ROOT = Path(__file__).resolve().parent.parent


def read_catalog(path):
    """Read the msgid/msgstr, context and plural syntax used by PO catalogs."""
    catalog = {}
    entry = {}
    field = None
    fuzzy = False

    def save_entry():
        if "msgid" not in entry or fuzzy:
            return
        message = entry["msgid"]
        if "msgctxt" in entry:
            message = entry["msgctxt"] + "\x04" + message
        if "msgid_plural" in entry:
            message += "\x00" + entry["msgid_plural"]
            values = [entry[key] for key in sorted(
                (key for key in entry if key.startswith("msgstr[")),
                key=lambda key: int(key[7:-1]))]
            translated = "\x00".join(values)
        else:
            translated = entry.get("msgstr", "")
        if translated:
            catalog[message] = translated

    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line:
            save_entry()
            entry, field, fuzzy = {}, None, False
            continue
        if line.startswith("#"):
            if line.startswith("#,") and "fuzzy" in [flag.strip() for flag in line[2:].split(",")]:
                fuzzy = True
            continue
        if line.startswith('"'):
            if field is None:
                raise ValueError(f"{path}:{number}: string without a field")
            entry[field] += ast.literal_eval(line)
            continue
        try:
            name, value = line.split(None, 1)
            if name not in {"msgctxt", "msgid", "msgid_plural", "msgstr"} and not (
                    name.startswith("msgstr[") and name.endswith("]")):
                raise ValueError("unrecognized PO field")
            if name == "msgid" and "msgid" in entry:
                save_entry()
                entry, fuzzy = {}, False
            entry[name] = ast.literal_eval(value)
            field = name
        except (ValueError, SyntaxError) as error:
            raise ValueError(f"{path}:{number}: invalid PO entry") from error
    save_entry()
    return catalog


def compile_catalog(source):
    catalog = read_catalog(source)
    pairs = sorted((key.encode("utf-8"), value.encode("utf-8"))
                   for key, value in catalog.items())
    count = len(pairs)
    key_table = 28
    value_table = key_table + count * 8
    data_offset = value_table + count * 8
    original_data = b"".join(key + b"\x00" for key, _ in pairs)
    translated_data = b"".join(value + b"\x00" for _, value in pairs)
    originals, translations = [], []
    key_position, value_position = data_offset, data_offset + len(original_data)
    for key, value in pairs:
        originals.append(struct.pack("<II", len(key), key_position))
        translations.append(struct.pack("<II", len(value), value_position))
        key_position += len(key) + 1
        value_position += len(value) + 1
    header = struct.pack("<7I", 0x950412DE, 0, count, key_table, value_table, 0, 0)
    target = source.with_suffix(".mo")
    target.write_bytes(header + b"".join(originals) + b"".join(translations)
                       + original_data + translated_data)
    print(f"Compiled {target.relative_to(ROOT)} ({count - 1} messages)")


if __name__ == "__main__":
    sources = sorted((ROOT / "locale").glob("*/LC_MESSAGES/*.po"))
    if not sources:
        raise SystemExit("No catalogs found under locale/*/LC_MESSAGES/*.po")
    for source in sources:
        compile_catalog(source)
