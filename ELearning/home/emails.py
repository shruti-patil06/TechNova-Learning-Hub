import logging

from django.template.loader import render_to_string

from home.email_sender import is_email_configured, send_html_email

logger = logging.getLogger(__name__)


def send_welcome_email(user):
    """Send welcome email to the student's registered email address only."""
    if not user.email:
        logger.warning('Welcome email skipped: user %s has no email.', user.pk)
        return False

    if not is_email_configured():
        logger.warning(
            'Welcome email not sent: add RESEND_API_KEY or Gmail SMTP settings '
            'in ELearning/.env (see .env.example).'
        )
        return False

    name = user.first_name or user.username
    context = {
        'name': name,
        'email': user.email,
        'site_name': 'TechNova',
    }

    subject = render_to_string('welcome_email_subject.txt', context).strip()
    text_body = render_to_string('welcome_email.txt', context)
    html_body = render_to_string('welcome_email.html', context)

    ok, detail = send_html_email(
        to_email=user.email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
    if not ok:
        logger.error('Welcome email failed for %s: %s', user.email, detail)
    return ok
