from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from billing.models import PaymentRecord
from plans.models import PlantillaDiaEntrenamiento, PlantillaEjercicio, PlantillaEntrenamiento, TrainingPlan
from users.casos_muestra import crear_casos_muestra
from users.models import AuditLog


def preparar_plantilla(admin_user):
    plantilla = PlantillaEntrenamiento.objects.create(
        trainer=admin_user, nombre='Gimnasio · Empuje, tirón y piernas', esta_activa=True, es_compartida=True,
    )
    dia = PlantillaDiaEntrenamiento.objects.create(plantilla=plantilla, nombre='Empuje', etiqueta_dia='A')
    PlantillaEjercicio.objects.create(
        dia=dia, nombre='Press', grupo_muscular='chest', series=3,
        rango_repeticiones='8-10', imagen_referencia_url='https://example.invalid/press.jpg',
    )


@pytest.mark.django_db
def test_asigna_solo_a_clientes_ficticios_vigentes_sin_cambiar_pagos(admin_user):
    crear_casos_muestra()
    preparar_plantilla(admin_user)
    pagos_antes = list(PaymentRecord.objects.order_by('pk').values())
    salida = StringIO()
    call_command('asignar_rutinas_muestra', correo_dueno=admin_user.email, stdout=salida)
    assert 'Vista previa' in salida.getvalue()
    assert not TrainingPlan.objects.exists()
    with patch('users.management.commands.asignar_rutinas_muestra.entorno_publico_valido', return_value=True):
        call_command('asignar_rutinas_muestra', correo_dueno=admin_user.email, aplicar=True)
        assert TrainingPlan.objects.filter(status='active', is_active=True).count() == 4
        assert all(plan.member.trainer_asignado_id == plan.trainer_id for plan in TrainingPlan.objects.select_related('member'))
        assert AuditLog.objects.filter(user=admin_user, action_type='asignar_rutinas_muestra').count() == 1
        with pytest.raises(CommandError, match='ya tiene rutina'):
            call_command('asignar_rutinas_muestra', correo_dueno=admin_user.email, aplicar=True)
    assert list(PaymentRecord.objects.order_by('pk').values()) == pagos_antes


@pytest.mark.django_db
def test_fallo_de_publicacion_revierte_todas_las_rutinas(admin_user):
    crear_casos_muestra()
    preparar_plantilla(admin_user)
    with patch('users.management.commands.asignar_rutinas_muestra.entorno_publico_valido', return_value=True):
        with patch('plans.views.assert_ejercicios_con_referencia', side_effect=RuntimeError('fallo')):
            with pytest.raises(RuntimeError, match='fallo'):
                call_command('asignar_rutinas_muestra', correo_dueno=admin_user.email, aplicar=True)
    assert not TrainingPlan.objects.exists()
    assert not AuditLog.objects.filter(action_type='asignar_rutinas_muestra').exists()
