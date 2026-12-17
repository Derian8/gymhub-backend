"""Prepara variantes existentes para la muestra sin borrar planes ni cobros."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from rest_framework.test import APIRequestFactory, force_authenticate

from attendance.models import Attendance
from billing.services import membership_access
from plans.models import PlantillaEntrenamiento, TrainingPlan
from plans.views import PlantillaEntrenamientoViewSet, TrainingPlanViewSet
from progress.models import WorkoutSession
from users.audit import registrar_auditoria
from users.models import MemberProfile


RUTINA_LIBRE = 'Gimnasio · Empuje, tirón y piernas'
VARIANTES = {
    2: ('Gimnasio · Cuerpo completo inicial', 3, 18),
    3: ('Gimnasio · Torso y pierna', 4, 23),
    4: ('Gimnasio · Piernas y glúteos', 2, 10),
}


def entorno_publico_valido():
    return connection.vendor == 'postgresql' and not settings.DEBUG


def verificar_plantilla(plantilla, dias_esperados, ejercicios_esperados):
    dias = list(plantilla.dias.prefetch_related('ejercicios__catalogo_ejercicio').order_by('orden'))
    ejercicios = [ejercicio for dia in dias for ejercicio in dia.ejercicios.all()]
    if len(dias) != dias_esperados or len(ejercicios) != ejercicios_esperados:
        raise CommandError(f'La prescripción de {plantilla.nombre} cambió; no se aplicó nada.')
    if any(not dia.ejercicios.all() for dia in dias):
        raise CommandError(f'Hay un bloque vacío en {plantilla.nombre}.')
    for ejercicio in ejercicios:
        catalogo = ejercicio.catalogo_ejercicio
        if not any((
            ejercicio.imagen_referencia_url, ejercicio.url_video,
            catalogo.imagen_url if catalogo else '',
            catalogo.animacion_url if catalogo else '',
            catalogo.video_url if catalogo else '',
        )):
            raise CommandError(f'Falta la demostración de {ejercicio.nombre}.')


class Command(BaseCommand):
    help = 'Previsualiza o diversifica tres rutinas ficticias y publica la rutina libre aprobada.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        if options['aplicar'] and not entorno_publico_valido():
            raise CommandError('La carga pública requiere PostgreSQL y DEBUG desactivado.')
        correo = options['correo_dueno'].strip().lower()
        with transaction.atomic():
            usuarios = get_user_model().objects
            dueno = usuarios.filter(email__iexact=correo, is_active=True, is_staff=True).first()
            if not dueno:
                raise CommandError('No existe un dueño administrador activo.')

            nombres = [RUTINA_LIBRE, *(variante[0] for variante in VARIANTES.values())]
            consulta = PlantillaEntrenamiento.objects.filter(nombre__in=nombres, es_compartida=True)
            if options['aplicar']:
                consulta = consulta.select_for_update()
            plantillas = {plantilla.nombre: plantilla for plantilla in consulta}
            if len(plantillas) != len(nombres):
                raise CommandError('Falta una plantilla compartida inequívoca.')
            original = plantillas[RUTINA_LIBRE]
            if not original.esta_activa:
                raise CommandError('La rutina libre original no está activa.')
            verificar_plantilla(original, 3, 17)
            for nombre, dias, ejercicios in VARIANTES.values():
                verificar_plantilla(plantillas[nombre], dias, ejercicios)

            miembros = []
            planes_anteriores = []
            for numero in VARIANTES:
                identificador = f'piloto_ficticio_cliente_{numero:02}'
                consulta_miembro = MemberProfile.objects.select_related('user', 'trainer_asignado').filter(
                    user__username=identificador, user__email__iexact=f'{identificador}@example.invalid',
                    user__role='member', user__is_active=True, user__is_staff=False,
                    user__is_superuser=False, is_active=True,
                )
                if options['aplicar']:
                    consulta_miembro = consulta_miembro.select_for_update(of=('self',))
                miembro = consulta_miembro.first()
                if not miembro or not miembro.trainer_asignado or not miembro.trainer_asignado.is_active:
                    raise CommandError('Falta un cliente ficticio o su entrenador activo.')
                if miembro.trainer_asignado.role != 'trainer' or miembro.trainer_asignado.is_staff:
                    raise CommandError('La asignación del entrenador no coincide con la muestra.')
                if not membership_access(miembro)['allowed']:
                    raise CommandError('Un cliente ficticio no tiene membresía pagada vigente.')
                planes = TrainingPlan.objects.filter(member=miembro)
                if options['aplicar']:
                    planes = planes.select_for_update()
                planes = list(planes)
                if len(planes) != 1 or planes[0].status != 'active' or not planes[0].is_active or planes[0].plantilla_origen_id != original.pk:
                    raise CommandError('La rutina actual de un cliente no coincide; no se sobrescribió.')
                if Attendance.objects.filter(member=miembro).exists() or WorkoutSession.objects.filter(member=miembro).exists():
                    raise CommandError('Un cliente ya tiene actividad; no se cambió su rutina.')
                miembros.append(miembro)
                planes_anteriores.append(planes[0].pk)

            if not options['aplicar']:
                self.stdout.write('Vista previa: cliente 01 conserva su plan; 02 cuerpo completo, 03 torso/pierna, 04 piernas/glúteos. Se habilitaría la rutina libre original. No se modificó nada.')
                return

            for nombre, _, _ in VARIANTES.values():
                plantilla = plantillas[nombre]
                if not plantilla.esta_activa:
                    plantilla.esta_activa = True
                    plantilla.save(update_fields=['esta_activa'])
            original.disponible_clientes = True
            original.save(update_fields=['disponible_clientes'])

            fabrica = APIRequestFactory()
            aplicar = PlantillaEntrenamientoViewSet.as_view({'post': 'apply'})
            publicar = TrainingPlanViewSet.as_view({'post': 'publish'})
            planes_nuevos = []
            for miembro, (nombre, _, _) in zip(miembros, VARIANTES.values()):
                solicitud = fabrica.post('/interno/plantilla/', {'member_id': miembro.pk}, format='json')
                force_authenticate(solicitud, user=miembro.trainer_asignado)
                respuesta = aplicar(solicitud, pk=plantillas[nombre].pk)
                if respuesta.status_code != 201:
                    raise CommandError('No se pudo asignar una variante; se revirtió la operación.')
                plan_id = respuesta.data['id']
                solicitud = fabrica.post('/interno/publicar/', {}, format='json')
                force_authenticate(solicitud, user=miembro.trainer_asignado)
                respuesta = publicar(solicitud, pk=plan_id)
                if respuesta.status_code != 200:
                    raise CommandError('No se pudo publicar una variante; se revirtió la operación.')
                planes_nuevos.append(plan_id)
            registrar_auditoria(dueno, 'diversificar_rutinas_muestra', 'muestra', 'piloto', details={
                'planes_anteriores': planes_anteriores, 'planes_nuevos': planes_nuevos,
                'rutina_libre': original.pk,
            })
        self.stdout.write('Tres variantes publicadas y una rutina libre habilitada; planes anteriores conservados, sin cambiar cobros ni asistencias.')
