from django.core.management.base import BaseCommand
from shop.models import City, Street, DeliveryZone


# Районы, входящие в зону «Саратов центр»
CENTER_DISTRICTS = Street.CENTER_DISTRICTS  # Октябрьский, Фрунзенский, Кировский, Волжский

# Fallback: если район не определён — используем старый прямоугольник
SAR_CENTER_LAT = (51.495, 51.560)
SAR_CENTER_LON = (45.965, 46.075)


class Command(BaseCommand):
    help = 'Привязать улицы к зонам доставки по районам города'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true',
                            help='Только показать что будет сделано, без записи в БД')

    def handle(self, *args, **options):
        dry = options['dry_run']
        zones = DeliveryZone.objects.filter(is_active=True)

        # Найти зоны по ключевым словам в названии
        zone_sar_center = zones.filter(name__icontains='центр').first()
        zone_sar_other = (
            zones.filter(name__icontains='другие').first()
            or zones.filter(name__icontains='район').exclude(
                name__icontains='центр'
            ).exclude(name__icontains='энгельс').exclude(
                name__icontains='набережн'
            ).first()
        )
        zone_engels = zones.filter(name__icontains='энгельс').order_by('price_day').first()

        self.stdout.write('=== Найденные зоны ===')
        self.stdout.write(f'  Саратов центр:   {zone_sar_center or "НЕ НАЙДЕНА"}')
        self.stdout.write(f'  Саратов другие:  {zone_sar_other or "НЕ НАЙДЕНА"}')
        self.stdout.write(f'  Энгельс (базов): {zone_engels or "НЕ НАЙДЕНА"}')
        self.stdout.write(f'  Центр. районы:   {", ".join(CENTER_DISTRICTS)}')
        self.stdout.write('')

        stats = {
            'center': 0, 'other_sar': 0, 'engels': 0,
            'no_coords': 0, 'unknown_city': 0, 'fallback_center': 0, 'fallback_other': 0,
        }

        streets = Street.objects.select_related('city').filter(
            lat__isnull=False, lon__isnull=False
        )

        for street in streets:
            city_name = (street.city.name if street.city else '').lower()
            lat, lon = street.lat, street.lon
            zone = None

            if 'саратов' in city_name:
                if street.district:
                    # Есть определённый район — используем его
                    if street.is_center:
                        zone = zone_sar_center
                        stats['center'] += 1
                    else:
                        zone = zone_sar_other
                        stats['other_sar'] += 1
                else:
                    # Район не определён — fallback на координаты
                    if (SAR_CENTER_LAT[0] <= lat <= SAR_CENTER_LAT[1]
                            and SAR_CENTER_LON[0] <= lon <= SAR_CENTER_LON[1]):
                        zone = zone_sar_center
                        stats['fallback_center'] += 1
                    else:
                        zone = zone_sar_other
                        stats['fallback_other'] += 1

            elif 'энгельс' in city_name:
                zone = zone_engels
                stats['engels'] += 1

            else:
                stats['unknown_city'] += 1
                continue

            if zone and not dry:
                street.delivery_zone = zone
                street.save(update_fields=['delivery_zone'])

        # Улицы без координат
        no_coords = Street.objects.filter(lat__isnull=True).count()
        stats['no_coords'] = no_coords

        self.stdout.write('=== Результат ===')
        self.stdout.write(f'  Саратов центр (по району):    {stats["center"]} улиц')
        self.stdout.write(f'  Саратов другие (по району):   {stats["other_sar"]} улиц')
        self.stdout.write(f'  Саратов центр (fallback):     {stats["fallback_center"]} улиц')
        self.stdout.write(f'  Саратов другие (fallback):    {stats["fallback_other"]} улиц')
        self.stdout.write(f'  Энгельс:                      {stats["engels"]} улиц')
        self.stdout.write(f'  Без координат:                {stats["no_coords"]} улиц (пропущены)')
        self.stdout.write(f'  Неизвестный город:            {stats["unknown_city"]} улиц (пропущены)')

        if dry:
            self.stdout.write(self.style.WARNING('\n  DRY RUN — в БД ничего не записано'))
        else:
            total = (stats['center'] + stats['other_sar'] + stats['engels']
                     + stats['fallback_center'] + stats['fallback_other'])
            self.stdout.write(self.style.SUCCESS(f'\n  Привязано: {total} улиц'))
