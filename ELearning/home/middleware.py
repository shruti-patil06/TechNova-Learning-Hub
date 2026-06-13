from django.shortcuts import redirect
from django.urls import reverse

from home.models import Profile


class ProfileCompletionMiddleware:
    """Redirect students without a profile to the complete-profile page."""

    EXEMPT_PREFIXES = (
        '/profile/',
        '/auth/redirect/',
        '/login/',
        '/signup/',
        '/landing/',
        '/admin_landing/',
        '/admin_login/',
        '/admin_signup/',
        '/oauth/',
        '/admin/',
        '/static/',
        '/media/',
    )

    EXEMPT_PATHS = ('/',)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._should_redirect(request):
            return redirect(reverse('profile'))
        return self.get_response(request)

    def _should_redirect(self, request):
        user = request.user
        if not user.is_authenticated or user.is_staff:
            return False
        path = request.path
        if path in self.EXEMPT_PATHS or path.startswith(self.EXEMPT_PREFIXES):
            return False
        return not Profile.objects.filter(user=user).exists()
