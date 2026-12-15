from datetime import datetime, timedelta, timezone as zona_horaria
from unittest.mock import patch

import pytest
from django.utils import timezone

from attendance.ingreso_pendiente import resolver_ingreso_pendiente
from attendance.models import Attendance, IngresoPendienteQr


pytestmark = pytest.mark.django_db


def test_registra_una_asistencia_y_consume_el_ingreso(member_profile, admin_user):
    IngresoPendienteQr.objects.create(cliente=member_profile, escaneado_por=admin_user)
    resultado = resolver_ingreso_pendiente(member_profile, vigencia=timedelta(minutes=15))
    asistencia = Attendance.objects.get(pk=resultado['asistencia_id'])
    assert resultado['estado'] == 'registrada'
    assert asistencia.member == member_profile
    assert asistencia.checked_in_by == admin_user
    assert not IngresoPendienteQr.objects.exists()
    assert resolver_ingreso_pendiente(member_profile, vigencia=timedelta(minutes=15))['estado'] == 'sin_ingreso_pendiente'
    assert Attendance.objects.filter(member=member_profile).count() == 1


def test_descarta_ingreso_vencido_sin_inventar_asistencia(member_profile, admin_user):
    ahora = timezone.now()
    IngresoPendienteQr.objects.create(cliente=member_profile, escaneado_por=admin_user, escaneado_en=ahora - timedelta(minutes=16))
    assert resolver_ingreso_pendiente(member_profile, vigencia=timedelta(minutes=15), ahora=ahora)['estado'] == 'ingreso_vencido'
    assert not Attendance.objects.filter(member=member_profile).exists()


def test_no_traslada_una_entrada_al_dia_siguiente_en_costa_rica(member_profile, admin_user):
    escaneo = datetime(2026, 12, 16, 5, 59, tzinfo=zona_horaria.utc)
    pago = escaneo + timedelta(minutes=2)
    IngresoPendienteQr.objects.create(cliente=member_profile, escaneado_por=admin_user, escaneado_en=escaneo)
    resultado = resolver_ingreso_pendiente(member_profile, vigencia=timedelta(minutes=15), ahora=pago)
    assert resultado['estado'] == 'ingreso_vencido'
    assert not Attendance.objects.filter(member=member_profile).exists()


def test_rechaza_una_vigencia_no_positiva(member_profile):
    with pytest.raises(ValueError, match='positiva'):
        resolver_ingreso_pendiente(member_profile, vigencia=timedelta(0))


def test_error_al_guardar_asistencia_no_consume_el_escaneo(member_profile, admin_user):
    IngresoPendienteQr.objects.create(cliente=member_profile, escaneado_por=admin_user)
    with patch('attendance.ingreso_pendiente.Attendance.objects.create', side_effect=RuntimeError('fallo de prueba')):
        with pytest.raises(RuntimeError, match='fallo de prueba'):
            resolver_ingreso_pendiente(member_profile, vigencia=timedelta(minutes=15))
    assert IngresoPendienteQr.objects.filter(cliente=member_profile).exists()
    assert not Attendance.objects.filter(member=member_profile).exists()


@pytest.mark.parametrize(('salida', 'estado'), [(False, 'existente'), (True, 'salida_registrada')])
def test_reutiliza_entrada_y_no_reabre_una_salida(member_profile, admin_user, salida, estado):
    asistencia = Attendance.objects.create(member=member_profile, check_out_time=timezone.now() if salida else None)
    IngresoPendienteQr.objects.create(cliente=member_profile, escaneado_por=admin_user)
    resultado = resolver_ingreso_pendiente(member_profile, vigencia=timedelta(minutes=15))
    assert resultado == {'estado': estado, 'asistencia_id': asistencia.pk}
    asistencia.refresh_from_db()
    assert bool(asistencia.check_out_time) is salida
    assert Attendance.objects.filter(member=member_profile).count() == 1
