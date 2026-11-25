"""Escenario reproducible para presentar la aplicación con cuentas demo."""
from django.conf import settings
from django.db import OperationalError, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from .models import MemberProfile
from .simulacro import DOMINIO_SIMULACRO, GRUPO_SIMULACRO


MARCA_RUTINA = '[DEMO] '


class ReinicioEnCurso(APIException):
    status_code = 409
    default_detail = 'Ya hay un reinicio del simulacro en curso. Esperá a que termine.'
    default_code = 'reinicio_en_curso'


def actualizar_registro_demo(modelo, defaults, **busqueda):
    registro, creado = modelo.objects.select_for_update().get_or_create(
        **busqueda, defaults=defaults,
    )
    cambios = []
    if not creado:
        for campo, valor in defaults.items():
            if getattr(registro, campo) != valor:
                setattr(registro, campo, valor)
                cambios.append(campo)
        if cambios:
            cambios.extend(campo.name for campo in modelo._meta.local_concrete_fields
                           if getattr(campo, 'auto_now', False))
            registro.save(update_fields=cambios)
    return registro, creado


def perfiles_demo():
    correos = {correo.strip().lower() for correo in settings.DEMO_CORREOS_CLIENTES}
    return list(MemberProfile.objects.select_related('user').annotate(
        correo_demo_normalizado=Lower('user__email'),
    ).filter(
        Q(correo_demo_normalizado__in=correos) | Q(
            user__groups__name=GRUPO_SIMULACRO,
            user__email__endswith=f'@{DOMINIO_SIMULACRO}',
            user__username__startswith='simulacro_cliente_',
        ),
        user__role='member', user__is_staff=False, user__is_superuser=False,
    ).distinct().order_by('pk'))


def administrador_demo():
    from .models import User
    administrador = User.objects.filter(
        email__iexact=settings.DEMO_CORREO_ADMINISTRADOR,
        is_active=True, is_staff=True,
    ).first()
    if administrador is None:
        raise ValidationError('No existe la cuenta administradora demo activa configurada.')
    return administrador


def poblar_rutinas_demo(administrador, fichas=None):
    from .medios_demo import completar_catalogo_demo
    if fichas is None:
        fichas = completar_catalogo_demo()
    from plans.models import (
        PlantillaDiaEntrenamiento, PlantillaEjercicio, PlantillaEntrenamiento,
    )

    rutinas = [
        ('Fuerza de cuerpo completo', 'muscle_gain', [
            ('Base de fuerza', [
                ('Sentadilla a banco', 'legs', 'Bajá con control hasta el banco.', 0),
                ('Remo con mancuerna', 'back', 'Llevá el codo hacia la cadera sin girar el torso.', 0),
                ('Flexiones inclinadas', 'chest', 'Usá un banco estable y mantené el cuerpo alineado.', 0),
            ]),
            ('Piernas y zona media', [
                ('Puente de glúteos', 'glutes', 'Elevá la cadera sin arquear la espalda.', 0),
                ('Zancada asistida', 'legs', 'Usá un apoyo estable y bajá verticalmente.', 0),
                ('Plancha', 'core', 'Apoyá antebrazos y mantené el abdomen firme.', 30),
            ]),
        ]),
        ('Intervalos y resistencia', 'endurance', [
            ('Circuito por tiempo', [
                ('Marcha en el lugar', 'cardio', 'Marchá con pasos suaves y respiración regular.', 30),
                ('Sentadilla sin peso', 'legs', 'Bajá hasta una profundidad cómoda.', 20),
                ('Plancha lateral', 'core', 'Apoyá rodillas si necesitás reducir la dificultad.', 15),
            ]),
        ]),
        ('Movilidad y recuperación', 'flexibility', [
            ('Movilidad suave', [
                ('Movilidad de hombros', 'shoulders', 'Hacé círculos lentos sin dolor.', 20),
                ('Movilidad de cadera', 'glutes', 'Mové la cadera con apoyo y sin forzar.', 20),
                ('Respiración diafragmática', 'core', 'Inhalá suavemente y exhalá con control.', 30),
            ]),
        ]),
        ('Demostración rápida', 'general', [
            ('Fuerza y reloj en dos minutos', [
                ('Sentadilla a banco', 'legs', 'Tocá el banco con control antes de subir.', 0),
                ('Marcha en el lugar', 'cardio', 'Marchá a un ritmo cómodo.', 10),
            ]),
        ]),
    ]
    for nombre, objetivo, bloques in rutinas:
        plantilla, _ = actualizar_registro_demo(PlantillaEntrenamiento,
            trainer=administrador, nombre=MARCA_RUTINA + nombre,
            defaults={
                'descripcion': 'Ejemplo ficticio para demostración. Ajustar con el instructor.',
                'objetivo': objetivo, 'esta_activa': True, 'es_compartida': True,
                'disponible_clientes': True, 'modo_ejecucion': 'cycle',
                'dias_por_semana_sugeridos': len(bloques),
            },
        )
        for orden, (titulo, ejercicios) in enumerate(bloques):
            dia, _ = actualizar_registro_demo(PlantillaDiaEntrenamiento,
                plantilla=plantilla, etiqueta_dia='ABCDEFG'[orden],
                defaults={'nombre': titulo, 'orden': orden},
            )
            for posicion, (ejercicio, grupo, notas, segundos) in enumerate(ejercicios):
                prescripcion, _ = actualizar_registro_demo(PlantillaEjercicio,
                    dia=dia, orden=posicion,
                    defaults={
                        'nombre': ejercicio, 'grupo_muscular': grupo,
                        'tipo_ejercicio': 'timed' if segundos else 'strength',
                        'series': 2, 'rango_repeticiones': '' if segundos else '8-12',
                        'duracion_trabajo_segundos': segundos or None,
                        'descanso_segundos': 5 if nombre == 'Demostración rápida' else 30,
                        'descanso_entre_ejercicios_segundos': 5,
                        'notas_tecnicas': notas,
                    },
                )
                prescripcion.full_clean()
                if not prescripcion.catalogo_ejercicio_id and ejercicio in fichas:
                    prescripcion.catalogo_ejercicio = fichas[ejercicio]
                    prescripcion.save(update_fields=['catalogo_ejercicio'])
            dia.ejercicios.filter(orden__gte=len(ejercicios)).delete()
        plantilla.dias.filter(orden__gte=len(bloques)).delete()


@transaction.atomic
def reiniciar_demo():
    if not settings.DEMO_HABILITADO:
        raise PermissionDenied('El reinicio demo está deshabilitado en este entorno.')
    administrador = administrador_demo()
    # Serializa reinicios simultáneos sin reemplazar cuentas ni credenciales.
    from .models import User
    try:
        User.objects.select_for_update(nowait=True).get(pk=administrador.pk)
    except OperationalError as exc:
        if getattr(exc.__cause__, 'sqlstate', None) == '55P03':
            raise ReinicioEnCurso() from exc
        raise
    from .simulacro import asegurar_clientes_simulacro, preparar_perfiles_simulacro
    perfiles = asegurar_clientes_simulacro()
    ids = [perfil.pk for perfil in perfiles]
    list(MemberProfile.objects.select_for_update().filter(pk__in=ids))

    from alerts.models import InactivityAlert, MemberJustifiedAbsence, Notification
    from attendance.models import Attendance, TokenAccesoQr
    from billing.models import (
        MemberSubscription, PaymentMethod, PaymentSchedule, SeguimientoCobro,
    )
    from progress.models import ProgressLog, WorkoutSession
    from plans.models import TrainingPlan
    from ai_chat.models import AIChatConversation, AIChatMessage
    from billing.models import CorreoPendiente, PaymentRecord

    claves_correos = [
        f'comprobante:{identificador}' for identificador in
        PaymentRecord.objects.filter(schedule__member_id__in=ids).values_list('pk', flat=True)
    ]
    CorreoPendiente.objects.filter(
        clave__in=claves_correos, estado__in=['pendiente', 'fallido'],
    ).update(estado='revisar', ultimo_error='Simulacro reiniciado; envío cancelado.')

    # Primero sesiones (sus ejercicios y días están protegidos por PROTECT).
    for modelo in (
        WorkoutSession, TrainingPlan, ProgressLog, Attendance,
        MemberSubscription, PaymentSchedule, PaymentMethod,
        InactivityAlert, MemberJustifiedAbsence, AIChatMessage, AIChatConversation,
    ):
        modelo.objects.filter(member_id__in=ids).delete()
    TokenAccesoQr.objects.filter(cliente_id__in=ids).delete()
    SeguimientoCobro.objects.filter(cliente_id__in=ids).delete()
    Notification.objects.filter(user_id__in=[perfil.user_id for perfil in perfiles]).delete()
    from .medios_demo import completar_catalogo_demo
    fichas = completar_catalogo_demo()
    preparar_perfiles_simulacro(perfiles, administrador, fichas=fichas)
    poblar_rutinas_demo(administrador, fichas=fichas)
    return [perfil.user.email for perfil in perfiles]
