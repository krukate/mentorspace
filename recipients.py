from apps.accounts.models import Employee
from apps.mentoring.models import MentoringPair


def survey_mentees(mentor, program=None):
    pairs = MentoringPair.objects.filter(mentor=mentor, status="active")
    if program is not None:
        pairs = pairs.filter(program=program)
    return Employee.objects.filter(user__is_active=True, pk__in=pairs.values("mentee_id"))


def hr_recipients():
    return Employee.objects.filter(user__is_active=True, user__groups__name="hr")
