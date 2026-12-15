import json
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from plans.models import Exercise, TrainingPlan, WorkoutDay


@pytest.mark.django_db
def test_agrega_video_sin_publicar_ni_sobrescribir(tmp_path, admin_user, member_profile):
    plan = TrainingPlan.objects.create(
        member=member_profile, trainer=admin_user, name='Rutina personal - borrador privado',
        status='draft', is_active=False, start_date=timezone.localdate(),
    )
    dia = WorkoutDay.objects.create(plan=plan, name='Día', day_label='A')
    ejercicio = Exercise.objects.create(
        workout_day=dia, name='Máquina de abdominales ABS FIT PRO',
        muscle_group='core', sets=4, reps_range='15-20',
    )
    archivo = tmp_path / 'referencia.json'
    archivo.write_text(json.dumps([{'name': ejercicio.name, 'video_url': 'https://www.youtube.com/watch?v=abcdefghijk'}]))
    opciones = {'correo_dueno': admin_user.email, 'correo_cliente': member_profile.user.email, 'referencias': str(archivo)}
    call_command('completar_abs_fit_pro', **opciones)
    ejercicio.refresh_from_db()
    assert not ejercicio.video_url
    with patch('users.management.commands.completar_abs_fit_pro.entorno_publico_valido', return_value=True):
        call_command('completar_abs_fit_pro', **opciones, aplicar=True)
        with pytest.raises(CommandError, match='Ya existe una referencia'):
            call_command('completar_abs_fit_pro', **opciones, aplicar=True)
    ejercicio.refresh_from_db()
    plan.refresh_from_db()
    assert ejercicio.video_url == 'https://www.youtube.com/watch?v=abcdefghijk'
    assert ejercicio.sets == 4 and ejercicio.reps_range == '15-20'
    assert plan.status == 'draft' and not plan.is_active
