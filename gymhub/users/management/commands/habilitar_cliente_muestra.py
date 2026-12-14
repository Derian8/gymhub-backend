"""Habilita una cuenta ficticia concreta sin modificar pagos ni asistencia."""
import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, transaction

from billing.services import membership_access
from plans.models import TrainingPlan
from users.audit import registrar_auditoria


def entorno_publico_valido():
    return connection.vendor == 'postgresql' and not settings.DEBUG


class Command(BaseCommand):
    help = 'Previsualiza o habilita el acceso temporal de un cliente ficticio con rutina vigente.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--numero', required=True, type=int, choices=range(1, 5))
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        if options['numero'] not in range(1, 5):
            raise CommandError('Selecciona uno de los cuatro clientes ficticios vigentes.')
        correo = options['correo_dueno'].strip().lower()
        try:
            validate_email(correo)
        except ValidationError as exc:
            raise CommandError('El correo del dueño no es válido.') from exc
        usuarios = get_user_model()
        if not usuarios.objects.filter(email__iexact=correo, is_staff=True, is_active=True).exists():
            raise CommandError('No se encontró un dueño administrador activo.')
        nombre = f'piloto_ficticio_cliente_{options["numero"]:02}'

        def obtener_cliente(bloquear=False):
            consulta = usuarios.objects.select_for_update() if bloquear else usuarios.objects
            cliente = consulta.filter(
                username=nombre, email__iexact=f'{nombre}@example.invalid', role='member',
                is_active=True, is_staff=False, is_superuser=False,
            ).first()
            if not cliente or cliente.has_usable_password():
                raise CommandError('El cliente ficticio no existe o ya tiene contraseña; no se modificaron datos.')
            perfil = cliente.memberprofile
            if (not perfil.is_active or not membership_access(perfil)['allowed']
                    or not TrainingPlan.objects.filter(member=perfil, status='active', is_active=True).exists()):
                raise CommandError('El cliente ficticio requiere membresía vigente y rutina activa.')
            return cliente

        obtener_cliente()
        if not options['aplicar']:
            self.stdout.write('Vista previa: se habilitaría una cuenta ficticia; no se modificó ningún dato.')
            return
        if not entorno_publico_valido():
            raise CommandError('La operación pública requiere PostgreSQL y DEBUG desactivado.')
        privado = Path(settings.BASE_DIR) / '.piloto_privado'
        if not privado.is_dir() or privado.stat().st_mode & 0o077:
            raise CommandError('El directorio de credenciales debe existir y ser privado.')
        archivo = privado / 'acceso_cliente_muestra_publica.txt'
        try:
            descriptor = os.open(archivo, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        except FileExistsError as exc:
            raise CommandError('Ya existe el archivo de acceso; no se modificaron datos.') from exc
        try:
            with transaction.atomic(), os.fdopen(descriptor, 'w', encoding='utf-8') as salida:
                dueno = usuarios.objects.select_for_update().filter(email__iexact=correo, is_staff=True, is_active=True).first()
                if dueno is None:
                    raise CommandError('El dueño dejó de estar activo; no se modificaron datos.')
                cliente = obtener_cliente(bloquear=True)
                clave = secrets.token_urlsafe(24)
                cliente.set_password(clave)
                cliente.requiere_cambio_contrasena = True
                cliente.save(update_fields=['password', 'requiere_cambio_contrasena'])
                registrar_auditoria(dueno, 'habilitar_cliente_muestra', 'User', cliente.pk)
                salida.write(f'{cliente.email}\n{clave}\n')
                salida.flush()
                os.fsync(salida.fileno())
        except Exception:
            archivo.unlink(missing_ok=True)
            raise
        self.stdout.write('Acceso ficticio habilitado; clave temporal guardada en el directorio privado.')
