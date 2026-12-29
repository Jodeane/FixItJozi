"""Check production WSGI/static/recovery behavior without live data or external calls."""
from io import StringIO
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


PROJECT_DIR = Path(__file__).resolve().parents[1]


def main():
    with TemporaryDirectory(prefix="fixitjozi-production-") as temporary:
        temporary = Path(temporary)
        os.environ.update({"DJANGO_SETTINGS_MODULE": "fixitjozi.settings", "DJANGO_ENV": "production",
            "DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "DJANGO_ALLOWED_HOSTS": "127.0.0.1", "DJANGO_SSL_REDIRECT": "false",
            "DJANGO_DB_PATH": str(temporary / "smoke.sqlite3"), "DJANGO_MEDIA_ROOT": str(temporary / "media"),
            "DJANGO_STATIC_ROOT": str(temporary / "static"), "OTP_DELIVERY_BACKEND": "console"})
        # Use isolated SQLite even when a developer has database variables set.
        os.environ.pop("POSTGRES_DB", None)
        sys.path.insert(0, str(PROJECT_DIR))
        import django
        django.setup()
        from django.core.management import call_command
        from django.db import connections

        output = StringIO()
        try:
            call_command("migrate", verbosity=0, stdout=output)
            call_command("collectstatic", verbosity=0, interactive=False, stdout=output)
        finally:
            connections.close_all()
        base_url = "http://127.0.0.1:8766"
        process = None
        try:
            with (temporary / "server.log").open("w", encoding="utf-8") as log:
                process = subprocess.Popen([sys.executable, "-m", "waitress", "--listen=127.0.0.1:8766",
                    "--threads=4", "fixitjozi.wsgi:application"], cwd=PROJECT_DIR, env=os.environ.copy(),
                    stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                deadline = time.monotonic() + 20
                while True:
                    if process.poll() is not None:
                        raise RuntimeError("The isolated production server exited before becoming ready.")
                    try:
                        with urlopen(base_url + "/health/", timeout=1) as response:
                            assert response.status == 200
                        break
                    except (URLError, ConnectionError, TimeoutError):
                        if time.monotonic() > deadline:
                            raise RuntimeError("The isolated production server did not become ready.")
                        time.sleep(0.1)
                with urlopen(base_url, timeout=5) as response:
                    html = response.read().decode()
                    assert response.headers["X-Content-Type-Options"] == "nosniff"
                    assert response.headers["X-Frame-Options"] == "DENY"
                    assert "object-src 'none'" in response.headers["Content-Security-Policy"]
                stylesheet = re.search(r'href="(/static/css/styles\.[a-f0-9]+\.css)"', html)
                assert stylesheet, "Production HTML must use versioned static assets."
                with urlopen(base_url + stylesheet[1], timeout=5) as response:
                    assert response.status == 200 and "max-age" in response.headers["Cache-Control"]
                for path in ("/how-it-works/", "/pulse/", "/developers/", "/api/v1/reports/", "/api/v1/pulse/"):
                    with urlopen(base_url + path, timeout=5) as response:
                        assert response.status == 200
                with urlopen(base_url + "/pulse/", timeout=5) as response:
                    pulse_html = response.read().decode()
                    assert "https://tile.openstreetmap.org" in response.headers["Content-Security-Policy"]
                    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
                reference_data = re.search(r'data-roads-url="([^"]+)"', pulse_html)
                assert reference_data, "Pulse must include its locally served map reference."
                with urlopen(base_url + reference_data[1], timeout=5) as response:
                    data = json.load(response)
                    assert data["type"] == "FeatureCollection" and data["features"] and data["source_timestamp"]
                with urlopen(base_url + "/offline/report/", timeout=5) as response:
                    offline_html = response.read().decode()
                    assert 'data-offline-shell="true"' in offline_html and 'csrfmiddlewaretoken' not in offline_html
                with urlopen(base_url + "/offline-worker.js", timeout=5) as response:
                    source = response.read().decode()
                    assert response.headers['Service-Worker-Allowed'] == '/'
                    manifest = json.loads(re.search(r'const FILES = (\[.*\]);',source).group(1))
                for path in manifest:
                    with urlopen(base_url + path, timeout=5) as response:
                        assert response.status == 200, path
                try:
                    urlopen(base_url + "/not-a-page/", timeout=5)
                    raise AssertionError("A missing page must return 404.")
                except HTTPError as response:
                    assert response.code == 404 and "Go to home" in response.read().decode()
                print("Passed: Waitress, production templates, versioned static files, public offline shell/worker manifest, security headers, API and 404 recovery.")
                print("Isolated HTTP smoke check only. HTTPS, real SMS, PostgreSQL and public hosting are not exercised.")
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
            connections.close_all()


if __name__ == "__main__":
    main()
