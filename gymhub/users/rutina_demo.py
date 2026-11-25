"""Rutina vigente del cliente principal, independiente del historial del demo."""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from plans.models import Exercise, PlantillaEntrenamiento, TrainingPlan, WorkoutDay
from plans.serializers import CatalogoEjercicioSerializer


NOMBRE_RUTINA_PRINCIPAL = 'Gimnasio · Empuje, tirón y piernas'


@transaction.atomic
def asignar_rutina_principal(perfil, administrador):
    # Solo usa la biblioteca del administrador asignado; no modifica plantillas.
    plantilla = PlantillaEntrenamiento.objects.filter(
        trainer=administrador, nombre=NOMBRE_RUTINA_PRINCIPAL, esta_activa=True,
    ).prefetch_related('dias__ejercicios__catalogo_ejercicio').first()
    if plantilla is None:
        return None
    vigente = TrainingPlan.objects.select_for_update().get(member=perfil, status='active')
    if vigente.plantilla_origen_id == plantilla.pk:
        return vigente
    bloques = list(plantilla.dias.order_by('orden').prefetch_related(
        'ejercicios__catalogo_ejercicio',
    ))
    if not bloques or any(not list(bloque.ejercicios.all()) for bloque in bloques):
        raise ValidationError('La rutina principal del demo debe tener bloques completos.')
    # El historial conserva sus días y ejercicios originales.
    TrainingPlan.objects.filter(pk=vigente.pk).update(
        status='archived', is_active=False, archived_at=timezone.now(),
    )
    plan = TrainingPlan.objects.create(
        member=perfil, trainer=administrador, name=plantilla.nombre,
        goal=plantilla.objetivo, plantilla_origen=plantilla,
        start_date=timezone.localdate(), weeks_duration=vigente.weeks_duration,
        days_per_week=plantilla.dias_por_semana_sugeridos,
        level='intermediate', modo_ejecucion=plantilla.modo_ejecucion,
        notes=plantilla.descripcion + ' [SIMULACRO] Datos ficticios para presentación.',
        numero_version=vigente.numero_version + 1, plan_origen=vigente,
        publicado_en=timezone.now(), publicado_por=administrador,
    )
    dias = [WorkoutDay(
        plan=plan, name=bloque.nombre, day_label=bloque.etiqueta_dia,
        day_of_week=bloque.dia_semana if plantilla.modo_ejecucion == 'weekly' else None,
        order=bloque.orden,
    ) for bloque in bloques]
    WorkoutDay.objects.bulk_create(dias)
    ejercicios = []
    for dia, bloque in zip(dias, bloques):
        for prescripcion in bloque.ejercicios.all():
            ficha = prescripcion.catalogo_ejercicio
            ejercicios.append(Exercise(
                workout_day=dia, catalogo_ejercicio=ficha,
                detalle_catalogo_asignado=dict(CatalogoEjercicioSerializer(ficha).data) if ficha else {},
                name=prescripcion.nombre, muscle_group=prescripcion.grupo_muscular,
                exercise_type=prescripcion.tipo_ejercicio, sets=prescripcion.series,
                reps_range=prescripcion.rango_repeticiones,
                target_minutes=prescripcion.minutos_objetivo,
                duracion_trabajo_segundos=prescripcion.duracion_trabajo_segundos,
                rest_seconds=prescripcion.descanso_segundos,
                descanso_entre_ejercicios_segundos=prescripcion.descanso_entre_ejercicios_segundos,
                machine_id=prescripcion.maquina_id,
                weight_suggestion_kg=prescripcion.peso_sugerido_kg,
                weight_suggestion_unit=prescripcion.unidad_peso_sugerido,
                technique_notes=prescripcion.notas_tecnicas,
                imagen_referencia_url=prescripcion.imagen_referencia_url,
                video_url=prescripcion.url_video, order=prescripcion.orden,
            ))
    Exercise.objects.bulk_create(ejercicios)
    return plan
