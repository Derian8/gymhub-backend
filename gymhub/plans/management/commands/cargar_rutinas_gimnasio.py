import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from plans.biblioteca_gimnasio import cargar_biblioteca, revisar_biblioteca


class Command(BaseCommand):
    help = 'Previsualiza o agrega ocho rutinas de gimnasio sin reemplazar planes ni rutinas existentes.'

    def add_arguments(self, parser):
        parser.add_argument('--administrador', required=True, help='Correo del administrador propietario.')
        parser.add_argument('--aplicar', action='store_true', help='Guarda las nuevas rutinas; por defecto solo revisa.')
        parser.add_argument('--activar-completas', action='store_true', help='Activa solo las nuevas rutinas con todos sus videos y animaciones.')
        parser.add_argument('--completar-medios', action='store_true', help='Completa los medios vacíos con las demostraciones revisadas de gimnasio.')

    def handle(self, *args, **options):
        administrador = get_user_model().objects.filter(
            email__iexact=options['administrador'], is_active=True, is_staff=True,
        ).first()
        if not administrador:
            raise CommandError('No existe un administrador activo con ese correo.')
        try:
            if options['aplicar']:
                resultado = cargar_biblioteca(
                    administrador, options['activar_completas'], options['completar_medios'],
                )
            else:
                _, resumen = revisar_biblioteca()
                resultado = {'previsualizacion': True, 'rutinas': resumen}
        except ValidationError as error:
            raise CommandError('; '.join(error.messages)) from error
        self.stdout.write(json.dumps(resultado, ensure_ascii=False))
