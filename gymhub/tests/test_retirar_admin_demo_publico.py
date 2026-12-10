from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import AuditLog


@pytest.mark.django_db
def test_desactiva_demo_solo_con_dueno_verificado_y_preserva_registros(tmp_path):
    usuarios = get_user_model()
    dueno = usuarios.objects.create_user(username='owner_demo_test', email='owner@example.invalid', role='admin', password='ClaveSegura#2026')
    demo = usuarios.objects.create_user(username='demo_publico_test', email='demo@example.invalid', role='admin', password='ClaveDemo#2026')
    otro = usuarios.objects.create_user(username='otro_admin_test', email='otro@example.invalid', role='admin')
    token = str(RefreshToken.for_user(demo).access_token)
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    privado = tmp_path / '.piloto_privado'
    privado.mkdir(mode=0o700)
    archivo = privado / 'acceso_dueno_publico.txt'
    archivo.write_text('owner@example.invalid\nClaveSegura#2026\n', encoding='utf-8')
    archivo.chmod(0o600)
    opciones = {'correo_dueno': dueno.email, 'correo_demo': demo.email}
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        call_command('retirar_admin_demo_publico', **opciones)
        demo.refresh_from_db()
        assert demo.is_active
        with pytest.raises(CommandError, match='PostgreSQL'):
            call_command('retirar_admin_demo_publico', **opciones, aplicar=True)
        with patch.object(connection, 'vendor', 'postgresql'):
            call_command('retirar_admin_demo_publico', **opciones, aplicar=True)
    demo.refresh_from_db()
    otro.refresh_from_db()
    assert not demo.is_active and otro.is_active
    assert usuarios.objects.filter(pk=demo.pk).exists()
    assert AuditLog.objects.filter(user=dueno, action_type='desactivar_administrador_demo', target_id=str(demo.pk)).exists()
    assert cliente.get('/auth/me/').status_code == 401


@pytest.mark.django_db
def test_no_desactiva_si_credencial_no_es_valida(tmp_path):
    usuarios = get_user_model()
    dueno = usuarios.objects.create_user(username='dueno_malo', email='dueno-malo@example.invalid', role='admin', password='ClaveCorrecta#1')
    demo = usuarios.objects.create_user(username='demo_no_modificar', email='demo-no-modificar@example.invalid', role='admin')
    privado = tmp_path / '.piloto_privado'
    privado.mkdir(mode=0o700)
    archivo = privado / 'acceso_dueno_publico.txt'
    archivo.write_text(f'{dueno.email}\nclave-incorrecta\n', encoding='utf-8')
    archivo.chmod(0o600)
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch.object(connection, 'vendor', 'postgresql'):
            with pytest.raises(CommandError, match='verificar'):
                call_command('retirar_admin_demo_publico', correo_dueno=dueno.email, correo_demo=demo.email, aplicar=True)
    demo.refresh_from_db()
    assert demo.is_active
