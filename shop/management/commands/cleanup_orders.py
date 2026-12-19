from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from shop.models import Order
from accounts.models import SiteSettings


class Command(BaseCommand):
    help = 'Delete orders older than configured number of days'

    def handle(self, *args, **options):
        settings = SiteSettings.get()
        days = settings.orders_auto_delete_days

        if days <= 0:
            self.stdout.write('Auto-cleanup disabled (days=0)')
            return

        cutoff = timezone.now() - timedelta(days=days)
        count, _ = Order.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(f'Deleted {count} orders older than {days} days')
