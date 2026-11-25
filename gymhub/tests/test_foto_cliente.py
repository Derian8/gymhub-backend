from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def almacenamiento_temporal(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)


def foto_prueba():
    contenido = BytesIO()
    Image.new('RGB', (32, 32), '#226655').save(contenido, 'PNG')
    return SimpleUploadedFile('perfil.png', contenido.getvalue(), content_type='image/png')


def test_cliente_carga_reemplaza_y_quita_su_foto(member_user):
    cliente = APIClient()
    cliente.force_authenticate(member_user)
    perfil = member_user.memberprofile
    antes = (perfil.membership_plan_id, perfil.is_active, perfil.trainer_asignado_id)
    ruta = f'/api/members/{perfil.pk}/foto/'
    for _ in range(2):
        respuesta = cliente.patch(ruta, {'photo': foto_prueba()}, format='multipart')
        assert respuesta.status_code == 200, respuesta.data
        assert respuesta.data['photo']
        perfil.refresh_from_db()
        assert perfil.photo.storage.exists(perfil.photo.name)
        assert (perfil.membership_plan_id, perfil.is_active, perfil.trainer_asignado_id) == antes
    assert cliente.delete(ruta).status_code == 200
    perfil.refresh_from_db()
    assert not perfil.photo


def test_cliente_no_puede_cambiar_foto_ajena(member_user):
    ajeno = User.objects.create_user(username='ajeno', email='ajeno@example.com')
    cliente = APIClient()
    cliente.force_authenticate(member_user)
    ruta = f'/api/members/{ajeno.memberprofile.pk}/foto/'
    assert cliente.patch(ruta, {'photo': foto_prueba()}, format='multipart').status_code == 404
    assert cliente.delete(ruta).status_code == 404
    ajeno.memberprofile.refresh_from_db()
    assert not ajeno.memberprofile.photo


def test_foto_no_permite_modificar_membresia(member_user):
    cliente = APIClient()
    cliente.force_authenticate(member_user)
    ruta = f'/api/members/{member_user.memberprofile.pk}/foto/'
    respuesta = cliente.patch(ruta, {'photo': foto_prueba(), 'is_active': False}, format='multipart')
    assert respuesta.status_code == 400
    member_user.memberprofile.refresh_from_db()
    assert member_user.memberprofile.is_active
    assert not member_user.memberprofile.photo


def test_foto_rechaza_archivos_invalidos_y_grandes(member_user):
    cliente = APIClient()
    cliente.force_authenticate(member_user)
    ruta = f'/api/members/{member_user.memberprofile.pk}/foto/'
    invalida = SimpleUploadedFile('foto.png', b'no es imagen', content_type='image/png')
    assert cliente.patch(ruta, {'photo': invalida}, format='multipart').status_code == 400
    grande = foto_prueba()
    grande.seek(0, 2)
    grande.file.write(b'0' * (2 * 1024 * 1024))
    grande.seek(0)
    respuesta = cliente.patch(ruta, {'photo': grande}, format='multipart')
    assert respuesta.status_code == 400
    assert '2 MB' in str(respuesta.data)
    assert cliente.patch(ruta, {}, format='multipart').status_code == 400


def test_foto_exige_autenticacion_y_permite_administrador(member_user, admin_client):
    ruta = f'/api/members/{member_user.memberprofile.pk}/foto/'
    assert APIClient().patch(ruta, {'photo': foto_prueba()}, format='multipart').status_code in (401, 403)
    assert admin_client.patch(ruta, {'photo': foto_prueba()}, format='multipart').status_code == 200
