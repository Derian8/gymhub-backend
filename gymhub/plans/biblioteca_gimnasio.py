"""Rutinas de gimnasio reutilizables; no asignan ni reemplazan planes."""

import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    CatalogoEjercicio, PlantillaDiaEntrenamiento, PlantillaEjercicio,
    PlantillaEntrenamiento,
)


# Identificadores estables del catálogo, nunca coincidencias parciales de nombre.
EJERCICIOS = {
    'prensa': ('leg-press', 'Prensa de piernas', 'quadriceps'),
    'press_maquina': ('chest-press-machine', 'Press de pecho en máquina', 'chest'),
    'jalon': ('lat-pulldown', 'Jalón al pecho', 'lats'),
    'remo': ('gymhub-base:remo', 'Remo sentado en polea', 'back'),
    'curl_femoral': ('gymhub-base:curl-pierna', 'Curl femoral tumbado', 'hamstrings'),
    'laterales': ('gymhub-base:elevaciones-laterales', 'Elevaciones laterales', 'shoulders'),
    'dead_bug': ('dead-bug', 'Dead bug', 'core'),
    'press_mancuernas': ('db-bench-press', 'Press de banca con mancuernas', 'chest'),
    'peso_rumano': ('romanian-deadlift', 'Peso muerto rumano con barra', 'hamstrings'),
    'hombros': ('gymhub-base:press-militar', 'Press de hombros en máquina', 'shoulders'),
    'curl_biceps': ('bicep-curl', 'Curl de bíceps con mancuernas', 'biceps'),
    'plancha': ('plank', 'Plancha', 'core'),
    'hip_thrust': ('hip-thrust', 'Hip thrust con barra', 'glutes'),
    'extension': ('leg-extension', 'Extensión de rodilla en máquina', 'quadriceps'),
    'triceps': ('gymhub-base:extension-triceps-polea', 'Extensión de tríceps en polea', 'triceps'),
    'pantorrillas': ('standing-calf-raise', 'Elevación de talones de pie', 'calves'),
    'crunch': ('crunches', 'Crunch abdominal', 'abs'),
    'inclinado': ('incline-db-press', 'Press inclinado con mancuernas', 'chest'),
    'aperturas': ('machine-chest-fly', 'Aperturas en máquina', 'chest'),
    'pajaro': ('rear-delt-fly', 'Aperturas posteriores con mancuernas', 'shoulders'),
    'martillo': ('hammer-curl', 'Curl martillo con mancuernas', 'biceps'),
    'sentadilla': ('squat', 'Sentadilla con barra', 'quadriceps'),
    'abductores': ('hip-abduction', 'Abducción de cadera en máquina', 'abductors'),
    'zancadas': ('db-lunge', 'Zancadas con mancuernas', 'quadriceps'),
    'plancha_lateral': ('side-plank', 'Plancha lateral', 'obliques'),
}


def fuerza(clave, series=3, repeticiones='10-12', descanso=90):
    return (clave, series, repeticiones, descanso, None)


def tiempo(clave, segundos=25, series=2, descanso=45):
    return (clave, series, '', descanso, segundos)


EMPUJE = [
    fuerza('press_mancuernas', repeticiones='8-12', descanso=120),
    fuerza('inclinado'), fuerza('aperturas', repeticiones='12-15', descanso=60),
    fuerza('hombros'), fuerza('laterales', 2, '12-15', 60),
    fuerza('triceps', 2, '12-15', 60),
]
TIRON = [
    fuerza('jalon'), fuerza('remo'),
    fuerza('pajaro', 2, '12-15', 60),
    fuerza('curl_biceps', 2, '10-12', 60),
    fuerza('martillo', 2, '10-12', 60),
]
PIERNAS = [
    fuerza('prensa', descanso=120), fuerza('peso_rumano', descanso=120),
    fuerza('extension', 2, '12-15', 60),
    fuerza('curl_femoral', 2, '12-15', 60),
    fuerza('hip_thrust', descanso=120),
    fuerza('pantorrillas', 2, '12-15', 60),
]
ABDOMEN = [
    fuerza('dead_bug', 2, '8', 45), tiempo('plancha'),
    fuerza('crunch', 2, '10-15', 45), tiempo('plancha_lateral', segundos=20, series=4),
]

RUTINAS = [
    {
        'nombre': 'Gimnasio · Cuerpo completo inicial',
        'objetivo': 'general', 'nivel': 'Principiante', 'libre': False,
        'bloques': [
            ('Cuerpo completo A', [
                fuerza('prensa'), fuerza('press_maquina'), fuerza('jalon'),
                fuerza('curl_femoral', 2, '12-15', 60),
                fuerza('laterales', 2, '12-15', 60),
                fuerza('dead_bug', 2, '8', 45),
            ]),
            ('Cuerpo completo B', [
                fuerza('prensa'), fuerza('remo'), fuerza('press_mancuernas'),
                fuerza('hip_thrust', 2), fuerza('curl_biceps', 2, '10-12', 60),
                tiempo('plancha'),
            ]),
            ('Cuerpo completo C', [
                fuerza('prensa'), fuerza('curl_femoral'), fuerza('hombros', 2),
                fuerza('jalon'), fuerza('triceps', 2, '12-15', 60),
                fuerza('crunch', 2, '10-15', 45),
            ]),
        ],
    },
    {
        'nombre': 'Gimnasio · Torso y pierna',
        'objetivo': 'muscle_gain', 'nivel': 'Intermedio', 'libre': False,
        'bloques': [
            ('Torso A', [
                fuerza('press_mancuernas', descanso=120), fuerza('remo'),
                fuerza('jalon'), fuerza('laterales', 2, '12-15', 60),
                fuerza('triceps', 2, '12-15', 60),
                fuerza('curl_biceps', 2, '10-12', 60),
            ]),
            ('Pierna A', [
                fuerza('sentadilla', repeticiones='8-10', descanso=120),
                fuerza('prensa', descanso=120), fuerza('curl_femoral'),
                fuerza('pantorrillas', 2, '12-15', 60), tiempo('plancha'),
            ]),
            ('Torso B', [
                fuerza('inclinado'), fuerza('jalon'), fuerza('hombros'),
                fuerza('pajaro', 2, '12-15', 60),
                fuerza('martillo', 2, '10-12', 60),
                fuerza('triceps', 2, '12-15', 60),
            ]),
            ('Pierna B', [
                fuerza('peso_rumano', descanso=120),
                fuerza('hip_thrust', descanso=120), fuerza('extension'),
                fuerza('abductores', 2, '12-15', 60),
                fuerza('pantorrillas', 2, '12-15', 60),
                fuerza('dead_bug', 2, '8', 45),
            ]),
        ],
    },
    {
        'nombre': 'Gimnasio · Empuje, tirón y piernas',
        'objetivo': 'muscle_gain', 'nivel': 'Intermedio', 'libre': False,
        'bloques': [('Empuje', EMPUJE), ('Tirón', TIRON), ('Piernas', PIERNAS)],
    },
    {
        'nombre': 'Gimnasio · Piernas y glúteos',
        'objetivo': 'muscle_gain', 'nivel': 'Intermedio', 'libre': False,
        'bloques': [
            ('Cuádriceps y glúteos', [
                fuerza('prensa', descanso=120),
                fuerza('hip_thrust', descanso=120),
                fuerza('zancadas', 2, '10', 90),
                fuerza('extension', 2, '12-15', 60),
                fuerza('abductores', 2, '12-15', 60),
            ]),
            ('Cadena posterior', [
                fuerza('peso_rumano', descanso=120), fuerza('curl_femoral'),
                fuerza('hip_thrust', descanso=120),
                fuerza('pantorrillas', 2, '12-15', 60), tiempo('plancha'),
            ]),
        ],
    },
    {'nombre': 'Gimnasio · Empuje', 'objetivo': 'muscle_gain',
     'nivel': 'Intermedio', 'libre': True, 'bloques': [('Empuje', EMPUJE)]},
    {'nombre': 'Gimnasio · Tirón', 'objetivo': 'muscle_gain',
     'nivel': 'Intermedio', 'libre': True, 'bloques': [('Tirón', TIRON)]},
    {'nombre': 'Gimnasio · Piernas', 'objetivo': 'muscle_gain',
     'nivel': 'Intermedio', 'libre': True, 'bloques': [('Piernas', PIERNAS)]},
    {'nombre': 'Gimnasio · Abdomen y estabilidad', 'objetivo': 'endurance',
     'nivel': 'Principiante', 'libre': True, 'bloques': [('Abdomen y estabilidad', ABDOMEN)]},
]


def revisar_biblioteca():
    identificadores = [datos[0] for datos in EJERCICIOS.values()]
    catalogo = {
        ejercicio.identificador_origen: ejercicio
        for ejercicio in CatalogoEjercicio.objects.filter(
            identificador_origen__in=identificadores, esta_activo=True,
        )
    }
    faltantes = sorted(set(identificadores) - set(catalogo))
    if faltantes:
        raise ValidationError('Faltan ejercicios activos del catálogo: ' + ', '.join(faltantes))
    resumen = []
    for rutina in RUTINAS:
        claves = {fila[0] for _, bloque in rutina['bloques'] for fila in bloque}
        pendientes = []
        for clave in sorted(claves):
            ejercicio = catalogo[EJERCICIOS[clave][0]]
            medios = [nombre for nombre, valor in (
                ('video', ejercicio.video_url), ('animación', ejercicio.animacion_url),
            ) if not valor]
            if medios:
                pendientes.append({'ejercicio': EJERCICIOS[clave][1], 'medios': medios})
        resumen.append({
            'nombre': rutina['nombre'], 'bloques': len(rutina['bloques']),
            'ejercicios': sum(len(bloque) for _, bloque in rutina['bloques']),
            'pendientes': pendientes,
        })
    return catalogo, resumen


def asociar_demostraciones():
    """Completa medios vacíos del catálogo sin alterar copias ni referencias existentes."""
    ruta = Path(__file__).parent / 'recursos' / 'demostraciones_gimnasio.json'
    fuentes = json.loads(ruta.read_text(encoding='utf-8'))
    actualizados = 0
    for fuente in fuentes:
        ejercicio = CatalogoEjercicio.objects.select_for_update().filter(
            identificador_origen=fuente['identificador'], esta_activo=True,
        ).first()
        if not ejercicio:
            continue
        campos = []
        for campo, clave in [('video_url', 'video'), ('animacion_url', 'animacion')]:
            valor = fuente.get(clave)
            if not getattr(ejercicio, campo) and valor:
                setattr(ejercicio, campo, valor)
                campos.append(campo)
        if campos:
            ejercicio.full_clean()
            ejercicio.save(update_fields=campos)
            actualizados += 1
    return actualizados


@transaction.atomic
def cargar_biblioteca(administrador, activar_completas=False, completar_medios=False):
    if not administrador.is_active or not administrador.is_staff:
        raise ValidationError('La biblioteca requiere un administrador activo.')
    # Verificar primero todas las fichas para que una carga incompleta no cambie medios.
    revisar_biblioteca()
    medios_actualizados = asociar_demostraciones() if completar_medios else 0
    catalogo, resumen = revisar_biblioteca()
    creadas = conservadas = 0
    for rutina, detalle in zip(RUTINAS, resumen):
        # Una segunda carga conserva incluso las ediciones manuales posteriores.
        if PlantillaEntrenamiento.objects.filter(nombre=rutina['nombre']).exists():
            conservadas += 1
            continue
        completa = not detalle['pendientes']
        activa = activar_completas and completa
        descripcion = (
            f"Nivel {rutina['nivel'].lower()}. Continuá los bloques en orden según "
            'tu asistencia. El instructor ajusta la carga y la técnica antes de iniciar. '
            'Realizá el calentamiento indicado por el instructor. '
            'No combines todos los programas de la biblioteca: elegí uno con tu instructor.'
        )
        if not completa:
            descripcion += ' Demostraciones pendientes de completar; rutina en preparación.'
        plantilla = PlantillaEntrenamiento.objects.create(
            trainer=administrador, nombre=rutina['nombre'], descripcion=descripcion,
            objetivo=rutina['objetivo'], modo_ejecucion='cycle',
            dias_por_semana_sugeridos=len(rutina['bloques']),
            nivel_adherencia_recomendado='medium', es_compartida=True,
            esta_activa=activa, disponible_clientes=activa and rutina['libre'],
        )
        for orden, (nombre, filas) in enumerate(rutina['bloques']):
            dia = PlantillaDiaEntrenamiento.objects.create(
                plantilla=plantilla, nombre=nombre, etiqueta_dia=chr(65 + orden),
                orden=orden, dia_semana=None,
            )
            for posicion, (clave, series, repeticiones, descanso, segundos) in enumerate(filas):
                identificador, nombre, grupo = EJERCICIOS[clave]
                ejercicio = catalogo[identificador]
                notas = ejercicio.instrucciones_es
                if clave in {'dead_bug', 'zancadas'}:
                    notas += ' Completá ambos lados: la prescripción es por lado.'
                elif clave == 'plancha_lateral':
                    notas += ' Alterná lado en cada serie: derecha, izquierda, derecha, izquierda. Son dos series por lado.'
                prescripcion = PlantillaEjercicio(
                    dia=dia, catalogo_ejercicio=ejercicio, nombre=nombre,
                    grupo_muscular=grupo, maquina=ejercicio.maquina_recomendada,
                    tipo_ejercicio='timed' if segundos else 'strength',
                    series=series, rango_repeticiones=repeticiones,
                    duracion_trabajo_segundos=segundos,
                    descanso_segundos=descanso,
                    descanso_entre_ejercicios_segundos=60,
                    peso_sugerido_kg=None, notas_tecnicas=notas, orden=posicion,
                )
                prescripcion.full_clean()
                prescripcion.save()
        creadas += 1
    if creadas or medios_actualizados:
        from users.models import AuditLog

        AuditLog.objects.create(
            user=administrador, action_type='cargar_biblioteca_gimnasio',
            target_model='plantillas_entrenamiento', target_id='gimnasio',
            details={'creadas': creadas, 'medios_actualizados': medios_actualizados},
        )
    return {
        'creadas': creadas, 'conservadas': conservadas,
        'medios_actualizados': medios_actualizados, 'rutinas': resumen,
    }
