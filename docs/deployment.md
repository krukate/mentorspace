# Развёртывание и резервное копирование

## Среда разработки

Требуются Docker Engine с Compose v2, PostgreSQL 16 из состава Compose и доступ к реестрам базовых образов, PyPI и npm. В существующем checkout сохраняются локальные настройки. Для новой установки создайте свой `.env` из `.env.example` и задайте случайные значения ключа Django и пароля PostgreSQL.

```bash
[[ -e .env ]] || (umask 077; cp .env.example .env)
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec backend python manage.py migrate --noinput
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python -m pytest -q
docker compose exec frontend npm run build
curl -fsS http://localhost:5173/api/v1/health/
```

Редактирование `.env` выполняется до запуска. При проверке pytest используется отдельная база с префиксом `test_`. Запускайте один процесс pytest на имя тестовой базы. Для параллельных независимых прогонов задавайте разные значения `POSTGRES_DB` в тестовых процессах. Для остановки используйте `docker compose stop`, чтобы сохранялись контейнеры и данные.

В окружении с доверенным TLS-прокси сертификат или системный CA bundle передаётся как BuildKit secret `build_ca` обоим образам. TLS-проверка сохраняется. Сертификат не попадает в слои образов.

```yaml
services:
  backend:
    build:
      secrets: [build_ca]
  frontend:
    build:
      secrets: [build_ca]
secrets:
  build_ca:
    file: /etc/ssl/certs/ca-certificates.crt
```

## Первичная настройка администратора

Для создания первой учётной записи выполните `docker compose exec backend python manage.py createsuperuser`. Войдите в техническую Django admin на `/admin/`. Создайте карточку Employee для этого пользователя и добавьте его в группу `admin`. В прикладном интерфейсе роль администратора берётся из группы, а действия сотрудников используют карточку Employee. Для обычной работы создайте отдельную прикладную учётную запись из «Администрирование → Сотрудники» и назначьте нужную роль.

## Эксплуатационная конфигурация

- Backend запускается через Gunicorn с `DJANGO_SETTINGS_MODULE=config.settings.prod`. Для frontend предназначен Docker target `production` с Nginx. Образы для разработки используют Vite и Django runserver.
- Перед запуском задаются реальный `DJANGO_ALLOWED_HOSTS`, список HTTPS-источников `DJANGO_CSRF_TRUSTED_ORIGINS`, сильный `DJANGO_SECRET_KEY` и параметры приватной БД. Управляйте секретами через защищённое хранилище платформы.
- Приложение размещается за доверенным HTTPS ingress. Nginx должен передавать Django подтверждённый протокол клиента в `X-Forwarded-Proto`. Если TLS завершается до Nginx, настройте передачу этого значения из доверенного ingress. Внешние клиенты не должны напрямую задавать доверенный заголовок backend.
- Миграции выполняются отдельной единственной операцией развёртывания. Выполните `python manage.py collectstatic --noinput` для Django admin, затем `python manage.py check --deploy --tag security --fail-level WARNING` с рабочей конфигурацией. Проверяйте HTTPS-перенаправление, health endpoint, вход, CSRF и доступность статических ресурсов.
- Пользовательские данные находятся в PostgreSQL. Для рабочих данных требуются резервные копии и контроль операций. Владельцы приложения создаются техническим суперпользователем. Дальнейшее управление обычными сотрудниками доступно из раздела «Администрирование».

## Резервная копия PostgreSQL

Подставьте имя БД и пользователя из своей конфигурации. Архив содержит персональные данные и требует ограниченных прав хранения.

```bash
set -euo pipefail
umask 077
backup_dir="$PWD/.local-backups"
mkdir -p "$backup_dir"
archive="$backup_dir/mentoring-$(date +%Y%m%d-%H%M%S).dump"
docker compose exec -T db pg_dump --username mentoring --dbname mentoring --format custom > "$archive.part"
docker compose exec -T db pg_restore --list < "$archive.part" > "$archive.toc"
mv "$archive.part" "$archive"
```

Проверка списка объектов выявляет повреждения заголовка архива и не подтверждает успешное восстановление. Для полноценной проверки выделите новый изолированный экземпляр PostgreSQL 16 и пустую базу. Затем выполните `pg_restore --exit-on-error --no-owner --dbname <новая_база> <архив>`, проверьте основные таблицы и запустите приложение с копией. Смена рабочей БД выполняется после согласования времени простоя и отдельной проверки копии. Архив и список объектов не включаются в Git.

## Обновление существующего проекта в WSL2

1. Проверьте `git status --short --branch` в существующем checkout и сохраните свои изменения до смены ветки. Зафиксируйте имя Compose-проекта и том PostgreSQL текущего стенда. При обновлении используйте тот же проект и тот же том.
2. До применения миграций остановите запись в приложение, создайте резервную копию по инструкции выше и проверьте восстановление в отдельной БД. Сохраните действующий `.env` и используйте параметры БД этого стенда.
3. Перейдите на проверенный коммит. Выполните `docker compose up -d --build --wait` и посмотрите `docker compose exec backend python manage.py migrate --plan`. В стандартном Compose миграции запускаются отдельной командой.
4. Примените миграции командой `docker compose exec backend python manage.py migrate --noinput`. Запустите Django check и проверьте вход, наличие прежних записей и доступность frontend. Если старый том frontend содержит несовместимые зависимости, выполните `docker compose exec frontend npm ci` и перезапустите frontend.
