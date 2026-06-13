from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from home.email_sender import is_email_configured, send_html_email
from django.conf import settings


class Command(BaseCommand):
    help = 'Send a test welcome email to verify email configuration.'

    def add_arguments(self, parser):
        parser.add_argument(
            'email',
            nargs='?',
            default='',
            help='Recipient email (defaults to EMAIL_HOST_USER if using Gmail)',
        )

    def handle(self, *args, **options):
        if not is_email_configured():
            self.stderr.write(self.style.ERROR(
                'Email is NOT configured.\n'
                'Create ELearning/.env with either:\n'
                '  RESEND_API_KEY=re_xxxx\n'
                '  RESEND_FROM_EMAIL=onboarding@resend.dev\n'
                'OR Gmail:\n'
                '  EMAIL_HOST_USER=your@gmail.com\n'
                '  EMAIL_HOST_PASSWORD=your_app_password'
            ))
            return

        to_email = options['email'] or getattr(settings, 'EMAIL_HOST_USER', '')
        if not to_email:
            self.stderr.write(self.style.ERROR('Provide an email: python manage.py test_welcome_email you@email.com'))
            return

        self.stdout.write(f'Sending test email to {to_email}...')
        ok, detail = send_html_email(
            to_email=to_email,
            subject='TechNova test email',
            text_body='If you received this, welcome emails are working.',
            html_body='<p>If you received this, <strong>welcome emails are working</strong>.</p>',
        )
        if ok:
            self.stdout.write(self.style.SUCCESS(f'Success: {detail}'))
        else:
            self.stderr.write(self.style.ERROR(f'Failed: {detail}'))
