from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import override_settings

from billing.models import MemberSubscription, PaymentRecord


@pytest.mark.django_db
def test_rechaza_entornos_que_no_son_el_piloto_local():
    with pytest.raises(CommandError, match='solo funciona'):
        call_command('preparar_piloto_local', correo_administrador='admin@example.invalid', correo_cliente='cliente@example.invalid', nombre_cliente='Cliente', inicio='2026-12-10')
    assert not get_user_model().objects.filter(email='cliente@example.invalid').exists()


@pytest.mark.django_db
def test_crea_cuentas_y_cobro_pendiente_sin_sobrescribir(tmp_path):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir()
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(privado / 'piloto.sqlite3')}):
            datos = dict(correo_administrador='admin@example.invalid', correo_cliente='cliente@example.invalid', nombre_cliente='Cliente', inicio='2026-12-10')
            call_command('preparar_piloto_local', **datos)
            admin = get_user_model().objects.get(email='admin@example.invalid')
            cliente = get_user_model().objects.get(email='cliente@example.invalid')
            assert admin.is_staff and admin.requiere_cambio_contrasena
            assert cliente.requiere_cambio_contrasena and cliente.memberprofile.trainer_asignado == admin
            membresia = MemberSubscription.objects.get(member=cliente.memberprofile)
            assert membresia.cobro_mensual_dia_10 and membresia.agreed_price == 12500
            assert membresia.status == 'pending' and membresia.current_period_end is None
            assert PaymentRecord.objects.get(schedule__subscription=membresia).status == 'pending'
            assert (privado / 'accesos_iniciales.txt').stat().st_mode & 0o777 == 0o600
            with pytest.raises(CommandError):
                call_command('preparar_piloto_local', **datos)
            assert get_user_model().objects.filter(email__in=[admin.email, cliente.email]).count() == 2


@pytest.mark.django_db
def test_un_fallo_revierte_las_cuentas_y_el_archivo(tmp_path):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir()
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(privado / 'piloto.sqlite3')}):
            with patch('users.management.commands.preparar_piloto_local.initialize_subscription', side_effect=RuntimeError('fallo de prueba')):
                with pytest.raises(RuntimeError):
                    call_command('preparar_piloto_local', correo_administrador='admin2@example.invalid', correo_cliente='cliente2@example.invalid', nombre_cliente='Cliente', inicio='2026-12-10')
            assert not (privado / 'accesos_iniciales.txt').exists()
            assert not get_user_model().objects.filter(email='cliente2@example.invalid').exists()
