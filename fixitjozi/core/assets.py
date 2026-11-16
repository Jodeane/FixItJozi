"""Registered asset identity and coordinates shared by HTML and API reporting."""
from django.core.exceptions import ValidationError
from .models import RegisteredAsset


def asset_initial(asset):
    return {"asset_token": asset.public_id, "address": asset.address, "neighbourhood": asset.neighbourhood,
        "latitude": asset.latitude, "longitude": asset.longitude, "location_accuracy": "pin", "issue_type": asset.category}


def bind_asset(issue, asset):
    """Re-read inside the report transaction, keeping old reports as snapshots."""
    current = RegisteredAsset.objects.select_for_update().filter(pk=asset.pk, is_active=True).first()
    if not current:
        raise ValidationError("This asset is no longer accepting reports. Start a general report instead.")
    issue.asset = current
    issue.asset_label = f"{current.code} · {current.name}"
    issue.address, issue.neighbourhood = current.address, current.neighbourhood
    issue.latitude, issue.longitude = current.latitude, current.longitude
    issue.location_accuracy = "pin"


def qr_svg(url):
    # Local generation: no resident or asset information is sent to a QR service.
    import qrcode
    from qrcode.image.svg import SvgPathFillImage
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    return qr.make_image(image_factory=SvgPathFillImage).to_string()
