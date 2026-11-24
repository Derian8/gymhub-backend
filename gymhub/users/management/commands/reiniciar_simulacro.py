"""Atajo explícito para repetir la presentación desde su estado inicial."""
from .poblar_demo import Command as PrepararDemo


class Command(PrepararDemo):
    help = 'Restaura el simulacro de 100 clientes. Sin --yes solo muestra la vista previa.'

    def handle(self, *args, **options):
        options['reiniciar'] = True
        return super().handle(*args, **options)
