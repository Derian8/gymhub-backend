import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from plans.models import Exercise, TrainingPlan, WorkoutDay
from progress.models import ProgressLog, WorkoutSession


@pytest.mark.django_db
def test_entrenador_no_accede_a_rutina_ni_progreso_de_otro_cliente(member_profile, training_plan, admin_client):
    usuarios = get_user_model()
    entrenador = usuarios.objects.create_user(username='privacidad_rutina_a', email='rutina-a@example.invalid', role='trainer')
    otro_entrenador = usuarios.objects.create_user(username='privacidad_rutina_b', email='rutina-b@example.invalid', role='trainer')
    otro_usuario = usuarios.objects.create_user(username='privacidad_rutina_m', email='rutina-m@example.invalid', role='member')
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    otro = otro_usuario.memberprofile
    otro.trainer_asignado = otro_entrenador
    otro.save(update_fields=['trainer_asignado'])
    plan_ajeno = TrainingPlan.objects.create(member=otro, trainer=otro_entrenador, name='Plan ajeno', start_date=training_plan.start_date)
    dia_ajeno = WorkoutDay.objects.create(plan=plan_ajeno, name='Bloque', day_label='A', day_of_week='mon')
    ejercicio_ajeno = Exercise.objects.create(workout_day=dia_ajeno, name='Ejercicio ficticio', muscle_group='full_body', sets=1, reps_range='1')
    sesion_ajena = WorkoutSession.objects.create(member=otro, workout_day=dia_ajeno)
    progreso_ajeno = ProgressLog.objects.create(member=otro, notes='Registro ficticio')
    cliente = APIClient()
    cliente.force_authenticate(user=entrenador)
    for ruta in (
        f'/api/plans/{plan_ajeno.id}/', f'/api/workout-days/{dia_ajeno.id}/',
        f'/api/exercises/{ejercicio_ajeno.id}/', f'/api/workout-sessions/{sesion_ajena.id}/',
        f'/api/progress-logs/{progreso_ajeno.id}/',
    ):
        assert cliente.get(ruta).status_code == 404
        assert admin_client.get(ruta).status_code == 200
