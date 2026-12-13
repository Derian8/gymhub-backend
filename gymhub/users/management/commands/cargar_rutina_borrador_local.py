"""Carga una transcripción privada como borrador en el piloto aislado."""
import sys
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from users.rutina_personal import crear_rutina_personal


class Command(BaseCommand):
    help = 'Carga un borrador privado desde la entrada estándar, solo en el piloto aislado.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-cliente', required=True)

    def handle(self, *args, **options):
        ruta = Path(settings.BASE_DIR) / '.piloto_privado' / 'piloto.sqlite3'
        if (settings.SETTINGS_MODULE != 'gymhub.settings_piloto_local'
                or connection.vendor != 'sqlite'
                or Path(connection.settings_dict['NAME']).resolve() != ruta.resolve()
                or settings.RESEND_HABILITADO):
            raise CommandError('Este comando solo funciona en el piloto local aislado.')
        try:
            cliente = get_user_model().objects.get(email__iexact=options['correo_cliente'], role='member').memberprofile
        except (get_user_model().DoesNotExist, AttributeError) as exc:
            raise CommandError('No existe una cuenta de cliente válida.') from exc
        if not cliente.trainer_asignado_id:
            raise CommandError('El cliente necesita un responsable asignado.')
        if cliente.plans.filter(name='Rutina personal - borrador privado').exists():
            raise CommandError('El borrador ya existe; no se sobrescribió.')
        crear_rutina_personal(cliente, sys.stdin.read())
        self.stdout.write(self.style.SUCCESS('Borrador privado creado; referencias visuales pendientes de revisión.'))
