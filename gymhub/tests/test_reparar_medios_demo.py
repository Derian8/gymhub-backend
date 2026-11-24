"""La reparación solo completa medios y puede repetirse sin perder progreso."""
from copy import deepcopy

import pytest
from django.core.management import call_command
from django.utils import timezone

from plans.models import CatalogoEjercicio, Exercise, TrainingPlan, WorkoutDay
from progress.models import WorkoutSession
from users.medios_demo import miniatura_youtube, reparar_medios_demo
from users.models import User

pytestmark = pytest.mark.django_db


def preparar(administrador, correo='principal@example.com'):
    usuario = User.objects.create_user(username=correo, email=correo, role='member')
    perfil = usuario.memberprofile
    perfil.trainer_asignado = administrador
    perfil.save()
    plan = TrainingPlan.objects.create(
        member=perfil, trainer=administrador, name='Demo', start_date=timezone.localdate(),
    )
    dia = WorkoutDay.objects.create(plan=plan, name='A', day_label='A')
    ejercicio = Exercise.objects.create(
        workout_day=dia, name='Sentadilla a banco', sets=3,
        reps_range='8-12', rest_seconds=75,
    )
    return perfil, ejercicio


def test_reparacion_conserva_prescripcion_progreso_medios_manuales_y_ajenos(admin_user):
    perfil, ejercicio = preparar(admin_user)
    ajeno, ejercicio_ajeno = preparar(admin_user, 'ajeno@example.com')
    manual = Exercise.objects.create(
        workout_day=ejercicio.workout_day, name='Plancha', sets=2,
        reps_range='8', imagen_referencia_url='https://example.com/manual.webp',
        video_url='https://youtu.be/abcdefghijk',
        detalle_catalogo_asignado={'id': 99999, 'nombre': 'Personalizado'},
    )
    estado = {'indice': 0, 'serie': 2, 'revision': 7, 'decisiones': ['realizada']}
    congelada = {
        'id': ejercicio.pk, 'name': ejercicio.name, 'sets': 3,
        'reps_range': '8-12', 'rest_seconds': 75,
        'imagen_visual_url': '', 'catalogo_detalle': None,
    }
    sesion = WorkoutSession.objects.create(
        member=perfil, workout_day=ejercicio.workout_day,
        detalle_iniciado={'prescripcion': [congelada]}, progreso_guiado=estado,
    )
    inicial_ajeno = Exercise.objects.filter(pk=ejercicio_ajeno.pk).values().get()
    inicial_manual = Exercise.objects.filter(pk=manual.pk).values().get()
    resumen = reparar_medios_demo(admin_user, [perfil])
    assert resumen['ejercicios'] == 1
    ejercicio.refresh_from_db()
    assert ejercicio.catalogo_ejercicio.identificador_origen == 'demo:sentadilla-banco'
    assert ejercicio.detalle_catalogo_asignado['video_url']
    assert (ejercicio.sets, ejercicio.reps_range, ejercicio.rest_seconds) == (3, '8-12', 75)
    sesion.refresh_from_db()
    assert sesion.progreso_guiado == estado
    reparada = sesion.detalle_iniciado['prescripcion'][0]
    for campo in ['id', 'name', 'sets', 'reps_range', 'rest_seconds']:
        assert reparada[campo] == congelada[campo]
    assert reparada['imagen_visual_url']
    assert reparada['catalogo_detalle']['video_url']
    assert Exercise.objects.filter(pk=ejercicio_ajeno.pk).values().get() == inicial_ajeno
    assert Exercise.objects.filter(pk=manual.pk).values().get() == inicial_manual
    assert reparar_medios_demo(admin_user, [perfil]) == {
        'ejercicios': 0, 'plantillas': 0, 'sesiones': 0,
    }


def test_miniaturas_interval_timer_no_se_presentan_como_animacion(admin_user):
    ficha = CatalogoEjercicio.objects.create(
        identificador_origen='interval-timer:bird-dog', nombre='Bird Dog',
        video_url='https://www.youtube.com/watch?v=RJi-QuhWG-k',
        atribucion_media='Crédito original',
    )
    reparar_medios_demo(admin_user, [])
    ficha.refresh_from_db()
    assert ficha.imagen_url == 'https://i.ytimg.com/vi/RJi-QuhWG-k/hqdefault.jpg'
    assert ficha.animacion_url == ''
    assert ficha.atribucion_media == 'Crédito original'


def test_vista_previa_revierte_todos_los_cambios_y_aplicacion_respalda(admin_user, tmp_path):
    perfil, ejercicio = preparar(admin_user)
    antes = deepcopy(Exercise.objects.get(pk=ejercicio.pk).__dict__)
    opciones = {'administrador': admin_user.email, 'cliente': perfil.user.email}
    call_command('reparar_medios_demo', **opciones)
    ejercicio.refresh_from_db()
    assert ejercicio.catalogo_ejercicio_id is None
    assert not CatalogoEjercicio.objects.filter(identificador_origen__startswith='demo:').exists()
    respaldo = tmp_path / 'respaldo.json'
    call_command('reparar_medios_demo', aplicar=True, respaldo=str(respaldo), **opciones)
    ejercicio.refresh_from_db()
    assert ejercicio.catalogo_ejercicio_id
    assert 'plans.exercise' in respaldo.read_text()
    assert ejercicio.sets == antes['sets']


@pytest.mark.parametrize('valor', [
    'https://evil.test/?v=abcdefghijk', 'javascript:alert(1)',
    'http://youtu.be/abcdefghijk', 'https://youtu.be/corto',
])
def test_miniatura_rechaza_fuentes_invalidas(valor):
    assert miniatura_youtube(valor) == ''
