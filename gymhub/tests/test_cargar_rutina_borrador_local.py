import io
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import override_settings

from plans.models import TrainingPlan


def transcripcion():
    def tabla(cantidad):
        return '\n'.join(f'| {i} | Ejercicio {i} | 4 | 8–10 | 20 lb por lado |' for i in range(1, cantidad + 1))
    return '\n'.join((f'## Lunes y viernes\n{tabla(9)}', f'## Martes\n{tabla(8)}', f'## Miércoles\n{tabla(12)}'))


@pytest.mark.django_db
def test_solo_piloto_local_y_transaccion_sin_duplicados(tmp_path, member_profile):
    with pytest.raises(CommandError, match='solo funciona'):
        call_command('cargar_rutina_borrador_local', correo_cliente=member_profile.user.email)
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(tmp_path / '.piloto_privado' / 'piloto.sqlite3')}):
            with patch('sys.stdin', io.StringIO(transcripcion())):
                call_command('cargar_rutina_borrador_local', correo_cliente=member_profile.user.email)
            plan = TrainingPlan.objects.get(member=member_profile)
            assert plan.status == 'draft' and not plan.is_active
            assert list(plan.workout_days.values_list('day_of_week', flat=True)) == ['mon', 'tue', 'wed', 'fri']
            ejercicio = plan.workout_days.first().exercises.first()
            assert ejercicio.weight_suggestion_unit == 'lb'
            assert ejercicio.weight_suggestion_kg == pytest.approx(20 * 0.45359237)
            assert ejercicio.technique_notes.endswith('20 lb por lado')
            with pytest.raises(CommandError, match='ya existe'):
                call_command('cargar_rutina_borrador_local', correo_cliente=member_profile.user.email)
            assert TrainingPlan.objects.filter(member=member_profile).count() == 1


@pytest.mark.django_db
def test_no_publica_plan_sin_demostracion(admin_client, member_profile, training_plan, mocker):
    mocker.patch('plans.views.assert_member_training_eligible')
    training_plan.status = 'draft'
    training_plan.save()
    for ejercicio in training_plan.workout_days.first().exercises.all():
        ejercicio.catalogo_ejercicio = None
        ejercicio.detalle_catalogo_asignado = {}
        ejercicio.imagen_referencia_url = ''
        ejercicio.video_url = ''
        ejercicio.save()
    respuesta = admin_client.post(f'/api/plans/{training_plan.id}/publish/', {}, format='json')
    assert respuesta.status_code == 400
    training_plan.refresh_from_db()
    assert training_plan.status == 'draft'


@pytest.mark.django_db
def test_referencia_local_no_sobrescribe_ni_modifica_planes_publicados(tmp_path, member_profile, training_plan):
    ejercicio = training_plan.workout_days.first().exercises.first()
    training_plan.name = 'Rutina personal - borrador privado'
    training_plan.status = 'draft'
    training_plan.save()
    datos = {'correo_cliente': member_profile.user.email, 'ejercicio': ejercicio.name,
             'imagen': 'https://example.invalid/muestra.jpg'}
    with pytest.raises(CommandError, match='solo funciona'):
        call_command('asignar_referencia_local', **datos)
    connection.ensure_connection()
    with override_settings(SETTINGS_MODULE='gymhub.settings_piloto_local', BASE_DIR=tmp_path, RESEND_HABILITADO=False):
        with patch.dict(connection.settings_dict, {'NAME': str(tmp_path / '.piloto_privado' / 'piloto.sqlite3')}):
            call_command('asignar_referencia_local', **datos)
            ejercicio.refresh_from_db()
            assert ejercicio.imagen_referencia_url == datos['imagen']
            with pytest.raises(CommandError, match='otra referencia'):
                call_command('asignar_referencia_local', **{**datos, 'imagen': 'https://example.invalid/otra.jpg'})
            ejercicio.refresh_from_db()
            assert ejercicio.imagen_referencia_url == datos['imagen']
            training_plan.status = 'active'
            training_plan.save()
            with pytest.raises(CommandError, match='No se encontró'):
                call_command('asignar_referencia_local', **datos)
