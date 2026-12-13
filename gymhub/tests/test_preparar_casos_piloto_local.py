from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import override_settings

from billing.models import MemberSubscription, PaymentRecord
from billing.services import membership_access


@pytest.mark.django_db
def test_casos_solo_en_piloto_y_sin_sobrescribir(tmp_path, member_profile):
    with pytest.raises(CommandError, match='solo funciona'):
        call_command('preparar_casos_piloto_local')
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(tmp_path / '.piloto_privado' / 'piloto.sqlite3')}):
            call_command('preparar_casos_piloto_local')
            usuarios = get_user_model().objects.filter(email__endswith='@example.invalid')
            assert usuarios.filter(role='trainer').count() == 3
            assert usuarios.filter(role='member').count() == 10
            assert all(not usuario.has_usable_password() for usuario in usuarios)
            assert MemberSubscription.objects.filter(member__user__in=usuarios).count() == 9
            assert PaymentRecord.objects.filter(schedule__member__user__in=usuarios, status='paid').count() == 4
            clientes = list(usuarios.filter(role='member').select_related('memberprofile'))
            accesos = [membership_access(usuario.memberprofile) for usuario in clientes]
            assert sum(acceso['allowed'] for acceso in accesos) == 4
            assert sum(acceso['reason'] == 'payment_overdue' for acceso in accesos) == 2
            assert sum(acceso['reason'] == 'payment_required' for acceso in accesos) == 3
            assert sum(acceso['reason'] == 'no_membership' for acceso in accesos) == 1
            assert len({usuario.memberprofile.trainer_asignado_id for usuario in clientes}) == 3
            assert not MemberSubscription.objects.filter(member=member_profile).exists()
            with pytest.raises(CommandError, match='Ya existen'):
                call_command('preparar_casos_piloto_local')
            assert usuarios.count() == 13


@pytest.mark.django_db
def test_fallo_revierte_todos_los_casos(tmp_path):
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(tmp_path / '.piloto_privado' / 'piloto.sqlite3')}):
            with patch('users.casos_muestra.PaymentRecord.objects.create', side_effect=RuntimeError('fallo')):
                with pytest.raises(RuntimeError):
                    call_command('preparar_casos_piloto_local')
            assert not get_user_model().objects.filter(username__startswith='piloto_ficticio_').exists()


@pytest.mark.django_db
def test_colision_de_correo_sin_distinguir_mayusculas_no_cambia_datos(tmp_path):
    usuario = get_user_model().objects.create_user(
        username='cuenta_existente', email='PILOTO_FICTICIO_CLIENTE_01@example.invalid',
    )
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(tmp_path / '.piloto_privado' / 'piloto.sqlite3')}):
            with pytest.raises(CommandError, match='Ya existen'):
                call_command('preparar_casos_piloto_local')
    usuario.refresh_from_db()
    assert usuario.username == 'cuenta_existente'
    assert not get_user_model().objects.filter(username__startswith='piloto_ficticio_').exists()
    assert not PaymentRecord.objects.exists()
