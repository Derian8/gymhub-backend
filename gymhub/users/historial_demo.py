"""Historial ficticio reproducible, sin depender de IDs de producción."""
import math
import random
from datetime import datetime, time, timedelta

from django.utils import timezone

from attendance.models import Attendance
from plans.biblioteca_gimnasio import EJERCICIOS, RUTINAS
from plans.models import (
    CatalogoEjercicio, Exercise, PlantillaEntrenamiento, TrainingPlan, WorkoutDay,
)
from plans.serializers import CatalogoEjercicioSerializer
from progress.models import ExerciseLog, ProgressLog, WorkoutSession

MARCA_RECURRENTE = '[DEMO RECURRENTE]'


def instante_demo(fecha, hora=17, minuto=30):
    return timezone.make_aware(
        datetime.combine(fecha, time(hora, minuto)), timezone.get_current_timezone(),
    )


def completar_cliente_recurrente(perfil, administrador):
    """Invocado dentro de la transacción del simulacro tras crear el plan actual."""
    hoy = timezone.localdate()
    aleatorio = random.Random(65)
    perfil.join_date = hoy - timedelta(days=180)
    perfil.save(update_fields=['join_date'])
    ProgressLog.objects.bulk_create([
        ProgressLog(
            member=perfil,
            recorded_at=instante_demo(hoy - timedelta(days=169 - indice * 7), 8, 0),
            height_cm=168.0,
            weight_kg=round(71 - indice * (5.8 / 24) + math.sin(indice * 1.4) * .12, 1)
            if indice < 24 else 65.2,
            body_fat_pct=round(27 - indice * .15 + math.sin(indice) * .12, 1),
            muscle_mass_kg=round(31.5 + indice * .055, 1),
            waist_cm=round(98 - indice * .29 + math.sin(indice) * .2, 1),
            source='manual',
            notes=f'{MARCA_RECURRENTE} Medición semanal ficticia {indice + 1:02d}',
        ) for indice in range(25)
    ])
    catalogo = {
        ejercicio.identificador_origen: ejercicio
        for ejercicio in CatalogoEjercicio.objects.filter(
            identificador_origen__in=[dato[0] for dato in EJERCICIOS.values()],
        )
    }
    copias_catalogo = {
        identificador: dict(CatalogoEjercicioSerializer(ficha).data)
        for identificador, ficha in catalogo.items()
    }
    plantillas = {
        plantilla.nombre: plantilla
        for plantilla in PlantillaEntrenamiento.objects.filter(
            nombre__in=[rutina['nombre'] for rutina in RUTINAS[:3]],
        ).order_by('-pk')
    }
    for fase, rutina in enumerate(RUTINAS[:3]):
        inicio = hoy - timedelta(days=168 - fase * 56)
        fin = inicio + timedelta(days=55)
        plan = TrainingPlan.objects.create(
            member=perfil, trainer=administrador,
            name=f"{MARCA_RECURRENTE} Etapa {fase + 1} · {rutina['nombre']}",
            goal=rutina['objetivo'], start_date=inicio, end_date=fin,
            weeks_duration=8, days_per_week=3,
            level='beginner' if fase == 0 else 'intermediate',
            status='finished', is_active=False, finished_at=instante_demo(fin, 19),
            publicado_en=instante_demo(inicio, 8), publicado_por=administrador,
            modo_ejecucion='cycle', plantilla_origen=plantillas.get(rutina['nombre']),
            notes=f'{MARCA_RECURRENTE} Programa finalizado y actividad ficticia de demostración.',
        )
        bloques = list(rutina['bloques'])
        dias_nuevos = [WorkoutDay(
            plan=plan, name=nombre, day_label=chr(65 + orden), order=orden,
        ) for orden, (nombre, _) in enumerate(bloques)]
        WorkoutDay.objects.bulk_create(dias_nuevos)
        dias = []
        ejercicios_nuevos = []
        for dia, (_, filas) in zip(dias_nuevos, bloques):
            ejercicios = []
            for posicion, (clave, series, repeticiones, descanso, segundos) in enumerate(filas):
                identificador, nombre_ejercicio, grupo = EJERCICIOS[clave]
                ficha = catalogo.get(identificador)
                ejercicio = Exercise(
                    workout_day=dia, catalogo_ejercicio=ficha,
                    detalle_catalogo_asignado=copias_catalogo.get(identificador, {}),
                    name=nombre_ejercicio, muscle_group=grupo,
                    exercise_type='timed' if segundos else 'strength',
                    sets=series, reps_range=repeticiones,
                    duracion_trabajo_segundos=segundos, rest_seconds=descanso,
                    descanso_entre_ejercicios_segundos=60, order=posicion,
                    technique_notes=ficha.instrucciones_es if ficha else
                    'Ejemplo histórico ficticio. Técnica supervisada por el instructor.',
                    video_url=ficha.video_url if ficha else '',
                    imagen_referencia_url=(ficha.animacion_url or ficha.imagen_url) if ficha else '',
                )
                ejercicios_nuevos.append(ejercicio)
                ejercicios.append((identificador, ejercicio))
            dias.append((dia, ejercicios))
        Exercise.objects.bulk_create(ejercicios_nuevos)
        fechas = [
            inicio + timedelta(days=(numero // 3) * 7 + [2, 4, 6][numero % 3])
            for numero in range(24)
        ]
        asistencias = {
            asistencia.attendance_date: asistencia
            for asistencia in Attendance.objects.filter(member=perfil, attendance_date__in=fechas)
        }
        nuevas = []
        for numero, fecha in enumerate(fechas):
            if fecha in asistencias:
                continue
            entrada = instante_demo(fecha, 17, 15 + numero % 3 * 5)
            nuevas.append(Attendance(
                member=perfil, attendance_date=fecha, check_in_time=entrada,
                check_out_time=entrada + timedelta(minutes=45 + numero % 4 * 5),
                checked_in_by=administrador,
                notes=f'{MARCA_RECURRENTE} Asistencia ficticia de la etapa {fase + 1}',
            ))
        Attendance.objects.bulk_create(nuevas)
        asistencias.update({asistencia.attendance_date: asistencia for asistencia in nuevas})
        sesiones = []
        registros = []
        for numero in range(24):
            semana = numero // 3
            fecha = fechas[numero]
            asistencia = asistencias[fecha]
            dia, ejercicios = dias[numero % len(dias)]
            sesion = WorkoutSession(
                member=perfil, workout_day=dia, attendance=asistencia,
                completed_at=asistencia.check_out_time, is_completed=True,
                overall_feeling=[4, 4, 3, 5][numero % 4], motivo_cierre='manual',
                trainer_notes=f'{MARCA_RECURRENTE} Etapa {fase + 1}, sesión {numero + 1:02d}',
                detalle_iniciado={'plan_nombre': plan.name, 'dia_nombre': dia.name},
            )
            sesiones.append(sesion)
            for posicion, (identificador, ejercicio) in enumerate(ejercicios):
                omitido = numero % 13 == 9 and posicion == len(ejercicios) - 1
                rango = [int(valor) for valor in ejercicio.reps_range.split('-')] if ejercicio.reps_range else []
                sin_carga = identificador in {'dead-bug', 'plank', 'side-plank', 'crunches'}
                base = {
                    'leg-press': 60, 'lat-pulldown': 25, 'chest-press-machine': 20,
                    'hip-thrust': 30, 'romanian-deadlift': 25,
                }.get(identificador, 10)
                registros.append(ExerciseLog(
                    session=sesion, exercise=ejercicio,
                    sets_completed=0 if omitido else ejercicio.sets,
                    reps_completed=aleatorio.randint(rango[0], rango[-1]) if rango and not omitido else 0,
                    weight_used_kg=None if omitido or sin_carga else base + fase * 2.5 + semana * 1.25,
                    minutes_completed=math.ceil(
                        ejercicio.duracion_trabajo_segundos * ejercicio.sets / 60,
                    ) if ejercicio.exercise_type == 'timed' and not omitido else None,
                    rpe=None if omitido else 6 + numero % 3,
                    estado='omitido' if omitido else 'realizado',
                    notes=f'{MARCA_RECURRENTE} Carga, repeticiones y esfuerzo ficticios.',
                ))
        WorkoutSession.objects.bulk_create(sesiones)
        for sesion in sesiones:
            sesion.started_at = sesion.attendance.check_in_time
        WorkoutSession.objects.bulk_update(sesiones, ['started_at'])
        ExerciseLog.objects.bulk_create(registros)
