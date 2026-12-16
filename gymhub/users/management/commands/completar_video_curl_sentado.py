"""Añade una demostración de curl sentado al borrador personal, sin publicarlo."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from plans.models import Exercise, TrainingPlan
from users.audit import registrar_auditoria


NOMBRE_EJERCICIO = 'Curl de pierna'
VIDEO = 'https://www.youtube.com/watch?v=_2Kd0d-JEUM'


class Command(BaseCommand):
    help = 'Añade la demostración de curl sentado al borrador personal de Derian.'

    def add_arguments(self, parser):
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql' or settings.DEBUG:
            raise CommandError('Esta operación requiere PostgreSQL público y DEBUG desactivado.')
        with transaction.atomic():
            dueno = get_user_model().objects.select_for_update().filter(
                email__iexact='pulso0831@gmail.com', is_staff=True, is_active=True,
            ).first()
            planes = TrainingPlan.objects.select_for_update().filter(
                member__user__email__iexact='derianisaac.ar@gmail.com',
                name='Rutina personal - borrador privado', status='draft', is_active=False,
            )
            if not dueno or planes.count() != 1:
                raise CommandError('Dueño o borrador personal ausente o ambiguo.')
            plan = planes.get()
            ejercicios = list(Exercise.objects.select_for_update().filter(
                workout_day__plan=plan, name=NOMBRE_EJERCICIO,
            ))
            if len(ejercicios) != 1 or ejercicios[0].imagen_referencia_url or ejercicios[0].video_url or ejercicios[0].catalogo_ejercicio_id or ejercicios[0].detalle_catalogo_asignado:
                raise CommandError('El ejercicio o su referencia cambió; no se modificó nada.')
            ejercicio = ejercicios[0]
            if not options['aplicar']:
                self.stdout.write('Vista previa: se añadiría un video al curl sentado; el borrador no cambiaría de estado.')
                return
            ejercicio.video_url = VIDEO
            ejercicio.full_clean()
            ejercicio.save(update_fields=['video_url'])
            registrar_auditoria(dueno, 'completar_video_curl_sentado', 'TrainingPlan', plan.pk,
                               details={'ejercicio_id': ejercicio.pk, 'video_url': VIDEO})
        self.stdout.write('Video añadido al curl sentado; la rutina sigue en borrador.')
