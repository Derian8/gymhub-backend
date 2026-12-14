import json
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from django.utils import timezone

from plans.models import Exercise, TrainingPlan, WorkoutDay
from users.models import AuditLog


@pytest.mark.django_db
def test_completa_solo_referencias_confirmadas_y_no_publica(tmp_path, admin_user, member_profile):
    plan = TrainingPlan.objects.create(
        member=member_profile, trainer=admin_user, name='Rutina personal - borrador privado',
        status='draft', is_active=False, start_date=timezone.localdate(),
    )
    dia = WorkoutDay.objects.create(plan=plan, name='Día', day_label='A')
    nombres = ['Extensión tras nuca', 'Extensión tras nuca',
               'Elevación de piernas', 'Sentadilla con barra libre']
    for nombre in nombres:
        Exercise.objects.create(workout_day=dia, name=nombre, muscle_group='full_body', sets=4, reps_range='8-10')
    archivo = tmp_path / 'referencias.json'
    archivo.write_text(json.dumps([{'name': n, 'imagen_referencia_url': 'https://example.invalid/imagen.jpg'} for n in dict.fromkeys(nombres)]))
    opciones = {'correo_dueno': admin_user.email, 'correo_cliente': member_profile.user.email, 'referencias': str(archivo)}
    call_command('completar_variantes_personales', **opciones)
    assert not Exercise.objects.filter(workout_day__plan=plan, imagen_referencia_url__gt='').exists()
    with override_settings(DEBUG=False):
        with patch('users.management.commands.completar_variantes_personales.entorno_publico_valido', return_value=True):
            call_command('completar_variantes_personales', **opciones, aplicar=True)
            with pytest.raises(CommandError, match='Ya existe una referencia'):
                call_command('completar_variantes_personales', **opciones, aplicar=True)
    plan.refresh_from_db()
    assert plan.status == 'draft' and not plan.is_active
    assert Exercise.objects.filter(workout_day__plan=plan, imagen_referencia_url__gt='').count() == 4
    assert AuditLog.objects.filter(user=admin_user, action_type='completar_variantes_personales').count() == 1


@pytest.mark.django_db
def test_referencia_insegura_rechaza_toda_la_operacion(tmp_path, admin_user, member_profile):
    archivo = tmp_path / 'referencias.json'
    archivo.write_text(json.dumps([
        {'name': 'Extensión tras nuca', 'imagen_referencia_url': 'http://example.invalid/inseguro.jpg'},
        {'name': 'Curl de pierna', 'imagen_referencia_url': 'https://example.invalid/imagen.jpg'},
    ]))
    with pytest.raises(CommandError, match='HTTPS'):
        call_command('completar_variantes_personales', correo_dueno=admin_user.email,
                     correo_cliente=member_profile.user.email, referencias=str(archivo), aplicar=True)
    assert not AuditLog.objects.filter(action_type='completar_variantes_personales').exists()
