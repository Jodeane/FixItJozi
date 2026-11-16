from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .models import RegisteredAsset
from .queries import report_queryset


@require_GET
@never_cache
def asset_detail(request, public_id):
    asset = get_object_or_404(RegisteredAsset, public_id=public_id)
    issues = report_queryset().filter(asset=asset).exclude(status="resolved")
    return render(request, "core/asset_detail.html", {"asset":asset, "asset_reports":issues[:5], "asset_open_count":issues.count()})
