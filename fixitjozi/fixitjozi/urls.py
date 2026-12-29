"""One site: public pages, three role portals and shared accounts."""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from residents import offline_views

handler400 = 'core.errors.bad_request'
handler403 = 'core.errors.forbidden'
handler404 = 'core.errors.not_found'
handler500 = 'core.errors.server_error'

urlpatterns = [
    path('offline/report/', offline_views.report_shell, name='offline_report'),
    path('offline-worker.js', offline_views.worker, name='offline_worker'),
    path('admin/', admin.site.urls),
    path('i18n/', include('django.conf.urls.i18n')),
    path('accounts/', include('accounts.urls')),
    path('resident/', include('residents.urls')),
    path('administration/', include('administration.urls')),
    path('platform/', include('platformadmin.urls')),
    path('worker/', include('workers.urls')),
    path('', include('fixitjozi.legacy_urls')),
    path('', include('core.urls'))
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
