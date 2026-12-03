# MentorSpace

Упрощённая редакция MentorSpace для выдачи доступа сотрудникам, создания наставнических пар, переписки и согласования ИПР. Анкеты назначаются сотрудникам с парой или без неё. Компетенции, встречи, отчёты и другие дополнительные возможности доступны из меню пользователя.

Пользователи входят по email. HR ведёт карточки сотрудников и отправляет администратору запросы на создание. Наставник составляет и утверждает ИПР своей пары. Ученик сдаёт задания на проверку. В панели сообщений доступны чат пары и переписка ученика с непосредственным руководителем. Администратор управляет учётными записями.

[Руководство пользователя](docs/user-guide.md) · [Сквозная демонстрация с подготовкой аккаунтов](docs/workflow-demo.md)

## Локальный запуск

Требуются Docker Engine и Compose v2. Стек включает Python 3.12, Django 5.2 LTS, Django REST Framework, PostgreSQL 16, Node.js 22, React, TypeScript, Material UI и Vite. Точные зависимости зафиксированы в [constraints.txt](backend/constraints.txt) и [package-lock.json](frontend/package-lock.json).

1. Создайте локальный `.env` из [шаблона](.env.example), если файла ещё нет. Задайте собственные случайные значения `DJANGO_SECRET_KEY` и `POSTGRES_PASSWORD`.
2. Поднимите контейнеры и примените миграции.

```bash
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec backend python manage.py migrate --noinput
```

3. Откройте [локальный интерфейс](http://localhost:5173). Технический суперпользователь создаётся через `docker compose exec backend python manage.py createsuperuser`. Для проверки с двумя синтетическими ролями используйте [демонстрационный сценарий](docs/demo.md).

Health endpoint `/api/v1/health/` проверяет соединение с БД. Состояние миграций проверяется отдельно. Интерактивная схема находится в `/api/v1/docs/`. Режим Compose предназначен для локальной разработки. Подготовка эксплуатационной конфигурации и резервных копий описана в [инструкции администратора](docs/deployment.md).

## Проверки

```bash
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python -m pytest -q
docker compose exec frontend npm run build
```

Полный прогон использует отдельную тестовую базу. Для сохранения локальных данных остановите контейнеры через `docker compose stop`.

## Материалы

- [Архитектура](docs/architecture.md), [ER-диаграммы](docs/data-model.md) и [бизнес-процессы](docs/processes.md)
- [Матрица ролей](docs/roles.md)
- [Руководство пользователя](docs/user-guide.md) и [демонстрация со скриншотами](docs/demo.md)

Уведомления создаются событиями приложения. Фоновые напоминания и NLP-классификация отсутствуют. Сводный отчёт описывает фактическую активность и состояние процессов. Методики расчёта влияния наставничества на эффективность сотрудников в системе нет.
