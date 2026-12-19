# Учебные базы данных

## Готовый пример SQLite

[Снимок canteen.sqlite3](canteen.sqlite3) содержит четыре категории и четыре блюда, два поступления, два чека от 18 декабря 2026 г., одно учебное обращение и три записи сотрудников. Пароли отключены. В нём нет сеансов, загруженных файлов и контактных данных.

Восстановите пример в отдельной копии проекта. Понадобятся Python 3.12 и PowerShell. Выполняйте команды из корня проекта. На компьютере с настроенным подключением PostgreSQL сначала откройте отдельную консоль без переменных `DATABASE_URL` и `POSTGRES_DB`. Команды ниже рассчитаны на новую папку без рабочей базы.

```powershell
$ErrorActionPreference = 'Stop'
if ((Test-Path Env:DATABASE_URL) -or (Test-Path Env:POSTGRES_DB)) {
    throw 'Для этого примера нужна локальная SQLite.'
}
if (Test-Path -LiteralPath .\db.sqlite3) {
    throw 'База уже существует. Возьмите отдельную копию проекта.'
}
python -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
Copy-Item -LiteralPath .\database\canteen.sqlite3 -Destination .\db.sqlite3
& $python manage.py migrate --noinput
& $python manage.py changepassword demo-admin
& $python manage.py changepassword demo-manager
& $python manage.py changepassword demo-cashier
& $python manage.py runserver 127.0.0.1:8000
```

Введите для каждой записи свой новый пароль два раза по запросу. В браузере откройте [меню](http://127.0.0.1:8000/). Войдите менеджером и в отчёте выберите 18 декабря 2026 г. По двум чекам продано две порции борща по 95 ₽ и одна порция морса за 55 ₽. Выручка составляет 245 ₽. В остатке шесть порций борща и девять порций морса. Дату новых продаж приложение определяет по московскому времени.

Рабочая копия `db.sqlite3` исключена из Git. Сохраните исходный файл `database/canteen.sqlite3` без изменений. Для проверки его целостности используйте `Get-FileHash .\database\canteen.sqlite3 -Algorithm SHA256`.

```text
c2b67a15d15cd2c8a7ad171dba68413ce95e12c675e3133214d179bf59833568
```

Автономная программа Windows сама создаёт базу в профиле пользователя, формирует новые пароли и хранит вложения на диске. Для стенда Render предусмотрены PostgreSQL 16 и хранение вложений в поле `sales_document.content`. При развёртывании снимок SQLite в облачную базу не импортируется.

## Схема PostgreSQL

Снимок подготовлен через `pg_dump` PostgreSQL 16.10 на чистой базе после миграций Django. `schema.sql` содержит схему приложения без владельцев, прав доступа и рабочих данных. В `migration_state.sql` записана только история применённых миграций Django.

### Восстановление в отдельную пустую базу

1. Создайте отдельную пустую базу PostgreSQL 16.
2. Из корня проекта выполните команды. Подставьте свои параметры подключения и вводите пароль только по запросу PostgreSQL.

   ```text
   psql -h 127.0.0.1 -U postgres -d canteen_restore -v ON_ERROR_STOP=1 -1 -f database/schema.sql -f database/migration_state.sql
   python manage.py migrate --noinput
   python manage.py setup_roles
   python manage.py seed_demo
   ```

Командам Django передайте параметры новой базы через переменные из [инструкции проекта](../README.md#подключение-postgresql). После восстановления `migrate` создаёт штатные права доступа и записи типов содержимого. Учётные записи настраиваются отдельно.

Для обычной установки без импорта SQL Django применяет исходные миграции напрямую из каталога `sales/migrations`.

В отдельной восстановленной учебной базе выполните `psql -v ON_ERROR_STOP=1 -d canteen_restore -f database/receipt_example.sql`. Пример создаёт тестовый чек, показывает две порции на 210,00 ₽, выручку категории 210,00 ₽ и остаток четыре порции после списания. В конце транзакция отменяется.
