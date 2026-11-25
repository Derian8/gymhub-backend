"""Referencias multimedia explícitas del demo, sin cambiar su prescripción."""
import re
from copy import deepcopy
from urllib.parse import parse_qs, urlparse

from django.db import transaction

from plans.models import CatalogoEjercicio, Exercise, PlantillaEjercicio
from plans.serializers import CatalogoEjercicioSerializer
from progress.models import WorkoutSession


# Nombre del demo: identificador estable, video adicional y autor del video.
# Los videos se reproducen desde YouTube; no se copian sus archivos.
REFERENCIAS = {
    'Sentadilla a banco': ('demo:sentadilla-banco', '7SlRu9WtUOY', 'TrackActive'),
    'Remo con mancuerna': ('single-arm-db-row', 'DmUX88nWClo', 'NASM'),
    'Press de pecho con mancuernas': ('db-bench-press', '', ''),
    'Puente de glúteos': ('glute-bridge', 'Z3cY3d3BBo4', 'NASM'),
    'Zancada asistida': ('demo:zancada-asistida', 'nXgZ0smNacE', 'Get Strong with Emily'),
    'Jalón al pecho': ('lat-pulldown', '', ''),
    'Press de hombros': ('dumbbell-shoulder-press', 'qEwKCR5JCog', 'ScottHermanFitness'),
    'Plancha': ('plank', '', ''),
    'Peso muerto con mancuernas': ('dumbbell-deadlift', 'GhznLtVRBNw', 'That Fit Friend'),
    'Remo sentado': ('gymhub-base:remo', '', ''),
    'Flexiones inclinadas': ('incline-push-ups', '0JUrOH--Kdk', 'NASM'),
    'Elevación de talones': ('bodyweight-calf-raise', 'Km0QS46bTEA', 'Balance In Motion'),
    'Marcha en el lugar': ('demo:marcha-lugar', 'u1gmWFvEluM', 'Margaret Martin, Physical Therapist'),
    'Sentadilla sin peso': ('bodyweight-squat', 'PiEtHBWixhk', 'Leap Fitness'),
    'Plancha lateral': ('side-plank', '', ''),
    'Movilidad de hombros': ('demo:movilidad-hombros', 'jDbfuzfdVHM', 'AskDoctorJo'),
    'Movilidad de cadera': ('demo:movilidad-cadera', '4-OTUubpEMU', 'Leap Fitness'),
    'Respiración diafragmática': ('demo:respiracion-diafragmatica', 'CW9s6fJ3SPM', 'Midlands Partnership University NHS FT'),
}
CAMPOS_MEDIOS = ('imagen_url', 'animacion_url', 'video_url', 'atribucion_media')


def miniatura_youtube(valor):
    direccion = urlparse(valor or '')
    if direccion.scheme != 'https':
        return ''
    if direccion.hostname in ('youtube.com', 'www.youtube.com'):
        identificador = parse_qs(direccion.query).get('v', [''])[0]
    elif direccion.hostname == 'youtu.be':
        identificador = direccion.path.lstrip('/')
    else:
        return ''
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', identificador):
        return ''
    return f'https://i.ytimg.com/vi/{identificador}/hqdefault.jpg'


@transaction.atomic
def completar_catalogo_demo():
    fichas = {}
    existentes = {
        ficha.identificador_origen: ficha
        for ficha in CatalogoEjercicio.objects.select_for_update().filter(
            identificador_origen__in=[valor[0] for valor in REFERENCIAS.values()],
        )
    }
    for nombre, (identificador, video, autor) in REFERENCIAS.items():
        ficha = existentes.get(identificador)
        if ficha is None and identificador.startswith('demo:'):
            ficha = CatalogoEjercicio.objects.create(
                identificador_origen=identificador, nombre=nombre,
                version_origen='Pulso/demo-medios-1', es_catalogo_base=True,
            )
        if ficha is None:
            continue
        cambios = []
        if video and not ficha.video_url:
            ficha.video_url = f'https://www.youtube.com/watch?v={video}'
            cambios.append('video_url')
            credito = f'Video: {autor} · {ficha.video_url}'
            ficha.atribucion_media = '\n'.join(filter(None, [ficha.atribucion_media, credito]))
            cambios.append('atribucion_media')
        if not ficha.imagen_url and not ficha.animacion_url:
            miniatura = miniatura_youtube(ficha.video_url)
            if miniatura:
                ficha.imagen_url = miniatura
                cambios.append('imagen_url')
        if cambios:
            ficha.save(update_fields=cambios)
        fichas[nombre] = ficha
    # Interval Timer ya incluye videos propios de cada movimiento. La miniatura
    # es una vista previa estática, nunca una animación ni un video alternativo.
    for ficha in CatalogoEjercicio.objects.select_for_update().filter(
        identificador_origen__startswith='interval-timer:', imagen_url='', animacion_url='',
    ).exclude(video_url=''):
        miniatura = miniatura_youtube(ficha.video_url)
        if miniatura:
            ficha.imagen_url = miniatura
            ficha.save(update_fields=['imagen_url'])
    return fichas


@transaction.atomic
def reparar_medios_demo(administrador, perfiles, fichas=None):
    """Completa vacíos; respeta medios manuales, snapshots y datos ajenos."""
    if fichas is None:
        fichas = completar_catalogo_demo()
    resumen = {'ejercicios': 0, 'plantillas': 0, 'sesiones': 0}
    ejercicios = Exercise.objects.select_for_update(of=('self',)).filter(
        workout_day__plan__member__in=perfiles,
        workout_day__plan__status__in=['active', 'draft'],
    ).select_related('catalogo_ejercicio')
    actualizados = []
    for ejercicio in ejercicios:
        copia = dict(ejercicio.detalle_catalogo_asignado or {})
        ficha = ejercicio.catalogo_ejercicio
        if ficha is None and not copia:
            ficha = fichas.get(ejercicio.name)
        if ficha is None:
            continue
        # Una referencia congelada a otro movimiento no se mezcla con el actual.
        if copia and copia.get('id') != ficha.pk:
            continue
        cambios = []
        if not ejercicio.catalogo_ejercicio_id:
            ejercicio.catalogo_ejercicio = ficha
            cambios.append('catalogo_ejercicio')
        if not copia:
            copia = dict(CatalogoEjercicioSerializer(ficha).data)
        else:
            for campo in CAMPOS_MEDIOS:
                if not copia.get(campo) and getattr(ficha, campo):
                    copia[campo] = getattr(ficha, campo)
        if copia != ejercicio.detalle_catalogo_asignado:
            ejercicio.detalle_catalogo_asignado = copia
            cambios.append('detalle_catalogo_asignado')
        if cambios:
            actualizados.append(ejercicio)
            resumen['ejercicios'] += 1
    if actualizados:
        Exercise.objects.bulk_update(
            actualizados, ['catalogo_ejercicio', 'detalle_catalogo_asignado'], batch_size=100,
        )
    for ejercicio in PlantillaEjercicio.objects.select_for_update().filter(
        dia__plantilla__trainer=administrador,
        dia__plantilla__nombre__startswith='[DEMO] ', catalogo_ejercicio=None,
    ):
        ficha = fichas.get(ejercicio.nombre)
        if ficha:
            ejercicio.catalogo_ejercicio = ficha
            ejercicio.save(update_fields=['catalogo_ejercicio'])
            resumen['plantillas'] += 1
    # Las sesiones abiertas congelan la prescripción. Solo se completan sus
    # referencias visuales vacías; series, reloj, revisiones y decisiones siguen intactos.
    referencias = {
        ejercicio.pk: ejercicio for ejercicio in ejercicios
    }
    for sesion in WorkoutSession.objects.select_for_update().filter(
        member__in=perfiles, is_completed=False,
    ):
        detalle = deepcopy(sesion.detalle_iniciado)
        for prescripcion in detalle.get('prescripcion', []):
            copia = prescripcion.get('catalogo_detalle') or {}
            ficha = None
            ejercicio = referencias.get(prescripcion.get('id')) if sesion.origen != 'libre' else None
            if ejercicio:
                ficha = ejercicio.catalogo_ejercicio
            elif copia.get('id'):
                ficha = CatalogoEjercicio.objects.filter(pk=copia['id']).first()
            if ficha is None or (copia and copia.get('id') != ficha.pk):
                continue
            copia = dict(copia)
            copia.setdefault('id', ficha.pk)
            for campo in CAMPOS_MEDIOS:
                if not copia.get(campo) and getattr(ficha, campo):
                    copia[campo] = getattr(ficha, campo)
            prescripcion['catalogo_detalle'] = copia
            if not prescripcion.get('imagen_visual_url'):
                prescripcion['imagen_visual_url'] = copia.get('animacion_url') or copia.get('imagen_url') or ''
            if not prescripcion.get('video_display_url'):
                prescripcion['video_display_url'] = copia.get('video_url') or ''
        if detalle != sesion.detalle_iniciado:
            sesion.detalle_iniciado = detalle
            sesion.save(update_fields=['detalle_iniciado'])
            resumen['sesiones'] += 1
    return resumen
