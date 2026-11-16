# Deployment preparation

The app now has a production configuration, compressed static assets and a Twilio SMS adapter. It has been developed and tested locally. Deployment, real SMS delivery, PostgreSQL integration and a municipal partnership still require a real environment and verification.

## Configure and start

1. Install Python 3.12+ and `pip install -r requirements-prod.txt` inside an isolated environment. Runtime development dependencies are in `requirements.txt`; browser tooling is optional.
2. Use `.env.example` as a reference and configure variables in your host's environment/secret manager. Django does **not** automatically load `.env`. Supply a unique random secret of at least 50 characters, exact allowed hosts, HTTPS CSRF origins and database credentials. Do not commit real secrets.
3. Use PostgreSQL for concurrent public traffic. SQLite remains suitable for local demonstrations. Back up the database and media together and verify a restore before launch.
4. Configure `OTP_DELIVERY_BACKEND=twilio`, account SID, auth token and a sender that can deliver to your intended South African recipients. Test on an actual permitted recipient in your provider account. Unit tests mock the provider; they cannot prove delivery. Console OTPs require `DEBUG=true` and are intended for a local demonstration.
5. Run `python manage.py migrate`, `python manage.py collectstatic --noinput`, `python manage.py check --deploy`, and `python manage.py createsuperuser`. Resolve the deployment checks for your actual host. HSTS subdomain coverage is opt-in; enable it only when every subdomain supports HTTPS.
6. Start `waitress-serve --listen=127.0.0.1:8000 --threads=4 fixitjozi.wsgi:application` from the application folder. Place a managed HTTPS reverse proxy in front. Use a host/service manager to keep this process running and restart it on failure. Django `runserver` is for development.

Secure cookies, HTTPS redirects, HSTS, CSRF protection, frame protection, MIME sniffing protection and a Content Security Policy are configured when debug is disabled. If TLS terminates at a proxy, enable `DJANGO_TRUST_PROXY=true` **only** when that proxy overwrites `X-Forwarded-Proto` and direct public access to Waitress is blocked. Keep `DJANGO_SSL_REDIRECT=true` publicly. Verify HTTPS and forwarded scheme on the selected host to avoid redirect loops.

## Static files and uploads

WhiteNoise serves collected, versioned, compressed **static** files. It deliberately does not serve uploaded media. Configure persistent media storage with `DJANGO_MEDIA_ROOT`; serve `/media/` through your reverse proxy or a dedicated media host. Prevent execution and directory browsing, use correct content types and `X-Content-Type-Options: nosniff`, and set a request upload limit slightly above the app's 15 MB combined file maximum (for example 20 MB).

Example Nginx fragment, adjusted for your actual paths and domain:

```nginx
client_max_body_size 20m;
location /media/ {
    alias /srv/fixitjozi/media/;
    autoindex off;
    add_header X-Content-Type-Options nosniff always;
}
location / {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:8000;
}
```

This fragment does not configure TLS certificates, renewal, firewalling or hosting. Public uploads need a moderation/reporting process and an operator contact. No arbitrary attachment types are allowed, but file signatures alone do not constitute malware scanning. Review the app's public-address/evidence notice, retention, deletion/support procedures and privacy content for the real operator before launch.

## Service checks

- `/health/` returns 200 only when a database query succeeds; it does not test SMS, media storage or a municipal system.
- `python manage.py test` exercises access controls, reporting, idempotent retries, OTP limits, status assignment, feedback, API validation and mocked provider failures.
- `python tools/browser_smoke.py` runs Edge against isolated development data and saves screenshots. External services are blocked to verify graceful fallbacks.
- `python tools/production_smoke.py` checks Waitress, production static-file handling, security headers and recovery pages using temporary SQLite data. It does not contact external services.
- Configure monitoring, error reporting, backups, edge rate limits, real-client IP policy and capacity/load checks for your chosen deployment. Review dependencies periodically.

Address search is an optional configurable Photon/OSM integration, not a purchased geocoding SLA. See [API.md](API.md) for provider limits and fallback behavior. Keep project teams distinct from city departments unless a real dispatch agreement and verified integration exist. Never seed demonstration reports in a public operational dataset.

References: [Django deployment checklist](https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/), [WhiteNoise Django integration](https://whitenoise.readthedocs.io/en/stable/django.html), [Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/), [Twilio Messages](https://www.twilio.com/docs/messaging/api/message-resource), [Photon](https://github.com/komoot/photon).
