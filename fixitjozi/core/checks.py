from django.conf import settings
from django.core.checks import Error, Tags, Warning, register


@register(Tags.security, deploy=True)
def production_configuration(app_configs, **kwargs):
    if settings.DEBUG:
        return []
    errors = []
    if settings.OTP_DELIVERY_BACKEND != "twilio":
        errors.append(Error("Configure the Twilio SMS backend for production sign-in.", id="core.E001"))
    elif not all([settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_FROM_NUMBER]):
        errors.append(Error("Configure all three Twilio environment variables.", id="core.E002"))
    if settings.DATABASES["default"]["ENGINE"].endswith("sqlite3"):
        errors.append(Warning("Use PostgreSQL for a concurrent public deployment.", id="core.W001"))
    return errors
