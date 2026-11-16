# EquipmentServiceOrders

Сервис бронирования оборудования для студентов и сотрудников. Консольная
версия создаёт и отменяет брони; сайт показывает каталог, историю, доступность,
стоимость и статистику. Сайт использует Django ORM; формы создают, изменяют и отменяют брони.

## Запуск в PowerShell

Нужен Python 3.10+. Из корня проекта:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m db.import_json
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py import_legacy
.\.venv\Scripts\python.exe manage.py runserver
```

Открыть [сайт](http://127.0.0.1:8000/). По умолчанию используется SQLite.
Рабочая база Django ORM — db.sqlite3. Миграции обязательны. База
ПР7 data/equipment.sqlite3 сохранена как источник одноразового переноса.
Команду import_legacy повторяют только для добавления отсутствующих ID;
последующие изменения сайта в старую базу не записываются.
PostgreSQL можно включить через DATABASE_ENGINE; параметры — в .env.example.

Импорт выбирает существующий `data/service.json`, иначе `data/example.json`.
Можно явно задать источник и отдельную базу:

```powershell
.\.venv\Scripts\python.exe -m db.import_json --json data/example.json --database data/example.sqlite3
```

Повторный импорт добавляет только отсутствующие ID, не перезаписывает и не
удаляет существующие записи. Для полной независимой копии задайте новый путь.
Путь архивной базы ПР7 задан настройкой `SERVICE_DATABASE_FILE`. В ПР6–ПР7 сайт читал эту базу;
начиная с ПР9 сайт читает модели из рабочей базы Django.
Исходные JSON, классы и консольная версия сохранены.

## Страницы

| Адрес | Возможности |
| --- | --- |
| `/` | Главная и навигация |
| `/equipment/` | Каталог SQLite, поиск по названию и максимальному тарифу |
| `/equipment/1/` | Карточка, стоимость, проверка точного периода |
| `/equipment/available/` | Поиск свободной техники на дату или период |
| `/bookings/` | История с именами пользователей и техники через JOIN |
| `/bookings/?status=active` | Подтвержденные, то есть не отменённые брони |
| `/bookings/1/` | Карточка брони и связанные объекты через JOIN |
| `/bookings/statistics/` | Счётчики, группировка и популярное оборудование |

Время — местное московское, без смещения. Дата означает весь день от 00:00
до 00:00 следующего дня и имеет приоритет над полями периода.
Пересечение: `booking.start < period.end AND booking.end > period.start`.
Соседние интервалы разрешены; отменённые брони не занимают технику,
неисправные устройства исключаются из результатов поиска.
Каждый начатый час оплачивается полностью: 2,5 часа по 250 рублей стоят 750.
Тариф сохраняется в брони и не зависит от дальнейшего изменения цены техники.
Статистика учитывает подтвержденные брони, включая прошедшие, и нулевые группы.

## ПР6: шаблоны Django

`templates/base.html` задаёт блоки title и content. Страницы используют extends,
контекст render(), циклы for/empty, условия if, фильтры floatformat, default,
length. Навигация, карточка техники и статус брони вынесены через include в
`templates/includes/`, `templates/equipment/includes/`,
`templates/bookings/includes/`.

Пространства имён URL: homepage, equipment, bookings. Ссылки строятся тегом url.
CSS, изображение SVG и JavaScript из `homepage/static/homepage/` подключаются
через static. JavaScript проверяет порядок дат; сервер повторно проверяет ввод.
Автоэкранирование включено. Отсутствующие объекты вызывают Http404;
при DEBUG=False используется общий `404.html`.

## ПР7: SQLite и SQL без ORM

Схема — `sql/schema.sql`. Все поля обязательны (NOT NULL); NULL не предусмотрен.
`id INTEGER PRIMARY KEY` идентифицирует запись, булевы поля имеют CHECK на 0/1.

| Таблица | Поля и типы |
| --- | --- |
| users | id INTEGER PK, name TEXT, email TEXT, is_active INTEGER |
| equipment | id INTEGER PK, name TEXT, hourly_rate TEXT, is_working INTEGER |
| bookings | id INTEGER PK, user_id INTEGER FK, equipment_id INTEGER FK, start TEXT, end TEXT, is_cancelled INTEGER, hourly_rate TEXT |

Внешние ключи bookings.user_id и bookings.equipment_id ссылаются на users.id
и equipment.id; удаление связанных записей запрещено. Время хранится в ISO
с микросекундами. CHECK проверяет даты и порядок границ. Индексы ускоряют
поиск по оборудованию, периоду и пользователю. Деньги хранятся десятичным
текстом, стоимость рассчитывается через Decimal.

`db/database.py` использует sqlite3.connect(), PRAGMA foreign_keys = ON,
sqlite3.Row и закрывает соединение после использования. Функция lower дополнена
casefold для поиска на русском. `db/import_json.py` проверяет данные через
core.storage, использует executemany(), параметры `?` и одну транзакцию.
Пользовательские значения передаются только параметрами. Django ORM для
предметной области не применяется.

`sql/queries.sql` — единый источник 13 запросов, выполняемых сайтом:

| № | Запрос | Тип и страница |
| --- | --- | --- |
| 1 | equipment_list | SELECT: каталог |
| 2 | users_list | SELECT: пользователи в статистике |
| 3 | equipment_search | WHERE: поиск по названию и тарифу |
| 4 | equipment_detail | WHERE: карточка техники |
| 5 | available_equipment | WHERE / NOT EXISTS: свободная техника |
| 6 | bookings_list | JOIN: история бронирований |
| 7 | active_bookings | JOIN / WHERE: подтвержденные брони |
| 8 | booking_detail | JOIN / WHERE: карточка брони |
| 9 | booking_totals | COUNT / SUM: счётчики бронирований |
| 10 | equipment_totals | COUNT / SUM: счётчики оборудования |
| 11 | equipment_statistics | GROUP BY / LEFT JOIN: брони по технике |
| 12 | user_statistics | GROUP BY / LEFT JOIN: брони по пользователям |
| 13 | popular_equipment | GROUP BY / HAVING: число броней больше порога |

Представления передают sqlite3.Row через context, шаблоны обращаются к полям
по именам. SQL-код не выводится пользователю. В Python 3.12+ есть консоль SQLite:

```powershell
.\.venv\Scripts\python.exe -m sqlite3 data/equipment.sqlite3 "SELECT * FROM equipment;"
.\.venv\Scripts\python.exe -m sqlite3 data/equipment.sqlite3 "PRAGMA foreign_key_check;"
```

## Консольная версия и структура

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe main.py --demo
```

- `core/models/`: User, Equipment, Period, Booking — классы ПР3.
- `core/services.py`, `core/storage.py`: бизнес-правила и JSON для консоли.
- `homepage/`, `equipment/`, `bookings/`: Django-представления и URL.
- `templates/`, `homepage/static/`: шаблоны и собственная статика.
- `db/`, `sql/`: подключение, импорт, схема и запросы ПР7.
- `tests/`, `equipment/tests.py`: проверки консоли, базы и сайта.
- `docs/`: заготовки отчётов и статус выполнения практик.

## Проверки

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test equipment
.\.venv\Scripts\python.exe -m pytest -v -o cache_dir=.tmp/pytest-cache
.\.venv\Scripts\python.exe -m flake8 .
```

Проверяются все 13 SQL-запросов, SQLite как источник веб-данных, поиск и границы
интервалов, отменённые брони, неисправная техника, статистика с нулевыми группами,
HAVING, неверный ввод, SQL-инъекции, экранирование HTML, 404, импорт без дубликатов,
внешние ключи и сохранение тарифа брони.

Учебные задания в аккаунте Яндекс Практикума и личные сведения для отчётов
требуют заполнения студентом; их выполнение автоматически не подтверждалось.

## ПР9 — Django ORM

Рабочая база сайта теперь db.sqlite3. Equipment, ServiceUser и Booking
используют DecimalField, DateTimeField, ForeignKey(PROTECT), related_name,
ограничения тарифа и периода. ServiceUser — участник бронирования,
а django.contrib.auth.User — учётная запись доступа к админке.

Команда manage.py import_legacy переносит отдельную SQLite-базу ПР7
транзакционно, сохраняя ID и связанные объекты. Повторный запуск пропускает
существующие ID. JSON, исходная база, SQL-запросы и консоль остаются архивом
предыдущего этапа и не являются рабочим хранилищем сайта.

Представления используют ORM, select_related, Q, Exists, aggregate, annotate,
values и Paginator. Сортировка выбирается из разрешённого списка, ссылки
пагинации сохраняют параметры. Поиск на SQLite учитывает регистр кириллицы.

Проверки веб-слоя: manage.py test equipment bookings. Проверки консоли
и SQL ПР7: python -m pytest.

## ПР10 — админка и статусы

Откройте /admin/; создайте личный доступ командой manage.py createsuperuser.
Админка содержит Equipment, ServiceUser и Booking, поиск по связанным
полям, фильтры, сортировку и встроенный просмотр связанных броней.
TextChoices задаёт active, cancelled, completed. Миграция 0003 переносит
старый is_cancelled до его удаления; отмена и завершение сохраняют запись.
Доступность и статистика учитывают только active. Статусы выводятся отдельно.
Slug транслитерируется, уникален и используется get_absolute_url(); числовые
ссылки сохранены. GeneratedField вычисляет признак тарифа от 300 рублей.
Контекстный процессор добавляет общее число позиций в футер.

Для SQL-панели задайте в PowerShell $env:ENABLE_DEBUG_TOOLBAR='1'
и запустите manage.py runserver. Панель доступна с 127.0.0.1 при DEBUG=True;
тесты её отключают. Проверка пяти броней: без select_related — 11 запросов,
с ним — 1. Список с пагинацией и общим счётчиком выполняет 3 запроса.

## ПР11 — формы и изображения

BookingFilterForm проверяет GET-фильтры по дате, оборудованию, пользователю,
статусу и тексту; sort выбирается из разрешённого списка. Ошибочные значения
показывают сообщения формы и пустой список. Пагинация сохраняет параметры.

/bookings/create/ создаёт бронь, /bookings/ID/edit/ редактирует подтверждённую
бронь, /bookings/ID/cancel/ принимает только POST. CSRF обязателен.
BookingForm проверяет даты, активность пользователя, исправность техники,
пересечение с активными бронями; текущая запись исключается при редактировании.
Соседние интервалы разрешены. При смене техники берётся её текущий тариф;
при редактировании той же техники сохранённый тариф не изменяется.
Завершённые и отменённые записи доступны для просмотра и не занимают технику.

На /equipment/ID/image/ сотрудник (is_staff) может загрузить PNG, JPEG или
WebP до 5 МБ; изображение также доступно в админке. Файлы хранятся в media/,
которая исключена из Git, и показываются в карточке техники. В локальном
DEBUG-режиме Django обслуживает MEDIA_URL. Доступ к админке создаётся
командой manage.py createsuperuser; пароль в проекте не задан.

Это учебный локальный сервис: формы бронирования доступны без авторизации,
а участник выбирается из ServiceUser. Для публичного многопользовательского
развёртывания нужны авторизация, привязка владельца и защита от параллельных
бронирований на уровне СУБД; конкурентная работа SQLite не заявляется.

Итоговая проверка: manage.py check; manage.py makemigrations --check --dry-run;
manage.py test equipment bookings — 42 теста; python -m pytest — 40 тестов;
python -m flake8 . — без замечаний. После добавления форм список выполняет
5 запросов: счётчик, страница с JOIN, общий счётчик каталога, два списка выбора.

Отчёты ПР9–ПР11 в output/reports оформлены как прежние отчёты, с пустыми
подписанными рамками для скриншотов. ФИО и преподаватель сохранены из образца;
группу и вариант студент заполняет самостоятельно. Выполнение внешнего курса
Яндекс Практикума, защита и отправка в удалённый репозиторий не подтверждались.
