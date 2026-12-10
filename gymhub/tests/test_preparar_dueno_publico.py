from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import override_settings


@pytest.mark.django_db
def test_vista_previa_y_guardas_no_crean_cuentas(tmp_path):
    correo = 'dueno@example.invalid'
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        call_command('preparar_dueno_publico', correo=correo)
        with pytest.raises(CommandError, match='PostgreSQL'):
            call_command('preparar_dueno_publico', correo=correo, aplicar=True)
    assert not get_user_model().objects.filter(email=correo).exists()


@pytest.mark.django_db
def test_crea_cuenta_con_clave_privada_sin_alterar_admin_existente(tmp_path, admin_user):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir(mode=0o700)
    correo = 'dueno@example.invalid'
    contraseña_original = admin_user.password
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch.object(connection, 'vendor', 'postgresql'):
            call_command('preparar_dueno_publico', correo=correo, aplicar=True)
            archivo = privado / 'acceso_dueno_publico.txt'
            assert archivo.stat().st_mode & 0o777 == 0o600
            lineas = archivo.read_text(encoding='utf-8').splitlines()
            cuenta = get_user_model().objects.get(email=correo)
            assert cuenta.is_staff and cuenta.requiere_cambio_contrasena
            assert cuenta.check_password(lineas[1])
            with pytest.raises(CommandError, match='ya existe'):
                call_command('preparar_dueno_publico', correo=correo, aplicar=True)
    admin_user.refresh_from_db()
    assert admin_user.is_active and admin_user.password == contraseña_original


@pytest.mark.django_db
def test_error_de_creacion_revierte_y_borra_credencial(tmp_path):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir(mode=0o700)
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch.object(connection, 'vendor', 'postgresql'):
            with patch.object(get_user_model().objects, 'create_user', side_effect=RuntimeError('fallo')):
                with pytest.raises(RuntimeError):
                    call_command('preparar_dueno_publico', correo='dueno@example.invalid', aplicar=True)
    assert not (privado / 'acceso_dueno_publico.txt').exists()
    assert not get_user_model().objects.filter(email='dueno@example.invalid').exists()
