import io
import json
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from billing.models import MemberSubscription, PaymentRecord
from plans.models import TrainingPlan
from users.models import AuditLog
from users.identificacion_muestra import GRUPO_SIN_CORREO_AUTOMATICO


def transcripcion():
    def tabla(cantidad):
        return '\n'.join(f'| {i} | Ejercicio {i} | 4 | 8–10 | 20 lb por lado |' for i in range(1, cantidad + 1))
    return '\n'.join((f'## Lunes y viernes\n{tabla(9)}', f'## Martes\n{tabla(8)}', f'## Miércoles\n{tabla(12)}'))


@pytest.mark.django_db
def test_prepara_cuenta_y_rutina_en_borrador_sin_registrar_pago(tmp_path, admin_user, mailoutbox):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir(mode=0o700)
    archivo = privado / 'acceso_cliente_personal_publico.txt'
    opciones = {'correo_dueno': admin_user.email, 'correo_cliente': 'cliente@example.invalid',
                'nombre_cliente': 'Cliente', 'inicio': '2027-01-10', 'importe': '12500'}
    nombres = [f'Ejercicio {i}' for cantidad in (9, 8, 12, 9) for i in range(1, cantidad + 1)]
    referencias = tmp_path / 'referencias.json'
    referencias.write_text(json.dumps([
        {'name': nombre, 'imagen_referencia_url': 'https://example.invalid/imagen.jpg' if indice == 0 else '', 'video_url': ''}
        for indice, nombre in enumerate(nombres)
    ]))
    call_command('preparar_cliente_personal_publico', **opciones)
    assert not get_user_model().objects.filter(email__iexact=opciones['correo_cliente']).exists()
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch('users.management.commands.preparar_cliente_personal_publico.entorno_publico_valido', return_value=True):
            with patch('sys.stdin', io.StringIO(transcripcion())):
                call_command('preparar_cliente_personal_publico', **opciones, aplicar=True, referencias=str(referencias))
    cuenta = get_user_model().objects.get(email=opciones['correo_cliente'])
    correo, clave = archivo.read_text().splitlines()
    assert correo == cuenta.email and cuenta.check_password(clave)
    assert archivo.stat().st_mode & 0o077 == 0
    assert cuenta.requiere_cambio_contrasena
    assert cuenta.groups.filter(name=GRUPO_SIN_CORREO_AUTOMATICO).exists()
    membresia = MemberSubscription.objects.get(member=cuenta.memberprofile)
    assert membresia.agreed_price == 12500 and membresia.cobro_mensual_dia_10
    assert membresia.start_date.isoformat() == '2027-01-10'
    assert PaymentRecord.objects.filter(schedule__member=cuenta.memberprofile, status='pending').count() == 1
    assert not PaymentRecord.objects.filter(schedule__member=cuenta.memberprofile, status='paid').exists()
    plan = TrainingPlan.objects.get(member=cuenta.memberprofile)
    assert plan.status == 'draft' and not plan.is_active
    assert sum(dia.exercises.count() for dia in plan.workout_days.all()) == 38
    assert sum(dia.exercises.filter(imagen_referencia_url__gt='').count() for dia in plan.workout_days.all()) == 1
    assert AuditLog.objects.filter(user=admin_user, action_type='preparar_cliente_personal').exists()
    assert not mailoutbox


@pytest.mark.django_db
def test_no_modifica_datos_si_la_rutina_es_incompleta(tmp_path, admin_user):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir(mode=0o700)
    opciones = {'correo_dueno': admin_user.email, 'correo_cliente': 'cliente@example.invalid',
                'nombre_cliente': 'Cliente', 'inicio': '2027-01-10', 'importe': '12500'}
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch('users.management.commands.preparar_cliente_personal_publico.entorno_publico_valido', return_value=True):
            with patch('sys.stdin', io.StringIO('incompleta')):
                with pytest.raises(CommandError, match='sección'):
                    call_command('preparar_cliente_personal_publico', **opciones, aplicar=True)
    assert not get_user_model().objects.filter(email=opciones['correo_cliente']).exists()
    assert not PaymentRecord.objects.exists()
    assert not (privado / 'acceso_cliente_personal_publico.txt').exists()


@pytest.mark.django_db
def test_no_acepta_importes_invalidos(admin_user):
    with pytest.raises(CommandError, match='importe'):
        call_command('preparar_cliente_personal_publico', correo_dueno=admin_user.email,
                     correo_cliente='otro@example.invalid', nombre_cliente='Otro', inicio='2027-01-10', importe='-1')


@pytest.mark.django_db
def test_referencias_fuera_de_orden_revierte_cuenta_y_cobro(tmp_path, admin_user):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir(mode=0o700)
    referencias = tmp_path / 'referencias.json'
    referencias.write_text(json.dumps([{'name': 'Ejercicio incorrecto'}] * 38))
    opciones = {'correo_dueno': admin_user.email, 'correo_cliente': 'cliente@example.invalid',
                'nombre_cliente': 'Cliente', 'inicio': '2027-01-10', 'importe': '12500'}
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch('users.management.commands.preparar_cliente_personal_publico.entorno_publico_valido', return_value=True):
            with patch('sys.stdin', io.StringIO(transcripcion())):
                with pytest.raises(CommandError, match='secuencia'):
                    call_command('preparar_cliente_personal_publico', **opciones, aplicar=True, referencias=str(referencias))
    assert not get_user_model().objects.filter(email=opciones['correo_cliente']).exists()
    assert not PaymentRecord.objects.exists()
    assert not (privado / 'acceso_cliente_personal_publico.txt').exists()
