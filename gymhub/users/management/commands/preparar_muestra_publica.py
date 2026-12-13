"""Prepara una muestra identificable sin modificar ni borrar registros anteriores."""
import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, transaction
from django.db.models import Q

from users.casos_muestra import crear_casos_muestra
from users.audit import registrar_auditoria


def entorno_publico_valido():
    return connection.vendor == 'postgresql' and not settings.DEBUG


class Command(BaseCommand):
    help = 'Previsualiza o crea tres entrenadores y diez clientes ficticios, sin borrar datos.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--aplicar', action='store_true')
        parser.add_argument(
            '--protecciones-publicadas', action='store_true',
            help='Afirmación del operador: verificar antes el despliegue; esta bandera no lo comprueba.',
        )

    def handle(self, *args, **options):
        correo = options['correo_dueno'].strip().lower()
        try:
            validate_email(correo)
        except ValidationError as exc:
            raise CommandError('El correo del dueño no es válido.') from exc
        usuarios = get_user_model()
        if not usuarios.objects.filter(email__iexact=correo, is_staff=True, is_active=True).exists():
            raise CommandError('No se encontró un dueño administrador activo.')
        nombres = [f'piloto_ficticio_entrenador_{i:02}' for i in range(1, 4)] + [
            f'piloto_ficticio_cliente_{i:02}' for i in range(1, 11)
        ]
        colisiones = Q(username__in=nombres)
        for nombre in nombres:
            colisiones |= Q(email__iexact=f'{nombre}@example.invalid')
        if usuarios.objects.filter(colisiones).exists():
            raise CommandError('Ya existen identificadores de muestra; no se modificaron datos.')
        if not options['aplicar']:
            self.stdout.write('Vista previa: se crearían 3 entrenadores y 10 clientes ficticios; no se cambió ningún dato.')
            return
        if not entorno_publico_valido():
            raise CommandError('La carga pública requiere PostgreSQL y DEBUG desactivado.')
        if not options['protecciones_publicadas']:
            raise CommandError('Antes de aplicar, verifica en el despliegue las protecciones financieras y de notificaciones.')
        privado = Path(settings.BASE_DIR) / '.piloto_privado'
        if not privado.is_dir() or privado.stat().st_mode & 0o077:
            raise CommandError('El directorio de credenciales debe existir y ser privado.')
        archivo = privado / 'accesos_entrenadores_muestra_publica.txt'
        try:
            descriptor = os.open(archivo, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        except FileExistsError as exc:
            raise CommandError('Ya existe el archivo de accesos; no se modificaron datos.') from exc
        try:
            with transaction.atomic(), os.fdopen(descriptor, 'w', encoding='utf-8') as salida:
                dueno = usuarios.objects.select_for_update().filter(
                    email__iexact=correo, is_staff=True, is_active=True,
                ).first()
                if dueno is None:
                    raise CommandError('El dueño dejó de estar activo; no se modificaron datos.')
                crear_casos_muestra()
                for numero in range(1, 4):
                    entrenador = usuarios.objects.get(username=f'piloto_ficticio_entrenador_{numero:02}')
                    clave = secrets.token_urlsafe(24)
                    entrenador.set_password(clave)
                    entrenador.requiere_cambio_contrasena = True
                    entrenador.save(update_fields=['password', 'requiere_cambio_contrasena'])
                    salida.write(f'{entrenador.email}\n{clave}\n\n')
                registrar_auditoria(dueno, 'crear_muestra_ficticia', 'muestra', 'piloto', details={
                    'entrenadores': 3, 'clientes': 10, 'cobros': 9,
                })
                salida.flush()
                os.fsync(salida.fileno())
        except Exception:
            archivo.unlink(missing_ok=True)
            raise
        self.stdout.write('Muestra creada; accesos temporales guardados en el directorio privado. No se borraron datos.')
