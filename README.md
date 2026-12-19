# Катин шарик

Интернет-магазин воздушных шаров и праздничного декора на Django. Включает каталог, конструктор композиций, оформление заказов, расчёт доставки и панель управления магазином.

## Возможности

- Каталог с категориями, карточками товаров, фильтрами и дополнительными услугами.
- Корзина, оформление заказа, выбор способа оплаты, даты и зоны доставки.
- Конструктор композиций с сохранением эскизов.
- Личный кабинет покупателя и история заказов.
- Панель сотрудников для управления товарами, заказами, услугами, городами, улицами, зонами доставки и настройками конструктора.
- Уведомления о заказах через VK и статистика посещений.

В текущей реализации подтверждение оплаты меняет статус заказа внутри Django. Интеграции с платёжным провайдером в коде пока нет. Вход через VK также отключён в настройках.

## Локальный запуск

Для разработки используются Python 3.12, Django и SQLite. Команды для Windows (PowerShell):

```powershell
git clone https://github.com/Destian1995/katin_sharic.git
cd katin_sharic
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py createsuperuser
.\venv\Scripts\python.exe manage.py runserver
```

На Linux вместо `.\venv\Scripts\python.exe` используйте `./venv/bin/python`.

Сайт будет доступен по адресу `http://127.0.0.1:8000/`. После миграций база будет пустой. Товары, категории, настройки доставки и изображения можно добавить через панель управления.

| Адрес | Раздел |
| --- | --- |
| `/` | Главная страница |
| `/catalog/` | Каталог |
| `/composer/` | Конструктор композиций |
| `/cart/` | Корзина |
| `/checkout/` | Оформление заказа |
| `/accounts/profile/` | Личный кабинет |
| `/accounts/management/` | Панель сотрудников |
| `/admin/` | Административная панель Django |

## Структура проекта

| Путь | Назначение |
| --- | --- |
| `balloon_shop/` | Настройки, маршрутизация, ASGI/WSGI |
| `shop/` | Каталог, корзина, заказы, доставка, редактор композиций, уведомления |
| `accounts/` | Пользователи, настройки магазина, статистика, панель управления |
| `templates/` | HTML-шаблоны сайта и панели управления |
| `static/` | CSS и JavaScript |
| `media/` | Загружаемые изображения товаров и эскизы |
| `streets_data.sql`, `zones_data.sql` | Справочные данные улиц и зон доставки |
| `scripts/backup_mysql.sh` | Создание резервных копий серверной MySQL/MariaDB |
| `scripts/upload_backup_git.sh` | Шифрование и отправка дампов в приватный репозиторий |
| `docs/backup.md` | Регламент резервного копирования и восстановления |

## Сервер

Основной домен — `katin-sharic.ru`. В production используются MySQL, настройки `balloon_shop.settings_prod` и WSGI. Локальная SQLite и серверная MySQL являются отдельными базами.

Для нового серверного окружения:

1. Создайте `balloon_shop/settings_prod.py` из `balloon_shop/settings_prod.py.example`.
2. Задайте окружению приложения `DJANGO_SECRET_KEY`, `DB_NAME`, `DB_USER` и `DB_PASSWORD`. Ключ Django должен быть уникальным и постоянным для этого окружения. Проверьте адрес хоста БД в конфигурации.
3. Установите зависимости из `requirements.txt` и драйвер MySQL (`pip install mysqlclient`, при необходимости установите системные библиотеки для его сборки).
4. Настройте `DJANGO_SETTINGS_MODULE=balloon_shop.settings_prod` для WSGI-процесса и HTTPS. Веб-сервер должен обслуживать `/static/` из `staticfiles/` и `/media/` из постоянного каталога `media/`.

Перед обновлением уже работающего сервера создайте резервную копию существующей БД. Затем проверьте настройки и план миграций с помощью команд:

```bash
python manage.py check --settings=balloon_shop.settings_prod
python manage.py migrate --plan --settings=balloon_shop.settings_prod
python manage.py migrate --settings=balloon_shop.settings_prod
python manage.py collectstatic --noinput --settings=balloon_shop.settings_prod
```

Перезапустите WSGI-приложение средствами хостинга и проверьте каталог, авторизацию, оформление заказа и панель управления.

## Обслуживание

```bash
python manage.py check
python manage.py test
python manage.py showmigrations
python manage.py detect_districts --dry-run
python manage.py assign_zones --dry-run
```

Команды `load_streets --city`, `fix_coords --file`, `detect_districts` и `assign_zones` помогают обслуживать справочники доставки. `load_streets` получает данные из OpenStreetMap, а `detect_districts` использует данные ginfo.ru. Команда `cleanup_orders` удаляет заказы старше периода, указанного в настройках магазина. Запускайте команды, изменяющие данные, после проверки настроек и создания резервной копии.

## Резервное копирование

Для действующей серверной БД предусмотрен ежедневный сжатый SQL-дамп с проверкой целостности и хранением за 30 дней. После настройки SSH-доступа и шифрования `age` скрипт автоматически отправляет зашифрованные архивы в [приватный репозиторий резервных копий](https://github.com/Destian1995/bd_bakup_katin_sharic). Также требуется отдельная копия файлов `media/`. Настройка, расписание и проверка восстановления описаны в [регламенте резервного копирования](docs/backup.md).

В Git входят исходный код, миграции и справочные данные. Локальная БД, загруженные файлы, виртуальное окружение, резервные копии и production-конфигурация с учётными данными исключены через `.gitignore`.
