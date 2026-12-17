from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from attendance.models import Attendance
from billing.models import PaymentRecord
from plans.models import PlantillaDiaEntrenamiento, PlantillaEjercicio, PlantillaEntrenamiento, TrainingPlan
from progress.models import WorkoutSession
from users.casos_muestra import crear_casos_muestra
from users.management.commands.diversificar_rutinas_muestra import RUTINA_LIBRE, VARIANTES
from users.models import AuditLog


def preparar_plantilla(administrador, nombre, cantidad_dias, cantidad_ejercicios, activa):
    plantilla = PlantillaEntrenamiento.objects.create(
        trainer=administrador, nombre=nombre, esta_activa=activa, es_compartida=True,
        disponible_clientes=False, dias_por_semana_sugeridos=cantidad_dias,
    )
    for indice in range(cantidad_dias):
        dia = PlantillaDiaEntrenamiento.objects.create(
            plantilla=plantilla, nombre=f'Bloque {indice + 1}',
            etiqueta_dia=chr(65 + indice), orden=indice,
        )
        for orden in range(cantidad_ejercicios // cantidad_dias + int(indice < cantidad_ejercicios % cantidad_dias)):
            PlantillaEjercicio.objects.create(
                dia=dia, nombre=f'Ejercicio {indice}-{orden}', grupo_muscular='chest',
                series=3, rango_repeticiones='8-10', orden=orden,
                imagen_referencia_url='https://example.invalid/ejercicio.jpg',
            )
    return plantilla


def preparar_muestra(administrador):
    crear_casos_muestra()
    original = preparar_plantilla(administrador, RUTINA_LIBRE, 3, 17, True)
    variantes = {
        nombre: preparar_plantilla(administrador, nombre, dias, ejercicios, False)
        for nombre, dias, ejercicios in VARIANTES.values()
    }
    with patch('users.management.commands.asignar_rutinas_muestra.entorno_publico_valido', return_value=True):
        call_command('asignar_rutinas_muestra', correo_dueno=administrador.email, aplicar=True, stdout=StringIO())
    return original, variantes


@pytest.mark.django_db
def test_diversifica_solo_muestra_y_conserva_cobros_e_historial(admin_user):
    original, variantes = preparar_muestra(admin_user)
    pagos_antes = list(PaymentRecord.objects.order_by('pk').values())
    anteriores = list(TrainingPlan.objects.order_by('pk').values_list('pk', flat=True))
    salida = StringIO()
    call_command('diversificar_rutinas_muestra', correo_dueno=admin_user.email, stdout=salida)
    assert 'Vista previa' in salida.getvalue()
    assert not original.disponible_clientes

    with patch('users.management.commands.diversificar_rutinas_muestra.entorno_publico_valido', return_value=True):
        call_command('diversificar_rutinas_muestra', correo_dueno=admin_user.email, aplicar=True, stdout=StringIO())
        with pytest.raises(CommandError, match='rutina actual'):
            call_command('diversificar_rutinas_muestra', correo_dueno=admin_user.email, aplicar=True)

    original.refresh_from_db()
    assert original.disponible_clientes
    assert all(plantilla.__class__.objects.get(pk=plantilla.pk).esta_activa for plantilla in variantes.values())
    activos = TrainingPlan.objects.filter(status='active', is_active=True)
    assert activos.count() == 4
    assert set(activos.values_list('plantilla_origen_id', flat=True)) == {original.pk, *(p.pk for p in variantes.values())}
    assert TrainingPlan.objects.filter(pk__in=anteriores, status='finished', is_active=False).count() == 3
    assert list(PaymentRecord.objects.order_by('pk').values()) == pagos_antes
    assert not Attendance.objects.exists()
    assert not WorkoutSession.objects.exists()
    assert AuditLog.objects.filter(action_type='diversificar_rutinas_muestra').count() == 1


@pytest.mark.django_db
def test_fallo_de_publicacion_revierte_variantes_y_disponibilidad(admin_user):
    original, variantes = preparar_muestra(admin_user)
    with patch('users.management.commands.diversificar_rutinas_muestra.entorno_publico_valido', return_value=True):
        with patch('plans.views.assert_ejercicios_con_referencia', side_effect=RuntimeError('fallo')):
            with pytest.raises(RuntimeError, match='fallo'):
                call_command('diversificar_rutinas_muestra', correo_dueno=admin_user.email, aplicar=True)
    original.refresh_from_db()
    assert not original.disponible_clientes
    assert all(not plantilla.__class__.objects.get(pk=plantilla.pk).esta_activa for plantilla in variantes.values())
    assert TrainingPlan.objects.count() == 4
    assert TrainingPlan.objects.filter(status='active', is_active=True).count() == 4
    assert not AuditLog.objects.filter(action_type='diversificar_rutinas_muestra').exists()
