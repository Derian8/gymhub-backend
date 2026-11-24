from io import StringIO
import json

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command

from plans.biblioteca_gimnasio import EJERCICIOS, RUTINAS, cargar_biblioteca
from plans.models import CatalogoEjercicio, PlantillaEjercicio, PlantillaEntrenamiento, TrainingPlan


pytestmark = pytest.mark.django_db


@pytest.fixture
def catalogo_gimnasio():
    return {
        clave: CatalogoEjercicio.objects.update_or_create(
            identificador_origen=identificador,
            defaults={
                'nombre': nombre, 'grupo_muscular_plan': grupo,
                'instrucciones_es': 'Controlá el movimiento.',
                'imagen_url': 'https://ejemplo.test/referencia.webp',
                'video_url': '', 'animacion_url': '', 'esta_activo': True,
            },
        )[0]
        for clave, (identificador, nombre, grupo) in EJERCICIOS.items()
    }


def test_previsualizacion_no_crea_rutinas(admin_user, catalogo_gimnasio):
    salida = StringIO()
    call_command('cargar_rutinas_gimnasio', administrador=admin_user.email, stdout=salida)
    assert 'previsualizacion' in salida.getvalue()
    assert PlantillaEntrenamiento.objects.count() == 0


def test_crea_ocho_rutinas_con_bloques_y_prescripciones_validas(admin_user, catalogo_gimnasio):
    resultado = cargar_biblioteca(admin_user, activar_completas=True)
    assert resultado['creadas'] == 8
    assert sum(r['bloques'] for r in resultado['rutinas']) == 16
    assert not PlantillaEntrenamiento.objects.filter(esta_activa=True).exists()
    assert not PlantillaEntrenamiento.objects.filter(disponible_clientes=True).exists()
    assert TrainingPlan.objects.count() == 0
    for rutina in PlantillaEntrenamiento.objects.prefetch_related('dias__ejercicios'):
        assert rutina.modo_ejecucion == 'cycle'
        for dia in rutina.dias.all():
            assert dia.dia_semana is None
            for ejercicio in dia.ejercicios.all():
                ejercicio.full_clean()
                assert ejercicio.peso_sugerido_kg is None
                if ejercicio.tipo_ejercicio == 'timed':
                    assert not ejercicio.rango_repeticiones
                    assert ejercicio.duracion_trabajo_segundos > 0
    lateral = PlantillaEjercicio.objects.filter(nombre='Plancha lateral').first()
    assert lateral.series == 4
    assert 'por lado' in lateral.notas_tecnicas


def test_segunda_carga_conserva_ediciones_y_no_duplica(admin_user, catalogo_gimnasio):
    cargar_biblioteca(admin_user)
    rutina = PlantillaEntrenamiento.objects.get(nombre=RUTINAS[0]['nombre'])
    rutina.descripcion = 'Edición manual del instructor'
    rutina.save(update_fields=['descripcion'])
    cantidad = PlantillaEjercicio.objects.count()
    resultado = cargar_biblioteca(admin_user, activar_completas=True)
    rutina.refresh_from_db()
    assert resultado['creadas'] == 0
    assert resultado['conservadas'] == 8
    assert rutina.descripcion == 'Edición manual del instructor'
    assert PlantillaEjercicio.objects.count() == cantidad


def test_solo_activa_rutinas_con_ambos_medios(admin_user, catalogo_gimnasio):
    CatalogoEjercicio.objects.update(
        video_url='https://www.youtube.com/watch?v=abcdefghijk',
        animacion_url='https://ejemplo.test/movimiento.webp',
    )
    # Un solo ejercicio incompleto mantiene inactivos todos los bloques que lo usan.
    incompleto = catalogo_gimnasio['prensa']
    incompleto.animacion_url = ''
    incompleto.save(update_fields=['animacion_url'])
    cargar_biblioteca(admin_user, activar_completas=True)
    assert PlantillaEntrenamiento.objects.get(nombre='Gimnasio · Empuje').disponible_clientes
    assert not PlantillaEntrenamiento.objects.get(nombre='Gimnasio · Piernas').esta_activa
    assert PlantillaEntrenamiento.objects.filter(disponible_clientes=True).count() == 3
    incompleto.refresh_from_db()
    assert not incompleto.animacion_url


def test_rechaza_catalogo_incompleto_sin_escrituras(admin_user, catalogo_gimnasio):
    catalogo_gimnasio['prensa'].delete()
    with pytest.raises(ValidationError, match='leg-press'):
        cargar_biblioteca(admin_user)
    assert not PlantillaEntrenamiento.objects.exists()


def test_rechaza_propietario_sin_permiso(admin_user, catalogo_gimnasio):
    admin_user.is_staff = False
    with pytest.raises(ValidationError, match='administrador'):
        cargar_biblioteca(admin_user)
    assert not PlantillaEntrenamiento.objects.exists()


def test_completar_medios_conserva_video_preexistente_y_creditos(admin_user, catalogo_gimnasio, mocker):
    ejercicio = catalogo_gimnasio['prensa']
    ejercicio.video_url = 'https://www.youtube.com/watch?v=abcdefghijk'
    ejercicio.atribucion_media = 'Crédito de la imagen original'
    ejercicio.save(update_fields=['video_url', 'atribucion_media'])
    mocker.patch('plans.biblioteca_gimnasio.Path.read_text', return_value=json.dumps([{
        'identificador': ejercicio.identificador_origen,
        'video': 'https://www.pulsocr.me/ejercicios-gimnasio/leg-press.mp4',
        'animacion': 'https://www.pulsocr.me/ejercicios-gimnasio/leg-press.webp',
    }]))
    cargar_biblioteca(admin_user, completar_medios=True)
    ejercicio.refresh_from_db()
    assert ejercicio.video_url == 'https://www.youtube.com/watch?v=abcdefghijk'
    assert ejercicio.animacion_url.endswith('/leg-press.webp')
    assert ejercicio.atribucion_media == 'Crédito de la imagen original'
