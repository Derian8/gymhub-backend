"""Resuelve un ingreso escaneado únicamente después de regularizar la membresía."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from users.models import MemberProfile
from .models import Attendance, IngresoPendienteQr


@transaction.atomic
def resolver_ingreso_pendiente(cliente, *, vigencia, ahora=None):
    """Consume el intento reciente sin reabrir una asistencia con salida."""
    if not isinstance(vigencia, timedelta) or vigencia <= timedelta(0):
        raise ValueError('La vigencia del ingreso pendiente debe ser positiva.')
    ahora = ahora or timezone.now()
    cliente = MemberProfile.objects.select_for_update().get(pk=cliente.pk)
    ingreso = IngresoPendienteQr.objects.select_for_update().filter(cliente=cliente).first()
    if not ingreso:
        return {'estado': 'sin_ingreso_pendiente', 'asistencia_id': None}

    antiguedad = ahora - ingreso.escaneado_en
    if antiguedad < timedelta(0) or antiguedad > vigencia or timezone.localdate(ingreso.escaneado_en) != timezone.localdate(ahora):
        ingreso.delete()
        return {'estado': 'ingreso_vencido', 'asistencia_id': None}

    asistencia = Attendance.objects.select_for_update().filter(
        member=cliente, attendance_date=timezone.localdate(ahora),
    ).first()
    if asistencia:
        ingreso.delete()
        return {
            'estado': 'salida_registrada' if asistencia.check_out_time else 'existente',
            'asistencia_id': asistencia.pk,
        }

    asistencia = Attendance.objects.create(
        member=cliente, checked_in_by=ingreso.escaneado_por,
        attendance_date=timezone.localdate(ahora), check_in_time=ahora,
        notes='Ingreso escaneado y registrado al confirmar el pago.',
    )
    ingreso.delete()
    return {'estado': 'registrada', 'asistencia_id': asistencia.pk}
