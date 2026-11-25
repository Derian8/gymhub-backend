from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.db import OperationalError
from django.utils import timezone
from rest_framework.test import APIClient

from attendance.models import Attendance
from billing.models import MemberSubscription, PaymentRecord
from billing.services import membership_access
from plans.models import PlantillaEntrenamiento, TrainingPlan
from progress.models import WorkoutSession
from users.models import AuditLog, User


@pytest.fixture
def escenario(db, settings, admin_user):
    settings.DEMO_HABILITADO = True
    settings.DEMO_CORREOS_CLIENTES = ['imasisc@ctpplatanares.ed.cr']
    settings.DEMO_CORREO_ADMINISTRADOR = admin_user.email
    settings.DEMO_CORREOS_DESTINATARIOS = ['persona.uno@example.com', 'persona.dos@example.com']
    demo = User.objects.create_user(
        username='demo', email='imasisc@ctpplatanares.ed.cr', password='Demo#Segura2026!',
    )
    real = User.objects.create_user(username='real', email='real@example.com')
    return demo, real


@pytest.mark.django_db
def test_exige_administrador_habilitacion_y_confirmacion(admin_client, escenario, settings):
    demo, _ = escenario
    anonimo = APIClient()
    assert anonimo.post('/api/admin/demo/', {}, format='json').status_code in (401, 403)
    anonimo.force_authenticate(demo)
    assert anonimo.get('/api/admin/demo/').status_code == 403
    assert anonimo.post('/api/admin/demo/', {'confirmado': True}, format='json').status_code == 403
    assert admin_client.post('/api/admin/demo/', {}, format='json').status_code == 400
    for valor in (False, None, 'true', 1, 'REINICIAR DEMO'):
        assert admin_client.post('/api/admin/demo/', {'confirmado': valor}, format='json').status_code == 400
    settings.DEMO_HABILITADO = False
    assert admin_client.get('/api/admin/demo/').data == {'habilitado': False, 'clientes': [], 'correos_prueba': []}
    assert admin_client.post('/api/admin/demo/', {'confirmado': True}, format='json').status_code == 403
    assert not TrainingPlan.objects.exists()


@pytest.mark.django_db
def test_reinicio_repetible_conserva_cuentas_y_restaura_actividad(admin_client, escenario):
    demo, real = escenario
    protegidos = list(User.objects.order_by('pk').values())
    asistencia_real = Attendance.objects.create(member=real.memberprofile)
    for _ in range(2):
        respuesta = admin_client.post('/api/admin/demo/', {'confirmado': True}, format='json')
        assert respuesta.status_code == 200, respuesta.data
        perfil = demo.memberprofile
        plan = TrainingPlan.objects.get(member=perfil, status='active')
        assert plan.indice_bloque_actual == 0
        assert plan.workout_days.count() == 3
        assert plan.workout_days.filter(exercises__exercise_type='timed').exists()
        assert perfil.workout_sessions.count() == 84
        assert not perfil.workout_sessions.filter(is_completed=False).exists()
        assert not perfil.attendances.filter(attendance_date=timezone.localdate()).exists()
        assert not membership_access(perfil)['allowed']
        assert membership_access(perfil)['reason'] == 'payment_overdue'
        assert MemberSubscription.objects.filter(member=perfil).count() == 1
        assert PaymentRecord.objects.filter(schedule__member=perfil).count() == 2
        assert perfil.progress_logs.count() == 27
        assert PlantillaEntrenamiento.objects.filter(disponible_clientes=True).count() == 4
        assert protegidos == list(User.objects.filter(
            pk__in=[usuario['id'] for usuario in protegidos],
        ).order_by('pk').values())
        assert Attendance.objects.filter(pk=asistencia_real.pk).exists()
        assert not TrainingPlan.objects.filter(member=real.memberprofile).exists()
        # Una presentación cambia actividad y cursor; el siguiente reinicio los restaura.
        plan.indice_bloque_actual = 2
        plan.save()
        WorkoutSession.objects.create(member=perfil, workout_day=plan.workout_days.first())
        Attendance.objects.create(member=perfil)
    assert AuditLog.objects.filter(action_type='reiniciar_demo').count() == 2


@pytest.mark.django_db
def test_fallo_revierte_borrado(admin_client, escenario):
    demo, _ = escenario
    asistencia = Attendance.objects.create(member=demo.memberprofile)
    with patch('users.demo.poblar_rutinas_demo', side_effect=RuntimeError('fallo')):
        with pytest.raises(RuntimeError):
            admin_client.post('/api/admin/demo/', {'confirmado': True}, format='json')
    assert Attendance.objects.filter(pk=asistencia.pk).exists()
    assert not TrainingPlan.objects.exists()
    assert not AuditLog.objects.filter(action_type='reiniciar_demo').exists()


@pytest.mark.django_db
def test_segundo_reinicio_responde_conflicto_sin_modificar_datos(admin_client, escenario):
    demo, _ = escenario
    asistencia = Attendance.objects.create(member=demo.memberprofile)
    causa = Exception('lock not available')
    causa.sqlstate = '55P03'
    error = OperationalError('lock not available')
    error.__cause__ = causa
    with patch.object(User.objects, 'select_for_update', side_effect=error):
        respuesta = admin_client.post('/api/admin/demo/', {'confirmado': True}, format='json')
    assert respuesta.status_code == 409
    assert 'en curso' in str(respuesta.data['detail'])
    assert Attendance.objects.filter(pk=asistencia.pk).exists()
    assert not AuditLog.objects.filter(action_type='reiniciar_demo').exists()


@pytest.mark.django_db
def test_error_bd_no_se_confunde_con_reinicio_en_curso(admin_client, escenario):
    with patch.object(User.objects, 'select_for_update', side_effect=OperationalError('sin conexión')):
        with pytest.raises(OperationalError, match='sin conexión'):
            admin_client.post('/api/admin/demo/', {'confirmado': True}, format='json')


@pytest.mark.django_db
def test_poblar_tiene_vista_previa_no_duplica_y_no_envia_correo(escenario, settings):
    settings.RESEND_HABILITADO = True
    call_command('poblar_demo', stdout=StringIO())
    assert not TrainingPlan.objects.exists()
    with patch('billing.correos.encolar_comprobante') as enviar:
        for _ in range(2):
            call_command('poblar_demo', yes=True, stdout=StringIO())
        enviar.assert_not_called()
    assert TrainingPlan.objects.count() == 103
    assert PlantillaEntrenamiento.objects.count() == 4
    assert WorkoutSession.objects.count() == 282
    assert PaymentRecord.objects.count() == 110


@pytest.mark.django_db
def test_correo_exige_confirmacion_y_lista_personal(admin_client, escenario, settings):
    demo, _ = escenario
    settings.RESEND_HABILITADO = True
    settings.RESEND_MODO_DEMO = True
    settings.RESEND_DESTINATARIO_DEMO = demo.email
    ruta = '/api/admin/demo/correo-prueba/'
    with patch('users.demo_views.EmailMessage.send') as enviar:
        assert admin_client.post(ruta, {'correo': 'persona.uno@example.com'}, format='json').status_code == 400
        assert admin_client.post(ruta, {'correo': 'ajeno@example.com', 'confirmacion': 'ENVIAR CORREO'}, format='json').status_code == 400
        assert admin_client.post(ruta, {'correo': settings.DEMO_CORREO_ADMINISTRADOR, 'confirmacion': 'ENVIAR CORREO'}, format='json').status_code == 400
        enviar.assert_not_called()
        assert admin_client.post(ruta, {'correo': 'persona.uno@example.com', 'confirmacion': 'ENVIAR CORREO'}, format='json').status_code == 202
        enviar.assert_called_once()
    assert AuditLog.objects.filter(action_type='correo_prueba_demo').count() == 1


@pytest.mark.django_db
def test_correos_personales_conservan_remitente(admin_client, escenario, settings, mailoutbox):
    settings.RESEND_HABILITADO = True
    remitente = settings.DEFAULT_FROM_EMAIL
    for correo in settings.DEMO_CORREOS_DESTINATARIOS:
        respuesta = admin_client.post('/api/admin/demo/correo-prueba/', {
            'correo': correo, 'confirmacion': 'ENVIAR CORREO',
        }, format='json')
        assert respuesta.status_code == 202
    assert [mensaje.to for mensaje in mailoutbox] == [[correo] for correo in settings.DEMO_CORREOS_DESTINATARIOS]
    assert all(mensaje.from_email == remitente for mensaje in mailoutbox)


@pytest.mark.django_db
def test_relaciones_de_cliente_real_impiden_borrado_y_revierten(admin_client, escenario):
    demo, real = escenario
    assert admin_client.post('/api/admin/demo/', {
        'confirmado': True,
    }, format='json').status_code == 200
    dia = TrainingPlan.objects.get(member=demo.memberprofile, status='active').workout_days.first()
    sesion_real = WorkoutSession.objects.create(member=real.memberprofile, workout_day=dia)
    sesiones_demo = list(demo.memberprofile.workout_sessions.values_list('pk', flat=True))
    respuesta = admin_client.post('/api/admin/demo/', {
        'confirmado': True,
    }, format='json')
    assert respuesta.status_code == 400
    assert WorkoutSession.objects.filter(pk=sesion_real.pk).exists()
    assert set(sesiones_demo) == set(demo.memberprofile.workout_sessions.values_list('pk', flat=True))


@pytest.mark.django_db
def test_lista_demo_no_incluye_staff_ni_cuentas_legacy(admin_client, escenario, settings, admin_user):
    demo, _ = escenario
    legacy = User.objects.create_user(username='member1', email='member1@gymhub.com')
    settings.DEMO_CORREOS_CLIENTES = [demo.email, admin_user.email]
    assert admin_client.get('/api/admin/demo/').data['clientes'] == [demo.email]
    assert admin_client.post('/api/admin/demo/', {
        'confirmado': True,
    }, format='json').status_code == 200
    assert not TrainingPlan.objects.filter(member=legacy.memberprofile).exists()
    assert User.objects.filter(pk=admin_user.pk, is_staff=True).exists()


@pytest.mark.django_db
def test_seed_no_duplica_historial_al_repetir():
    opciones = {
        'trainer_password': 'Clave-Trainer#2026!',
        'member_password': 'Clave-Member#2026!',
        'stdout': StringIO(),
    }
    call_command('seed_data', **opciones)
    cantidad = WorkoutSession.objects.count()
    call_command('seed_data', **opciones)
    assert WorkoutSession.objects.count() == cantidad == 24
    assert PlantillaEntrenamiento.objects.count() == 4
    assert all(sesion.started_at < sesion.completed_at for sesion in WorkoutSession.objects.all())
