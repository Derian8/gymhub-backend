"""Prepara el acceso del dueño sin modificar cuentas administrativas existentes."""
import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, transaction


class Command(BaseCommand):
    help = 'Previsualiza o crea una cuenta de dueño; no desactiva cuentas existentes.'

    def add_arguments(self, parser):
        parser.add_argument('--correo', required=True)
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        correo = options['correo'].strip().lower()
        try:
            validate_email(correo)
        except ValidationError as exc:
            raise CommandError('El correo no es válido.') from exc
        usuario = get_user_model()
        if usuario.objects.filter(email__iexact=correo).exists():
            raise CommandError('El correo ya existe; no se modificó ninguna cuenta.')
        if usuario.objects.filter(username='dueno_piloto_pulso').exists():
            raise CommandError('El identificador del dueño ya existe; no se modificó ninguna cuenta.')
        if not options['aplicar']:
            self.stdout.write('Vista previa: se crearía un dueño; ninguna cuenta existente se modificaría.')
            return
        if connection.vendor != 'postgresql' or settings.DEBUG:
            raise CommandError('La creación pública requiere PostgreSQL y DEBUG desactivado.')
        privado = Path(settings.BASE_DIR) / '.piloto_privado'
        if not privado.is_dir() or privado.stat().st_mode & 0o077:
            raise CommandError('El directorio de credenciales debe existir y ser privado.')
        archivo = privado / 'acceso_dueno_publico.txt'
        try:
            descriptor = os.open(archivo, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        except FileExistsError as exc:
            raise CommandError('Ya existe el archivo de acceso; no se modificó ninguna cuenta.') from exc
        try:
            with transaction.atomic(), os.fdopen(descriptor, 'w', encoding='utf-8') as salida:
                clave = secrets.token_urlsafe(24)
                cuenta = usuario.objects.create_user(
                    username='dueno_piloto_pulso', email=correo, first_name='Dueño',
                    role='admin', password=clave, requiere_cambio_contrasena=True,
                )
                if not cuenta.is_staff or not cuenta.check_password(clave):
                    raise CommandError('No se pudo verificar la cuenta creada.')
                salida.write(f'{correo}\n{clave}\n')
                salida.flush()
                os.fsync(salida.fileno())
        except Exception:
            archivo.unlink(missing_ok=True)
            raise
        self.stdout.write('Cuenta creada y acceso guardado en el directorio privado; las cuentas existentes se conservaron.')
