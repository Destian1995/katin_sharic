from shop.models import Street

# Удалить дубль
Street.objects.filter(pk=2942).delete()
print('Удалён дубль: улица имени Рахова В. Г.')

# Исправить координаты оставшейся
s = Street.objects.get(pk=2668)
s.lat = 51.5379306
s.lon = 46.0161445
s.district = ''
s.save()
print(f'Исправлены координаты: {s.name} -> lat={s.lat}, lon={s.lon}')
