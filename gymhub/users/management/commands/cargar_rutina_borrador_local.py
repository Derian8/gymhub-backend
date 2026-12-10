"""Carga una transcripción privada como borrador en el piloto aislado."""
import re
import sys
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from plans.models import Exercise, TrainingPlan, WorkoutDay


class Command(BaseCommand):
    help = 'Carga un borrador privado desde la entrada estándar, solo en el piloto aislado.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-cliente', required=True)

    def handle(self, *args, **options):
        ruta = Path(settings.BASE_DIR) / '.piloto_privado' / 'piloto.sqlite3'
        if (settings.SETTINGS_MODULE != 'gymhub.settings_piloto_local'
                or connection.vendor != 'sqlite'
                or Path(connection.settings_dict['NAME']).resolve() != ruta.resolve()
                or settings.RESEND_HABILITADO):
            raise CommandError('Este comando solo funciona en el piloto local aislado.')
        try:
            cliente = get_user_model().objects.get(email__iexact=options['correo_cliente'], role='member').memberprofile
        except (get_user_model().DoesNotExist, AttributeError) as exc:
            raise CommandError('No existe una cuenta de cliente válida.') from exc
        if not cliente.trainer_asignado_id:
            raise CommandError('El cliente necesita un responsable asignado.')
        if cliente.plans.filter(name='Rutina personal - borrador privado').exists():
            raise CommandError('El borrador ya existe; no se sobrescribió.')
        texto = sys.stdin.read()
        secciones = []
        for titulo in ('Lunes y viernes', 'Martes', 'Miércoles'):
            bloque = texto.split('## ' + titulo + '\n', 1)
            if len(bloque) != 2:
                raise CommandError('Falta una sección de la rutina.')
            lineas = bloque[1].split('\n## ', 1)[0].splitlines()
            filas = [linea for linea in lineas if re.match(r'^\|\s*\d+\s*\|', linea)]
            secciones.append([[campo.strip() for campo in linea.strip('|').split('|')] for linea in filas])
        if [len(filas) for filas in secciones] != [9, 8, 12]:
            raise CommandError('La transcripción no contiene todos los ejercicios esperados.')
        with transaction.atomic():
            plan = TrainingPlan.objects.create(
                member=cliente, trainer=cliente.trainer_asignado,
                name='Rutina personal - borrador privado', start_date=timezone.localdate(),
                days_per_week=4, status='draft', is_active=False, modo_ejecucion='weekly',
                notes='Transcripción privada pendiente de revisión de demostraciones. Jueves: descanso.',
            )
            for orden_dia, (nombre, dia, filas, descanso) in enumerate((
                ('Lunes', 'mon', secciones[0], 120), ('Martes', 'tue', secciones[1], 180),
                ('Miércoles', 'wed', secciones[2], 120), ('Viernes', 'fri', secciones[0], 120),
            )):
                jornada = WorkoutDay.objects.create(plan=plan, name=nombre, day_label='ABCD'[orden_dia], day_of_week=dia, order=orden_dia)
                for indice, fila in enumerate(filas):
                    _, nombre_ejercicio, series, repeticiones, carga = fila
                    tiempo = 'segundos' in repeticiones
                    peso = re.search(r'(\d+(?:[.,]\d+)?)\s*(lb|kg)', carga, re.I)
                    valor_peso = float(peso.group(1).replace(',', '.')) if peso else None
                    if peso and peso.group(2).lower() == 'lb':
                        valor_peso *= 0.45359237
                    ejercicio = Exercise(
                        workout_day=jornada, name=nombre_ejercicio, muscle_group='full_body',
                        exercise_type='timed' if tiempo else 'strength', sets=int(series),
                        reps_range='' if tiempo else repeticiones.replace('–', '-'),
                        duracion_trabajo_segundos=int(re.search(r'\d+', repeticiones).group()) if tiempo else None,
                        weight_suggestion_kg=valor_peso,
                        weight_suggestion_unit=peso.group(2).lower() if peso else 'kg',
                        rest_seconds=descanso, technique_notes='Carga indicada: ' + carga, order=indice,
                    )
                    ejercicio.full_clean()
                    ejercicio.save()
        self.stdout.write(self.style.SUCCESS('Borrador privado creado; referencias visuales pendientes de revisión.'))
