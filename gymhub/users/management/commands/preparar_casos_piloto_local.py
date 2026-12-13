"""Crea casos ficticios exclusivamente en la base aislada del piloto."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from users.casos_muestra import crear_casos_muestra


class Command(BaseCommand):
    help = 'Prepara tres entrenadores y diez clientes ficticios en el piloto local aislado.'

    def handle(self, *args, **options):
        ruta = Path(settings.BASE_DIR) / '.piloto_privado' / 'piloto.sqlite3'
        if (settings.SETTINGS_MODULE != 'gymhub.settings_piloto_local'
                or connection.vendor != 'sqlite'
                or Path(connection.settings_dict['NAME']).resolve() != ruta.resolve()
                or settings.RESEND_HABILITADO):
            raise CommandError('Este comando solo funciona en el piloto local aislado.')
        crear_casos_muestra()
        self.stdout.write(self.style.SUCCESS('Casos ficticios locales creados: 3 entrenadores y 10 clientes.'))
