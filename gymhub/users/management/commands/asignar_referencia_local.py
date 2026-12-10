"""Asigna una referencia visual revisada a un borrador del piloto aislado."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from django.db import connection, transaction

from plans.models import Exercise


class Command(BaseCommand):
    help = 'Añade una imagen HTTPS a ejercicios de un borrador local, sin sobrescribir referencias.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-cliente', required=True)
        parser.add_argument('--ejercicio', required=True)
        parser.add_argument('--imagen', required=True)

    def handle(self, *args, **options):
        ruta = Path(settings.BASE_DIR) / '.piloto_privado' / 'piloto.sqlite3'
        if (settings.SETTINGS_MODULE != 'gymhub.settings_piloto_local'
                or connection.vendor != 'sqlite'
                or Path(connection.settings_dict['NAME']).resolve() != ruta.resolve()
                or settings.RESEND_HABILITADO):
            raise CommandError('Este comando solo funciona en el piloto local aislado.')
        imagen = options['imagen']
        try:
            URLValidator(schemes=['https'])(imagen)
        except ValidationError as exc:
            raise CommandError('La referencia debe ser una URL HTTPS válida.') from exc
        with transaction.atomic():
            ejercicios = Exercise.objects.select_for_update().filter(
                workout_day__plan__member__user__email__iexact=options['correo_cliente'],
                workout_day__plan__name='Rutina personal - borrador privado',
                workout_day__plan__status='draft', name=options['ejercicio'],
            )
            elementos = list(ejercicios)
            if not elementos:
                raise CommandError('No se encontró el ejercicio en el borrador local.')
            if any(e.imagen_referencia_url not in ('', imagen) or e.catalogo_ejercicio_id
                   or e.detalle_catalogo_asignado or e.video_url for e in elementos):
                raise CommandError('Ya existe otra referencia; no se modificó el borrador.')
            ejercicios.filter(imagen_referencia_url='').update(imagen_referencia_url=imagen)
        self.stdout.write(self.style.SUCCESS(f'Referencia revisada guardada en {len(elementos)} ejercicios del borrador local.'))
