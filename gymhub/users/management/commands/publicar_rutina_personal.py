"""Publica el borrador personal usando la acción normal de planes."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from rest_framework.test import APIRequestFactory, force_authenticate

from plans.models import TrainingPlan
from plans.views import TrainingPlanViewSet, assert_ejercicios_con_referencia


class Command(BaseCommand):
    help = 'Previsualiza o publica la rutina personal verificada sin registrar pagos.'

    def add_arguments(self, parser):
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql' or settings.DEBUG:
            raise CommandError('Esta operación requiere PostgreSQL y DEBUG desactivado.')
        with transaction.atomic():
            dueno = get_user_model().objects.select_for_update().filter(
                email__iexact='pulso0831@gmail.com', is_staff=True, is_active=True,
            ).first()
            planes = TrainingPlan.objects.select_for_update().filter(
                member__user__email__iexact='derianisaac.ar@gmail.com',
                name='Rutina personal - borrador privado', status='draft', is_active=False,
            )
            if not dueno or planes.count() != 1:
                raise CommandError('Dueño o borrador personal ausente o ambiguo.')
            plan = planes.get()
            if not plan.member.is_active or not plan.member.user.is_active:
                raise CommandError('El perfil del cliente no está activo.')
            if TrainingPlan.objects.filter(member=plan.member, status='active').exclude(pk=plan.pk).exists():
                raise CommandError('Ya existe otra rutina activa; requiere revisión antes de reemplazarla.')
            dias = list(plan.workout_days.prefetch_related('exercises').all())
            if len(dias) != 4 or sum(len(dia.exercises.all()) for dia in dias) != 38:
                raise CommandError('La estructura de cuatro días y 38 ejercicios cambió.')
            assert_ejercicios_con_referencia(dias)
            if not options['aplicar']:
                self.stdout.write('Vista previa: cuatro días y 38 ejercicios con referencia; no se modificó el plan.')
                return
            solicitud = APIRequestFactory().post(
                f'/api/plans/{plan.pk}/publish/', {}, format='json',
                HTTP_HOST='www.pulsocr.me',
            )
            force_authenticate(solicitud, user=dueno)
            respuesta = TrainingPlanViewSet.as_view({'post': 'publish'})(solicitud, pk=plan.pk)
            if respuesta.status_code != 200:
                raise CommandError(f'La API rechazó la publicación (HTTP {respuesta.status_code}); no se guardó.')
        self.stdout.write('Rutina personal publicada mediante la API; no se registró ningún pago.')
