"""Regresiones de medios y asignaciones al restaurar el demo."""
from datetime import timedelta

import pytest
from django.utils import timezone

from plans.biblioteca_gimnasio import EJERCICIOS, cargar_biblioteca
from plans.models import (
    CatalogoEjercicio, Exercise, PlantillaDiaEntrenamiento,
    PlantillaEjercicio, PlantillaEntrenamiento, TrainingPlan, WorkoutDay,
)
from progress.models import ExerciseLog, WorkoutSession
from users.models import User

pytestmark = pytest.mark.django_db


def test_dos_reinicios_conservan_biblioteca_medios_y_asignaciones_ajenas(
    settings, admin_user, admin_client,
):
    settings.DEMO_HABILITADO = True
    settings.DEMO_CORREO_ADMINISTRADOR = admin_user.email
    settings.DEMO_CORREOS_CLIENTES = ['principal@example.com']
    principal = User.objects.create_user(
        username='principal_medios', email=settings.DEMO_CORREOS_CLIENTES[0],
    )
    ajeno = User.objects.create_user(
        username='cliente_ajeno', email='ajeno@example.com',
    )
    catalogo = {
        identificador: CatalogoEjercicio.objects.update_or_create(
            identificador_origen=identificador, defaults=dict(nombre=nombre,
            grupo_muscular_plan=grupo, instrucciones_es='Controlá el movimiento.',
            video_url=f'https://example.com/{clave}.mp4',
            imagen_url=f'https://example.com/{clave}.jpg',
            animacion_url=f'https://example.com/{clave}.webp',
            atribucion_media='Fuente de prueba',
        ))[0]
        for clave, (identificador, nombre, grupo) in EJERCICIOS.items()
    }
    cargar_biblioteca(admin_user, activar_completas=True)
    plantilla = PlantillaEntrenamiento.objects.get(
        nombre='Gimnasio · Cuerpo completo inicial',
    )
    plan = TrainingPlan.objects.create(
        member=ajeno.memberprofile, trainer=admin_user,
        name='Rutina asignada que debe conservarse',
        start_date=timezone.localdate() - timedelta(days=14),
        plantilla_origen=plantilla,
    )
    dia = WorkoutDay.objects.create(plan=plan, name='Piernas', day_label='A')
    ejercicio = Exercise.objects.create(
        workout_day=dia, catalogo_ejercicio=catalogo['leg-press'],
        name='Prensa personalizada', muscle_group='quadriceps',
        sets=4, reps_range='8-10', rest_seconds=120,
        video_url='https://example.com/video-personalizado.mp4',
        imagen_referencia_url='https://example.com/imagen-personalizada.webp',
        technique_notes='Instrucciones específicas del cliente ajeno.',
    )
    sesion = WorkoutSession.objects.create(
        member=ajeno.memberprofile, workout_day=dia,
        is_completed=True, completed_at=timezone.now(),
    )
    ExerciseLog.objects.create(
        session=sesion, exercise=ejercicio, sets_completed=4,
        reps_completed=10, weight_used_kg=50, rpe=7,
    )
    modelos = {
        CatalogoEjercicio: CatalogoEjercicio.objects.all(),
        PlantillaEntrenamiento: PlantillaEntrenamiento.objects.all(),
        PlantillaDiaEntrenamiento: PlantillaDiaEntrenamiento.objects.all(),
        PlantillaEjercicio: PlantillaEjercicio.objects.all(),
        TrainingPlan: TrainingPlan.objects.filter(member=ajeno.memberprofile),
        WorkoutDay: WorkoutDay.objects.filter(plan=plan),
        Exercise: Exercise.objects.filter(workout_day=dia),
        WorkoutSession: WorkoutSession.objects.filter(member=ajeno.memberprofile),
        ExerciseLog: ExerciseLog.objects.filter(session=sesion),
    }
    protegidos = {
        modelo: list(consulta.order_by('pk').values())
        for modelo, consulta in modelos.items()
    }
    for _ in range(2):
        respuesta = admin_client.post(
            '/api/admin/demo/', {'confirmado': True}, format='json',
        )
        assert respuesta.status_code == 200, respuesta.data
        principal.refresh_from_db()
        vigente = principal.memberprofile.plans.get(status='active')
        assert vigente.name == 'Gimnasio · Empuje, tirón y piernas'
        assert vigente.plantilla_origen.nombre == vigente.name
        assert list(vigente.workout_days.values_list('name', flat=True)) == [
            'Empuje', 'Tirón', 'Piernas',
        ]
        assert Exercise.objects.filter(workout_day__plan=vigente).count() == 17
        assert vigente.indice_bloque_actual == 0
        assert principal.memberprofile.workout_sessions.count() == 84
        assert principal.memberprofile.progress_logs.count() == 27
        assert principal.memberprofile.plans.filter(status='archived').count() == 1
        sintetico = User.objects.get(email='cliente.simulacro001@demo.invalid')
        assert sintetico.memberprofile.plans.get(status='active').workout_days.first().name == 'Cuerpo completo A'
        for modelo, datos in protegidos.items():
            assert list(modelo.objects.filter(
                pk__in=[dato['id'] for dato in datos],
            ).order_by('pk').values()) == datos, modelo.__name__
        assert PlantillaEntrenamiento.objects.filter(
            nombre__startswith='Gimnasio ·',
        ).count() == 8
        historicos = principal.memberprofile.plans.filter(status='finished')
        assert historicos.count() == 3
        for historico in historicos:
            assert historico.plantilla_origen_id
            assert historico.workout_days.exists()
            for bloque in historico.workout_days.all():
                assert bloque.exercises.exists()
                for prescripcion in bloque.exercises.all():
                    prescripcion.full_clean()
                    assert prescripcion.catalogo_ejercicio_id
                    assert prescripcion.imagen_referencia_url
                    assert prescripcion.video_url
                    copia = prescripcion.detalle_catalogo_asignado
                    assert copia['video_url']
                    assert copia['animacion_url']
                    assert copia['atribucion_media'] == 'Fuente de prueba'
