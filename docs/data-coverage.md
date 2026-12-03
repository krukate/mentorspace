# Data coverage — 35 логических сущностей

Источник: `reference/model_35_tables.json`, версия Согласованная проектная версия 1.1. Таблица — преимущественно **планируемое** соответствие; на этапе 2 создан только базовый `accounts.User`, остальные доменные модели отсутствуют.

| № | Логическая таблица | Модуль | Будущая Django-модель / mapping | Поля JSON | Статус |
|---:|---|---|---|---:|---|
| 1 | `users` | `common` | `accounts.User` | 5 | Инфраструктурная основа создана; полнота полей по JSON не проверена |
| 2 | `employees` | `common` | `accounts.Employee` | 6 | Запланировано |
| 3 | `departments` | `common` | `organization.Department` | 3 | Запланировано |
| 4 | `positions` | `common` | `organization.Position` | 3 | Запланировано |
| 5 | `roles` | `common` | `auth.Group` | 3 | Django auth mapping, не отдельная модель |
| 6 | `user_roles` | `common` | `accounts.User.groups` | 3 | Django auth mapping, не отдельная модель |
| 7 | `competencies` | `skills` | `competencies.Competencies` | 5 | Запланировано |
| 8 | `position_competencies` | `skills` | `competencies.PositionCompetency` | 3 | Запланировано |
| 9 | `assessment_sessions` | `skills` | `competencies.AssessmentSession` | 6 | Запланировано |
| 10 | `assessment_scores` | `skills` | `competencies.AssessmentScore` | 5 | Запланировано |
| 11 | `development_plans` | `idp` | `idp.DevelopmentPlans` | 7 | Запланировано |
| 12 | `development_goals` | `idp` | `idp.DevelopmentGoals` | 8 | Запланировано |
| 13 | `development_activities` | `idp` | `idp.DevelopmentActivities` | 8 | Запланировано |
| 14 | `development_plan_versions` | `idp` | `idp.DevelopmentPlanVersion` | 6 | Запланировано |
| 15 | `plan_decisions` | `idp` | `idp.PlanDecision` | 6 | Запланировано |
| 16 | `goal_evaluations` | `idp` | `idp.GoalEvaluation` | 6 | Запланировано |
| 17 | `mentoring_programs` | `mentor` | `mentoring.MentoringPrograms` | 6 | Запланировано |
| 18 | `program_stages` | `mentor` | `mentoring.ProgramStage` | 5 | Запланировано |
| 19 | `mentor_profiles` | `mentor` | `mentoring.MentorProfile` | 5 | Запланировано |
| 20 | `mentor_competencies` | `mentor` | `mentoring.MentorCompetency` | 3 | Запланировано |
| 21 | `program_participants` | `mentor` | `mentoring.ProgramParticipant` | 8 | Запланировано |
| 22 | `mentoring_pairs` | `mentor` | `mentoring.MentoringPair` | 9 | Запланировано |
| 23 | `pair_stages` | `mentor` | `mentoring.PairStage` | 5 | Запланировано |
| 24 | `mentoring_sessions` | `mentor` | `mentoring.MentoringSession` | 6 | Запланировано |
| 25 | `mentoring_tasks` | `mentor` | `mentoring.MentoringTask` | 9 | Запланировано |
| 26 | `task_submissions` | `mentor` | `mentoring.TaskSubmission` | 6 | Запланировано |
| 27 | `task_reviews` | `mentor` | `mentoring.TaskReview` | 6 | Запланировано |
| 28 | `survey_templates` | `survey` | `surveys.SurveyTemplate` | 5 | Запланировано |
| 29 | `survey_questions` | `survey` | `surveys.SurveyQuestion` | 7 | Запланировано |
| 30 | `survey_responses` | `survey` | `surveys.SurveyResponse` | 7 | Запланировано |
| 31 | `survey_answers` | `survey` | `surveys.SurveyAnswer` | 5 | Запланировано |
| 32 | `mentoring_messages` | `system` | `communications.MentoringMessage` | 5 | Запланировано |
| 33 | `message_classifications` | `system` | `communications.MessageClassification` | 7 | Запланировано |
| 34 | `notifications` | `system` | `communications.Notification` | 7 | Запланировано |
| 35 | `audit_events` | `system` | `audit.AuditEvent` | 7 | Запланировано |

**Итог:** 35 логических сущностей = 33 прикладные модели (из них 1 — инфраструктурная основа без завершённого покрытия) + 2 соответствия Django auth (`auth_group` и штатная M2M `User.groups`; физическое имя таблицы M2M зависит от настройки кастомного User). Дополнительные служебные таблицы Django допустимы.

## Критерии покрытия для следующего этапа
- Для каждой из 33 моделей проверить все поля JSON (тип, nullability, FK, unique, default), индексы и DB CHECK/UniqueConstraint; модельная строка выше не означает проверку полей.
- Связи исторических данных защищать PROTECT; допустимые SET_NULL документировать. Важные межтабличные инварианты проверять сервисами и интеграционными тестами.
- Полный перечень полей и ограничений — в JSON, не переписывать его вручную и не подменять референсным SQL.
- Отдельно сверить partial unique активных пар, версии ИПР, уникальные попытки и ревью, ответы анкет, XOR ответов, диапазоны 1–5 и индексы.
- В `communications` физически хранить сообщения/классификации/уведомления, в `audit` — события аудита; это архитектурное разделение логического модуля `system`.


## Актуализация модуля ИПР — 2026-11-22

Фактически реализованы все шесть модельных соответствий JSON: `DevelopmentPlan`, `DevelopmentGoal`, `DevelopmentActivity`, `DevelopmentPlanVersion`, `PlanDecision`, `GoalEvaluation`. Историческая таблица выше сохранена как исходная матрица проектирования и не отражает текущее состояние. Добавлены **две вспомогательные сущности** `ActivityProgressEvent` для истории выполнения и `PlanStatusEvent` для переходов статусов плана.

Расширения базовой модели: `DevelopmentPlan.archived_at` (архив без шестого статуса), `DevelopmentGoal.priority` (1–3), `DevelopmentActivity.responsible` и `progress` (0–100). Новые поля и таблица добавляются миграцией `0002_idp_operations.py`; существующая миграция `0001_initial.py` сохранена. Уровни компетенций 1–5 связаны с `competencies.Competency`; согласованные снимки версий остаются в `DevelopmentPlanVersion`. Не использовать референсную SQL-схему для создания таблиц.


## Актуализация соответствия после этапа 05 (2026-11-22)

В верхней таблице сохранена историческая формулировка «Запланировано». Текущие сущности 17–27 **реализованы исходным Django ORM** в `backend/apps/mentoring/models.py`, первоначальная миграция — `mentoring/0001_initial.py`.

| Таблицы reference/model_35_tables.json | Реальный mapping | Состояние |
|---|---|---|
| 17 `mentoring_programs` | `MentoringProgram` | Добавлены description, objectives, requirements, responsible, finished_at |
| 18 `program_stages` | `ProgramStage` | Добавлено description |
| 19–20 `mentor_profiles`, `mentor_competencies` | `MentorProfile`, `MentorCompetency` | Добавлено experience, capacity/availability сохранены |
| 21 `program_participants` | `ProgramParticipant` | Существующая модель сохранена |
| 22–23 `mentoring_pairs`, `pair_stages` | `MentoringPair`, `PairStage` | Существующие модели и частичный unique сохранены |
| 24 `mentoring_sessions` | `MentoringSession` | Добавлены topic, agenda, format; planned→scheduled |
| 25 `mentoring_tasks` | `MentoringTask` | XOR-связь с goal/activity, миграция статусов |
| 26–27 `task_submissions`, `task_reviews` | `TaskSubmission`, `TaskReview` | Существующая история сохранена |
| Дополнительная `mentoring_events` | `MentoringEvent` | 1 служебная модель истории поверх 35 логических сущностей; `0002_stage05_workflows.py` |

Наличие моделей и миграций в исходниках **не означает** подтверждённого применения к PostgreSQL. Учетные роли по-прежнему через `auth.Group`.
