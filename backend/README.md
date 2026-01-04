# Backend (Django REST)

Инструкции по локальному запуску описаны ниже.

Установка зависимостей:

```bash
python -m venv .venv
source .venv/bin/activate  # on Windows use .venv\Scripts\activate
pip install -r requirements.txt
```

Миграции и запуск:

```bash
python manage.py migrate
python manage.py runserver
```

GET /health/ должен вернуть {"status": "ok"}.
