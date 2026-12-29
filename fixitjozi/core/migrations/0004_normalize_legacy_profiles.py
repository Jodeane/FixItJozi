import re
from django.conf import settings
from django.db import migrations


def normalize_legacy_profiles(apps, schema_editor):
    Profile = apps.get_model('core', 'UserProfile')
    Report = apps.get_model('core', 'Report')
    Feedback = apps.get_model('core', 'ResolutionFeedback')
    Vote = apps.get_model('core', 'Vote')
    User = apps.get_model(settings.AUTH_USER_MODEL)
    for profile in Profile.objects.order_by('pk').iterator():
        original = profile.phone
        compact = re.sub(r'[\s()\-]', '', original)
        if re.fullmatch(r'0[6-8]\d{8}', compact):
            normalized = '+27' + compact[1:]
        elif re.fullmatch(r'27[6-8]\d{8}', compact):
            normalized = '+' + compact
        elif re.fullmatch(r'\+27[6-8]\d{8}', compact):
            normalized = compact
        else:
            continue
        existing = Profile.objects.filter(phone=normalized).exclude(pk=profile.pk).first()
        if existing:
            Report.objects.filter(user_id=profile.pk).update(user_id=existing.pk)
            for vote in Vote.objects.filter(user_id=profile.pk):
                if Vote.objects.filter(user_id=existing.pk, report_id=vote.report_id).exists():
                    vote.delete()
                else:
                    vote.user_id = existing.pk
                    vote.save(update_fields=['user'])
            for feedback in Feedback.objects.filter(user_id=profile.pk):
                if Feedback.objects.filter(user_id=existing.pk, report_id=feedback.report_id).exists():
                    feedback.delete()
                else:
                    feedback.user_id = existing.pk
                    feedback.save(update_fields=['user'])
            profile.delete()
            profile = existing
        else:
            profile.phone = normalized
            profile.save(update_fields=['phone'])
        if profile.auth_user_id is None:
            account = User.objects.filter(username__in=[original, compact, normalized]).order_by('pk').first()
            if account and not Profile.objects.filter(auth_user_id=account.pk).exists():
                profile.auth_user_id = account.pk
                profile.save(update_fields=['auth_user'])


class Migration(migrations.Migration):
    dependencies = [('core', '0003_vote_alter_report_options_alter_reportupdate_options_and_more')]
    operations = [migrations.RunPython(normalize_legacy_profiles, migrations.RunPython.noop)]
