import logging

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class HomeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'home'

    def ready(self):
        from home.email_sender import is_email_configured

        if not is_email_configured():
            logger.warning(
                'Welcome emails are OFF. Create ELearning/.env with RESEND_API_KEY '
                'or Gmail EMAIL_HOST_USER + EMAIL_HOST_PASSWORD. '
                'Test: python manage.py test_welcome_email your@email.com'
            )
