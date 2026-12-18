from datetime import timedelta
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from attendance.models import Attendance, IngresoPendienteQr
from billing.models import MemberSubscription
from billing.services import initialize_subscription
from plans.models import CatalogoEjercicio


@pytest.mark.django_db
def test_pago_y_nuevo_escaneo_registran_asistencia_y_habilitan_rutina(
    admin_client, member_client, member_profile, membership_plan,
):
    entrenador = get_user_model().objects.create_user(
        username='instructor_piloto', email='instructor-piloto@example.invalid', role='trainer',
    )
    instructor = APIClient()
    instructor.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    asignacion = admin_client.post(
        f'/api/members/{member_profile.id}/assign-administrator/',
        {'trainer_id': entrenador.id}, format='json',
    )
    assert asignacion.status_code == 200, asignacion.data
    hoy = timezone.localdate()
    membresia = MemberSubscription.objects.create(
        member=member_profile, trainer=entrenador, plan=membership_plan,
        membership_name='Piloto', agreed_price='12000', start_date=hoy - timedelta(days=35),
        next_billing_date=hoy - timedelta(days=35), recurrence_type='monthly',
        grace_period_days=0, status='pending',
    )
    _, cobro = initialize_subscription(membresia)
    assert member_client.get('/api/entrenamiento-cliente/').data['acceso_habilitado'] is False
    qr = member_client.get('/api/attendance/qr-token/').data['token']
    assert instructor.post('/api/attendance/check-in/', {'qr_token': qr}, format='json').status_code == 403
    assert not IngresoPendienteQr.objects.filter(cliente=member_profile).exists()
    resultado = instructor.post(f'/api/payment-records/{cobro.id}/mark-paid/', {'method': 'cash'}, format='json')
    assert resultado.status_code == 200, resultado.data
    assert resultado.data['asistencia_automatica'] is None
    assert member_client.get('/api/entrenamiento-cliente/').data['acceso_habilitado'] is False
    entrada = instructor.post('/api/attendance/check-in/', {'qr_token': qr}, format='json')
    assert entrada.status_code == 201, entrada.data
    asistencia = Attendance.objects.get(member=member_profile)
    assert entrada.data['id'] == asistencia.pk
    assert asistencia.checked_in_by == entrenador
    assert not IngresoPendienteQr.objects.filter(cliente=member_profile).exists()
    acceso = member_client.get('/api/entrenamiento-cliente/').data
    assert acceso['acceso_habilitado'] is True
    assert acceso['asistencia_activa'] is True

    plan = instructor.post('/api/plans/', {
        'member': member_profile.id, 'name': 'Rutina de prueba', 'goal': 'general',
        'start_date': hoy.isoformat(), 'weeks_duration': 8, 'days_per_week': 1,
        'status': 'draft', 'is_active': False,
    }, format='json')
    assert plan.status_code == 201, plan.data
    dia = instructor.post('/api/workout-days/', {
        'plan': plan.data['id'], 'name': 'Bloque de prueba', 'day_label': 'A',
        'day_of_week': ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'][hoy.weekday()], 'order': 0,
    }, format='json')
    assert dia.status_code == 201, dia.data
    catalogo = CatalogoEjercicio.objects.create(
        identificador_origen='flujo-piloto-prueba', nombre='Ejercicio de prueba',
        imagen_url='https://example.invalid/ejercicio.jpg',
    )
    ejercicio = instructor.post('/api/exercises/', {
        'workout_day': dia.data['id'], 'catalogo_ejercicio': catalogo.id,
        'name': catalogo.nombre, 'muscle_group': 'full_body', 'exercise_type': 'strength',
        'sets': 2, 'reps_range': '5', 'target_minutes': None, 'rest_seconds': 60, 'order': 0,
    }, format='json')
    assert ejercicio.status_code == 201, ejercicio.data
    publicado = instructor.post(f"/api/plans/{plan.data['id']}/publish/", {}, format='json')
    assert publicado.status_code == 200, publicado.data
    inicio = member_client.post('/api/entrenamiento-cliente/', {'workout_day_id': dia.data['id']}, format='json')
    assert inicio.status_code == 201, inicio.data
    assert inicio.data['attendance'] == asistencia.pk
    sesion = inicio.data
    continuar = member_client.post(f"/api/entrenamiento-cliente/{sesion['id']}/accion/", {
        'accion': 'comenzar', 'revision': sesion['progreso_guiado']['revision'],
        'identificador': str(uuid4()),
    }, format='json')
    assert continuar.status_code == 200, continuar.data
    assert continuar.data['progreso_guiado']['fase'] == 'preparacion'
    recuperada = member_client.get('/api/entrenamiento-cliente/')
    assert recuperada.data['sesion']['id'] == sesion['id']
    assert Attendance.objects.filter(member=member_profile).count() == 1
