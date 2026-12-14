"""Transcribe una rutina personal como borrador, sin publicarla ni asignar medios."""
import re

from django.core.management.base import CommandError
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone

from plans.models import Exercise, TrainingPlan, WorkoutDay


def crear_rutina_personal(cliente, texto, referencias=None):
    if not cliente.trainer_asignado_id:
        raise CommandError('El cliente necesita un responsable asignado.')
    if cliente.plans.filter(name='Rutina personal - borrador privado').exists():
        raise CommandError('El borrador ya existe; no se sobrescribió.')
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
    nombres = [fila[1] for filas in (secciones[0], secciones[1], secciones[2], secciones[0]) for fila in filas]
    if referencias is not None:
        if not isinstance(referencias, list) or len(referencias) != len(nombres):
            raise CommandError('Las referencias no coinciden con la cantidad de ejercicios.')
        validar_url = URLValidator(schemes=['https'])
        for nombre, referencia in zip(nombres, referencias):
            if not isinstance(referencia, dict) or referencia.get('name') != nombre:
                raise CommandError('Las referencias no corresponden a la secuencia de la rutina.')
            for campo in ('imagen_referencia_url', 'video_url'):
                url = referencia.get(campo) or ''
                if not isinstance(url, str):
                    raise CommandError('Una referencia visual no es válida.')
                if url:
                    try:
                        validar_url(url)
                    except ValidationError as exc:
                        raise CommandError('Una referencia visual no es una URL HTTPS válida.') from exc
    with transaction.atomic():
        plan = TrainingPlan.objects.create(
            member=cliente, trainer=cliente.trainer_asignado,
            name='Rutina personal - borrador privado', start_date=timezone.localdate(),
            days_per_week=4, status='draft', is_active=False, modo_ejecucion='weekly',
            notes='Transcripción privada pendiente de revisión de demostraciones. Jueves: descanso.',
        )
        indice_referencia = 0
        for orden_dia, (nombre, dia, filas, descanso) in enumerate((
            ('Lunes', 'mon', secciones[0], 120), ('Martes', 'tue', secciones[1], 180),
            ('Miércoles', 'wed', secciones[2], 120), ('Viernes', 'fri', secciones[0], 120),
        )):
            jornada = WorkoutDay.objects.create(plan=plan, name=nombre, day_label='ABCD'[orden_dia], day_of_week=dia, order=orden_dia)
            for indice, fila in enumerate(filas):
                _, nombre_ejercicio, series, repeticiones, carga = fila
                referencia = referencias[indice_referencia] if referencias is not None else {}
                indice_referencia += 1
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
                    imagen_referencia_url=referencia.get('imagen_referencia_url') or '',
                    video_url=referencia.get('video_url') or '',
                    rest_seconds=descanso, technique_notes='Carga indicada: ' + carga, order=indice,
                )
                ejercicio.full_clean()
                ejercicio.save()
        return plan
