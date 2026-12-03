import csv

from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import has_role
from apps.organization.models import Department

from .reports import report_programs, report_row


class ReportFilters(serializers.Serializer):
    program = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    department = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    status = serializers.ChoiceField(("draft", "active", "completed", "cancelled"), required=False)

    def validate(self, attrs):
        if attrs.get("start") and attrs.get("end") and attrs["start"] > attrs["end"]:
            raise serializers.ValidationError({"end": "Окончание периода должно быть не раньше начала."})
        return attrs


CSV_FIELDS = (
    ("Программа", "title"), ("Статус", "status"), ("Начало", "start_date"), ("Окончание", "end_date"),
    ("Ответственный", "responsible"), ("Участники", "participants"), ("Средняя длительность пары, дни", "mean_pair_days"),
    ("Пары", "pairs.total"), ("Активные пары", "pairs.active"), ("Завершённые пары", "pairs.completed"),
    ("Отменённые пары", "pairs.cancelled"), ("Наставники", "pairs.mentors"), ("Распределение нагрузки", "active_load"),
    ("Встречи", "sessions.total"), ("Запланированные встречи", "sessions.scheduled"),
    ("Проведённые встречи", "sessions.held"), ("Отменённые встречи", "sessions.cancelled"),
    ("Доля проведённых встреч, %", "held_percent"),
    ("Задания", "tasks.total"), ("Назначенные задания", "tasks.assigned"), ("Задания в работе", "tasks.in_progress"),
    ("Задания на проверке", "tasks.review"), ("Задания на доработке", "tasks.revision"), ("Принятые задания", "tasks.completed"),
    ("Отменённые задания", "tasks.cancelled"), ("Просроченные задания", "tasks.overdue"),
    ("Назначения анкет", "surveys.total"), ("Ожидающие анкеты", "surveys.pending"), ("Заполненные анкеты", "surveys.completed"),
    ("Отменённые анкеты", "surveys.cancelled"), ("Просроченные анкеты", "surveys.overdue"),
    ("Первичные назначения", "surveys.baseline"), ("Повторные назначения", "surveys.followup"),
    ("ИПР", "plans.total"), ("Черновики ИПР", "plans.draft"), ("На согласовании", "plans.pending_approval"),
    ("ИПР на пересмотре", "plans.revision"), ("Активные ИПР", "plans.active"), ("Завершённые ИПР", "plans.completed"),
    ("Мероприятия ИПР", "activities.total"), ("Запланированные мероприятия", "activities.planned"),
    ("Мероприятия в работе", "activities.in_progress"), ("Завершённые мероприятия", "activities.completed"),
    ("Отменённые мероприятия", "activities.cancelled"),
)


def csv_value(value):
    if isinstance(value, dict):
        return ", ".join(f"{load}: {mentors}" for load, mentors in value.items())
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))):
        return "'" + value
    return value


class CsvBuffer:
    def write(self, value):
        return value


def render_csv(rows):
    writer = csv.writer(CsvBuffer())
    yield "\ufeff"
    yield writer.writerow([label for label, _ in CSV_FIELDS])
    for row in rows:
        cells = []
        for _, field in CSV_FIELDS:
            section, _, key = field.partition(".")
            value = row[section][key] if key else row[section]
            cells.append(csv_value(value))
        yield writer.writerow(cells)


def report_scope(request):
    staff = has_role(request.user, "hr", "admin")
    employee_id = getattr(getattr(request.user, "employee", None), "pk", None)
    if not staff and not (employee_id and has_role(request.user, "mentor")):
        raise PermissionDenied()
    return staff, employee_id


class ReportOptions(APIView):
    def get(self, request):
        staff, employee_id = report_scope(request)
        programs = report_programs({}, staff, employee_id).order_by("title", "pk").values("id", "title")
        departments = Department.objects.order_by("name", "pk").values("id", "name") if staff else ()
        return Response({"programs": list(programs), "departments": list(departments)})


class MentoringReport(APIView):
    export_csv = False

    def get(self, request):
        staff, employee_id = report_scope(request)
        serializer = ReportFilters(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        filters = serializer.validated_data
        if not staff and filters.get("department"):
            raise PermissionDenied("Фильтр подразделений доступен HR и администратору.")
        programs = report_programs(filters, staff, employee_id)
        as_of = timezone.now()
        if self.export_csv:
            rows = (report_row(program, filters, staff, employee_id, as_of) for program in programs.iterator())
            return StreamingHttpResponse(
                render_csv(rows), content_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="mentoring-report.csv"'},
            )
        pagination = PageNumberPagination()
        page = pagination.paginate_queryset(programs, request, view=self)
        rows = [report_row(program, filters, staff, employee_id, as_of) for program in page]
        return pagination.get_paginated_response(rows)
