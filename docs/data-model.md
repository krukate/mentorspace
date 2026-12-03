# ER-диаграммы MentorSpace

Диаграммы показывают прикладные таблицы и встроенные связи ролей Django. Имена таблиц и колонок сверены с PostgreSQL после применения миграций. Таблицы, относящиеся к другому модулю, повторяются в виде ссылок. Служебные таблицы Django для миграций, административного журнала и сессий опущены.

Пунктир обозначает связь по внешнему ключу, который не входит в первичный ключ дочерней таблицы. Маркеры около таблиц показывают минимальную и максимальную мощности связи. Nullable FK допускает отсутствие родителя, а OneToOne ограничивает число дочерних записей.

## Учётные записи, организация и компетенции

```mermaid
erDiagram
    users {
        bigint id PK
        varchar password
        timestamptz last_login
        boolean is_superuser
        varchar first_name
        varchar last_name
        boolean is_staff
        boolean is_active
        boolean must_change_password
        varchar email UK
        timestamptz created_at
    }
    employees {
        bigint id PK
        bigint user_id FK,UK
        varchar full_name
        bigint department_id FK
        bigint position_id FK
        bigint manager_id FK
    }
    auth_login_attempts {
        bigint id PK
        varchar key UK
        smallint failures
        timestamptz window_started
    }
    departments {
        bigint id PK
        varchar name
        bigint parent_id FK
    }
    positions {
        bigint id PK
        varchar name
        text description
    }
    competencies {
        bigint id PK
        varchar code UK
        varchar name
        varchar type
        text description
    }
    position_competencies {
        bigint id PK
        bigint position_id FK
        bigint competency_id FK
        smallint required_level
    }
    assessment_sessions {
        bigint id PK
        bigint employee_id FK
        bigint evaluator_id FK
        varchar assessment_type
        varchar phase
        timestamptz assessed_at
    }
    assessment_scores {
        bigint id PK
        bigint assessment_id FK
        bigint competency_id FK
        smallint level
        text comment
    }
    auth_group {
        integer id PK
        varchar name UK
    }
    auth_permission {
        integer id PK
        varchar name
        integer content_type_id FK
        varchar codename
    }
    users_groups {
        bigint id PK
        bigint user_id FK
        integer group_id FK
    }
    users_user_permissions {
        bigint id PK
        bigint user_id FK
        integer permission_id FK
    }
    users ||..o| employees : user
    departments |o..o{ employees : department
    positions |o..o{ employees : position
    employees |o..o{ employees : manager
    departments |o..o{ departments : parent
    positions ||..o{ position_competencies : position
    competencies ||..o{ position_competencies : competency
    employees ||..o{ assessment_sessions : employee
    employees |o..o{ assessment_sessions : evaluator
    assessment_sessions ||..o{ assessment_scores : assessment
    competencies ||..o{ assessment_scores : competency
    django_content_type ||..o{ auth_permission : content_type
    users ||..o{ users_groups : user
    auth_group ||..o{ users_groups : group
    users ||..o{ users_user_permissions : user
    auth_permission ||..o{ users_user_permissions : permission
```

## Индивидуальные планы развития

```mermaid
erDiagram
    development_plans {
        bigint id PK
        bigint employee_id FK
        date period_start
        date period_end
        varchar status
        timestamptz created_at
        timestamptz updated_at
        timestamptz archived_at
    }
    development_goals {
        bigint id PK
        bigint plan_id FK
        bigint competency_id FK
        varchar title
        text success_criteria
        boolean share_with_mentor
        smallint target_level
        date deadline
        varchar status
        smallint priority
    }
    development_activities {
        bigint id PK
        bigint goal_id FK
        varchar title
        varchar activity_type
        date due_at
        varchar status
        text result_summary
        timestamptz completed_at
        bigint responsible_id FK
        smallint progress
    }
    development_plan_versions {
        bigint id PK
        bigint plan_id FK
        integer version_no
        jsonb snapshot
        bigint approved_by_id FK
        timestamptz approved_at
    }
    plan_decisions {
        bigint id PK
        bigint plan_id FK
        bigint reviewer_id FK
        varchar decision
        text comment
        timestamptz created_at
    }
    goal_evaluations {
        bigint id PK
        bigint goal_id FK
        bigint evaluator_id FK
        varchar result
        text comment
        timestamptz assessed_at
    }
    development_activity_events {
        bigint id PK
        bigint activity_id FK
        bigint actor_id FK
        varchar from_status
        varchar to_status
        smallint progress
        text comment
        timestamptz created_at
    }
    development_plan_status_events {
        bigint id PK
        bigint plan_id FK
        bigint actor_id FK
        varchar from_status
        varchar to_status
        text comment
        timestamptz created_at
    }
    employees ||..o{ development_plans : employee
    development_plans ||..o{ development_goals : plan
    competencies |o..o{ development_goals : competency
    development_goals ||..o{ development_activities : goal
    employees |o..o{ development_activities : responsible
    development_plans ||..o{ development_plan_versions : plan
    employees ||..o{ development_plan_versions : approved_by
    development_plans ||..o{ plan_decisions : plan
    employees ||..o{ plan_decisions : reviewer
    development_goals ||..o{ goal_evaluations : goal
    employees ||..o{ goal_evaluations : evaluator
    development_activities ||..o{ development_activity_events : activity
    employees ||..o{ development_activity_events : actor
    development_plans ||..o{ development_plan_status_events : plan
    employees ||..o{ development_plan_status_events : actor
```

## Наставничество

```mermaid
erDiagram
    mentoring_programs {
        bigint id PK
        varchar title
        varchar program_type
        text description
        text objectives
        text requirements
        bigint responsible_id FK
        timestamptz finished_at
        date start_date
        date end_date
        varchar status
    }
    program_stages {
        bigint id PK
        bigint program_id FK
        integer stage_order
        varchar title
        boolean is_required
        text description
    }
    mentor_profiles {
        bigint id PK
        bigint employee_id FK,UK
        varchar specialization
        smallint capacity
        boolean is_available
        text experience
    }
    mentor_competencies {
        bigint id PK
        bigint mentor_profile_id FK
        bigint competency_id FK
        smallint proficiency_level
    }
    program_participants {
        bigint id PK
        bigint program_id FK
        bigint employee_id FK
        varchar role
        varchar status
        text request_text
        timestamptz consent_recorded_at
        varchar consent_reference
    }
    mentoring_pairs {
        bigint id PK
        bigint program_id FK
        bigint mentor_id FK
        bigint mentee_id FK
        bigint assigned_by_id FK
        varchar status
        timestamptz started_at
        timestamptz ended_at
        text end_reason
    }
    pair_stages {
        bigint id PK
        bigint pair_id FK
        bigint stage_id FK
        varchar status
        timestamptz completed_at
    }
    mentoring_sessions {
        bigint id PK
        bigint pair_id FK
        timestamptz planned_at
        timestamptz actual_at
        varchar topic
        text agenda
        varchar format
        varchar status
        text outcome_summary
    }
    mentoring_tasks {
        bigint id PK
        bigint pair_id FK
        varchar title
        text description
        text acceptance_criteria
        timestamptz due_at
        varchar status
        bigint goal_id FK
        bigint activity_id FK
    }
    task_submissions {
        bigint id PK
        bigint task_id FK
        integer attempt_no
        bigint submitted_by_id FK
        text result_text
        timestamptz submitted_at
    }
    task_reviews {
        bigint id PK
        bigint submission_id FK,UK
        bigint reviewer_id FK
        boolean accepted
        text comment
        timestamptz reviewed_at
    }
    mentoring_events {
        bigint id PK
        bigint actor_id FK
        bigint program_id FK
        bigint pair_id FK
        varchar event_type
        jsonb details
        timestamptz created_at
    }
    employees |o..o{ mentoring_programs : responsible
    mentoring_programs ||..o{ program_stages : program
    employees ||..o| mentor_profiles : employee
    mentor_profiles ||..o{ mentor_competencies : mentor_profile
    competencies ||..o{ mentor_competencies : competency
    mentoring_programs ||..o{ program_participants : program
    employees ||..o{ program_participants : employee
    mentoring_programs ||..o{ mentoring_pairs : program
    employees ||..o{ mentoring_pairs : mentor
    employees ||..o{ mentoring_pairs : mentee
    employees ||..o{ mentoring_pairs : assigned_by
    mentoring_pairs ||..o{ pair_stages : pair
    program_stages ||..o{ pair_stages : stage
    mentoring_pairs ||..o{ mentoring_sessions : pair
    mentoring_pairs ||..o{ mentoring_tasks : pair
    development_goals |o..o{ mentoring_tasks : goal
    development_activities |o..o{ mentoring_tasks : activity
    mentoring_tasks ||..o{ task_submissions : task
    employees ||..o{ task_submissions : submitted_by
    task_submissions ||..o| task_reviews : submission
    employees ||..o{ task_reviews : reviewer
    employees ||..o{ mentoring_events : actor
    mentoring_programs |o..o{ mentoring_events : program
    mentoring_pairs |o..o{ mentoring_events : pair
```

## Анкетирование, коммуникации и аудит

```mermaid
erDiagram
    survey_templates {
        bigint id PK
        bigint created_by_id FK
        varchar title
        varchar target_role
        text purpose
        boolean is_active
    }
    survey_questions {
        bigint id PK
        bigint template_id FK
        integer position
        text question_text
        varchar answer_type
        smallint scale_min
        smallint scale_max
    }
    survey_responses {
        bigint id PK
        bigint template_id FK
        bigint respondent_id FK
        bigint program_id FK
        bigint pair_id FK
        varchar phase
        bigint assignment_id FK,UK
        timestamptz submitted_at
    }
    survey_answers {
        bigint id PK
        bigint response_id FK
        bigint question_id FK
        numeric numeric_answer
        text text_answer
    }
    survey_assignments {
        bigint id PK
        bigint template_id FK
        bigint assigned_by_id FK
        bigint respondent_id FK
        bigint program_id FK
        bigint pair_id FK
        varchar phase
        varchar status
        timestamptz starts_at
        timestamptz due_at
        timestamptz created_at
        timestamptz completed_at
    }
    survey_access_grants {
        bigint id PK
        bigint grantee_id FK
        bigint respondent_id FK
        bigint program_id FK
        bigint pair_id FK
        bigint granted_by_id FK
        boolean can_view_answers
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }
    mentoring_messages {
        bigint id PK
        bigint pair_id FK
        bigint sender_id FK
        varchar text
        timestamptz created_at
        timestamptz read_at
    }
    notifications {
        bigint id PK
        bigint recipient_id FK
        varchar kind
        bigint source_id
        varchar title
        varchar path
        timestamptz created_at
        timestamptz read_at
    }
    audit_events {
        bigint id PK
        bigint actor_id FK
        varchar action
        varchar entity_type
        bigint entity_id
        timestamptz occurred_at
        jsonb metadata
    }
    employees |o..o{ survey_templates : created_by
    survey_templates ||..o{ survey_questions : template
    survey_templates ||..o{ survey_responses : template
    employees ||..o{ survey_responses : respondent
    mentoring_programs |o..o{ survey_responses : program
    mentoring_pairs |o..o{ survey_responses : pair
    survey_assignments |o..o| survey_responses : assignment
    survey_responses ||..o{ survey_answers : response
    survey_questions ||..o{ survey_answers : question
    survey_templates ||..o{ survey_assignments : template
    employees ||..o{ survey_assignments : assigned_by
    employees ||..o{ survey_assignments : respondent
    mentoring_programs |o..o{ survey_assignments : program
    mentoring_pairs |o..o{ survey_assignments : pair
    employees ||..o{ survey_access_grants : grantee
    employees ||..o{ survey_access_grants : respondent
    mentoring_programs |o..o{ survey_access_grants : program
    mentoring_pairs |o..o{ survey_access_grants : pair
    employees ||..o{ survey_access_grants : granted_by
    mentoring_pairs ||..o{ mentoring_messages : pair
    employees ||..o{ mentoring_messages : sender
    employees ||..o{ notifications : recipient
    users ||..o{ audit_events : actor
```

## Ограничения из миграций

- Email уникален также без учёта регистра, а иерархии сотрудников и подразделений проверяются при записи.
- В одной программе у подопечного допускается одна активная пара. Наставник и подопечный должны различаться.
- Задание связывается максимум с одной целью или мероприятием. Попытка уникальна внутри задания по номеру, а проверка ссылается на одну попытку.
- Ответ привязан к назначению, шаблону и респонденту. Значение `starts_at = NULL` сохраняет открытое начало периода старого назначения.
- Уведомление уникально по получателю, событию и источнику. Унифицированный аудит хранит идентификатор сущности без общего внешнего ключа, чтобы история оставалась доступна после допустимого удаления черновика.
