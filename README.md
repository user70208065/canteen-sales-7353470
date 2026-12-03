# Учёт продаж столовой

Веб-сервис для столовой ООО «А». Стартовая страница показывает учебное меню с ценами.

## Локальный запуск

Требуется Python 3.12. Команды для PowerShell запускаются из корня проекта.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py runserver
```

Откройте [стартовую страницу](http://127.0.0.1:8000/). Проект использует Django 5.2 LTS.

## Проверка

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

Тест проверяет, что стартовая страница открывается и показывает учебное меню. Для запуска этой итерации достаточно установленных зависимостей.

При подготовке первой итерации использован OpenAI Codex.
