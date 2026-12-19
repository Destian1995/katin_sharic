import requests
from django.core.management.base import BaseCommand
from shop.models import City, Street


class Command(BaseCommand):
    help = 'Load streets with coordinates from OpenStreetMap'

    def add_arguments(self, parser):
        parser.add_argument('--city', type=str, help='Load for specific city name')

    def handle(self, *args, **options):
        city_name = options.get('city')
        cities = City.objects.all()
        if city_name:
            cities = cities.filter(name__icontains=city_name)

        for city in cities:
            self.stdout.write(f'Loading streets for {city.name}...')
            streets = self.fetch_streets(city.name)
            created = 0
            for name, lat, lon in streets:
                obj, is_new = Street.objects.get_or_create(city=city, name=name)
                if is_new:
                    created += 1
                if lat and lon and not obj.lat:
                    obj.lat = lat
                    obj.lon = lon
                    obj.save()
            self.stdout.write(self.style.SUCCESS(f'  {city.name}: {created} new ({city.streets.count()} total)'))

    def fetch_streets(self, city_name):
        try:
            # Get OSM area ID
            resp = requests.get(
                'https://nominatim.openstreetmap.org/search',
                params={'q': city_name, 'format': 'json', 'limit': 1},
                headers={'User-Agent': 'KatinSharic/1.0'},
                timeout=30,
            )
            results = resp.json()
            if not results:
                self.stderr.write(f'  Not found: {city_name}')
                return []
            osm_id = int(results[0]['osm_id'])
            area_id = osm_id + 3600000000

            # Fetch streets with center coordinates
            query = f'[out:json][timeout:90];area({area_id})->.a;way["highway"]["name"](area.a);out center;'
            resp2 = requests.post(
                'https://overpass-api.de/api/interpreter',
                data={'data': query},
                headers={'User-Agent': 'KatinSharic/1.0'},
                timeout=180,
            )
            data = resp2.json()
            streets = {}
            for el in data.get('elements', []):
                name = el.get('tags', {}).get('name', '')
                if not name:
                    continue
                center = el.get('center', {})
                if name not in streets and center:
                    streets[name] = (name, center.get('lat'), center.get('lon'))
                elif name not in streets:
                    streets[name] = (name, None, None)
            return list(streets.values())
        except Exception as e:
            self.stderr.write(f'  Error: {e}')
            return []
