"""Revoca una cuenta demo después de verificar el acceso del dueño."""
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from users.audit import registrar_auditoria


class Command(BaseCommand):
    help = 'Desactiva una cuenta demo concreta conservando sus registros y el acceso del dueño.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--correo-demo', required=True)
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        correo_dueno = options['correo_dueno'].strip().lower()
        correo_demo = options['correo_demo'].strip().lower()
        if not correo_dueno or not correo_demo or correo_dueno == correo_demo:
            raise CommandError('Las cuentas deben ser distintas.')
        archivo = Path(settings.BASE_DIR) / '.piloto_privado' / 'acceso_dueno_publico.txt'
        if not archivo.is_file() or archivo.is_symlink() or archivo.stat().st_mode & 0o077:
            raise CommandError('No existe un archivo privado de acceso del dueño válido.')
        lineas = archivo.read_text(encoding='utf-8').splitlines()
        if len(lineas) != 2 or lineas[0].lower() != correo_dueno or not lineas[1]:
            raise CommandError('El archivo privado no corresponde al dueño indicado.')
        if options['aplicar'] and (connection.vendor != 'postgresql' or settings.DEBUG):
            raise CommandError('La desactivación pública requiere PostgreSQL y DEBUG desactivado.')
        with transaction.atomic():
            usuarios = get_user_model().objects.select_for_update() if options['aplicar'] else get_user_model().objects
            try:
                dueno = usuarios.get(email__iexact=correo_dueno)
                demo = usuarios.get(email__iexact=correo_demo)
            except get_user_model().DoesNotExist as exc:
                raise CommandError('Falta alguna cuenta requerida; no se modificaron datos.') from exc
            if not dueno.is_active or not dueno.is_staff or not dueno.check_password(lineas[1]):
                raise CommandError('No se pudo verificar el acceso administrativo del dueño.')
            if not demo.is_staff or demo.is_superuser:
                raise CommandError('La cuenta demo no coincide con el alcance permitido.')
            if not demo.is_active:
                raise CommandError('La cuenta demo ya está desactivada; no se modificaron datos.')
            if options['aplicar']:
                demo.is_active = False
                demo.save(update_fields=['is_active'])
                registrar_auditoria(dueno, 'desactivar_administrador_demo', 'User', demo.id,
                                    details={'motivo': 'Retiro del acceso público de simulacro.'})
        if options['aplicar']:
            self.stdout.write('Acceso demo desactivado; cuenta y registros conservados.')
        else:
            self.stdout.write('Vista previa: se desactivaría únicamente el acceso demo indicado.')
