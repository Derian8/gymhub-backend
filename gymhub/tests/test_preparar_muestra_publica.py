from io import StringIO
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from billing.models import PaymentRecord
from users.models import AuditLog


def preparar_directorio(tmp_path):
    directorio = tmp_path / '.piloto_privado'
    directorio.mkdir(mode=0o700)
    return directorio / 'accesos_entrenadores_muestra_publica.txt'


@pytest.mark.django_db
def test_vista_previa_no_escribe_y_detecta_colisiones(admin_user):
    salida = StringIO()
    call_command('preparar_muestra_publica', correo_dueno=admin_user.email, stdout=salida)
    assert 'Vista previa' in salida.getvalue()
    assert not get_user_model().objects.filter(username__startswith='piloto_ficticio_').exists()
    get_user_model().objects.create_user(username='existente', email='PILOTO_FICTICIO_CLIENTE_01@example.invalid')
    with pytest.raises(CommandError, match='identificadores'):
        call_command('preparar_muestra_publica', correo_dueno=admin_user.email)
    assert not PaymentRecord.objects.exists()


@pytest.mark.django_db
def test_creacion_transaccional_con_accesos_privados_y_sin_sobrescribir(tmp_path, admin_user, member_profile, mailoutbox):
    archivo = preparar_directorio(tmp_path)
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch('users.management.commands.preparar_muestra_publica.entorno_publico_valido', return_value=True):
            with pytest.raises(CommandError, match='protecciones'):
                call_command('preparar_muestra_publica', correo_dueno=admin_user.email, aplicar=True)
            assert not archivo.exists()
            call_command('preparar_muestra_publica', correo_dueno=admin_user.email,
                         aplicar=True, protecciones_publicadas=True)
            usuarios = get_user_model().objects.filter(username__startswith='piloto_ficticio_')
            assert usuarios.filter(role='trainer', requiere_cambio_contrasena=True).count() == 3
            assert usuarios.filter(role='member').count() == 10
            assert all(usuario.has_usable_password() for usuario in usuarios.filter(role='trainer'))
            assert all(not usuario.has_usable_password() for usuario in usuarios.filter(role='member'))
            assert PaymentRecord.objects.filter(schedule__member__user__in=usuarios).count() == 9
            assert not PaymentRecord.objects.filter(schedule__member=member_profile).exists()
            assert archivo.stat().st_mode & 0o077 == 0
            lineas = [linea for linea in archivo.read_text().splitlines() if linea]
            assert len(lineas) == 6
            for indice in range(0, len(lineas), 2):
                assert usuarios.get(email=lineas[indice]).check_password(lineas[indice + 1])
            assert not mailoutbox
            assert AuditLog.objects.filter(user=admin_user, action_type='crear_muestra_ficticia').count() == 1
            with pytest.raises(CommandError, match='identificadores'):
                call_command('preparar_muestra_publica', correo_dueno=admin_user.email,
                             aplicar=True, protecciones_publicadas=True)
            assert usuarios.count() == 13


@pytest.mark.django_db
def test_error_revierte_cuentas_pagos_y_archivo(tmp_path, admin_user):
    archivo = preparar_directorio(tmp_path)
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch('users.management.commands.preparar_muestra_publica.entorno_publico_valido', return_value=True):
            with patch('users.casos_muestra.PaymentRecord.objects.create', side_effect=RuntimeError('fallo')):
                with pytest.raises(RuntimeError, match='fallo'):
                    call_command('preparar_muestra_publica', correo_dueno=admin_user.email,
                                 aplicar=True, protecciones_publicadas=True)
    assert not archivo.exists()
    assert not get_user_model().objects.filter(username__startswith='piloto_ficticio_').exists()
    assert not PaymentRecord.objects.exists()
    assert not AuditLog.objects.filter(action_type='crear_muestra_ficticia').exists()


@pytest.mark.django_db
def test_no_aplica_en_base_de_pruebas(admin_user):
    with pytest.raises(CommandError, match='PostgreSQL'):
        call_command('preparar_muestra_publica', correo_dueno=admin_user.email,
                     aplicar=True, protecciones_publicadas=True)
