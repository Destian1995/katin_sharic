from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse


class EditorMaterial(models.Model):
    name = models.CharField('Название', max_length=100)
    code = models.SlugField('Код', unique=True, help_text='latex, foil, chrome и т.д.')
    order = models.PositiveIntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Материал (редактор)'
        verbose_name_plural = 'Материалы (редактор)'
        ordering = ['order']

    def __str__(self):
        return self.name


class EditorSize(models.Model):
    label = models.CharField('Размер', max_length=50, help_text='Например: 25 см')
    value = models.PositiveIntegerField('Значение (пикс)', help_text='Размер на холсте в пикселях')
    order = models.PositiveIntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Размер (редактор)'
        verbose_name_plural = 'Размеры (редактор)'
        ordering = ['order']

    def __str__(self):
        return self.label


class EditorColor(models.Model):
    name = models.CharField('Название', max_length=50)
    hex_code = models.CharField('HEX цвет', max_length=7, help_text='#ff6b8a')
    order = models.PositiveIntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Цвет (редактор)'
        verbose_name_plural = 'Цвета (редактор)'
        ordering = ['order']

    def __str__(self):
        return f'{self.name} ({self.hex_code})'


class City(models.Model):
    name = models.CharField('Населённый пункт', max_length=200)
    order = models.PositiveIntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Населённый пункт'
        verbose_name_plural = 'Населённые пункты'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class Street(models.Model):
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='streets')
    name = models.CharField('Улица', max_length=300)
    lat = models.FloatField('Широта', null=True, blank=True)
    lon = models.FloatField('Долгота', null=True, blank=True)
    district = models.CharField('Район города', max_length=200, blank=True, default='')
    delivery_zone = models.ForeignKey('DeliveryZone', on_delete=models.SET_NULL, null=True, blank=True, related_name='streets', verbose_name='Зона доставки')

    CENTER_DISTRICTS = ['Октябрьский', 'Фрунзенский', 'Кировский', 'Волжский']

    class Meta:
        verbose_name = 'Улица'
        verbose_name_plural = 'Улицы'
        ordering = ['name']

    def __str__(self):
        return f'{self.city.name}, {self.name}'

    @property
    def is_center(self):
        return any(d in self.district for d in self.CENTER_DISTRICTS)


class DeliveryZone(models.Model):
    name = models.CharField('Район/зона', max_length=200)
    price_day = models.DecimalField('Цена днём (09:00-21:00)', max_digits=10, decimal_places=2)
    price_night = models.DecimalField('Цена ночью (21:00-09:00)', max_digits=10, decimal_places=2)
    estimated_time = models.CharField('Время доставки', max_length=100, blank=True, help_text='Например: 30-60 мин')
    polygon = models.TextField('Полигон (JSON)', blank=True, help_text='GeoJSON координаты зоны')
    color = models.CharField('Цвет на карте', max_length=7, default='#7c5cfc')
    order = models.PositiveIntegerField('Порядок', default=0)
    is_active = models.BooleanField('Активна', default=True)

    class Meta:
        verbose_name = 'Зона доставки'
        verbose_name_plural = 'Зоны доставки'
        ordering = ['order', 'name']

    def __str__(self):
        return f'{self.name} — день {self.price_day}₽ / ночь {self.price_night}₽'

    def get_price_for_hour(self, hour):
        from accounts.models import SiteSettings
        s = SiteSettings.get()
        if s.delivery_day_start <= hour < s.delivery_day_end:
            return self.price_day
        return self.price_night

    def get_current_price(self):
        from django.utils import timezone
        return self.get_price_for_hour(timezone.localtime().hour)

    @staticmethod
    def is_night_now():
        from django.utils import timezone
        from accounts.models import SiteSettings
        s = SiteSettings.get()
        hour = timezone.localtime().hour
        return hour < s.delivery_day_start or hour >= s.delivery_day_end

    @staticmethod
    def get_day_hours():
        from accounts.models import SiteSettings
        s = SiteSettings.get()
        return s.delivery_day_start, s.delivery_day_end


class Category(models.Model):
    name = models.CharField('Категория', max_length=200)
    slug = models.SlugField(unique=True)
    image = models.ImageField('Изображение', upload_to='categories/', blank=True)
    description = models.TextField('Описание', blank=True)
    order = models.PositiveIntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('shop:category', kwargs={'slug': self.slug})


class Service(models.Model):
    PRICING_CHOICES = [
        ('fixed', 'Фиксированная цена'),
        ('per_unit', 'За единицу товара'),
    ]

    name = models.CharField('Название услуги', max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField('Описание', blank=True)
    price = models.DecimalField('Цена', max_digits=10, decimal_places=2)
    pricing_type = models.CharField('Тип цены', max_length=10, choices=PRICING_CHOICES, default='fixed')
    icon = models.CharField('Иконка (FA класс)', max_length=50, default='fas fa-magic')
    is_active = models.BooleanField('Активна', default=True)
    order = models.PositiveIntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Услуга'
        verbose_name_plural = 'Услуги'
        ordering = ['order', 'name']

    def __str__(self):
        if self.pricing_type == 'per_unit':
            return f'{self.name} — {self.price} ₽/шт'
        return f'{self.name} — {self.price} ₽'


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products', verbose_name='Категория')
    name = models.CharField('Название', max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField('Описание', blank=True)
    price = models.DecimalField('Цена', max_digits=10, decimal_places=2)
    old_price = models.DecimalField('Старая цена', max_digits=10, decimal_places=2, blank=True, null=True)
    image = models.ImageField('Изображение', upload_to='products/')
    size = models.CharField('Размер', max_length=100, blank=True, help_text='Например: 30 см, 90 см, 45×45 см')
    country = models.CharField('Страна-производитель', max_length=100, blank=True)
    colors = models.CharField('Доступные цвета', max_length=300, blank=True, help_text='Через запятую: красный, синий, золотой')
    available_services = models.ManyToManyField(Service, blank=True, related_name='products', verbose_name='Доступные услуги')
    is_available = models.BooleanField('В наличии', default=True)
    is_hit = models.BooleanField('Хит продаж', default=False)
    is_new = models.BooleanField('Новинка', default=False)
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)

    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('shop:product_detail', kwargs={'slug': self.slug})

    @property
    def discount_percent(self):
        if self.old_price and self.old_price > self.price:
            return int(100 - (self.price / self.old_price * 100))
        return 0

    def get_colors(self):
        return self.color_variants.all()

    @property
    def has_colors(self):
        return self.color_variants.exists()


class ProductColor(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='color_variants')
    name = models.CharField('Название цвета', max_length=100)
    image = models.ImageField('Фото в этом цвете', upload_to='products/colors/')
    order = models.PositiveIntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Цвет товара'
        verbose_name_plural = 'Цвета товара'
        ordering = ['order']

    def __str__(self):
        return f'{self.product.name} — {self.name}'


class Cart(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=40, null=True, blank=True)
    sketch_image = models.ImageField('Эскиз композиции', upload_to='sketches/', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Корзина'
        verbose_name_plural = 'Корзины'

    @property
    def total_price(self):
        products = sum(item.total_price for item in self.items.all())
        services = sum(si.total_price for si in self.service_items.all())
        return products + services

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def services_total(self):
        return sum(si.total_price for si in self.service_items.all())


class Sketch(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='sketches')
    image = models.ImageField('Эскиз', upload_to='sketches/')
    is_selected = models.BooleanField('Выбран для заказа', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Эскиз #{self.pk}'


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField('Количество', default=1)
    selected_color = models.CharField('Выбранный цвет', max_length=100, blank=True)

    class Meta:
        verbose_name = 'Элемент корзины'
        verbose_name_plural = 'Элементы корзины'

    @property
    def total_price(self):
        return self.product.price * self.quantity


class CartServiceItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='service_items')
    service = models.ForeignKey(Service, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField('Количество', default=1)
    note = models.CharField('Примечание', max_length=200, blank=True)

    class Meta:
        verbose_name = 'Услуга в корзине'
        verbose_name_plural = 'Услуги в корзине'

    @property
    def total_price(self):
        if self.service.pricing_type == 'per_unit':
            return self.service.price * self.quantity
        return self.service.price


class Order(models.Model):
    STATUS_CHOICES = [
        ('new', 'Новый'),
        ('paid', 'Оплачен'),
        ('processing', 'В обработке'),
        ('shipped', 'Отправлен'),
        ('delivered', 'Доставлен'),
        ('cancelled', 'Отменён'),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='orders')
    full_name = models.CharField('ФИО', max_length=200)
    email = models.EmailField('Email')
    phone = models.CharField('Телефон', max_length=20)
    address = models.TextField('Адрес доставки')
    total_price = models.DecimalField('Сумма', max_digits=10, decimal_places=2)
    PAYMENT_CHOICES = [
        ('online', 'Онлайн оплата'),
        ('sbp', 'Перевод по СБП'),
        ('cash', 'Наличными при встрече'),
    ]

    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default='new')
    payment_method = models.CharField('Способ оплаты', max_length=20, choices=PAYMENT_CHOICES, default='online')
    created_at = models.DateTimeField('Дата заказа', auto_now_add=True)
    CONTACT_CHOICES = [
        ('phone', 'Телефон'),
        ('telegram', 'Telegram'),
        ('vk', 'ВКонтакте'),
        ('max', 'Max'),
    ]

    delivery_zone_name = models.CharField('Зона доставки', max_length=200, blank=True)
    delivery_price = models.DecimalField('Стоимость доставки', max_digits=10, decimal_places=2, default=0)
    delivery_date = models.CharField('Дата доставки', max_length=20, blank=True)
    delivery_time = models.CharField('Время доставки', max_length=10, blank=True)
    delivery_time_type = models.CharField('Тариф', max_length=10, blank=True)
    comment = models.TextField('Комментарий', blank=True)
    contact_method = models.CharField('Способ связи', max_length=20, choices=CONTACT_CHOICES, default='phone')
    messenger_contact = models.CharField('Контакт в мессенджере', max_length=200, blank=True)
    sketch_image = models.ImageField('Эскиз композиции', upload_to='order_sketches/', blank=True)

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Заказ #{self.pk} — {self.full_name}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField('Название', max_length=200)
    price = models.DecimalField('Цена', max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField('Количество', default=1)
    selected_color = models.CharField('Выбранный цвет', max_length=100, blank=True)

    @property
    def total_price(self):
        return self.price * self.quantity


class OrderServiceItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='service_items')
    service_name = models.CharField('Услуга', max_length=200)
    price = models.DecimalField('Цена за ед.', max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField('Количество', default=1)
    note = models.CharField('Примечание', max_length=200, blank=True)

    @property
    def total_price(self):
        return self.price * self.quantity
