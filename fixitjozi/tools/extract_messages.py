"""Export the marked interface messages for maintaining language assets."""
import ast
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
APPLICATIONS = ("core", "accounts", "residents", "administration", "workers", "platformadmin")


def extract_messages():
    messages = set()
    for application in APPLICATIONS:
        for path in (ROOT / application / "templates").rglob("*.html"):
            messages.update(match[1] for match in re.findall(r'''{%\s*(?:translate|trans)\s+(['"])(.*?)\1\s*%}''', path.read_text(encoding="utf-8")))
        for path in (ROOT / application).rglob("*.py"):
            if "migrations" in path.parts or path.name.startswith("test"):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"_", "gettext", "gettext_lazy", "gettext_noop"}:
                    if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        messages.add(node.args[0].value)
    return sorted(messages)


if __name__ == "__main__":
    destination = ROOT / "locale" / "messages.json"
    destination.write_text(json.dumps(extract_messages(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {len(extract_messages())} marked messages to locale/messages.json.")
