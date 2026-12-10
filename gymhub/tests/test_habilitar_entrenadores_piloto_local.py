from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import override_settings


@pytest.mark.django_db
def test_accesos_solo_locales_privados_y_sin_sobrescribir(tmp_path):
    with pytest.raises(CommandError, match='solo funciona'):
        call_command('habilitar_entrenadores_piloto_local')
    privado = tmp_path / '.piloto_privado'
    privado.mkdir()
    usuarios = get_user_model()
    for numero in range(1, 4):
        nombre = f'piloto_ficticio_entrenador_{numero:02}'
        usuarios.objects.create_user(username=nombre, email=f'{nombre}@example.invalid', role='trainer')
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(privado / 'piloto.sqlite3')}):
            call_command('habilitar_entrenadores_piloto_local')
            archivo = privado / 'accesos_entrenadores_ficticios.txt'
            assert archivo.stat().st_mode & 0o777 == 0o600
            lineas = archivo.read_text(encoding='utf-8').splitlines()
            for posicion in range(0, 9, 3):
                usuario = usuarios.objects.get(email=lineas[posicion])
                assert usuario.check_password(lineas[posicion + 1])
                assert usuario.requiere_cambio_contrasena
                assert not usuario.is_staff
            with pytest.raises(CommandError, match='Ya existe'):
                call_command('habilitar_entrenadores_piloto_local')


@pytest.mark.django_db
def test_accesos_se_revierten_si_falta_un_entrenador(tmp_path):
    privado = tmp_path / '.piloto_privado'
    privado.mkdir()
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(privado / 'piloto.sqlite3')}):
            with pytest.raises(CommandError, match='no coinciden'):
                call_command('habilitar_entrenadores_piloto_local')
    assert not (privado / 'accesos_entrenadores_ficticios.txt').exists()
