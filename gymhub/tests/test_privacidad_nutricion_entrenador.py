import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from nutrition.models import NutritionGuideline, NutritionProfile, PlanNutritionLink
from plans.models import TrainingPlan


@pytest.mark.django_db
def test_entrenador_solo_consulta_informacion_de_clientes_asignados(member_profile, training_plan, admin_client):
    usuario = get_user_model()
    primero = usuario.objects.create_user(username='privacidad_a', email='privacidad-a@example.invalid', role='trainer')
    segundo = usuario.objects.create_user(username='privacidad_b', email='privacidad-b@example.invalid', role='trainer')
    otro = usuario.objects.create_user(username='privacidad_cliente', email='privacidad-cliente@example.invalid', role='member')
    member_profile.trainer_asignado = primero
    member_profile.save(update_fields=['trainer_asignado'])
    otro.memberprofile.trainer_asignado = segundo
    otro.memberprofile.save(update_fields=['trainer_asignado'])
    plan_ajeno = TrainingPlan.objects.create(
        member=otro.memberprofile, trainer=segundo, name='Plan ajeno',
        start_date=training_plan.start_date, status='draft', is_active=False,
    )
    propio = NutritionProfile.objects.create(training_plan=training_plan, goal_type='maintenance')
    ajeno = NutritionProfile.objects.create(training_plan=plan_ajeno, goal_type='maintenance')
    guia = NutritionGuideline.objects.create(goal_type='maintenance', title='Guía ficticia', description='Ejemplo')
    enlace_propio = PlanNutritionLink.objects.create(plan=training_plan, guideline=guia)
    enlace_ajeno = PlanNutritionLink.objects.create(plan=plan_ajeno, guideline=guia)
    cliente = APIClient()
    cliente.force_authenticate(user=primero)
    for ruta, visible, oculto in (
        ('/api/nutrition-profiles/', propio, ajeno),
        ('/api/plan-nutrition-links/', enlace_propio, enlace_ajeno),
    ):
        respuesta = cliente.get(ruta)
        assert respuesta.status_code == 200
        resultados = respuesta.data.get('results', respuesta.data)
        assert {item['id'] for item in resultados} == {visible.id}
        assert cliente.get(f'{ruta}{oculto.id}/').status_code == 404
        assert admin_client.get(f'{ruta}{oculto.id}/').status_code == 200
    cliente.force_authenticate(user=member_profile.user)
    assert cliente.get(f'/api/nutrition-profiles/{ajeno.id}/').status_code == 404
    assert cliente.get(f'/api/plan-nutrition-links/{enlace_ajeno.id}/').status_code == 404
