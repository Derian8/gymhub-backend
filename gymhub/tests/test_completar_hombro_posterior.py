import json
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from plans.models import Exercise, TrainingPlan, WorkoutDay


@pytest.mark.django_db
def test_dos_dias_sin_sobrescribir_ni_publicar(tmp_path, admin_user, member_profile):
    plan = TrainingPlan.objects.create(
        member=member_profile, trainer=admin_user, name='Rutina personal - borrador privado',
        status='draft', is_active=False, start_date=timezone.localdate(),
    )
    for etiqueta in ('A', 'B'):
        dia = WorkoutDay.objects.create(plan=plan, name='Día', day_label=etiqueta)
        Exercise.objects.create(workout_day=dia, name='Extensión posterior de hombro en máquina',
                                muscle_group='full_body', sets=4, reps_range='8-10')
    archivo = tmp_path / 'referencias.json'
    archivo.write_text(json.dumps([{'name': 'Extensión posterior de hombro en máquina',
                                    'imagen_referencia_url': 'https://example.invalid/imagen.png'}]))
    opciones = {'correo_dueno': admin_user.email, 'correo_cliente': member_profile.user.email, 'referencias': str(archivo)}
    call_command('completar_hombro_posterior', **opciones)
    assert not Exercise.objects.filter(workout_day__plan=plan, imagen_referencia_url__gt='').exists()
    with patch('users.management.commands.completar_hombro_posterior.entorno_publico_valido', return_value=True):
        call_command('completar_hombro_posterior', **opciones, aplicar=True)
        with pytest.raises(CommandError, match='Ya existe una referencia'):
            call_command('completar_hombro_posterior', **opciones, aplicar=True)
    plan.refresh_from_db()
    assert Exercise.objects.filter(workout_day__plan=plan, imagen_referencia_url__gt='').count() == 2
    assert plan.status == 'draft' and not plan.is_active
