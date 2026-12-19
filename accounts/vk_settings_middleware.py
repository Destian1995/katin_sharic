from django.conf import settings


class VKSettingsMiddleware:
    """Load VK OAuth keys from SiteSettings DB on each request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            from .models import SiteSettings
            s = SiteSettings.get()
            if s.vk_app_id:
                settings.SOCIAL_AUTH_VK_OAUTH2_KEY = s.vk_app_id
            if s.vk_app_secret:
                settings.SOCIAL_AUTH_VK_OAUTH2_SECRET = s.vk_app_secret
        except Exception:
            pass
        return self.get_response(request)
