# Учёт продаж столовой

Веб-сервис для столовой ООО «А». Стартовая страница показывает учебное меню с ценами.

## Локальный запуск

Требуется Python 3.12. Команды для PowerShell запускаются из корня проекта.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Откройте [стартовую страницу](http://127.0.0.1:8000/). Проект использует Django 5.2 LTS.

## Подключение PostgreSQL

Локальный запуск по умолчанию использует SQLite. Для PostgreSQL создайте отдельную базу проекта и задайте в среде запуска `POSTGRES_DB`, `POSTGRES_USER` и `POSTGRES_PASSWORD`. Адрес и порт задаются переменными `POSTGRES_HOST` и `POSTGRES_PORT`. Значения по умолчанию для них — `127.0.0.1` и `5432`.

После настройки подключения выполните миграции командой `manage.py migrate` через Python из виртуального окружения. Для запуска тестов пользователю БД потребуется право создавать тестовую базу.

## Проверка

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

Тесты проверяют стартовую страницу, сохранение цены продажи при изменении меню и ограничение на количество позиции.

При подготовке первой итерации использован OpenAI Codex.
