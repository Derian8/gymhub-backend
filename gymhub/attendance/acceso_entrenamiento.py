"""Una membresía vigente necesita entrada de hoy o pago que regularizó el acceso hoy."""
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from billing.services import current_member_membership, membership_access
from .models import Attendance, PermisoEntrenamientoPago


def estado_acceso_entrenamiento(cliente):
    acceso = membership_access(cliente)
    if not acceso['allowed']:
        return {
            'habilitado': False, 'motivo': acceso['reason'],
            'mensaje': 'Tenés que regularizar tu membresía para habilitar los ejercicios.',
        }
    hoy = timezone.localdate()
    if Attendance.objects.filter(
        member=cliente, attendance_date=hoy, check_out_time__isnull=True,
    ).exists():
        return {'habilitado': True, 'motivo': 'asistencia', 'mensaje': ''}
    suscripcion = current_member_membership(cliente)
    if suscripcion and PermisoEntrenamientoPago.objects.filter(
        cliente=cliente, fecha=hoy, pago__status='paid',
        pago__schedule__subscription=suscripcion,
    ).exists():
        return {'habilitado': True, 'motivo': 'pago', 'mensaje': ''}
    return {
        'habilitado': False, 'motivo': 'asistencia_requerida',
        'mensaje': 'Registrá tu asistencia en recepción para habilitar los ejercicios.',
    }


def exigir_acceso_entrenamiento(cliente):
    estado = estado_acceso_entrenamiento(cliente)
    if not estado['habilitado']:
        raise PermissionDenied({'message': estado['mensaje'], 'reason': estado['motivo']})
    return estado
