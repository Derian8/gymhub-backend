"""Inspecciona colisiones antes de preparar una muestra, sin escribir datos."""
import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.db.models import Q

from attendance.models import Attendance
from billing.models import PaymentRecord
from plans.models import TrainingPlan
from progress.models import WorkoutSession
from users.models import MemberProfile
from users.simulacro import DOMINIO_SIMULACRO, GRUPO_SIMULACRO


class Command(BaseCommand):
    help = 'Revisa cuentas y relaciones de la muestra; nunca crea, modifica ni elimina datos.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--correo-cliente', required=True)

    def handle(self, *args, **options):
        try:
            with transaction.atomic():
                if connection.vendor == 'postgresql':
                    with connection.cursor() as cursor:
                        cursor.execute('SET TRANSACTION READ ONLY')
                self._previsualizar(options)
        finally:
            if connection.vendor == 'postgresql':
                connection.close()

    def _previsualizar(self, options):
        usuarios = get_user_model()
        correo_dueno = options['correo_dueno'].strip()
        correo_cliente = options['correo_cliente'].strip()
        nombres = [f'piloto_ficticio_entrenador_{i:02}' for i in range(1, 4)] + [
            f'piloto_ficticio_cliente_{i:02}' for i in range(1, 11)
        ]
        correos = [f'{nombre}@example.invalid' for nombre in nombres]
        colisiones = Q(username__in=nombres)
        for correo in correos:
            colisiones |= Q(email__iexact=correo)
        sinteticos = MemberProfile.objects.filter(
            user__groups__name=GRUPO_SIMULACRO,
            user__email__endswith=f'@{DOMINIO_SIMULACRO}',
            user__username__startswith='simulacro_cliente_',
            user__role='member', user__is_staff=False, user__is_superuser=False,
        ).values_list('pk', flat=True).distinct()
        sesiones = WorkoutSession.objects.filter(workout_day__isnull=False)
        resumen = {
            'solo_lectura': True,
            'dueno_administrador_activo': usuarios.objects.filter(
                email__iexact=correo_dueno, is_active=True, is_staff=True,
            ).exists(),
            'cuentas_cliente_existentes': usuarios.objects.filter(email__iexact=correo_cliente).count(),
            'identificadores_muestra_ocupados': usuarios.objects.filter(colisiones).count(),
            'perfiles_simulacro': MemberProfile.objects.filter(pk__in=sinteticos).count(),
            'planes_simulacro': TrainingPlan.objects.filter(member_id__in=sinteticos).count(),
            'asistencias_simulacro': Attendance.objects.filter(member_id__in=sinteticos).count(),
            'pagos_simulacro': PaymentRecord.objects.filter(schedule__member_id__in=sinteticos).count(),
            'sesiones_ajenas_en_planes_simulacro': sesiones.filter(
                workout_day__plan__member_id__in=sinteticos,
            ).exclude(member_id__in=sinteticos).count(),
            'sesiones_simulacro_en_planes_ajenos': sesiones.filter(
                member_id__in=sinteticos,
            ).exclude(workout_day__plan__member_id__in=sinteticos).count(),
        }
        self.stdout.write(json.dumps(resumen, ensure_ascii=False, sort_keys=True))
