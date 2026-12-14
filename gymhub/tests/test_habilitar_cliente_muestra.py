from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from django.utils import timezone

from attendance.models import Attendance
from billing.models import PaymentRecord
from plans.models import TrainingPlan
from users.casos_muestra import crear_casos_muestra
from users.models import AuditLog, User


@pytest.mark.django_db
def test_habilita_solo_cliente_ficticio_y_conserva_datos(tmp_path, admin_user, mailoutbox):
    crear_casos_muestra()
    cliente = User.objects.get(username='piloto_ficticio_cliente_01')
    TrainingPlan.objects.create(member=cliente.memberprofile, trainer=admin_user, name='Plan',
                                start_date=timezone.localdate(), status='active', is_active=True)
    pagos_antes = list(PaymentRecord.objects.order_by('pk').values())
    directorio = tmp_path / '.piloto_privado'
    directorio.mkdir(mode=0o700)
    archivo = directorio / 'acceso_cliente_muestra_publica.txt'
    salida = StringIO()
    call_command('habilitar_cliente_muestra', correo_dueno=admin_user.email, numero=1, stdout=salida)
    assert 'Vista previa' in salida.getvalue() and not archivo.exists()
    with override_settings(BASE_DIR=tmp_path, DEBUG=False):
        with patch('users.management.commands.habilitar_cliente_muestra.entorno_publico_valido', return_value=True):
            call_command('habilitar_cliente_muestra', correo_dueno=admin_user.email, numero=1, aplicar=True)
            with pytest.raises(CommandError, match='ya tiene contraseña'):
                call_command('habilitar_cliente_muestra', correo_dueno=admin_user.email, numero=1, aplicar=True)
    cliente.refresh_from_db()
    correo, clave = archivo.read_text().splitlines()
    assert correo == cliente.email and cliente.check_password(clave) and cliente.requiere_cambio_contrasena
    assert archivo.stat().st_mode & 0o077 == 0
    assert User.objects.filter(username__startswith='piloto_ficticio_cliente_').count() == 10
    assert all(not usuario.has_usable_password() for usuario in User.objects.filter(username__startswith='piloto_ficticio_cliente_').exclude(pk=cliente.pk))
    assert list(PaymentRecord.objects.order_by('pk').values()) == pagos_antes
    assert not Attendance.objects.exists() and not mailoutbox
    assert AuditLog.objects.filter(user=admin_user, action_type='habilitar_cliente_muestra').count() == 1


@pytest.mark.django_db
def test_no_habilita_si_no_tiene_rutina_o_numero_no_autorizado(admin_user):
    crear_casos_muestra()
    with pytest.raises(CommandError, match='membresía vigente y rutina activa'):
        call_command('habilitar_cliente_muestra', correo_dueno=admin_user.email, numero=1)
    with pytest.raises(CommandError):
        call_command('habilitar_cliente_muestra', correo_dueno=admin_user.email, numero=5)
