import json
import logging
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)


def is_email_configured():
    resend_key = getattr(settings, 'RESEND_API_KEY', '')
    if resend_key and resend_key != 're_paste_your_key_here':
        return True

    smtp_user = getattr(settings, 'EMAIL_HOST_USER', None)
    smtp_pass = getattr(settings, 'EMAIL_HOST_PASSWORD', None)
    if (
        smtp_user 
        and smtp_pass 
        and smtp_user != 'your.email@gmail.com'
        and smtp_pass != 'your_16_char_app_password'
    ):
        return True

    # Fallback to true if we are running in tests or debug console mode
    backend = getattr(settings, 'EMAIL_BACKEND', '')
    if (
        backend == 'django.core.mail.backends.locmem.EmailBackend'
        or backend == 'django.core.mail.backends.console.EmailBackend'
    ):
        return True

    return False


def send_html_email(*, to_email, subject, text_body, html_body):
    """Send to one recipient via Resend API (preferred) or Gmail SMTP or Django Backend fallback."""
    if not to_email:
        return False, 'No recipient email address.'

    # If we are running tests (locmem backend), route directly to Django's native mail system
    backend = getattr(settings, 'EMAIL_BACKEND', '')
    if backend == 'django.core.mail.backends.locmem.EmailBackend':
        return _send_via_smtp(to_email, subject, text_body, html_body)

    # Try Resend API
    resend_key = getattr(settings, 'RESEND_API_KEY', '')
    if resend_key and resend_key != 're_paste_your_key_here':
        return _send_via_resend(to_email, subject, text_body, html_body)

    # Try Gmail SMTP
    smtp_user = getattr(settings, 'EMAIL_HOST_USER', '')
    smtp_pass = getattr(settings, 'EMAIL_HOST_PASSWORD', '')
    if (
        smtp_user 
        and smtp_pass 
        and smtp_user != 'your.email@gmail.com'
        and smtp_pass != 'your_16_char_app_password'
    ):
        return _send_via_smtp(to_email, subject, text_body, html_body)

    # Fallback to Django SMTP wrapper if Console backend is configured in settings
    if backend == 'django.core.mail.backends.console.EmailBackend':
        return _send_via_smtp(to_email, subject, text_body, html_body)

    return False, (
        'Email is not configured. Add RESEND_API_KEY to ELearning/.env '
        'or set EMAIL_HOST_USER and EMAIL_HOST_PASSWORD (Gmail App Password).'
    )


def _send_via_resend(to_email, subject, text_body, html_body):
    from_email = getattr(settings, 'RESEND_FROM_EMAIL', 'onboarding@resend.dev')
    payload = {
        'from': from_email,
        'to': [to_email],
        'subject': subject,
        'html': html_body,
        'text': text_body,
    }
    request = Request(
        'https://api.resend.com/emails',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {settings.RESEND_API_KEY}',
            'Content-Type': 'application/json',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        },
        method='POST',
    )
    try:
        with urlopen(request, timeout=30, context=ssl.create_default_context()) as response:
            if 200 <= response.status < 300:
                logger.info('Resend email sent to %s', to_email)
                return True, 'Sent via Resend.'
            body = response.read().decode('utf-8', errors='replace')
            return False, f'Resend error ({response.status}): {body}'
    except HTTPError as exc:
        body = exc.read().decode('utf-8', errors='replace')
        logger.exception('Resend HTTP error for %s', to_email)
        return False, f'Resend error ({exc.code}): {body}'
    except URLError as exc:
        logger.exception('Resend network error for %s', to_email)
        return False, f'Resend network error: {exc.reason}'


def _send_via_smtp(to_email, subject, text_body, html_body):
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to_email],
    )
    message.attach_alternative(html_body, 'text/html')
    try:
        message.send(fail_silently=False)
        logger.info('SMTP welcome email sent to %s', to_email)
        return True, 'Sent via SMTP.'
    except Exception as exc:
        logger.exception('SMTP failed for %s', to_email)
        return False, f'SMTP error: {exc}'
