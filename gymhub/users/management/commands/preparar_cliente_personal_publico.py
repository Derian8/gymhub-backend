"""Prepara una cuenta personal y su rutina como borrador, sin registrar pagos."""
import json
import os
import secrets
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, transaction
from django.utils.dateparse import parse_date

from billing.models import MemberSubscription
from billing.services import initialize_subscription
from users.audit import registrar_auditoria
from users.identificacion_muestra import GRUPO_SIN_CORREO_AUTOMATICO
from users.rutina_personal import crear_rutina_personal


def entorno_publico_valido():
    return connection.vendor == 'postgresql' and not settings.DEBUG


class Command(BaseCommand):
    help = 'Previsualiza o prepara una cuenta personal, un cobro pendiente y una rutina sin publicar.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--correo-cliente', required=True)
        parser.add_argument('--nombre-cliente', required=True)
        parser.add_argument('--inicio', required=True)
        parser.add_argument('--importe', required=True)
        parser.add_argument('--referencias', help='Archivo JSON privado con referencias provisionales, ordenadas por ejercicio.')
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        correo_dueno = options['correo_dueno'].strip().lower()
        correo_cliente = options['correo_cliente'].strip().lower()
        nombre = options['nombre_cliente'].strip()
        try:
            validate_email(correo_dueno)
            validate_email(correo_cliente)
            inicio = parse_date(options['inicio'])
            importe = Decimal(options['importe'])
        except (ValidationError, ValueError, InvalidOperation) as exc:
            raise CommandError('Indica correos, fecha e importe válidos.') from exc
        if not importe.is_finite() or importe <= 0 or importe.as_tuple().exponent < -2:
            raise CommandError('El importe debe ser positivo y tener como máximo dos decimales.')
        if not inicio or inicio.day != 10 or not nombre or correo_dueno == correo_cliente:
            raise CommandError('Indica un nombre, correos distintos y una fecha inicial que sea día 10.')
        usuarios = get_user_model()
        if not usuarios.objects.filter(email__iexact=correo_dueno, is_staff=True, is_active=True).exists():
            raise CommandError('No se encontró un dueño administrador activo.')
        if usuarios.objects.filter(email__iexact=correo_cliente).exists() or usuarios.objects.filter(username='cliente_personal_piloto').exists():
            raise CommandError('La cuenta o el identificador ya existe; no se modificaron datos.')
        if not options['aplicar']:
            self.stdout.write('Vista previa: se crearía la cuenta, un cobro pendiente y un borrador; no se registraría ningún pago.')
            return
        if not entorno_publico_valido():
            raise CommandError('La preparación pública requiere PostgreSQL y DEBUG desactivado.')
        texto = sys.stdin.read()
        referencias = None
        if options['referencias']:
            try:
                ruta = Path(options['referencias'])
                if ruta.stat().st_size > 1024 * 1024:
                    raise CommandError('El archivo de referencias es demasiado grande.')
                referencias = json.loads(ruta.read_text(encoding='utf-8'))
            except (OSError, ValueError) as exc:
                raise CommandError('No se pudo leer el archivo de referencias.') from exc
        privado = Path(settings.BASE_DIR) / '.piloto_privado'
        if not privado.is_dir() or privado.stat().st_mode & 0o077:
            raise CommandError('El directorio de credenciales debe existir y ser privado.')
        archivo = privado / 'acceso_cliente_personal_publico.txt'
        try:
            descriptor = os.open(archivo, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        except FileExistsError as exc:
            raise CommandError('Ya existe el archivo de acceso; no se modificaron datos.') from exc
        try:
            with transaction.atomic(), os.fdopen(descriptor, 'w', encoding='utf-8') as salida:
                dueno = usuarios.objects.select_for_update().filter(
                    email__iexact=correo_dueno, is_staff=True, is_active=True,
                ).first()
                if dueno is None:
                    raise CommandError('El dueño dejó de estar activo; no se modificaron datos.')
                if usuarios.objects.filter(email__iexact=correo_cliente).exists() or usuarios.objects.filter(username='cliente_personal_piloto').exists():
                    raise CommandError('La cuenta o el identificador ya existe; no se modificaron datos.')
                clave = secrets.token_urlsafe(24)
                cuenta = usuarios.objects.create_user(
                    username='cliente_personal_piloto', email=correo_cliente,
                    first_name=nombre, password=clave, role='member', requiere_cambio_contrasena=True,
                )
                grupo, _ = Group.objects.get_or_create(name=GRUPO_SIN_CORREO_AUTOMATICO)
                cuenta.groups.add(grupo)
                perfil = cuenta.memberprofile
                perfil.trainer_asignado = dueno
                perfil.save(update_fields=['trainer_asignado'])
                membresia = MemberSubscription.objects.create(
                    member=perfil, trainer=dueno, membership_name='Mensual',
                    agreed_price=importe, start_date=inicio, next_billing_date=inicio,
                    recurrence_type='monthly', cobro_mensual_dia_10=True,
                    grace_period_days=0, auto_generate_next=True, status='pending',
                )
                initialize_subscription(membresia)
                plan = crear_rutina_personal(perfil, texto, referencias=referencias)
                registrar_auditoria(dueno, 'preparar_cliente_personal', 'MemberProfile', perfil.pk, details={
                    'inicio_membresia': inicio.isoformat(), 'plan_borrador_id': plan.pk,
                })
                salida.write(f'{correo_cliente}\n{clave}\n')
                salida.flush()
                os.fsync(salida.fileno())
        except Exception:
            archivo.unlink(missing_ok=True)
            raise
        self.stdout.write('Cuenta y cobro pendiente creados; rutina en borrador sin publicar. Acceso guardado en el directorio privado.')
