"""Completa variantes verificadas en un borrador personal sin sobrescribir."""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator, validate_email
from django.db import connection, transaction

from plans.models import Exercise, TrainingPlan
from users.audit import registrar_auditoria


CANTIDADES_CONFIRMADAS = {
    'Extensión tras nuca': 2,
    'Elevación de piernas': 1,
    'Sentadilla con barra libre': 1,
}
NOMBRES_CONFIRMADOS = tuple(CANTIDADES_CONFIRMADAS)


def ejercicios_validos(ejercicios):
    return (
        len(ejercicios) == sum(CANTIDADES_CONFIRMADAS.values())
        and all(sum(e.name == nombre for e in ejercicios) == cantidad
                for nombre, cantidad in CANTIDADES_CONFIRMADAS.items())
    )


def entorno_publico_valido():
    return connection.vendor == 'postgresql' and not settings.DEBUG


class Command(BaseCommand):
    help = 'Añade imágenes confirmadas a un borrador personal sin publicar ni sobrescribir.'

    def add_arguments(self, parser):
        parser.add_argument('--correo-dueno', required=True)
        parser.add_argument('--correo-cliente', required=True)
        parser.add_argument('--referencias', required=True)
        parser.add_argument('--aplicar', action='store_true')

    def handle(self, *args, **options):
        correo_dueno = options['correo_dueno'].strip().lower()
        correo_cliente = options['correo_cliente'].strip().lower()
        try:
            validate_email(correo_dueno)
            validate_email(correo_cliente)
            ruta = Path(options['referencias'])
            if ruta.stat().st_size > 1024 * 1024:
                raise CommandError('El archivo de referencias es demasiado grande.')
            referencias = json.loads(ruta.read_text(encoding='utf-8'))
        except (ValidationError, OSError, ValueError) as exc:
            raise CommandError('No se pudieron validar los correos o las referencias.') from exc
        if not isinstance(referencias, list):
            raise CommandError('El archivo de referencias no contiene una lista válida.')
        urls = {}
        validar_url = URLValidator(schemes=['https'])
        for nombre in NOMBRES_CONFIRMADOS:
            coincidencias = [item for item in referencias if isinstance(item, dict) and item.get('name') == nombre]
            if len(coincidencias) != 1:
                raise CommandError('Las referencias confirmadas no son inequívocas.')
            url = coincidencias[0].get('imagen_referencia_url')
            try:
                validar_url(url)
            except (ValidationError, TypeError) as exc:
                raise CommandError('Una referencia confirmada no es una URL HTTPS válida.') from exc
            urls[nombre] = url
        usuarios = get_user_model()
        duenos = usuarios.objects.filter(email__iexact=correo_dueno, is_staff=True, is_active=True)
        if not duenos.exists():
            raise CommandError('No se encontró un dueño administrador activo.')
        planes = TrainingPlan.objects.filter(
            member__user__email__iexact=correo_cliente, name='Rutina personal - borrador privado',
            status='draft', is_active=False,
        )
        if planes.count() != 1:
            raise CommandError('No se encontró un único borrador personal válido.')
        plan = planes.first()
        ejercicios = list(Exercise.objects.filter(workout_day__plan=plan, name__in=NOMBRES_CONFIRMADOS))
        if not ejercicios_validos(ejercicios):
            raise CommandError('Los ejercicios confirmados no son inequívocos.')
        if any(e.imagen_referencia_url or e.video_url or e.catalogo_ejercicio_id for e in ejercicios):
            raise CommandError('Ya existe una referencia; no se sobrescribió ningún ejercicio.')
        if not options['aplicar']:
            self.stdout.write('Vista previa: se añadirían cuatro referencias al borrador; no se modificó ningún dato.')
            return
        if not entorno_publico_valido():
            raise CommandError('La operación pública requiere PostgreSQL y DEBUG desactivado.')
        with transaction.atomic():
            dueno = usuarios.objects.select_for_update().filter(email__iexact=correo_dueno, is_staff=True, is_active=True).first()
            plan = TrainingPlan.objects.select_for_update().filter(pk=plan.pk, status='draft', is_active=False).first()
            if not dueno or not plan:
                raise CommandError('El dueño o el borrador cambió; no se modificaron datos.')
            ejercicios = list(Exercise.objects.select_for_update().filter(workout_day__plan=plan, name__in=NOMBRES_CONFIRMADOS))
            if not ejercicios_validos(ejercicios):
                raise CommandError('Los ejercicios cambiaron; no se modificaron datos.')
            if any(e.imagen_referencia_url or e.video_url or e.catalogo_ejercicio_id for e in ejercicios):
                raise CommandError('Una referencia cambió; no se sobrescribió ningún ejercicio.')
            for ejercicio in ejercicios:
                ejercicio.imagen_referencia_url = urls[ejercicio.name]
                ejercicio.full_clean()
                ejercicio.save(update_fields=['imagen_referencia_url'])
            registrar_auditoria(dueno, 'completar_variantes_personales', 'TrainingPlan', plan.pk, details={
                'ejercicios': [ejercicio.pk for ejercicio in ejercicios],
            })
        self.stdout.write('Se añadieron cuatro imágenes al borrador; la rutina no se publicó.')
