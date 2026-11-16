"""A generic offline screen and public-only service-worker precache manifest."""
import hashlib
import json
from copy import copy
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.translation import override
from django.views.decorators.http import require_GET

from core.forms import ReportForm
from core.locations import area_location
from core.models import Report

SHELL_ASSETS = ["css/styles.css","css/experience.css","css/controls.css","css/reporting.css","css/team.css",
    "css/portals.css","css/community.css","css/assets.css","css/offline.css","css/brand.css","css/themes.css","js/theme.js","js/photo-processing.js","js/upload.js","js/toasts.js","images/icons.svg",
    "js/controls.js","js/app.js","js/maps.js","js/offline-store.js","js/offline-client.js",
    "residents/js/photos.js","residents/js/recorder.js","residents/js/report.js","residents/js/drafts.js",
    "vendor/leaflet/leaflet.css","vendor/leaflet/leaflet.js","vendor/leaflet/images/marker-icon.png",
    "vendor/leaflet/images/marker-icon-2x.png","vendor/leaflet/images/marker-shadow.png",
    "data/midrand-roads.geojson"]


@require_GET
def report_shell(request):
    # Never cache an authenticated page, session token, account identifier or
    # CSRF token. The local draft code chooses the account on this generic UI.
    safe_request = copy(request)
    safe_request.user = AnonymousUser()
    with override("en"):
        response = render(safe_request,"residents/report.html",{"form":ReportForm(), "offline_shell":True,
            "portal_base_template":"residents/offline_base.html", "editing_report":None,
            "area_locations":{name:area_location(name) for name,_ in Report.NEIGHBOURHOODS}})
    response["Cache-Control"] = "public, max-age=0, must-revalidate"
    return response


@require_GET
def worker(request):
    urls = [staticfiles_storage.url(name) for name in SHELL_ASSETS]
    version = "offline-v1:" + "|".join(urls)
    if settings.DEBUG:
        for name in SHELL_ASSETS:
            path = finders.find(name)
            if path:
                stat = Path(path).stat()
                version += f"{stat.st_mtime_ns}:{stat.st_size}"
    digest = hashlib.sha256(version.encode()).hexdigest()[:16]
    source = (Path(__file__).parent/"static/residents/js/offline-worker.js").read_text(encoding="utf-8")
    source = source.replace("__SHELL_FILES__",json.dumps(["/offline/report/",*urls])).replace("__CACHE_VERSION__",digest)
    response = HttpResponse(source,content_type="application/javascript")
    response["Cache-Control"] = "no-cache"
    response["Service-Worker-Allowed"] = "/"
    return response
