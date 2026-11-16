from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from .erd import artifacts


class ERDTests(SimpleTestCase):
    def test_checked_in_diagrams_match_the_current_models_without_database_access(self):
        call_command("export_erd", check=True, stdout=StringIO())
        for name, content in artifacts().items():
            if name.endswith(".svg"):
                ET.fromstring(content)

    def test_check_rejects_stale_artifacts_and_export_rebuilds_them(self):
        with TemporaryDirectory() as temp, override_settings(BASE_DIR=Path(temp)):
            call_command("export_erd", stdout=StringIO())
            path = Path(temp) / "docs/erd/reporting.svg"
            path.write_text("outdated diagram", encoding="utf-8")
            with self.assertRaisesMessage(CommandError, "ERD is out of date"):
                call_command("export_erd", check=True, stdout=StringIO())
            call_command("export_erd", stdout=StringIO())
            call_command("export_erd", check=True, stdout=StringIO())
