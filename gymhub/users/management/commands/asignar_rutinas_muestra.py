"""Asigna rutinas a clientes ficticios vigentes mediante las mismas reglas de la API."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, transaction
from rest_framework.test import APIRequestFactory, force_authenticate

from billing.services import membership_access
from plans.models import PlantillaEntrenamiento, TrainingPlan
from plans.views import PlantillaEntrenamientoViewSet, TrainingPlanViewSet
from users.audit import registrar_auditoria
from users.models import MemberProfile


NOMBRE_PLANTILLA = 'Gimnasio · Empuje, tirón y piernas'


def entorno_publico_valido():
    return connection.vendor == 'postgresql' and not settings.DEBUG


class Command(BaseCommand):
    help = 'Previsualiza o asigna una rutina a cuatro clientes ficticios vigentes, sin cambiar pagos.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        correo = options['correo_dueno'].strip().lower()
        try:
            validate_email(correo)
        except ValidationError as exc:
            raise CommandError('El correo del dueño no es válido.') from exc
        usuarios = get_user_model()
        if not usuarios.objects.filter(email__iexact=correo, is_staff=True, is_active=True).exists():
            raise CommandError('No se encontró un dueño administrador activo.')
        plantillas = PlantillaEntrenamiento.objects.filter(
            nombre=NOMBRE_PLANTILLA, esta_activa=True, es_compartida=True,
        )
        if plantillas.count() != 1:
            raise CommandError('La plantilla aprobada no está disponible de forma inequívoca.')
        plantilla = plantillas.first()
        miembros = []
        for numero in range(1, 5):
            nombre = f'piloto_ficticio_cliente_{numero:02}'
            try:
                perfil = MemberProfile.objects.select_related('user', 'trainer_asignado').get(
                    user__username=nombre, user__email__iexact=f'{nombre}@example.invalid',
                    user__role='member', user__is_active=True, user__is_staff=False,
                    user__is_superuser=False, is_active=True,
                )
            except MemberProfile.DoesNotExist as exc:
                raise CommandError('Falta un cliente ficticio activo; no se modificaron datos.') from exc
            entrenador_nombre = f'piloto_ficticio_entrenador_{(numero - 1) % 3 + 1:02}'
            entrenador = perfil.trainer_asignado
            if (not entrenador or entrenador.username != entrenador_nombre
                    or entrenador.email.lower() != f'{entrenador_nombre}@example.invalid'
                    or entrenador.role != 'trainer' or entrenador.is_staff or not entrenador.is_active):
                raise CommandError('La asignación del entrenador no coincide con la muestra.')
            if not membership_access(perfil)['allowed']:
                raise CommandError('Un cliente de la muestra no tiene acceso de membresía vigente.')
            if TrainingPlan.objects.filter(member=perfil).exists():
                raise CommandError('Un cliente de la muestra ya tiene rutina; no se sobrescribió.')
            miembros.append(perfil)
        if not options['aplicar']:
            self.stdout.write('Vista previa: se asignarían cuatro rutinas ficticias a clientes vigentes; no se cambió ningún dato.')
            return
        if not entorno_publico_valido():
            raise CommandError('La asignación pública requiere PostgreSQL y DEBUG desactivado.')
        fabrica = APIRequestFactory()
        crear = PlantillaEntrenamientoViewSet.as_view({'post': 'apply'})
        publicar = TrainingPlanViewSet.as_view({'post': 'publish'})
        with transaction.atomic():
            dueno = usuarios.objects.select_for_update().filter(email__iexact=correo, is_staff=True, is_active=True).first()
            if not dueno:
                raise CommandError('El dueño dejó de estar activo; no se modificaron datos.')
            plantilla = PlantillaEntrenamiento.objects.select_for_update().filter(
                pk=plantilla.pk, esta_activa=True, es_compartida=True,
            ).first()
            if not plantilla:
                raise CommandError('La plantilla dejó de estar disponible; no se modificaron datos.')
            list(MemberProfile.objects.select_for_update().filter(pk__in=[m.pk for m in miembros]).values_list('pk', flat=True))
            if TrainingPlan.objects.filter(member__in=miembros).exists():
                raise CommandError('La muestra cambió durante la operación; no se sobrescribieron rutinas.')
            planes = []
            for miembro in miembros:
                solicitud = fabrica.post('/interno/plantilla/', {'member_id': miembro.pk}, format='json')
                force_authenticate(solicitud, user=miembro.trainer_asignado)
                respuesta = crear(solicitud, pk=plantilla.pk)
                if respuesta.status_code != 201:
                    raise CommandError('La rutina no superó la validación de asignación; se revirtió la operación.')
                plan_id = respuesta.data['id']
                solicitud_publicar = fabrica.post('/interno/publicar/', {}, format='json')
                force_authenticate(solicitud_publicar, user=miembro.trainer_asignado)
                respuesta_publicar = publicar(solicitud_publicar, pk=plan_id)
                if respuesta_publicar.status_code != 200:
                    raise CommandError('La rutina no superó la validación de publicación; se revirtió la operación.')
                planes.append(plan_id)
            registrar_auditoria(dueno, 'asignar_rutinas_muestra', 'muestra', 'piloto', details={
                'planes': planes, 'plantilla': plantilla.pk,
            })
        self.stdout.write('Cuatro rutinas ficticias asignadas y publicadas; no se cambiaron pagos ni asistencias.')
