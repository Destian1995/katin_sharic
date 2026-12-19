from datetime import date
from .models import Cart


def cart_count(request):
    count = 0
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
    else:
        session_key = request.session.session_key
        cart = Cart.objects.filter(session_key=session_key).first() if session_key else None
    if cart:
        count = cart.total_items
    return {'cart_count': count}


def seasonal_theme(request):
    # Test override: ?season=newyear, valentine, spring, etc.
    override = request.GET.get('season', '')
    if override:
        return {'seasonal_theme': f'season-{override}', 'seasonal_name': override}

    today = date.today()
    m, d = today.month, today.day

    # Holidays (priority over seasons)
    theme = ''
    theme_name = ''

    # New Year: Dec 20 - Jan 2
    if (m == 12 and d >= 20) or (m == 1 and d <= 2):
        theme = 'season-newyear'
        theme_name = 'Новый год'
    # Christmas: Jan 6-8
    elif m == 1 and 6 <= d <= 8:
        theme = 'season-christmas'
        theme_name = 'Рождество'
    # Valentine's: Feb 13-15
    elif m == 2 and 13 <= d <= 15:
        theme = 'season-valentine'
        theme_name = "День святого Валентина"
    # Women's day: Mar 7-9
    elif m == 3 and 7 <= d <= 9:
        theme = 'season-womensday'
        theme_name = '8 Марта'
    # Seasons
    elif m in (3, 4, 5):
        theme = 'season-spring'
        theme_name = 'Весна'
    elif m in (6, 7, 8):
        theme = 'season-summer'
        theme_name = 'Лето'
    elif m in (9, 10, 11):
        theme = 'season-autumn'
        theme_name = 'Осень'
    else:
        theme = 'season-winter'
        theme_name = 'Зима'

    return {
        'seasonal_theme': theme,
        'seasonal_name': theme_name,
    }
