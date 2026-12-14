import json
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from plans.models import Exercise, TrainingPlan, WorkoutDay


@pytest.mark.django_db
def test_solo_anade_imagen_sin_publicar_ni_sobrescribir(tmp_path, admin_user, member_profile):
    plan = TrainingPlan.objects.create(
        member=member_profile, trainer=admin_user, name='Rutina personal - borrador privado',
        status='draft', is_active=False, start_date=timezone.localdate(),
    )
    dia = WorkoutDay.objects.create(plan=plan, name='Día', day_label='A')
    ejercicio = Exercise.objects.create(
        workout_day=dia, name='Elevaciones de talón', muscle_group='full_body',
        sets=4, reps_range='8-10',
    )
    archivo = tmp_path / 'referencia.json'
    archivo.write_text(json.dumps([{'name': ejercicio.name, 'imagen_referencia_url': 'https://example.invalid/smith.png'}]))
    opciones = {'correo_dueno': admin_user.email, 'correo_cliente': member_profile.user.email, 'referencias': str(archivo)}
    call_command('completar_talones_smith', **opciones)
    ejercicio.refresh_from_db()
    assert not ejercicio.imagen_referencia_url
    with patch('users.management.commands.completar_talones_smith.entorno_publico_valido', return_value=True):
        call_command('completar_talones_smith', **opciones, aplicar=True)
        with pytest.raises(CommandError, match='Ya existe una referencia'):
            call_command('completar_talones_smith', **opciones, aplicar=True)
    ejercicio.refresh_from_db()
    plan.refresh_from_db()
    assert ejercicio.imagen_referencia_url == 'https://example.invalid/smith.png'
    assert ejercicio.sets == 4 and ejercicio.reps_range == '8-10'
    assert plan.status == 'draft' and not plan.is_active
