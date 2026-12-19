import json
import base64
from django.core.files.base import ContentFile
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth.decorators import login_required
from .models import Category, Product, Service, Cart, CartItem, CartServiceItem, Order, OrderItem, OrderServiceItem, EditorMaterial, EditorSize, EditorColor, Sketch, DeliveryZone, City, Street
from .notifications import notify_new_order


def _sync_per_unit_services(cart):
    """Update quantity of per_unit services to match total cart items."""
    total = cart.total_items
    for si in cart.service_items.select_related('service').all():
        if si.service.pricing_type == 'per_unit':
            if total <= 0:
                si.delete()
            elif si.quantity != total:
                si.quantity = total
                si.save()


def get_or_create_cart(request):
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
    else:
        if not request.session.session_key:
            request.session.create()
        cart, _ = Cart.objects.get_or_create(session_key=request.session.session_key)
    return cart


@ensure_csrf_cookie
def home(request):
    categories = Category.objects.all()
    hits = Product.objects.filter(is_hit=True, is_available=True)[:8]
    new_products = Product.objects.filter(is_new=True, is_available=True)[:8]
    return render(request, 'shop/home.html', {
        'categories': categories,
        'hits': hits,
        'new_products': new_products,
    })


@ensure_csrf_cookie
def catalog(request):
    categories = Category.objects.all()
    products = Product.objects.filter(is_available=True)

    category_slug = request.GET.get('category')
    sort = request.GET.get('sort', 'popular')
    search = request.GET.get('q', '')

    if category_slug:
        products = products.filter(category__slug=category_slug)
    if search:
        products = products.filter(name__icontains=search)

    if sort == 'price_asc':
        products = products.order_by('price')
    elif sort == 'price_desc':
        products = products.order_by('-price')
    elif sort == 'new':
        products = products.order_by('-created_at')

    return render(request, 'shop/catalog.html', {
        'products': products,
        'categories': categories,
        'current_category': category_slug,
        'current_sort': sort,
        'search_query': search,
    })


@ensure_csrf_cookie
def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug)
    related = Product.objects.filter(
        category=product.category, is_available=True
    ).exclude(pk=product.pk)[:4]
    return render(request, 'shop/product_detail.html', {
        'product': product,
        'related': related,
    })


@require_POST
def cart_add(request):
    data = json.loads(request.body)
    product_id = data.get('product_id')
    quantity = int(data.get('quantity', 1))
    color = data.get('color', '')

    product = get_object_or_404(Product, pk=product_id)
    cart = get_or_create_cart(request)

    # If color specified, match by color too
    if color:
        item, created = CartItem.objects.get_or_create(cart=cart, product=product, selected_color=color)
    else:
        item, created = CartItem.objects.get_or_create(cart=cart, product=product, selected_color='')
    if not created:
        item.quantity += quantity
    else:
        item.quantity = quantity
    item.save()

    return JsonResponse({
        'success': True,
        'cart_count': cart.total_items,
        'message': f'{product.name} добавлен в корзину',
    })


@require_POST
def cart_update(request):
    data = json.loads(request.body)
    item_id = data.get('item_id')
    quantity = int(data.get('quantity', 1))

    item = get_object_or_404(CartItem, pk=item_id)
    cart = item.cart

    if quantity <= 0:
        item.delete()
    else:
        item.quantity = quantity
        item.save()

    _sync_per_unit_services(cart)

    # Build service items data for live update
    svc_items = []
    for si in cart.service_items.select_related('service').all():
        svc_items.append({
            'id': si.pk,
            'name': si.service.name,
            'pricing_type': si.service.pricing_type,
            'unit_price': float(si.service.price),
            'quantity': si.quantity,
            'total': float(si.total_price),
        })

    return JsonResponse({
        'success': True,
        'cart_count': cart.total_items,
        'cart_total': float(cart.total_price),
        'item_total': float(item.total_price) if quantity > 0 else 0,
        'services_total': float(cart.services_total),
        'service_items': svc_items,
    })


@require_POST
def cart_remove(request):
    data = json.loads(request.body)
    item_id = data.get('item_id')
    item = get_object_or_404(CartItem, pk=item_id)
    cart = item.cart
    item.delete()

    _sync_per_unit_services(cart)

    return JsonResponse({
        'success': True,
        'cart_count': cart.total_items,
        'cart_total': float(cart.total_price),
    })


@require_POST
def cart_add_service(request):
    data = json.loads(request.body)
    service_id = data.get('service_id')
    note = data.get('note', '')
    service = get_object_or_404(Service, pk=service_id)
    cart = get_or_create_cart(request)

    # For per_unit services, use explicit quantity or auto-count from cart items
    if service.pricing_type == 'per_unit':
        quantity = int(data.get('quantity', 0))
        if quantity <= 0:
            quantity = cart.total_items or 1
    else:
        quantity = 1

    existing = CartServiceItem.objects.filter(cart=cart, service=service).first()
    if existing:
        existing.quantity = quantity
        existing.note = note or existing.note
        existing.save()
    else:
        CartServiceItem.objects.create(cart=cart, service=service, quantity=quantity, note=note)

    return JsonResponse({
        'success': True,
        'services_total': float(cart.services_total),
        'cart_total': float(cart.total_price),
    })


@require_POST
def cart_remove_service(request):
    data = json.loads(request.body)
    item_id = data.get('item_id')
    item = get_object_or_404(CartServiceItem, pk=item_id)
    cart = item.cart
    item.delete()
    return JsonResponse({
        'success': True,
        'services_total': float(cart.services_total),
        'cart_total': float(cart.total_price),
    })


def cart_view(request):
    cart = get_or_create_cart(request)
    available_services = Service.objects.filter(is_active=True)
    return render(request, 'shop/cart.html', {
        'cart': cart,
        'available_services': available_services,
    })


def checkout(request):
    cart = get_or_create_cart(request)
    if not cart.items.exists():
        return redirect('shop:cart')

    if request.method == 'POST':
        payment_method = request.POST.get('payment_method', 'online')
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            full_name=request.POST['full_name'],
            email=request.POST['email'],
            phone=request.POST['phone'],
            address=request.POST['address'],
            comment=request.POST.get('comment', ''),
            delivery_zone_name=request.POST.get('delivery_zone_name', ''),
            delivery_price=request.POST.get('delivery_price', 0) or 0,
            delivery_date=request.POST.get('delivery_date', ''),
            delivery_time=request.POST.get('delivery_time', ''),
            delivery_time_type='night' if DeliveryZone.is_night_now() else 'day',
            contact_method=request.POST.get('contact_method', 'phone'),
            messenger_contact=request.POST.get('messenger_contact', ''),
            total_price=cart.total_price,
            payment_method=payment_method,
        )
        # Attach selected sketch
        selected_sketch = cart.sketches.filter(is_selected=True).first()
        if selected_sketch and selected_sketch.image:
            from django.core.files.base import ContentFile
            order.sketch_image.save(
                f'order_{order.pk}_sketch.png',
                ContentFile(selected_sketch.image.read()),
                save=True,
            )
        for item in cart.items.all():
            OrderItem.objects.create(
                order=order,
                product=item.product,
                product_name=item.product.name,
                price=item.product.price,
                quantity=item.quantity,
                selected_color=item.selected_color,
            )
        for si in cart.service_items.all():
            OrderServiceItem.objects.create(
                order=order,
                service_name=si.service.name,
                price=si.service.price,
                quantity=si.quantity,
                note=si.note,
            )
        cart.items.all().delete()
        cart.service_items.all().delete()
        cart.sketches.all().delete()
        if cart.sketch_image:
            cart.sketch_image.delete(save=True)

        if payment_method in ('cash', 'sbp'):
            # Send VK notification immediately for cash/sbp orders
            try:
                notify_new_order(order)
            except Exception:
                pass
            return redirect('shop:order_success', order_id=order.pk)
        return redirect('shop:payment', order_id=order.pk)

    cities = City.objects.all()
    delivery_zones = DeliveryZone.objects.filter(is_active=True)
    day_start, day_end = DeliveryZone.get_day_hours()
    delivery_hours = []
    for h in range(24):
        is_night = h < day_start or h >= day_end
        delivery_hours.append({
            'hour': h,
            'label': f'{h:02d}:00',
            'is_night': is_night,
        })
    return render(request, 'shop/checkout.html', {
        'cart': cart,
        'cities': cities,
        'delivery_zones': delivery_zones,
        'delivery_hours': delivery_hours,
        'is_night': DeliveryZone.is_night_now(),
        'day_start': day_start,
        'day_end': day_end,
    })


def payment(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    return render(request, 'shop/payment.html', {'order': order})


@require_POST
def payment_process(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    order.status = 'paid'
    order.save()

    # Send VK notification after successful payment
    try:
        notify_new_order(order)
    except Exception:
        pass

    return JsonResponse({'success': True, 'redirect': f'/order/{order.pk}/success/'})


def order_success(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    return render(request, 'shop/order_success.html', {'order': order})


@require_POST
def save_sketch(request):
    data = json.loads(request.body)
    image_data = data.get('image', '')

    if not image_data:
        return JsonResponse({'success': True})

    if ',' not in image_data:
        return JsonResponse({'success': False})

    cart = get_or_create_cart(request)
    fmt, imgstr = image_data.split(',', 1)

    # Save as new sketch
    sketch = Sketch(cart=cart)
    sketch.image.save(f'sketch_{cart.pk}_{Sketch.objects.filter(cart=cart).count()}.png', ContentFile(base64.b64decode(imgstr)), save=True)

    # Also set as main sketch on cart
    cart.sketch_image.save(f'sketch_{cart.pk}.png', ContentFile(base64.b64decode(imgstr)), save=True)

    # Return all sketches
    sketches = list(cart.sketches.values('id', 'is_selected', 'created_at'))
    for s in sketches:
        sk = Sketch.objects.get(pk=s['id'])
        s['url'] = sk.image.url
        s['created_at'] = sk.created_at.strftime('%H:%M')
    return JsonResponse({'success': True, 'sketches': sketches})


def get_sketches(request):
    cart = get_or_create_cart(request)
    sketches = []
    for sk in cart.sketches.all():
        sketches.append({
            'id': sk.pk,
            'url': sk.image.url,
            'is_selected': sk.is_selected,
            'created_at': sk.created_at.strftime('%H:%M'),
        })
    return JsonResponse({'sketches': sketches})


@require_POST
def select_sketch(request):
    data = json.loads(request.body)
    sketch_id = data.get('sketch_id')
    cart = get_or_create_cart(request)

    # Deselect all, select chosen
    cart.sketches.update(is_selected=False)
    sk = get_object_or_404(Sketch, pk=sketch_id, cart=cart)
    sk.is_selected = True
    sk.save()

    # Set as main cart sketch
    cart.sketch_image.save(f'sketch_{cart.pk}.png', sk.image.read(), save=True)

    return JsonResponse({'success': True})


@require_POST
def delete_sketch(request):
    data = json.loads(request.body)
    sketch_id = data.get('sketch_id')
    cart = get_or_create_cart(request)
    Sketch.objects.filter(pk=sketch_id, cart=cart).delete()
    return JsonResponse({'success': True})


def api_cities(request):
    cities = City.objects.all().values('id', 'name')
    return JsonResponse({'cities': list(cities)})


def api_streets(request):
    city_id = request.GET.get('city_id')
    q = request.GET.get('q', '')
    if not city_id:
        return JsonResponse({'streets': []})
    streets = Street.objects.filter(city_id=city_id)
    if q:
        streets = streets.filter(name__icontains=q)
    result = []
    is_night = DeliveryZone.is_night_now()
    for s in streets[:20]:
        zone = s.delivery_zone
        result.append({
            'id': s.pk,
            'name': s.name,
            'zone_id': zone.pk if zone else None,
            'zone_name': zone.name if zone else '',
            'price': float(zone.get_current_price()) if zone else 0,
            'price_day': float(zone.price_day) if zone else 0,
            'price_night': float(zone.price_night) if zone else 0,
        })
    return JsonResponse({'streets': result, 'is_night': is_night})


def api_zone_map_data(request):
    """Return zones with polygons and streets with coords for the map."""
    zones = DeliveryZone.objects.filter(is_active=True)
    zone_data = []
    for z in zones:
        zone_data.append({
            'id': z.pk, 'name': z.name, 'color': z.color,
            'polygon': z.polygon,
            'price_day': float(z.price_day), 'price_night': float(z.price_night),
        })

    city_id = request.GET.get('city_id')
    streets = Street.objects.filter(lat__isnull=False, lon__isnull=False)
    if city_id:
        streets = streets.filter(city_id=city_id)
    street_data = list(streets.values('id', 'name', 'lat', 'lon', 'delivery_zone_id')[:5000])

    return JsonResponse({'zones': zone_data, 'streets': street_data})


def api_delivery_zones(request):
    zones = DeliveryZone.objects.filter(is_active=True)
    is_night = DeliveryZone.is_night_now()
    data = []
    for z in zones:
        data.append({
            'id': z.pk,
            'name': z.name,
            'price': float(z.get_current_price()),
            'price_day': float(z.price_day),
            'price_night': float(z.price_night),
            'estimated_time': z.estimated_time,
        })
    return JsonResponse({'zones': data, 'is_night': is_night})


def api_detect_zone(request):
    """Auto-detect delivery zone from address by finding street coords and matching to zone."""
    import re
    address = request.GET.get('address', '').strip()
    if len(address) < 3:
        return JsonResponse({'zone': None})

    addr_lower = address.lower()

    # 1. Определить город из текста адреса
    detected_city = None
    city_patterns = [
        (re.compile(r'(?:^|\s|г\.?\s*)энгельс', re.IGNORECASE), 'энгельс'),
        (re.compile(r'(?:^|\s|г\.?\s*)саратов', re.IGNORECASE), 'саратов'),
    ]
    for pattern, city_key in city_patterns:
        if pattern.search(address):
            detected_city = City.objects.filter(name__icontains=city_key).first()
            break

    # 2. Извлечь название улицы
    prefix_pattern = re.compile(
        r'(?:улица|ул\.?|проспект|пр\.?|переулок|пер\.?|бульвар|б-р|шоссе|ш\.?|'
        r'набережная|наб\.?|площадь|пл\.?|тупик|туп\.?|аллея|поселок|пос\.?|'
        r'микрорайон|мкр\.?)\s*\.?\s*([а-яёА-ЯЁ][а-яёА-ЯЁ\-]+)',
        re.IGNORECASE
    )
    match = prefix_pattern.search(address)

    if match:
        search_terms = [match.group(1)]
    else:
        # Убрать названия городов, номера домов и служебные слова
        cleaned = re.sub(
            r'\b(д\.?|дом|кв\.?|квартира|корп\.?|корпус|стр\.?|строение|эт\.?|этаж'
            r'|саратов[а-я]*|энгельс[а-я]*)\b',
            '', address, flags=re.IGNORECASE
        )
        cleaned = re.sub(r'\b\d+[а-яА-Я]?\b', '', cleaned)
        search_terms = sorted(set(re.findall(r'[а-яёА-ЯЁ]{4,}', cleaned)), key=len, reverse=True)

    if not search_terms:
        return JsonResponse({'zone': None})

    # 3. Искать улицу — сначала в определённом городе, потом во всех
    street = None
    for term in search_terms[:4]:
        qs = Street.objects.filter(
            name__icontains=term, lat__isnull=False, lon__isnull=False
        ).select_related('city', 'delivery_zone')
        if detected_city:
            found = qs.filter(city=detected_city).first()
            if found:
                street = found
                break
        # Если город не определён или улица не найдена в нём — ищем во всех
        found = qs.first()
        if found:
            street = found
            break

    if not street:
        return JsonResponse({'zone': None})

    # If street already has a zone assigned, use it directly
    if street.delivery_zone_id:
        zone = street.delivery_zone
    else:
        # Auto-detect zone by city + coordinates
        zone = _detect_zone_by_location(street)

    if not zone:
        return JsonResponse({'zone': None, 'street': street.name})

    is_night = DeliveryZone.is_night_now()
    return JsonResponse({
        'zone': {
            'id': zone.pk,
            'name': zone.name,
            'price': float(zone.get_current_price()),
            'price_day': float(zone.price_day),
            'price_night': float(zone.price_night),
            'estimated_time': zone.estimated_time,
        },
        'street': street.name,
        'is_night': is_night,
    })


def _detect_zone_by_location(street):
    """Detect delivery zone by district name, coordinates fallback, or city.

    Саратов центр: Октябрьский, Фрунзенский, Кировский, Волжский районы.
    Остальные районы Саратова -> «другие районы».
    Энгельс -> базовая зона (самая дешёвая).
    """
    lat, lon = street.lat, street.lon
    city_name = (street.city.name if street.city else '').lower()
    zones = DeliveryZone.objects.filter(is_active=True)

    if 'саратов' in city_name:
        # Приоритет: определённый район города
        if street.district and street.is_center:
            zone = zones.filter(name__icontains='центр').first()
            if zone:
                return zone
        elif street.district:
            zone = (
                zones.filter(name__icontains='другие').first()
                or zones.filter(name__icontains='саратов').exclude(name__icontains='центр').first()
            )
            return zone

        # Fallback на координаты если район не определён
        if lat and lon and 51.495 <= lat <= 51.560 and 45.965 <= lon <= 46.075:
            zone = zones.filter(name__icontains='центр').first()
            if zone:
                return zone
        zone = (
            zones.filter(name__icontains='другие').first()
            or zones.filter(name__icontains='саратов').exclude(name__icontains='центр').first()
        )
        return zone

    if 'энгельс' in city_name:
        zone = zones.filter(name__icontains='энгельс').order_by('price_day').first()
        return zone

    return None


@ensure_csrf_cookie
def composer(request):
    from .models import Service
    import json as json_lib

    categories = Category.objects.all()
    products = Product.objects.filter(is_available=True).select_related('category').prefetch_related('available_services')
    services = Service.objects.filter(is_active=True)

    products_json = []
    for p in products:
        products_json.append({
            'id': p.pk,
            'name': p.name,
            'price': float(p.price),
            'category': p.category.name,
            'category_id': p.category.pk,
            'image': p.image.url if p.image else '',
            'services': [s.pk for s in p.available_services.all()],
        })

    services_json = []
    for s in services:
        services_json.append({
            'id': s.pk,
            'name': s.name,
            'price': float(s.price),
            'pricing_type': s.pricing_type,
            'description': s.description,
            'icon': s.icon,
        })

    editor_materials = list(EditorMaterial.objects.values('name', 'code'))
    editor_sizes = list(EditorSize.objects.values('label', 'value'))
    editor_colors = list(EditorColor.objects.values('name', 'hex_code'))

    return render(request, 'shop/composer.html', {
        'categories': categories,
        'products': products,
        'services': services,
        'products_json': json_lib.dumps(products_json, ensure_ascii=False),
        'services_json': json_lib.dumps(services_json, ensure_ascii=False),
        'editor_materials': editor_materials,
        'editor_sizes': editor_sizes,
        'editor_colors': editor_colors,
        'editor_materials_json': json_lib.dumps(editor_materials, ensure_ascii=False),
        'editor_sizes_json': json_lib.dumps(editor_sizes, ensure_ascii=False),
        'editor_colors_json': json_lib.dumps(editor_colors, ensure_ascii=False),
    })
