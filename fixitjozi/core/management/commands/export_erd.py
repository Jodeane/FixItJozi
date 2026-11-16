from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.erd import artifacts


class Command(BaseCommand):
    help = "Generate ERD Markdown, Mermaid, SVG and schema manifest from the models (no database data)."

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true", help="Fail if a generated artifact is missing or stale.")

    def handle(self, *args, **options):
        root = Path(settings.BASE_DIR) / "docs"
        stale = []
        for name, content in artifacts().items():
            path = root / name
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != content:
                stale.append(name)
                if not options["check"]:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(content, encoding="utf-8", newline="\n")
        if options["check"] and stale:
            raise CommandError("ERD is out of date: " + ", ".join(stale) + ". Run python manage.py export_erd.")
        self.stdout.write(self.style.SUCCESS("ERD matches the models." if options["check"] else "ERD generated in docs/ERD.md and docs/erd/."))
