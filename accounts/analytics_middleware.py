import re

from django.utils import timezone

from .models import PageVisit

# Пути, которые не нужно отслеживать
EXCLUDED_PREFIXES = (
    '/static/',
    '/media/',
    '/accounts/management/',
    '/admin/',
    '/favicon.ico',
)

EXCLUDED_PATTERNS = re.compile(r'\.(css|js|png|jpg|jpeg|gif|svg|ico|woff2?|ttf|map)$', re.IGNORECASE)

# Маппинг путей к человекочитаемым названиям
PAGE_TITLES = {
    '/': 'Главная',
    '/catalog/': 'Каталог',
    '/cart/': 'Корзина',
    '/checkout/': 'Оформление заказа',
    '/about/': 'О нас',
    '/contacts/': 'Контакты',
    '/composer/': 'Редактор композиций',
    '/accounts/login/': 'Вход',
    '/accounts/register/': 'Регистрация',
    '/accounts/profile/': 'Профиль',
}


def get_page_title(path):
    if path in PAGE_TITLES:
        return PAGE_TITLES[path]
    if path.startswith('/catalog/'):
        return 'Каталог / Категория'
    if path.startswith('/product/'):
        return 'Товар'
    return path


def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class AnalyticsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.method != 'GET':
            return response

        path = request.path
        if any(path.startswith(p) for p in EXCLUDED_PREFIXES):
            return response
        if EXCLUDED_PATTERNS.search(path):
            return response

        if response.status_code != 200:
            return response

        try:
            ip = get_client_ip(request)
            today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)

            # Один IP + один путь за сутки = одно посещение
            already_visited = PageVisit.objects.filter(
                path=path,
                ip_address=ip,
                created_at__gte=today_start,
            ).exists()

            if not already_visited:
                PageVisit.objects.create(
                    path=path,
                    page_title=get_page_title(path),
                    user=request.user if request.user.is_authenticated else None,
                    ip_address=ip,
                    user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
                    referer=request.META.get('HTTP_REFERER', '')[:500],
                )
        except Exception:
            pass

        return response
