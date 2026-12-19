from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils.text import slugify
from django.utils import timezone
from django.db.models import Count
from datetime import timedelta
from unidecode import unidecode
from shop.models import Category, Product, Service, Order, EditorMaterial, EditorSize, EditorColor, DeliveryZone, City, Street
from .models import SiteSettings, PageVisit


def staff_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            messages.error(request, 'Доступ запрещён')
            return redirect('shop:home')
        return view_func(request, *args, **kwargs)
    return wrapper


def make_slug(name):
    return slugify(unidecode(name)) or slugify(name, allow_unicode=True)


@staff_required
def dashboard(request):
    products_count = Product.objects.count()
    categories_count = Category.objects.count()
    orders_count = Order.objects.count()
    recent_orders = Order.objects.all()[:10]

    # Аналитика
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    users_count = User.objects.count()
    visits_today = PageVisit.objects.filter(created_at__gte=today_start).count()
    visits_week = PageVisit.objects.filter(created_at__gte=week_ago).count()
    visits_month = PageVisit.objects.filter(created_at__gte=month_ago).count()
    visits_total = PageVisit.objects.count()

    # Уникальные посетители (по IP)
    unique_today = PageVisit.objects.filter(created_at__gte=today_start).values('ip_address').distinct().count()
    unique_week = PageVisit.objects.filter(created_at__gte=week_ago).values('ip_address').distinct().count()
    unique_month = PageVisit.objects.filter(created_at__gte=month_ago).values('ip_address').distinct().count()

    # Популярные страницы за последние 30 дней
    popular_pages = (
        PageVisit.objects.filter(created_at__gte=month_ago)
        .values('path', 'page_title')
        .annotate(visit_count=Count('id'))
        .order_by('-visit_count')[:10]
    )

    return render(request, 'management/dashboard.html', {
        'products_count': products_count,
        'categories_count': categories_count,
        'orders_count': orders_count,
        'recent_orders': recent_orders,
        'users_count': users_count,
        'visits_today': visits_today,
        'visits_week': visits_week,
        'visits_month': visits_month,
        'visits_total': visits_total,
        'unique_today': unique_today,
        'unique_week': unique_week,
        'unique_month': unique_month,
        'popular_pages': popular_pages,
    })


@staff_required
def clear_statistics(request):
    if request.method == 'POST':
        count, _ = PageVisit.objects.all().delete()
        messages.success(request, f'Статистика очищена. Удалено записей: {count}')
    return redirect('accounts:mgmt_dashboard')


# === Products ===

@staff_required
def product_list(request):
    products = Product.objects.select_related('category').all()
    categories = Category.objects.all()
    return render(request, 'management/product_list.html', {
        'products': products,
        'categories': categories,
    })


@staff_required
def product_create(request):
    categories = Category.objects.all()
    services = Service.objects.filter(is_active=True)
    if request.method == 'POST':
        product = Product(
            name=request.POST['name'],
            slug=make_slug(request.POST['name']),
            category_id=request.POST['category'],
            price=request.POST['price'],
            old_price=request.POST.get('old_price') or None,
            description=request.POST.get('description', ''),
            size=request.POST.get('size', ''),
            country=request.POST.get('country', ''),
            colors=request.POST.get('colors', ''),
            is_available='is_available' in request.POST,
            is_hit='is_hit' in request.POST,
            is_new='is_new' in request.POST,
        )
        if 'image' in request.FILES:
            product.image = request.FILES['image']
        product.save()
        product.available_services.set(request.POST.getlist('services'))
        messages.success(request, f'Товар «{product.name}» создан')
        return redirect('accounts:mgmt_products')
    return render(request, 'management/product_form.html', {
        'categories': categories,
        'services': services,
        'title': 'Добавить товар',
    })


@staff_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    categories = Category.objects.all()
    services = Service.objects.filter(is_active=True)
    if request.method == 'POST':
        product.name = request.POST['name']
        product.slug = make_slug(request.POST['name'])
        product.category_id = request.POST['category']
        product.price = request.POST['price']
        product.old_price = request.POST.get('old_price') or None
        product.description = request.POST.get('description', '')
        product.size = request.POST.get('size', '')
        product.country = request.POST.get('country', '')
        product.colors = request.POST.get('colors', '')
        product.is_available = 'is_available' in request.POST
        product.is_hit = 'is_hit' in request.POST
        product.is_new = 'is_new' in request.POST
        if 'image' in request.FILES:
            product.image = request.FILES['image']
        product.save()
        product.available_services.set(request.POST.getlist('services'))
        messages.success(request, f'Товар «{product.name}» обновлён')
        return redirect('accounts:mgmt_products')
    return render(request, 'management/product_form.html', {
        'product': product,
        'categories': categories,
        'services': services,
        'title': 'Редактировать товар',
    })


@staff_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        name = product.name
        product.delete()
        messages.success(request, f'Товар «{name}» удалён')
    return redirect('accounts:mgmt_products')


# === Categories ===

@staff_required
def category_list(request):
    categories = Category.objects.all()
    return render(request, 'management/category_list.html', {'categories': categories})


@staff_required
def category_create(request):
    if request.method == 'POST':
        cat = Category(
            name=request.POST['name'],
            slug=make_slug(request.POST['name']),
            description=request.POST.get('description', ''),
            order=request.POST.get('order', 0) or 0,
        )
        if 'image' in request.FILES:
            cat.image = request.FILES['image']
        cat.save()
        messages.success(request, f'Категория «{cat.name}» создана')
        return redirect('accounts:mgmt_categories')
    return render(request, 'management/category_form.html', {'title': 'Добавить категорию'})


@staff_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        category.name = request.POST['name']
        category.slug = make_slug(request.POST['name'])
        category.description = request.POST.get('description', '')
        category.order = request.POST.get('order', 0) or 0
        if 'image' in request.FILES:
            category.image = request.FILES['image']
        category.save()
        messages.success(request, f'Категория «{category.name}» обновлена')
        return redirect('accounts:mgmt_categories')
    return render(request, 'management/category_form.html', {
        'category': category,
        'title': 'Редактировать категорию',
    })


@staff_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        name = category.name
        category.delete()
        messages.success(request, f'Категория «{name}» удалена')
    return redirect('accounts:mgmt_categories')


# === Services ===

@staff_required
def service_list(request):
    services = Service.objects.all()
    return render(request, 'management/service_list.html', {'services': services})


@staff_required
def service_create(request):
    if request.method == 'POST':
        svc = Service(
            name=request.POST['name'],
            slug=make_slug(request.POST['name']),
            price=request.POST['price'],
            pricing_type=request.POST.get('pricing_type', 'fixed'),
            description=request.POST.get('description', ''),
            icon=request.POST.get('icon', 'fas fa-magic'),
            order=request.POST.get('order', 0) or 0,
            is_active='is_active' in request.POST,
        )
        svc.save()
        messages.success(request, f'Услуга «{svc.name}» создана')
        return redirect('accounts:mgmt_services')
    return render(request, 'management/service_form.html', {'title': 'Добавить услугу'})


@staff_required
def service_edit(request, pk):
    service = get_object_or_404(Service, pk=pk)
    if request.method == 'POST':
        service.name = request.POST['name']
        service.slug = make_slug(request.POST['name'])
        service.price = request.POST['price']
        service.pricing_type = request.POST.get('pricing_type', 'fixed')
        service.description = request.POST.get('description', '')
        service.icon = request.POST.get('icon', 'fas fa-magic')
        service.order = request.POST.get('order', 0) or 0
        service.is_active = 'is_active' in request.POST
        service.save()
        messages.success(request, f'Услуга «{service.name}» обновлена')
        return redirect('accounts:mgmt_services')
    return render(request, 'management/service_form.html', {
        'service': service,
        'title': 'Редактировать услугу',
    })


@staff_required
def service_delete(request, pk):
    service = get_object_or_404(Service, pk=pk)
    if request.method == 'POST':
        name = service.name
        service.delete()
        messages.success(request, f'Услуга «{name}» удалена')
    return redirect('accounts:mgmt_services')


# === Orders ===

@staff_required
def order_list(request):
    orders = Order.objects.all()
    return render(request, 'management/order_list.html', {'orders': orders})


@staff_required
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status:
            order.status = new_status
            order.save()
            messages.success(request, f'Статус заказа #{order.pk} обновлён')
            return redirect('accounts:mgmt_order_detail', pk=pk)
    return render(request, 'management/order_detail.html', {'order': order})


@staff_required
def order_delete(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        order.delete()
        messages.success(request, f'Заказ #{pk} удалён')
    return redirect('accounts:mgmt_orders')


@staff_required
def orders_cleanup(request):
    if request.method == 'POST':
        days = int(request.POST.get('days', 0))
        if days > 0:
            from django.utils import timezone
            from datetime import timedelta
            cutoff = timezone.now() - timedelta(days=days)
            count, _ = Order.objects.filter(created_at__lt=cutoff).delete()
            messages.success(request, f'Удалено заказов старше {days} дней: {count}')
        else:
            messages.error(request, 'Укажите количество дней')
    return redirect('accounts:mgmt_orders')


# === Cities ===

@staff_required
def city_list(request):
    zones = DeliveryZone.objects.filter(is_active=True)

    # Фильтры
    filter_zone = request.GET.get('zone', '')
    filter_district = request.GET.get('district', '')
    filter_search = request.GET.get('q', '').strip()
    filter_city = request.GET.get('city', '')

    cities = City.objects.prefetch_related('streets').all()

    # Собрать список уникальных районов для фильтра
    districts = (Street.objects.exclude(district='')
                 .values_list('district', flat=True).distinct().order_by('district'))

    # Применить фильтры к улицам (для отображения)
    street_filters = {}
    if filter_zone:
        if filter_zone == 'none':
            street_filters['delivery_zone__isnull'] = True
        else:
            street_filters['delivery_zone_id'] = filter_zone
    if filter_district:
        street_filters['district'] = filter_district
    if filter_search:
        street_filters['name__icontains'] = filter_search
    if filter_city:
        street_filters['city_id'] = filter_city

    # Отфильтрованные улицы — группировка по городу
    filtered_streets = Street.objects.filter(**street_filters).select_related('delivery_zone', 'city')
    streets_by_city = {}
    for s in filtered_streets:
        streets_by_city.setdefault(s.city_id, []).append(s)

    has_filters = bool(filter_zone or filter_district or filter_search or filter_city)

    # Прикрепить отфильтрованные улицы к объектам городов
    for city in cities:
        city.filtered_streets = streets_by_city.get(city.pk, [])
        city.filtered_count = len(city.filtered_streets)

    return render(request, 'management/city_list.html', {
        'cities': cities,
        'zones': zones,
        'districts': districts,
        'filter_zone': filter_zone,
        'filter_district': filter_district,
        'filter_search': filter_search,
        'filter_city': filter_city,
        'has_filters': has_filters,
    })


@staff_required
def city_create(request):
    if request.method == 'POST':
        City.objects.create(name=request.POST['name'], order=request.POST.get('order', 0) or 0)
        messages.success(request, 'Город добавлен')
    return redirect('accounts:mgmt_cities')


@staff_required
def city_delete(request, pk):
    if request.method == 'POST':
        City.objects.filter(pk=pk).delete()
        messages.success(request, 'Город удалён')
    return redirect('accounts:mgmt_cities')


@staff_required
def city_load_streets(request, pk):
    city = get_object_or_404(City, pk=pk)
    if request.method == 'POST':
        from django.core.management import call_command
        from io import StringIO
        out = StringIO()
        call_command('load_streets', city=city.name, stdout=out)
        messages.success(request, out.getvalue())
    return redirect('accounts:mgmt_cities')


@staff_required
def street_set_zone(request):
    if request.method == 'POST':
        street_ids = request.POST.getlist('street_ids')
        zone_id = request.POST.get('zone_id')
        zone = DeliveryZone.objects.get(pk=zone_id) if zone_id else None
        Street.objects.filter(pk__in=street_ids).update(delivery_zone=zone)
        messages.success(request, f'Зона обновлена для {len(street_ids)} улиц')
    return redirect('accounts:mgmt_cities')


@staff_required
def zone_save_polygon(request):
    """Save polygon for a zone and auto-assign streets inside it."""
    if request.method == 'POST':
        import json as json_lib
        data = json_lib.loads(request.body)
        zone_id = data.get('zone_id')
        polygon = data.get('polygon', '')  # JSON array of [lat,lng] pairs

        zone = get_object_or_404(DeliveryZone, pk=zone_id)
        zone.polygon = polygon
        zone.save()

        # Auto-assign streets inside polygon
        if polygon:
            coords = json_lib.loads(polygon)
            assigned = 0
            for street in Street.objects.filter(lat__isnull=False, lon__isnull=False):
                if point_in_polygon(street.lat, street.lon, coords):
                    street.delivery_zone = zone
                    street.save(update_fields=['delivery_zone'])
                    assigned += 1
            return JsonResponse({'success': True, 'assigned': assigned})
        return JsonResponse({'success': True, 'assigned': 0})
    return JsonResponse({'success': False})


@staff_required
def zone_delete_polygon(request):
    if request.method == 'POST':
        import json as json_lib
        data = json_lib.loads(request.body)
        zone_id = data.get('zone_id')
        zone = get_object_or_404(DeliveryZone, pk=zone_id)
        # Unassign streets from this zone
        Street.objects.filter(delivery_zone=zone).update(delivery_zone=None)
        zone.polygon = ''
        zone.save()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})


def point_in_polygon(lat, lon, polygon):
    """Ray casting algorithm to check if point is inside polygon."""
    n = len(polygon)
    inside = False
    j = n - 1
    for i in range(n):
        yi, xi = polygon[i]
        yj, xj = polygon[j]
        if ((yi > lon) != (yj > lon)) and (lat < (xj - xi) * (lon - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


# === Delivery Zones ===

@staff_required
def delivery_zones(request):
    zones = DeliveryZone.objects.all()
    return render(request, 'management/delivery_zones.html', {
        'zones': zones,
        'is_night': DeliveryZone.is_night_now(),
    })


@staff_required
def delivery_zone_create(request):
    if request.method == 'POST':
        DeliveryZone.objects.create(
            name=request.POST['name'],
            price_day=request.POST['price_day'],
            price_night=request.POST['price_night'],
            estimated_time=request.POST.get('estimated_time', ''),
            color=request.POST.get('color', '#7c5cfc'),
            order=request.POST.get('order', 0) or 0,
            is_active='is_active' in request.POST,
        )
        messages.success(request, 'Зона доставки добавлена')
    return redirect('accounts:mgmt_delivery')


@staff_required
def delivery_zone_edit(request, pk):
    zone = get_object_or_404(DeliveryZone, pk=pk)
    if request.method == 'POST':
        zone.name = request.POST['name']
        zone.price_day = request.POST['price_day']
        zone.price_night = request.POST['price_night']
        zone.estimated_time = request.POST.get('estimated_time', '')
        zone.order = request.POST.get('order', 0) or 0
        zone.is_active = 'is_active' in request.POST
        zone.save()
        messages.success(request, f'Зона «{zone.name}» обновлена')
    return redirect('accounts:mgmt_delivery')


@staff_required
def delivery_zone_delete(request, pk):
    if request.method == 'POST':
        DeliveryZone.objects.filter(pk=pk).delete()
        messages.success(request, 'Зона удалена')
    return redirect('accounts:mgmt_delivery')


# === Site Settings ===

@staff_required
def settings_edit(request):
    settings = SiteSettings.get()
    if request.method == 'POST':
        settings.phone = request.POST.get('phone', '')
        settings.email = request.POST.get('email', '')
        settings.address = request.POST.get('address', '')
        settings.vk_link = request.POST.get('vk_link', '')
        settings.telegram_link = request.POST.get('telegram_link', '')
        settings.max_link = request.POST.get('max_link', '')
        settings.about_text = request.POST.get('about_text', '')
        settings.delivery_day_start = int(request.POST.get('delivery_day_start', 9) or 9)
        settings.delivery_day_end = int(request.POST.get('delivery_day_end', 21) or 21)
        settings.orders_auto_delete_days = int(request.POST.get('orders_auto_delete_days', 0) or 0)
        settings.vk_app_id = request.POST.get('vk_app_id', '')
        settings.vk_app_secret = request.POST.get('vk_app_secret', '')
        settings.vk_bot_token = request.POST.get('vk_bot_token', '')
        settings.vk_chat_id = request.POST.get('vk_chat_id', '')
        settings.vk_notify_enabled = 'vk_notify_enabled' in request.POST
        settings.save()
        messages.success(request, 'Настройки сохранены')
        return redirect('accounts:mgmt_settings')
    return render(request, 'management/settings.html', {'settings': settings})


# === Editor Config ===

@staff_required
def editor_config(request):
    materials = EditorMaterial.objects.all()
    sizes = EditorSize.objects.all()
    colors = EditorColor.objects.all()
    return render(request, 'management/editor_config.html', {
        'materials': materials, 'sizes': sizes, 'colors': colors,
    })


@staff_required
def editor_add_material(request):
    if request.method == 'POST':
        EditorMaterial.objects.create(
            name=request.POST['name'], code=make_slug(request.POST['name']),
            order=request.POST.get('order', 0) or 0,
        )
        messages.success(request, 'Материал добавлен')
    return redirect('accounts:mgmt_editor')


@staff_required
def editor_delete_material(request, pk):
    if request.method == 'POST':
        EditorMaterial.objects.filter(pk=pk).delete()
        messages.success(request, 'Материал удалён')
    return redirect('accounts:mgmt_editor')


@staff_required
def editor_add_size(request):
    if request.method == 'POST':
        EditorSize.objects.create(
            label=request.POST['label'], value=request.POST['value'],
            order=request.POST.get('order', 0) or 0,
        )
        messages.success(request, 'Размер добавлен')
    return redirect('accounts:mgmt_editor')


@staff_required
def editor_delete_size(request, pk):
    if request.method == 'POST':
        EditorSize.objects.filter(pk=pk).delete()
        messages.success(request, 'Размер удалён')
    return redirect('accounts:mgmt_editor')


@staff_required
def editor_add_color(request):
    if request.method == 'POST':
        EditorColor.objects.create(
            name=request.POST['name'], hex_code=request.POST['hex_code'],
            order=request.POST.get('order', 0) or 0,
        )
        messages.success(request, 'Цвет добавлен')
    return redirect('accounts:mgmt_editor')


@staff_required
def editor_delete_color(request, pk):
    if request.method == 'POST':
        EditorColor.objects.filter(pk=pk).delete()
        messages.success(request, 'Цвет удалён')
    return redirect('accounts:mgmt_editor')
