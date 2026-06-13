from home.emails import send_welcome_email


def send_welcome_email_on_signup(strategy, details, user=None, is_new=False, *args, **kwargs):
    """Social-auth pipeline step: welcome email for new non-admin users."""
    if is_new and user and not user.is_staff:
        send_welcome_email(user)
    return None
