"""Corrige una etiqueta temporal en una rutina ya publicada."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from plans.models import TrainingPlan
from users.audit import registrar_auditoria


class Command(BaseCommand):
    help = 'Cambia únicamente el título temporal de la rutina personal publicada.'

    def add_arguments(self, parser):
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql' or settings.DEBUG:
            raise CommandError('Esta operación requiere PostgreSQL y DEBUG desactivado.')
        with transaction.atomic():
            dueno = get_user_model().objects.select_for_update().filter(
                email__iexact='pulso0831@gmail.com', is_staff=True, is_active=True,
            ).first()
            planes = TrainingPlan.objects.select_for_update().filter(
                member__user__email__iexact='derianisaac.ar@gmail.com',
                name='Rutina personal - borrador privado', status='active', is_active=True,
            )
            if not dueno or planes.count() != 1:
                raise CommandError('Dueño o rutina activa ausente o ambiguo.')
            plan = planes.get()
            if plan.workout_days.count() != 4:
                raise CommandError('La estructura de la rutina cambió.')
            if not options['aplicar']:
                self.stdout.write('Vista previa: el título pasaría a «Rutina personal de Derian».')
                return
            titulo_anterior = plan.name
            plan.name = 'Rutina personal de Derian'
            plan.save(update_fields=['name'])
            registrar_auditoria(dueno, 'corregir_nombre_rutina_personal', 'TrainingPlan', plan.pk,
                               details={'anterior': titulo_anterior, 'nuevo': plan.name})
        self.stdout.write('Título de la rutina corregido; prescripción y membresía intactas.')
