"""Desactiva perfiles sintéticos identificados sin borrar su historial."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, transaction

from users.audit import registrar_auditoria
from users.models import MemberProfile
from users.simulacro import DOMINIO_SIMULACRO, GRUPO_SIMULACRO


def entorno_publico_valido():
    return connection.vendor == 'postgresql' and not settings.DEBUG


def perfiles_simulacro():
    return MemberProfile.objects.filter(
        user__username__startswith='simulacro_cliente_',
        user__email__endswith=f'@{DOMINIO_SIMULACRO}',
        user__groups__name=GRUPO_SIMULACRO,
        user__role='member', user__is_staff=False, user__is_superuser=False,
    ).distinct()


class Command(BaseCommand):
    help = 'Previsualiza o desactiva perfiles del simulacro; nunca elimina registros.'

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
        if not usuarios.objects.filter(email__iexact=correo, is_active=True, is_staff=True).exists():
            raise CommandError('No se encontró un dueño administrador activo.')
        candidatos = perfiles_simulacro()
        if not options['aplicar']:
            self.stdout.write(f'Vista previa: {candidatos.count()} perfiles identificados; no se modificó ningún dato.')
            return
        if not entorno_publico_valido():
            raise CommandError('La operación pública requiere PostgreSQL y DEBUG desactivado.')
        with transaction.atomic():
            dueno = usuarios.objects.select_for_update().filter(
                email__iexact=correo, is_active=True, is_staff=True,
            ).first()
            if dueno is None:
                raise CommandError('El dueño dejó de estar activo; no se modificaron datos.')
            ids = list(candidatos.values_list('pk', flat=True))
            perfiles = list(MemberProfile.objects.select_for_update().filter(pk__in=ids).values_list('pk', 'user_id', 'is_active'))
            ids_usuarios = [usuario_id for _, usuario_id, _ in perfiles]
            cuentas = list(usuarios.objects.select_for_update().filter(pk__in=ids_usuarios).values_list('pk', 'is_active'))
            if set(ids) != set(perfiles_simulacro().values_list('pk', flat=True)):
                raise CommandError('La selección cambió durante la operación; no se modificaron datos.')
            perfiles_cambiados = MemberProfile.objects.filter(pk__in=ids, is_active=True).update(is_active=False)
            cuentas_cambiadas = usuarios.objects.filter(pk__in=ids_usuarios, is_active=True).update(is_active=False)
            registrar_auditoria(dueno, 'retirar_perfiles_simulacro', 'muestra', 'simulacro', details={
                'perfiles_identificados': len(ids), 'perfiles_desactivados': perfiles_cambiados,
                'cuentas_desactivadas': cuentas_cambiadas,
                'ids_perfiles_desactivados': [pk for pk, _, activo in perfiles if activo],
                'ids_cuentas_desactivadas': [pk for pk, activo in cuentas if activo],
            })
        self.stdout.write(f'Perfiles identificados: {len(ids)}; perfiles desactivados: {perfiles_cambiados}; cuentas desactivadas: {cuentas_cambiadas}. No se borraron datos.')
