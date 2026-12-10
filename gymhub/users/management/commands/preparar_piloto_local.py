"""Prepara cuentas y membresía de prueba únicamente en la base local aislada."""
import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, transaction
from django.utils.dateparse import parse_date

from billing.models import MemberSubscription
from billing.services import initialize_subscription


class Command(BaseCommand):
    help = 'Crea dos cuentas iniciales y una membresía pendiente en el piloto local aislado.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-administrador', required=True)
        parser.add_argument('--correo-cliente', required=True)
        parser.add_argument('--nombre-cliente', required=True)
        parser.add_argument('--inicio', required=True)

    def handle(self, *args, **options):
        ruta_esperada = Path(settings.BASE_DIR) / '.piloto_privado' / 'piloto.sqlite3'
        if (settings.SETTINGS_MODULE != 'gymhub.settings_piloto_local'
                or connection.vendor != 'sqlite'
                or Path(connection.settings_dict['NAME']).resolve() != ruta_esperada.resolve()
                or settings.RESEND_HABILITADO):
            raise CommandError('Este comando solo funciona en la base local aislada del piloto.')
        try:
            inicio = parse_date(options['inicio'])
        except ValueError as exc:
            raise CommandError('El inicio debe ser una fecha válida que sea día 10.') from exc
        if not inicio or inicio.day != 10:
            raise CommandError('El inicio debe ser una fecha válida que sea día 10.')
        correo_admin = options['correo_administrador'].strip().lower()
        correo_cliente = options['correo_cliente'].strip().lower()
        nombre = options['nombre_cliente'].strip()
        if not correo_admin or not correo_cliente or correo_admin == correo_cliente or not nombre:
            raise CommandError('Indica correos distintos y el nombre del cliente.')
        try:
            validate_email(correo_admin)
            validate_email(correo_cliente)
        except ValidationError as exc:
            raise CommandError('Indica correos válidos.') from exc
        usuario = get_user_model()
        if usuario.objects.filter(email__iexact=correo_admin).exists() or usuario.objects.filter(email__iexact=correo_cliente).exists():
            raise CommandError('Alguna cuenta ya existe; no se modificaron datos.')

        credenciales = ruta_esperada.parent / 'accesos_iniciales.txt'
        claves = [secrets.token_urlsafe(18), secrets.token_urlsafe(18)]
        try:
            descriptor = os.open(credenciales, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise CommandError('Ya existe el archivo de accesos; no se modificaron datos.') from exc
        try:
            with transaction.atomic(), os.fdopen(descriptor, 'w', encoding='utf-8') as archivo:
                admin = usuario.objects.create_user(
                    username='administrador_pulso_local', email=correo_admin,
                    password=claves[0], role='admin', requiere_cambio_contrasena=True,
                )
                cliente = usuario.objects.create_user(
                    username='cliente_piloto_local', email=correo_cliente,
                    first_name=nombre, password=claves[1], role='member',
                    requiere_cambio_contrasena=True,
                )
                perfil = cliente.memberprofile
                perfil.trainer_asignado = admin
                perfil.save(update_fields=['trainer_asignado'])
                membresia = MemberSubscription.objects.create(
                    member=perfil, trainer=admin, membership_name='Mensual piloto local',
                    agreed_price='12500.00', start_date=inicio, next_billing_date=inicio,
                    recurrence_type='monthly', cobro_mensual_dia_10=True,
                    grace_period_days=0, auto_generate_next=True, status='pending',
                    commercial_notes='Preparación local; no representa un pago recibido.',
                )
                initialize_subscription(membresia)
                archivo.write(f'Administración: {correo_admin}\nContraseña temporal: {claves[0]}\n\n')
                archivo.write(f'Cliente: {correo_cliente}\nContraseña temporal: {claves[1]}\n')
                archivo.flush()
                os.fsync(archivo.fileno())
        except Exception:
            credenciales.unlink(missing_ok=True)
            raise
        self.stdout.write(self.style.SUCCESS('Cuentas locales y membresía pendiente creadas; accesos guardados en el directorio privado.'))
