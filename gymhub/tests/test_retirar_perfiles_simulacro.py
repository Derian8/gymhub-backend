from io import StringIO
from unittest.mock import patch

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from attendance.models import Attendance
from billing.models import PaymentRecord, PaymentSchedule
from users.models import AuditLog, User
from users.simulacro import GRUPO_SIMULACRO


@pytest.mark.django_db
def test_retiro_es_especifico_reversible_y_conserva_historial(admin_user):
    grupo = Group.objects.create(name=GRUPO_SIMULACRO)
    demo = User.objects.create_user(username='simulacro_cliente_001', email='cliente.simulacro001@demo.invalid')
    demo.groups.add(grupo)
    ajeno = User.objects.create_user(username='simulacro_cliente_002', email='cliente.simulacro002@demo.invalid')
    admin_user.groups.add(grupo)
    entrada = Attendance.objects.create(member=demo.memberprofile)
    calendario = PaymentSchedule.objects.create(member=demo.memberprofile, due_date=timezone.localdate())
    pago = PaymentRecord.objects.create(schedule=calendario, amount=1000, status='pending')
    salida = StringIO()
    call_command('retirar_perfiles_simulacro', correo_dueno=admin_user.email, stdout=salida)
    assert '1 perfiles identificados' in salida.getvalue()
    demo.refresh_from_db()
    assert demo.is_active and demo.memberprofile.is_active
    with patch('users.management.commands.retirar_perfiles_simulacro.entorno_publico_valido', return_value=True):
        call_command('retirar_perfiles_simulacro', correo_dueno=admin_user.email, aplicar=True)
    demo.refresh_from_db()
    demo.memberprofile.refresh_from_db()
    ajeno.refresh_from_db()
    admin_user.refresh_from_db()
    assert not demo.is_active and not demo.memberprofile.is_active
    assert ajeno.is_active and admin_user.is_active
    assert Attendance.objects.filter(pk=entrada.pk).exists()
    assert PaymentRecord.objects.filter(pk=pago.pk).exists()
    auditoria = AuditLog.objects.get(user=admin_user, action_type='retirar_perfiles_simulacro')
    assert auditoria.details['ids_perfiles_desactivados'] == [demo.memberprofile.pk]
    assert auditoria.details['ids_cuentas_desactivadas'] == [demo.pk]


@pytest.mark.django_db
def test_retiro_rechaza_entorno_no_publico_y_sin_dueno(admin_user):
    with pytest.raises(CommandError, match='PostgreSQL'):
        call_command('retirar_perfiles_simulacro', correo_dueno=admin_user.email, aplicar=True)
    with pytest.raises(CommandError, match='administrador activo'):
        call_command('retirar_perfiles_simulacro', correo_dueno='noexiste@example.invalid', aplicar=True)
