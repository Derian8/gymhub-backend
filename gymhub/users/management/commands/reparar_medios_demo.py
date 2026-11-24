"""Repara referencias del demo sin restablecer sesiones ni prescripciones."""
import json
import os

from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Q

from plans.models import CatalogoEjercicio, Exercise, PlantillaEjercicio
from progress.models import WorkoutSession
from users.medios_demo import reparar_medios_demo
from users.models import MemberProfile, User
from users.simulacro import DOMINIO_SIMULACRO, GRUPO_SIMULACRO


class Command(BaseCommand):
    help = 'Completa medios del demo. Por defecto revierte todos los cambios.'

    def add_arguments(self, parser):
        parser.add_argument('--administrador', required=True)
        parser.add_argument('--cliente', required=True)
        parser.add_argument('--aplicar', action='store_true')
        parser.add_argument('--respaldo')

    def handle(self, *args, **options):
        try:
            administrador = User.objects.get(
                email__iexact=options['administrador'], is_staff=True, is_active=True,
            )
            perfiles = MemberProfile.objects.filter(
                Q(user__email__iexact=options['cliente']) | Q(
                    user__groups__name=GRUPO_SIMULACRO,
                    user__email__endswith=f'@{DOMINIO_SIMULACRO}',
                    user__username__startswith='simulacro_cliente_',
                ),
                trainer_asignado=administrador, user__role='member',
                user__is_staff=False, user__is_superuser=False,
            ).distinct()
            if not perfiles.filter(user__email__iexact=options['cliente']).exists():
                raise CommandError('El cliente principal no pertenece al administrador.')
            with transaction.atomic():
                list(User.objects.select_for_update().filter(pk=administrador.pk))
                if options['aplicar']:
                    if not options['respaldo']:
                        raise CommandError('--aplicar requiere --respaldo en un archivo nuevo.')
                    objetos = [
                        *CatalogoEjercicio.objects.all(),
                        *Exercise.objects.filter(workout_day__plan__member__in=perfiles),
                        *WorkoutSession.objects.filter(member__in=perfiles, is_completed=False),
                        *PlantillaEjercicio.objects.filter(
                            dia__plantilla__trainer=administrador,
                            dia__plantilla__nombre__startswith='[DEMO] ',
                        ),
                    ]
                    descriptor = os.open(
                        options['respaldo'], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600,
                    )
                    with os.fdopen(descriptor, 'w') as archivo:
                        serializers.serialize('json', objetos, stream=archivo)
                        archivo.flush()
                        os.fsync(archivo.fileno())
                resumen = reparar_medios_demo(administrador, perfiles)
                if not options['aplicar']:
                    transaction.set_rollback(True)
                self.stdout.write(json.dumps({
                    'aplicado': options['aplicar'], **resumen,
                }))
        finally:
            connection.close()
