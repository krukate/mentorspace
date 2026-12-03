from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.db.models.functions import Coalesce

from apps.idp.models import DevelopmentActivity, DevelopmentPlan
from apps.mentoring.models import MentoringPair, MentoringProgram, MentoringSession, MentoringTask
from apps.surveys.models import SurveyAssignment


def overlapping(queryset, start_field, end_field, filters):
    if end := filters.get("end"):
        queryset = queryset.filter(**{f"{start_field}__lte": end})
    if start := filters.get("start"):
        queryset = queryset.filter(Q(**{f"{end_field}__gte": start}) | Q(**{f"{end_field}__isnull": True}))
    return queryset


def between(queryset, field, filters):
    if start := filters.get("start"):
        queryset = queryset.filter(**{f"{field}__gte": start})
    if end := filters.get("end"):
        queryset = queryset.filter(**{f"{field}__lte": end})
    return queryset


def report_programs(filters, staff, employee_id):
    programs = MentoringProgram.objects.select_related("responsible").order_by("pk")
    if not staff:
        programs = programs.filter(pk__in=MentoringPair.objects.filter(mentor_id=employee_id).values("program_id"))
    if program := filters.get("program"):
        programs = programs.filter(pk=program)
    if status := filters.get("status"):
        programs = programs.filter(status=status)
    if department := filters.get("department"):
        programs = programs.filter(
            Q(participants__employee__department_id=department) | Q(pairs__mentee__department_id=department)
        ).distinct()
    return overlapping(programs, "start_date", "end_date", filters)


def counts(queryset, statuses, **additional):
    return queryset.aggregate(
        total=Count("pk"),
        **{status: Count("pk", filter=Q(status=status)) for status in statuses},
        **additional,
    )


def report_row(program, filters, staff, employee_id, as_of):
    pairs = MentoringPair.objects.filter(program=program)
    assignments = SurveyAssignment.objects.filter(Q(program=program) | Q(pair__program=program))
    participants = program.participants.all()
    if not staff:
        pairs = pairs.filter(mentor_id=employee_id)
        assignments = assignments.filter(Q(pair__in=pairs) | Q(assigned_by_id=employee_id))
    if department := filters.get("department"):
        pairs = pairs.filter(mentee__department_id=department)
        assignments = assignments.filter(respondent__department_id=department)
        participants = participants.filter(employee__department_id=department)
    pairs = overlapping(pairs, "started_at__date", "ended_at__date", filters)

    pair_counts = counts(pairs, ("active", "completed", "cancelled"), mentors=Count("mentor_id", distinct=True))
    active_load = list(
        pairs.filter(status="active").values("mentor_id").order_by("mentor_id").annotate(active=Count("pk"))
    )
    # Report the distribution of active workload without extending directory access.
    distribution = {}
    for row in active_load:
        active = row["active"]
        distribution[active] = distribution.get(active, 0) + 1
    duration = pairs.aggregate(mean=Avg(ExpressionWrapper(
        Coalesce(F("ended_at"), as_of) - F("started_at"), output_field=DurationField(),
    )))["mean"]

    sessions = between(MentoringSession.objects.filter(pair__in=pairs), "planned_at__date", filters)
    session_counts = counts(sessions, ("scheduled", "held", "cancelled"))
    session_denominator = session_counts["held"] + session_counts["scheduled"]
    tasks = MentoringTask.objects.filter(pair__in=pairs)
    task_counts = counts(
        tasks, ("assigned", "in_progress", "review", "revision", "completed", "cancelled"),
        overdue=Count("pk", filter=Q(due_at__lt=as_of, status__in=("assigned", "in_progress", "revision"))),
    )
    assignments = between(assignments, "created_at__date", filters)
    survey_counts = counts(
        assignments, ("pending", "completed", "cancelled"),
        baseline=Count("pk", filter=Q(phase="baseline")),
        followup=Count("pk", filter=Q(phase="followup")),
        overdue=Count("pk", filter=Q(status="pending", due_at__lt=as_of)),
    )

    plans = DevelopmentPlan.objects.all()
    activities = DevelopmentActivity.objects.all()
    if staff:
        plans = plans.filter(
            Q(employee_id__in=participants.values("employee_id")) |
            Q(employee_id__in=pairs.values("mentee_id")) |
            Q(employee_id__in=pairs.values("mentor_id"))
        )
        if department:
            plans = plans.filter(employee__department_id=department)
        participant_count = participants.values("employee_id").distinct().count()
    else:
        plans = plans.filter(Q(pk__in=tasks.values("goal__plan_id")) | Q(pk__in=tasks.values("activity__goal__plan_id")))
        activities = activities.filter(pk__in=tasks.values("activity_id"))
        participant_count = pairs.values("mentee_id").distinct().count() + int(pair_counts["total"] > 0 and not department)
    plans = overlapping(plans, "period_start", "period_end", filters)
    activities = activities.filter(goal__plan__in=plans)
    return {
        "id": program.pk,
        "title": program.title,
        "status": program.status,
        "start_date": program.start_date,
        "end_date": program.end_date,
        "responsible": program.responsible.full_name if staff and program.responsible else None,
        "participants": participant_count,
        "pairs": pair_counts,
        "active_load": dict(sorted(distribution.items())),
        "mean_pair_days": round(duration.total_seconds() / 86400, 1) if duration is not None else None,
        "sessions": session_counts,
        "held_percent": round(100 * session_counts["held"] / session_denominator, 1) if session_denominator else None,
        "tasks": task_counts,
        "surveys": survey_counts,
        "plans": counts(plans, ("draft", "pending_approval", "revision", "active", "completed")),
        "activities": counts(activities, ("planned", "in_progress", "completed", "cancelled")),
    }
