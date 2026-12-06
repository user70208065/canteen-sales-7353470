# Схема PostgreSQL

Снимок подготовлен через `pg_dump` PostgreSQL 16.10 на чистой базе после миграций Django. `schema.sql` содержит схему приложения без владельцев, прав доступа и рабочих данных. В `migration_state.sql` записана только история применённых миграций Django.

## Восстановление в отдельную пустую базу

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
