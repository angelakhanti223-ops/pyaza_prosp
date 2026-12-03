"""Shared office checklist: progress is stored separately for each calendar day."""
from datetime import date
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import DailyOfficeProgress

ROUTINE = [
    ('hot_tours', 'Пост про горящие туры', 1),
    ('new_destination', 'Пост про новое направление', 1),
    ('hotel_of_day', 'Пост «Отель дня»', 1),
    ('old_clients', 'Написать трем старым клиентам', 3),
]

class ProgressInput(serializers.Serializer):
    date = serializers.DateField()
    code = serializers.ChoiceField(choices=[x[0] for x in ROUTINE])
    progress = serializers.IntegerField(min_value=0, max_value=3)

    def validate(self, attrs):
        target = next(x[2] for x in ROUTINE if x[0] == attrs['code'])
        if attrs['progress'] > target:
            raise serializers.ValidationError({'progress': f'Максимум: {target}'})
        return attrs

class DailyRoutineView(APIView):
    permission_classes = [IsAuthenticated]

    def payload(self, day):
        stored = {r.code: r for r in DailyOfficeProgress.objects.filter(date=day).select_related('updated_by')}
        return {'date': day.isoformat(), 'scope': 'office', 'tasks': [
            {'code': code, 'title': title, 'target': target,
             'progress': stored[code].progress if code in stored else 0,
             'updated_by': (stored[code].updated_by.get_full_name() or stored[code].updated_by.username)
                if code in stored and stored[code].updated_by else None}
            for code, title, target in ROUTINE
        ]}

    def get(self, request):
        try:
            day = date.fromisoformat(request.query_params['date']) if 'date' in request.query_params else timezone.localdate()
        except (ValueError, TypeError):
            return Response({'date': ['Укажите дату в формате ГГГГ-ММ-ДД.']}, status=400)
        return Response(self.payload(day))

    def patch(self, request):
        serializer = ProgressInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        DailyOfficeProgress.objects.update_or_create(
            date=values['date'], code=values['code'],
            defaults={'progress': values['progress'], 'updated_by': request.user},
        )
        return Response(self.payload(values['date']))
