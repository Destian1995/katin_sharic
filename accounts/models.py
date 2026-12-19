from django.db import models
from django.conf import settings


class PageVisit(models.Model):
    path = models.CharField('Путь', max_length=500)
    page_title = models.CharField('Название страницы', max_length=200, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    ip_address = models.GenericIPAddressField('IP-адрес', null=True, blank=True)
    user_agent = models.TextField('User-Agent', blank=True)
    referer = models.URLField('Источник', max_length=500, blank=True)
    created_at = models.DateTimeField('Дата', auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'Посещение'
        verbose_name_plural = 'Посещения'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['path', 'created_at']),
        ]

    def __str__(self):
        return f'{self.path} — {self.created_at:%d.%m.%Y %H:%M}'


class SiteSettings(models.Model):
    phone = models.CharField('Телефон', max_length=30, default='+7 (900) 123-45-67')
    email = models.EmailField('Email', default='info@sharkate.ru')
    address = models.CharField('Адрес', max_length=300, default='Москва, ул. Праздничная, 42')

    vk_link = models.URLField('ВКонтакте', blank=True, default='https://vk.com/')
    telegram_link = models.URLField('Telegram', blank=True, default='https://t.me/')
    max_link = models.URLField('Max', blank=True, default='https://max.ru/channel_sharkate')

    about_text = models.TextField('О нас (футер)', default='Создаём праздничное настроение с доставкой воздушных шаров по всему городу!', blank=True)

    vk_app_id = models.CharField('VK App ID (авторизация)', max_length=50, blank=True, help_text='ID приложения для входа через ВК')
    vk_app_secret = models.CharField('VK Secret Key (авторизация)', max_length=200, blank=True, help_text='Защищённый ключ приложения')
    delivery_day_start = models.PositiveIntegerField('Дневной тариф с (час)', default=9, help_text='Час начала дневного тарифа (0-23)')
    delivery_day_end = models.PositiveIntegerField('Дневной тариф до (час)', default=21, help_text='Час окончания дневного тарифа (0-23)')
    orders_auto_delete_days = models.PositiveIntegerField('Автоудаление заказов (дней)', default=0, help_text='0 = не удалять. Заказы старше этого срока удаляются автоматически')

    vk_bot_token = models.CharField('VK токен бота/группы', max_length=300, blank=True, help_text='Токен от сообщества VK для отправки сообщений')
    vk_chat_id = models.CharField('VK ID чата/беседы', max_length=50, blank=True, help_text='peer_id чата куда слать уведомления (2000000001 для беседы, или user_id)')
    vk_notify_enabled = models.BooleanField('Уведомления в VK', default=False)

    class Meta:
        verbose_name = 'Настройки сайта'
        verbose_name_plural = 'Настройки сайта'

    def __str__(self):
        return 'Настройки сайта'

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
