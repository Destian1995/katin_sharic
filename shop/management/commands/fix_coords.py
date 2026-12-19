import re
from django.core.management.base import BaseCommand
from shop.models import Street


class Command(BaseCommand):
    help = 'Обновить координаты улиц из streets_data.sql'

    def add_arguments(self, parser):
        parser.add_argument('--file', type=str, default='streets_data.sql',
                            help='Путь к SQL файлу (по умолчанию streets_data.sql)')

    def handle(self, *args, **options):
        path = options['file']
        pattern = re.compile(
            r"VALUES\s*\((\d+),\s*(\d+),\s*'([^']+)',\s*([\d.]+),\s*([\d.]+)"
        )

        updated = 0
        not_found = 0

        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                if 'shop_street' not in line:
                    continue
                m = pattern.search(line)
                if not m:
                    continue

                street_id = int(m.group(1))
                city_id = int(m.group(2))
                name = m.group(3)
                lat = float(m.group(4))
                lon = float(m.group(5))

                if lat == 0 or lon == 0:
                    continue

                # Принудительно обновить координаты (перезаписать)
                count = Street.objects.filter(pk=street_id).update(
                    lat=lat, lon=lon
                )
                if not count:
                    count = Street.objects.filter(
                        city_id=city_id, name=name
                    ).update(lat=lat, lon=lon)
                if count:
                    updated += count
                else:
                    not_found += 1

        no_coords = Street.objects.filter(lat__isnull=True).count()
        self.stdout.write(self.style.SUCCESS(f'Обновлено: {updated} улиц'))
        self.stdout.write(f'Не найдено в БД: {not_found}')
        self.stdout.write(f'Осталось без координат: {no_coords}')
