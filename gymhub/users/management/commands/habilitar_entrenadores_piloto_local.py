"""Prepara accesos temporales para entrenadores ficticios en la copia local."""
import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction


class Command(BaseCommand):
    help = 'Crea credenciales temporales privadas para los tres entrenadores ficticios locales.'

    def handle(self, *args, **options):
        ruta = Path(settings.BASE_DIR) / '.piloto_privado' / 'piloto.sqlite3'
        if (settings.SETTINGS_MODULE != 'gymhub.settings_piloto_local'
                or connection.vendor != 'sqlite'
                or Path(connection.settings_dict['NAME']).resolve() != ruta.resolve()
                or settings.RESEND_HABILITADO):
            raise CommandError('Este comando solo funciona en el piloto local aislado.')
        nombres = [f'piloto_ficticio_entrenador_{numero:02}' for numero in range(1, 4)]
        archivo = ruta.parent / 'accesos_entrenadores_ficticios.txt'
        try:
            descriptor = os.open(archivo, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise CommandError('Ya existe el archivo de accesos; no se modificaron cuentas.') from exc
        try:
            with transaction.atomic(), os.fdopen(descriptor, 'w', encoding='utf-8') as salida:
                usuarios = list(get_user_model().objects.select_for_update().filter(username__in=nombres).order_by('username'))
                if (len(usuarios) != 3 or any(
                    usuario.role != 'trainer' or usuario.is_staff or usuario.is_superuser
                    or usuario.email != f'{usuario.username}@example.invalid'
                    or usuario.has_usable_password() for usuario in usuarios
                )):
                    raise CommandError('Las cuentas de muestra no coinciden o ya tienen acceso; no se modificaron.')
                for usuario in usuarios:
                    clave = secrets.token_urlsafe(24)
                    usuario.set_password(clave)
                    usuario.requiere_cambio_contrasena = True
                    usuario.save(update_fields=['password', 'requiere_cambio_contrasena'])
                    salida.write(f'{usuario.email}\n{clave}\n\n')
                salida.flush()
                os.fsync(salida.fileno())
        except Exception:
            archivo.unlink(missing_ok=True)
            raise
        self.stdout.write(self.style.SUCCESS('Accesos locales preparados en el directorio privado; requieren cambio de contraseña.'))
