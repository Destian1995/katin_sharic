import logging
import requests
from accounts.models import SiteSettings

logger = logging.getLogger(__name__)


def _resolve_peer_id(chat_id_raw, token):
    """Resolve peer_id from various formats: number, invite link, vk.me link."""
    val = chat_id_raw.strip()

    # Already a number
    if val.lstrip('-').isdigit():
        return val

    # Invite link: extract hash and get chat via API
    invite_hash = None
    if 'vk.me/join/' in val:
        invite_hash = val.split('vk.me/join/')[-1].split('?')[0].split('&')[0]
    elif 'vk.com/invite/' in val:
        invite_hash = val.split('invite/')[-1].split('?')[0].split('&')[0]

    if invite_hash:
        try:
            resp = requests.get(
                'https://api.vk.com/method/messages.getInviteLink',
                params={
                    'peer_id': 0,
                    'access_token': token,
                    'v': '5.199',
                },
                timeout=10,
            )
        except Exception:
            pass

        # Try to join the chat and get peer_id
        try:
            resp = requests.post(
                'https://api.vk.com/method/messages.joinChatByInviteLink',
                data={
                    'link': val if val.startswith('http') else f'https://vk.me/join/{invite_hash}',
                    'access_token': token,
                    'v': '5.199',
                },
                timeout=10,
            )
            result = resp.json()
            if 'response' in result and 'chat_id' in result['response']:
                return str(2000000000 + result['response']['chat_id'])
        except Exception as e:
            logger.error(f'VK join chat failed: {e}')

    # vk.com/im?sel=c123 format
    if 'sel=c' in val:
        chat_num = val.split('sel=c')[-1].split('&')[0]
        if chat_num.isdigit():
            return str(2000000000 + int(chat_num))

    # vk.com/im?sel=123 (user)
    if 'sel=' in val:
        user_id = val.split('sel=')[-1].split('&')[0]
        if user_id.isdigit():
            return user_id

    return val


def notify_new_order(order):
    """Send order notification to VK chat."""
    settings = SiteSettings.get()
    if not settings.vk_notify_enabled or not settings.vk_bot_token or not settings.vk_chat_id:
        return

    # Support multiple peer_ids separated by comma
    raw_ids = [x.strip() for x in settings.vk_chat_id.split(',') if x.strip()]
    peer_ids = [_resolve_peer_id(pid, settings.vk_bot_token) for pid in raw_ids]
    if not peer_ids:
        return

    # Build message
    items_text = ''
    for item in order.items.all():
        color_info = f' [{item.selected_color}]' if item.selected_color else ''
        items_text += f'  • {item.product_name}{color_info} × {item.quantity} = {int(item.total_price)} ₽\n'

    services_text = ''
    for si in order.service_items.all():
        if si.quantity > 1:
            services_text += f'  ⚡ {si.service_name} × {si.quantity} = {int(si.total_price)} ₽\n'
        else:
            services_text += f'  ⚡ {si.service_name} = {int(si.price)} ₽\n'

    payment_map = {'online': 'Онлайн', 'sbp': 'Перевод по СБП', 'cash': 'Наличными (50% предоплата)'}
    payment = payment_map.get(order.payment_method, order.payment_method)

    contact_names = {'phone': 'Телефон', 'telegram': 'Telegram', 'vk': 'ВКонтакте', 'max': 'Max'}
    contact = contact_names.get(order.contact_method, 'Телефон')
    if order.messenger_contact:
        contact += f' ({order.messenger_contact})'

    message = (
        f'🎈 НОВЫЙ ЗАКАЗ #{order.pk}\n'
        f'━━━━━━━━━━━━━━━\n'
        f'👤 {order.full_name}\n'
        f'📱 {order.phone}\n'
        f'📧 {order.email}\n'
        f'📍 {order.address}\n'
    )

    if order.comment:
        message += f'💬 {order.comment}\n'

    message += f'\n📦 Товары:\n{items_text}'

    if services_text:
        message += f'\n🔧 Услуги:\n{services_text}'

    message += (
        f'\n🚚 Доставка: {order.delivery_zone_name or "Самовывоз"}'
        f'{" — " + str(int(order.delivery_price)) + " ₽" if order.delivery_price else ""}'
        f'{" | " + order.delivery_date + " " + order.delivery_time if order.delivery_date or order.delivery_time else ""}\n'
        f'📲 Связь: {contact}\n'
        f'💳 Оплата: {payment}\n'
        f'💰 ИТОГО: {int(order.total_price)} ₽\n'
        f'━━━━━━━━━━━━━━━'
    )

    for peer_id in peer_ids:
        try:
            random_id = order.pk * 1000 + int(order.created_at.timestamp()) % 1000 + hash(peer_id) % 999
            resp = requests.post(
                'https://api.vk.com/method/messages.send',
                data={
                    'peer_id': peer_id,
                    'message': message,
                    'random_id': random_id,
                    'access_token': settings.vk_bot_token,
                    'v': '5.199',
                },
                timeout=10,
            )
            result = resp.json()
            if 'error' in result:
                logger.error(f'VK API error for {peer_id}: {result["error"]}')
            else:
                logger.info(f'VK notification sent for order #{order.pk} to {peer_id}')
        except Exception as e:
            logger.error(f'VK notification to {peer_id} failed: {e}')
