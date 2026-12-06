# Учёт продаж столовой

Веб-сервис для столовой ООО «А». Стартовая страница показывает активные позиции каталога и актуальные цены из базы данных.

## Локальный запуск

Требуется Python 3.12. Команды для PowerShell запускаются из корня проекта.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Откройте [стартовую страницу](http://127.0.0.1:8000/). Перед первой продажей добавьте порции через страницу «Поступление порций» в личном кабинете менеджера или администратора. Затем войдите кассиром, выберите блюдо и укажите количество. Система спишет порции и покажет чек.

Команда `manage.py setup_roles` создаёт группы администратора, менеджера и кассира. Для учебных записей `demo-admin`, `demo-manager` и `demo-cashier` задайте разные пароли длиной от 12 символов в переменных `CANTEEN_DEMO_ADMIN_PASSWORD`, `CANTEEN_DEMO_MANAGER_PASSWORD` и `CANTEEN_DEMO_CASHIER_PASSWORD`, затем выполните `manage.py seed_demo_users`. Повторный запуск сохраняет текущие пароли.

## Подключение PostgreSQL

Локальный запуск по умолчанию использует SQLite. Для PostgreSQL создайте отдельную базу проекта и задайте в среде запуска `POSTGRES_DB`, `POSTGRES_USER` и `POSTGRES_PASSWORD`. Адрес и порт задаются переменными `POSTGRES_HOST` и `POSTGRES_PORT`. Значения по умолчанию для них — `127.0.0.1` и `5432`.

После настройки подключения выполните миграции командой `manage.py migrate` через Python из виртуального окружения. Для запуска тестов пользователю БД потребуется право создавать тестовую базу.

В [каталоге database](database/) есть снимок PostgreSQL, история миграций и инструкция восстановления в отдельную пустую базу.

## Проверка

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

Тесты проверяют применение ограничений БД, доступ к регистрации продажи, расчёт суммы, повторную отправку формы и запись цены на момент продажи. Повторная загрузка демоданных сохраняет текущие цены уже существующих позиций.

При разработке использован OpenAI Codex.
