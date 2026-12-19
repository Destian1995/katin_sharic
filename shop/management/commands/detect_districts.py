"""
Определение административного района для улиц Саратова.
Использует данные с saratov.ginfo.ru — точные списки улиц по районам.
Улица может принадлежать нескольким районам.
"""
import re
import subprocess
import json

from django.core.management.base import BaseCommand
from shop.models import City, Street


# Центральные районы + остальные для полноты
DISTRICTS = {
    'Кировский район': 346,
    'Октябрьский район': 343,
    'Фрунзенский район': 345,
    'Волжский район': 347,
    'Ленинский район': 349,
    'Заводской район': 342,
}


def slug_to_keywords(slug):
    """Convert URL slug to search keywords.
    e.g. 'ulica_rahova' -> ['рахова']
          'bolshaya_sadovaya_ulica' -> ['большая', 'садовая']
    """
    # Remove common type words from slug
    slug = slug.replace('_poselok_', '_').replace('_mikrorayon_', '_')
    parts = slug.split('_')
    # Remove type suffixes/prefixes
    skip = {'ulica', 'ulicy', 'prospekt', 'pereulok', 'proezd', 'bulvar',
            'shosse', 'naberezhnaya', 'ploshchad', 'ploschad', 'tupik',
            'alleya', 'imeni', 'poselok', 'mikrorayon', 'rayon', 'zhiloy',
            'kvartal', 'y', 'ya', 'iy', 'oy', 'yy', 'ay'}
    keywords = [p for p in parts if p not in skip and len(p) > 2]
    return keywords


def fetch_district_slugs(rayon_id):
    """Fetch street slugs from ginfo.ru for a district."""
    url = f'https://saratov.ginfo.ru/ulicy/?rayon={rayon_id}'
    raw = subprocess.run(
        ['curl', '-sk', '-L', url, '-H', 'User-Agent: Mozilla/5.0', '--compressed'],
        capture_output=True, timeout=30
    ).stdout
    html = raw.decode('utf-8', errors='replace')
    slugs = re.findall(r'href="/ulicy/([a-z0-9_-]+)/"', html)
    slugs = [s for s in slugs if s != 'goroda']
    return list(dict.fromkeys(slugs))  # unique, preserve order


def match_street_to_slug(street_name, slug):
    """Check if a street name matches a ginfo slug."""
    name_lower = street_name.lower()
    # Direct slug parts matching
    slug_parts = slug.replace('-', '_').split('_')

    # Remove type words from both
    type_words = {'улица', 'проспект', 'переулок', 'проезд', 'бульвар',
                  'шоссе', 'набережная', 'площадь', 'тупик', 'аллея',
                  'имени', 'им', 'ул'}

    # Transliteration mapping (simplified)
    translit = {
        'a': 'а', 'b': 'б', 'v': 'в', 'g': 'г', 'd': 'д', 'e': 'е',
        'zh': 'ж', 'z': 'з', 'i': 'и', 'y': 'й', 'k': 'к', 'l': 'л',
        'm': 'м', 'n': 'н', 'o': 'о', 'p': 'п', 'r': 'р', 's': 'с',
        't': 'т', 'u': 'у', 'f': 'ф', 'h': 'х', 'c': 'ц', 'ch': 'ч',
        'sh': 'ш', 'sch': 'щ', 'shch': 'щ', 'yu': 'ю', 'ya': 'я',
        'yo': 'ё', 'ey': 'ей', 'iy': 'ий', 'oy': 'ой', 'yy': 'ый',
        'ay': 'ай',
    }

    # Convert slug to approximate Russian
    def transliterate(s):
        result = ''
        i = 0
        while i < len(s):
            matched = False
            for ln in (4, 3, 2):
                chunk = s[i:i+ln]
                if chunk in translit:
                    result += translit[chunk]
                    i += ln
                    matched = True
                    break
            if not matched:
                ch = s[i]
                if ch in translit:
                    result += translit[ch]
                elif ch == '_' or ch == '-':
                    result += ' '
                else:
                    result += ch
                i += 1
        return result

    slug_russian = transliterate(slug)
    # Extract significant words (3+ chars, not type words)
    slug_words = [w for w in slug_russian.split() if len(w) >= 3 and w not in type_words]
    name_words = [w for w in re.split(r'[\s\-\.]+', name_lower) if len(w) >= 3 and w not in type_words]

    if not slug_words or not name_words:
        return False

    # Check if main keyword from slug is found in street name
    # Use the longest non-type word from slug as the key
    key_word = max(slug_words, key=len)
    # Fuzzy: check if key_word (minus last 1-2 chars for endings) is in name
    stem = key_word[:max(4, len(key_word)-2)]
    return stem in name_lower


class Command(BaseCommand):
    help = 'Определить район улиц Саратова по данным ginfo.ru'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--force', action='store_true',
                            help='Перезаписать уже определённые районы')

    def handle(self, *args, **options):
        dry = options['dry_run']
        force = options['force']

        saratov = None
        for c in City.objects.all():
            if 'саратов' in c.name.lower():
                saratov = c
                break
        if not saratov:
            self.stderr.write('Город Саратов не найден')
            return

        # 1. Fetch street slugs from ginfo.ru
        self.stdout.write('Загружаю списки улиц с saratov.ginfo.ru...')
        district_slugs = {}
        for name, rayon_id in DISTRICTS.items():
            slugs = fetch_district_slugs(rayon_id)
            district_slugs[name] = slugs
            self.stdout.write(f'  {name}: {len(slugs)} улиц')

        # 2. Build slug -> districts mapping
        slug_districts = {}  # slug -> set of district names
        for district_name, slugs in district_slugs.items():
            for slug in slugs:
                slug_districts.setdefault(slug, set()).add(district_name)

        self.stdout.write(f'\nВсего уникальных slug: {len(slug_districts)}')

        # 3. Match streets in DB to slugs
        streets = Street.objects.filter(city=saratov)
        if not force:
            streets = streets.filter(district='')

        street_list = list(streets)
        total = len(street_list)
        self.stdout.write(f'Улиц для обработки: {total}')

        stats = {}
        matched = 0
        unmatched_streets = []

        for street in street_list:
            found_districts = set()
            for slug, districts_set in slug_districts.items():
                if match_street_to_slug(street.name, slug):
                    found_districts.update(districts_set)

            if found_districts:
                # Join multiple districts with comma
                district_str = ', '.join(sorted(found_districts))
                if not dry:
                    street.district = district_str
                    street.save(update_fields=['district'])
                matched += 1
                for d in found_districts:
                    stats[d] = stats.get(d, 0) + 1
            else:
                unmatched_streets.append(street.name)

        self.stdout.write(f'\n=== Результат ===')
        for name, count in sorted(stats.items(), key=lambda x: -x[1]):
            is_center = any(d in name for d in Street.CENTER_DISTRICTS)
            marker = ' [ЦЕНТР]' if is_center else ''
            self.stdout.write(f'  {name}: {count} улиц{marker}')
        self.stdout.write(f'  Не определён: {len(unmatched_streets)} улиц')

        if unmatched_streets and len(unmatched_streets) <= 20:
            self.stdout.write('\n  Не сопоставлены:')
            for n in unmatched_streets:
                self.stdout.write(f'    - {n}')

        if dry:
            self.stdout.write(self.style.WARNING('\nDRY RUN'))
        else:
            self.stdout.write(self.style.SUCCESS(f'\nОбновлено: {matched} улиц'))
