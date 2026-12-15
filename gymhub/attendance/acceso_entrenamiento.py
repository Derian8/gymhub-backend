"""Una membresía vigente necesita una entrada de hoy sin salida."""
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from billing.services import membership_access
from .models import Attendance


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
    return {
        'habilitado': False, 'motivo': 'asistencia_requerida',
        'mensaje': 'Escaneá tu QR en recepción para registrar la asistencia y habilitar los ejercicios.',
    }


def exigir_acceso_entrenamiento(cliente):
    estado = estado_acceso_entrenamiento(cliente)
    if not estado['habilitado']:
        raise PermissionDenied({'message': estado['mensaje'], 'reason': estado['motivo']})
    return estado
