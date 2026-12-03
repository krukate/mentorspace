from collections import defaultdict

from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Employee
from apps.accounts.permissions import has_role
from apps.idp.models import DevelopmentActivity, DevelopmentPlan
from apps.mentoring.models import MentoringPair, MentoringSession, MentoringTask


class Dashboard(APIView):
    def get(self, request):
        me = getattr(request.user, 'employee', None)
        if me is None:
            return Response({'personal': None})

        pairs = MentoringPair.objects.filter(status='active')
        my_pairs = pairs.filter(mentor=me)
        mentees = Employee.objects.filter(pk__in=my_pairs.values('mentee_id')).order_by('full_name')
        reports = me.reports.filter(user__is_active=True) if has_role(request.user, 'manager') else Employee.objects.none()
        team = reports.filter(pk__in=pairs.values('mentee_id')).order_by('full_name')
        people = {me.pk, *(person.pk for person in mentees), *(person.pk for person in team)}
        plans = DevelopmentPlan.objects.filter(employee_id__in=people, status='active', archived_at__isnull=True)
        # For a mentor, include only plans from their own pairs unless the employee also reports to them.
        plans = plans.filter(Q(employee=me) | Q(employee__in=reports) | Q(pair__in=my_pairs))
        by_person = defaultdict(list)
        for plan in plans.annotate(percent=Avg('goals__activities__progress')).order_by('period_end', 'pk'):
            by_person[plan.employee_id].append({'id':plan.pk, 'progress':round(plan.percent or 0)})

        tasks = MentoringTask.objects.filter(pair__status='active', pair__mentee_id__in=people).exclude(
            status__in=['completed', 'cancelled'])
        tasks = tasks.filter(Q(pair__mentee=me) | Q(pair__mentee__in=reports) | Q(pair__in=my_pairs))
        counts = dict(tasks.values_list('pair__mentee_id').annotate(n=Count('pk')).order_by())
        activities = DevelopmentActivity.objects.filter(goal__plan__in=plans, goal__plan__pair__isnull=True).exclude(status='completed')
        for employee_id, n in activities.values_list('goal__plan__employee_id').annotate(n=Count('pk')).order_by():
            counts[employee_id] = counts.get(employee_id, 0) + n

        def row(person):
            return {'id':person.pk, 'name':person.full_name, 'plans':by_person[person.pk], 'tasks':counts.get(person.pk, 0)}

        sessions = MentoringSession.objects.filter(pair__status='active', planned_at__gte=timezone.now(), status='scheduled').filter(
            Q(pair__mentee=me) | Q(pair__mentor=me)).order_by('planned_at','pk')[:5]
        activities_due = DevelopmentActivity.objects.filter(goal__plan__in=plans, goal__plan__employee=me,
            due_at__gte=timezone.localdate()).exclude(status='completed').order_by('due_at','pk')[:5]
        mentors = reports.filter(Q(user__groups__name='mentor') | Q(pk__in=pairs.values('mentor_id'))).distinct()
        load = mentors.annotate(n=Count('mentor_pairs__mentee', filter=Q(mentor_pairs__status='active'), distinct=True))
        return Response({
            'personal':row(me), 'manager':me.manager.full_name if me.manager_id else None,
            'mentors':list(pairs.filter(mentee=me).values_list('mentor__full_name', flat=True).distinct()),
            'mentees':[row(person) for person in mentees], 'team':[row(person) for person in team],
            'load':[{'id':p.pk, 'name':p.full_name, 'count':p.n, 'capacity':getattr(getattr(p,'mentor_profile',None),'capacity',None)}
                    for p in load.select_related('mentor_profile').order_by('full_name')],
            'sessions':[{'id':s.pk, 'title':s.topic or 'Встреча', 'date':s.planned_at} for s in sessions],
            'activities':[{'id':a.pk, 'title':a.title, 'date':a.due_at} for a in activities_due],
        })
