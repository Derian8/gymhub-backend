"""Identifica únicamente los perfiles ficticios creados por herramientas conocidas."""
from django.db.models import Q

from .models import MemberProfile
from .simulacro import DOMINIO_SIMULACRO, GRUPO_SIMULACRO

GRUPO_SIN_CORREO_AUTOMATICO = 'sin_correos_automaticos'


def perfiles_ficticios_identificados():
    identificadores = Q(
        user__username__startswith='simulacro_cliente_',
        user__email__endswith=f'@{DOMINIO_SIMULACRO}',
        user__groups__name=GRUPO_SIMULACRO,
    )
    for numero in range(1, 11):
        nombre = f'piloto_ficticio_cliente_{numero:02}'
        identificadores |= Q(user__username=nombre, user__email__iexact=f'{nombre}@example.invalid')
    return MemberProfile.objects.filter(
        identificadores, user__role='member', user__is_staff=False, user__is_superuser=False,
    ).values('pk')


def excluir_ficticios(queryset, campo_miembro):
    return queryset.exclude(**{f'{campo_miembro}__in': perfiles_ficticios_identificados()})
