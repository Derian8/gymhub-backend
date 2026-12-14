from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth.models import Group
from django.utils import timezone

from alerts.models import Notification
from alerts.services import generate_inactivity_alerts
from billing.models import MemberSubscription, PaymentRecord, PaymentSchedule
from billing.tasks import check_membership_status_alerts, check_overdue_payments, check_upcoming_payments
from users.casos_muestra import crear_casos_muestra
from users.models import User
from users.identificacion_muestra import GRUPO_SIN_CORREO_AUTOMATICO
from users.simulacro import GRUPO_SIMULACRO


@pytest.mark.django_db
def test_tareas_ignoran_casos_ficticios_y_notifican_cliente_real(mailoutbox):
    crear_casos_muestra()
    hoy = timezone.localdate()
    muestra = User.objects.get(username='piloto_ficticio_cliente_07').memberprofile
    registro_muestra = PaymentRecord.objects.get(schedule__member=muestra)
    registro_muestra.schedule.due_date = hoy
    registro_muestra.schedule.save(update_fields=['due_date'])
    antiguo = User.objects.create_user(
        username='simulacro_cliente_001', email='cliente.simulacro001@demo.invalid', role='member',
    )
    antiguo.groups.add(Group.objects.create(name=GRUPO_SIMULACRO))
    calendario_antiguo = PaymentSchedule.objects.create(member=antiguo.memberprofile, due_date=hoy, is_active=True)
    PaymentRecord.objects.create(schedule=calendario_antiguo, amount=1000, status='pending')
    real = User.objects.create_user(username='real', email='real@example.invalid', role='member')
    calendario_real = PaymentSchedule.objects.create(member=real.memberprofile, due_date=hoy, is_active=True)
    registro_real = PaymentRecord.objects.create(schedule=calendario_real, amount=1000, status='pending')
    sin_correo = User.objects.create_user(username='sin_correo', email='sin-correo@example.invalid', role='member')
    sin_correo.groups.add(Group.objects.create(name=GRUPO_SIN_CORREO_AUTOMATICO))
    calendario_sin_correo = PaymentSchedule.objects.create(member=sin_correo.memberprofile, due_date=hoy, is_active=True)
    registro_sin_correo = PaymentRecord.objects.create(schedule=calendario_sin_correo, amount=1000, status='pending')

    check_upcoming_payments()
    assert len(mailoutbox) == 1 and mailoutbox[0].to == [real.email]
    assert not Notification.objects.filter(user=muestra.user).exists()
    assert not Notification.objects.filter(user=antiguo).exists()
    assert Notification.objects.filter(user=sin_correo).exists()

    registro_real.schedule.due_date = hoy - timedelta(days=10)
    registro_real.schedule.save(update_fields=['due_date'])
    registro_muestra.schedule.due_date = hoy - timedelta(days=10)
    registro_muestra.schedule.save(update_fields=['due_date'])
    calendario_sin_correo.due_date = hoy - timedelta(days=10)
    calendario_sin_correo.save(update_fields=['due_date'])
    check_overdue_payments()
    registro_real.refresh_from_db()
    registro_muestra.refresh_from_db()
    registro_sin_correo.refresh_from_db()
    assert registro_real.status == 'late'
    assert registro_muestra.status == 'pending'
    assert registro_sin_correo.status == 'late'
    assert len(mailoutbox) == 2 and mailoutbox[-1].to == [real.email]

    check_membership_status_alerts()
    assert not Notification.objects.filter(user=muestra.user).exists()
    assert not Notification.objects.filter(user__username__startswith='piloto_ficticio_cliente_').exists()
    assert MemberSubscription.objects.filter(member=muestra).exists()


@pytest.mark.django_db
def test_alerta_inactividad_solo_revisa_clientes_no_ficticios():
    crear_casos_muestra()
    real = User.objects.create_user(username='real', email='real@example.invalid', role='member')
    with patch('alerts.services.create_alert_if_needed', return_value=(None, False)) as crear:
        resultado = generate_inactivity_alerts()
    assert resultado['members_checked'] == 1
    assert crear.call_args.kwargs['today'] == timezone.localdate()
    assert crear.call_args.args[0].pk == real.memberprofile.pk
