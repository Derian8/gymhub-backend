"""Completa el demo existente; el reinicio es explícito y opcional."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from users.demo import administrador_demo, perfiles_demo, poblar_rutinas_demo, reiniciar_demo
from users.simulacro import asegurar_clientes_simulacro, preparar_perfiles_simulacro


class Command(BaseCommand):
    help = 'Amplía los datos demo existentes. --reiniciar vuelve al estado base.'

    def add_arguments(self, parser):
        parser.add_argument('--yes', action='store_true')
        parser.add_argument('--reiniciar', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        if not (settings.DEBUG and settings.DEMO_HABILITADO):
            raise CommandError('El simulacro solo se permite con DEBUG y DEMO_HABILITADO activos.')
        perfiles = perfiles_demo()
        if not perfiles:
            raise CommandError('No hay clientes demo. Revisá DEMO_CORREOS_CLIENTES y las cuentas existentes.')
        for perfil in perfiles:
            self.stdout.write(perfil.user.email)
        if not options['yes']:
            self.stdout.write('Base prevista: 100 clientes, 10 atrasados y 5 inactivos.')
            self.stdout.write('Vista previa: no se modificó nada. Usá --yes para aplicar.')
            return
        administrador = administrador_demo()
        if options['reiniciar']:
            reiniciar_demo()
        else:
            perfiles = asegurar_clientes_simulacro()
            preparar_perfiles_simulacro(perfiles, administrador)
            poblar_rutinas_demo(administrador)
        self.stdout.write(self.style.SUCCESS('Demo preparado con rutinas y datos de ejemplo.'))
