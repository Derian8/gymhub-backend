import io
import json
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.db.models import F
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.exceptions import ValidationError

from alerts.models import InactivityAlert
from attendance.models import Attendance, CredencialAccesoQr
from billing.models import CorreoPendiente, PaymentRecord
from billing.services import membership_access
from progress.models import WorkoutSession
from users.demo import perfiles_demo
from users.models import User
from users.simulacro import GRUPO_SIMULACRO


@pytest.fixture
def simulacro(db, settings, admin_user):
    settings.DEBUG = True
    admin_user.email = 'dacunar@ctpplatanares.ed.cr'
    admin_user.save(update_fields=['email'])
    settings.DEMO_HABILITADO = True
    settings.DEMO_CORREO_ADMINISTRADOR = admin_user.email
    settings.DEMO_CORREOS_CLIENTES = ['imasisc@ctpplatanares.ed.cr']
    cliente = User.objects.create_user(
        username='principal', email='imasisc@ctpplatanares.ed.cr',
        password='Presentacion#Segura2026!',
    )
    return cliente


@pytest.mark.django_db
def test_distribucion_exacta_y_reinicio_sin_duplicados(simulacro, admin_client):
    clave = simulacro.password
    salida = StringIO()
    call_command('reiniciar_simulacro', stdout=salida)
    assert User.objects.count() == 2
    assert '100 clientes, 10 atrasados y 5 inactivos' in salida.getvalue()
    for _ in range(2):
        call_command('reiniciar_simulacro', yes=True, stdout=StringIO())
        perfiles = perfiles_demo()
        assert len(perfiles) == 100
        assert sum(not perfil.is_active for perfil in perfiles) == 5
        accesos = [membership_access(perfil) for perfil in perfiles]
        assert sum(acceso['reason'] == 'payment_overdue' for acceso in accesos) == 10
        assert sum(acceso['allowed'] for acceso in accesos) == 85
        assert InactivityAlert.objects.filter(status='new').count() == 5
        assert User.objects.filter(groups__name=GRUPO_SIMULACRO).count() == 99
        assert all(not usuario.has_usable_password() for usuario in User.objects.filter(
            groups__name=GRUPO_SIMULACRO,
        ))
        assert not Attendance.objects.filter(attendance_date=timezone.localdate()).exists()
        assert not WorkoutSession.objects.filter(is_completed=False).exists()
        simulacro.refresh_from_db()
        assert simulacro.password == clave
        sesiones = simulacro.memberprofile.workout_sessions.filter(
            started_at__gte=timezone.now() - timedelta(days=30), is_completed=True,
            trainer_notes__startswith='[SIMULACRO] Historial ',
        )
        assert sesiones.count() == 12
        assert sesiones.values('workout_day_id').distinct().count() == 3
        assert not WorkoutSession.objects.filter(
            started_at__date__lt=F('workout_day__plan__start_date'),
        ).exists()
        perfil = simulacro.memberprofile
        perfil.refresh_from_db()
        assert perfil.join_date == timezone.localdate() - timedelta(days=180)
        assert perfil.progress_logs.count() == 27
        mediciones = perfil.progress_logs.filter(notes__startswith='[DEMO RECURRENTE]')
        assert mediciones.count() == 25
        assert set(mediciones.values_list('height_cm', flat=True)) == {168.0}
        assert mediciones.order_by('recorded_at').first().weight_kg == 71.0
        assert mediciones.order_by('-recorded_at').first().weight_kg == 65.2
        assert not mediciones.filter(body_fat_pct=None).exists()
        planes = perfil.plans.filter(status='finished')
        assert planes.count() == 3
        assert all('Gimnasio ·' in plan.name for plan in planes)
        assert not planes.filter(is_active=True).exists()
        assert perfil.workout_sessions.count() == 84
        assert perfil.attendances.count() == 79
        from progress.models import ExerciseLog
        registros = ExerciseLog.objects.filter(session__member=perfil)
        assert registros.count() == 466
        assert registros.filter(weight_used_kg__gt=0, rpe__gte=6).exists()
        assert registros.filter(estado='omitido').exists()
        assert not perfil.workout_sessions.filter(started_at__gte=F('completed_at')).exists()
        assert not perfil.attendances.filter(check_out_time=None).exists()
        resumen = admin_client.get('/api/admin/dashboard/').data['commercial']
        assert resumen['active_clients'] == 95
        assert resumen['current_clients'] == 85
        # Los nueve clientes sintéticos identificados no se suman a cobros reales.
        # El cliente principal usa una cuenta separada y conserva su estado operativo.
        assert resumen['overdue_count'] == 1
        assert admin_client.get('/api/members/').data['count'] == 100


@pytest.mark.django_db
def test_colision_con_cuenta_ajena_revierte_simulacro(simulacro):
    ajeno = User.objects.create_user(
        username='cuenta_ajena', email='cliente.simulacro001@demo.invalid',
    )
    with pytest.raises(ValidationError, match='cuenta ajena'):
        call_command('reiniciar_simulacro', yes=True, stdout=StringIO())
    assert User.objects.count() == 3
    assert User.objects.filter(pk=ajeno.pk, username='cuenta_ajena').exists()
    assert not User.objects.filter(groups__name=GRUPO_SIMULACRO).exists()
    assert not simulacro.memberprofile.plans.exists()


@pytest.mark.django_db
def test_recorrido_qr_pago_asistencia_rutina_y_correo_repetible(
    simulacro, admin_client, settings, django_capture_on_commit_callbacks,
):
    settings.RESEND_HABILITADO = True
    settings.RESEND_API_KEY = 're_prueba_sin_red'
    settings.RESEND_MODO_DEMO = True
    settings.RESEND_DESTINATARIO_DEMO = simulacro.email
    settings.EMAIL_BACKEND = 'billing.correos.ResendEmailBackend'
    principal = APIClient()
    principal.force_authenticate(simulacro)
    credencial, _ = CredencialAccesoQr.objects.get_or_create(cliente=simulacro.memberprofile)
    token = str(credencial.codigo)
    for _ in range(2):
        call_command('reiniciar_simulacro', yes=True, stdout=StringIO())
        assert principal.get('/api/attendance/qr-token/').data['token'] == token
        bloqueado = admin_client.post('/api/attendance/check-in/', {'qr_token': token}, format='json')
        assert bloqueado.status_code == 403
        assert bloqueado.data['blocked']
        assert bloqueado.data['reason'] == 'payment_overdue'
        assert bloqueado.data['days_overdue'] == 7
        assert not simulacro.memberprofile.attendances.filter(attendance_date=timezone.localdate()).exists()
        assert principal.post('/api/member/ver-rutina/').status_code == 403

        cargo = PaymentRecord.objects.get(schedule__member=simulacro.memberprofile, status='late')
        with patch('billing.comprobantes.generar_comprobante', return_value=b'%PDF-demo'), \
                patch('billing.correos.urlopen') as proveedor, \
                django_capture_on_commit_callbacks(execute=True):
            proveedor.return_value.__enter__.return_value = io.BytesIO(b'{"id":"prueba-resend"}')
            pago = admin_client.post(f'/api/payment-records/{cargo.pk}/mark-paid/', {
                'method': 'cash', 'aplicacion': 'activar',
                'notes': 'Pago de presentación registrado por el administrador.',
            }, format='json')
            assert pago.status_code == 200, pago.data
            assert pago.data['membresia_confirmada']['can_check_in']
        proveedor.assert_called_once()
        peticion = json.loads(proveedor.call_args.args[0].data)
        assert peticion['to'] == [simulacro.email]
        assert peticion['from'] == settings.DEFAULT_FROM_EMAIL
        assert peticion['attachments']
        assert CorreoPendiente.objects.get(clave=f'comprobante:{cargo.pk}').estado == 'aceptado'
        assert admin_client.post(f'/api/payment-records/{cargo.pk}/mark-paid/', {
            'method': 'cash',
        }, format='json').status_code == 400

        assert pago.data['asistencia_automatica']['estado'] == 'registrada'
        entrada = admin_client.post('/api/attendance/check-in/', {'qr_token': token}, format='json')
        assert entrada.status_code == 200, entrada.data
        assert entrada.data['entrada_ya_registrada']
        rutina = principal.post('/api/member/ver-rutina/')
        assert rutina.status_code == 200, rutina.data
        assert rutina.data['attendance']['id'] == entrada.data['id']
        assert rutina.data['access_enabled'] is True
        plan = simulacro.memberprofile.plans.get(status='active')
        inicio = principal.post('/api/entrenamiento-cliente/', {
            'workout_day_id': plan.workout_days.first().pk,
        }, format='json')
        assert inicio.status_code == 201, inicio.data
        assert inicio.data['attendance'] == entrada.data['id']
        assert simulacro.memberprofile.attendances.filter(attendance_date=timezone.localdate()).count() == 1
        assert simulacro.memberprofile.workout_sessions.filter(is_completed=False).count() == 1
        repetida = admin_client.post('/api/attendance/check-in/', {'qr_token': token}, format='json')
        assert repetida.status_code == 200
        assert repetida.data['entrada_ya_registrada']
        assert len(perfiles_demo()) == 100
        credencial.refresh_from_db()
        assert str(credencial.codigo) == token
    assert CorreoPendiente.objects.filter(estado='aceptado').count() == 2


@pytest.mark.django_db
def test_reinicio_cancela_comprobante_pendiente_sin_enviar(simulacro):
    call_command('reiniciar_simulacro', yes=True, stdout=StringIO())
    cargo = PaymentRecord.objects.get(schedule__member=simulacro.memberprofile, status='late')
    correo = CorreoPendiente.objects.create(
        clave=f'comprobante:{cargo.pk}', contenido={'to': [simulacro.email]},
    )
    with patch('billing.correos.encolar_comprobante') as enviar:
        call_command('reiniciar_simulacro', yes=True, stdout=StringIO())
        enviar.assert_not_called()
    correo.refresh_from_db()
    assert correo.estado == 'revisar'
    assert 'cancelado' in correo.ultimo_error

@pytest.mark.django_db
def test_historial_recurrente_copia_catalogo_y_vincula_plantilla(simulacro, admin_user):
    from plans.models import CatalogoEjercicio, Exercise, PlantillaEntrenamiento
    from users.historial_demo import completar_cliente_recurrente

    plantilla = PlantillaEntrenamiento.objects.create(
        trainer=admin_user, nombre='Gimnasio · Cuerpo completo inicial',
    )
    ficha = CatalogoEjercicio.objects.create(
        identificador_origen='leg-press', nombre='Prensa de piernas',
        instrucciones_es='Apoyá la espalda y controlá el movimiento.',
        video_url='https://example.com/prensa.mp4',
        animacion_url='https://example.com/prensa.webp',
        atribucion_media='Fuente de prueba',
    )
    completar_cliente_recurrente(simulacro.memberprofile, admin_user)
    plan = simulacro.memberprofile.plans.get(plantilla_origen=plantilla)
    ejercicios = Exercise.objects.filter(
        workout_day__plan=plan, catalogo_ejercicio=ficha,
    )
    assert ejercicios.count() == 3
    for ejercicio in ejercicios:
        assert ejercicio.video_url == ficha.video_url
        assert ejercicio.imagen_referencia_url == ficha.animacion_url
        assert ejercicio.technique_notes == ficha.instrucciones_es
        assert ejercicio.detalle_catalogo_asignado['atribucion_media'] == 'Fuente de prueba'
        ejercicio.full_clean()
    ficha.video_url = 'https://example.com/modificado.mp4'
    ficha.save()
    assert all(
        ejercicio.detalle_catalogo_asignado['video_url'] == 'https://example.com/prensa.mp4'
        for ejercicio in ejercicios.all()
    )
