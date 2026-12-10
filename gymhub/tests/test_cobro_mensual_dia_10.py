from datetime import date
import time

import pytest
from freezegun import freeze_time
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from billing.models import MemberSubscription, PaymentRecord
from billing.serializers import MemberMembershipSerializer
from billing.services import initialize_subscription, mark_payment_paid, membership_access, renew_membership


@pytest.mark.django_db
def test_api_crea_membresia_fija_y_cobra_sin_mover_fecha(admin_user, member_profile, monkeypatch):
    with freeze_time('2026-12-15 18:00:00'):
        monkeypatch.setattr(SimpleRateThrottle, 'timer', staticmethod(time.time))
        cliente = APIClient()
        cliente.force_authenticate(admin_user)
        respuesta = cliente.post('/api/member-memberships/', {
            'member': member_profile.id, 'membership_name': 'Mensual fija',
            'agreed_price': '12500', 'start_date': '2026-12-10',
            'recurrence_type': 'monthly', 'grace_period_days': 0,
            'cobro_mensual_dia_10': True, 'auto_renew': True,
        }, format='json')
        assert respuesta.status_code == 201, respuesta.data
        assert respuesta.data['cobro_mensual_dia_10'] is True
        cobro = PaymentRecord.objects.get(schedule__subscription_id=respuesta.data['id'])
        pagado = cliente.post(f'/api/payment-records/{cobro.id}/mark-paid/', {'method': 'cash'}, format='json')
        assert pagado.status_code == 200, pagado.data
        suscripcion = MemberSubscription.objects.get(pk=respuesta.data['id'])
        assert suscripcion.next_billing_date == date(2027, 1, 10)
        cambio = cliente.patch(f'/api/member-memberships/{suscripcion.id}/', {'cobro_mensual_dia_10': False}, format='json')
        assert cambio.status_code == 400


@pytest.mark.django_db
def test_pago_tardio_conserva_el_dia_10(member_profile, trainer_profile):
    with freeze_time('2026-12-15 18:00:00'):
        suscripcion = MemberSubscription.objects.create(
            member=member_profile, trainer=trainer_profile, membership_name='Mensual',
            agreed_price='12500', start_date=date(2026, 12, 10),
            next_billing_date=date(2026, 12, 10), recurrence_type='monthly',
            cobro_mensual_dia_10=True, grace_period_days=0, status='pending',
        )
        _, cobro = initialize_subscription(suscripcion)
        mark_payment_paid(cobro, enviar_comprobante=False)
        suscripcion.refresh_from_db()
        assert suscripcion.current_period_start == date(2026, 12, 10)
        assert suscripcion.current_period_end == date(2027, 1, 9)
        assert suscripcion.next_billing_date == date(2027, 1, 10)
        assert membership_access(member_profile)['allowed']
        siguiente = PaymentRecord.objects.get(schedule__subscription=suscripcion, status='pending')
        assert siguiente.schedule.due_date == date(2027, 1, 10)
        assert siguiente.amount == 12500
    with freeze_time('2027-01-15 18:00:00'):
        mark_payment_paid(siguiente, enviar_comprobante=False)
        suscripcion.refresh_from_db()
        assert suscripcion.current_period_end == date(2027, 2, 9)
        assert suscripcion.next_billing_date == date(2027, 2, 10)


@pytest.mark.django_db
def test_periodo_terminado_no_se_reescribe_ni_se_cobra_al_activar(member_profile, trainer_profile):
    with freeze_time('2027-02-15 18:00:00'):
        suscripcion = MemberSubscription.objects.create(
            member=member_profile, trainer=trainer_profile, membership_name='Mensual',
            agreed_price='12500', start_date=date(2026, 12, 10),
            next_billing_date=date(2026, 12, 10), recurrence_type='monthly',
            cobro_mensual_dia_10=True, status='pending',
        )
        calendario, cobro = initialize_subscription(suscripcion)
        with pytest.raises(ValueError, match='período terminado'):
            mark_payment_paid(cobro, enviar_comprobante=False)
        cobro.refresh_from_db()
        calendario.refresh_from_db()
        assert cobro.status == 'pending'
        assert calendario.period_start == date(2026, 12, 10)
        assert calendario.period_end == date(2027, 1, 9)
        _, actual, nuevo_cobro = renew_membership(suscripcion)
        assert actual.due_date == date(2027, 2, 10)
        assert nuevo_cobro.status == 'pending'
        cobro.refresh_from_db()
        assert cobro.status == 'pending'


@pytest.mark.django_db
@pytest.mark.parametrize(('inicio', 'recurrencia'), [('2026-12-11', 'monthly'), ('2026-12-10', 'weekly')])
def test_ciclo_fijo_exige_inicio_dia_10_y_mensual(member_profile, inicio, recurrencia):
    serializer = MemberMembershipSerializer(data={
        'member': member_profile.id, 'membership_name': 'Mensual', 'agreed_price': '12500',
        'start_date': inicio, 'recurrence_type': recurrencia, 'cobro_mensual_dia_10': True,
    })
    assert not serializer.is_valid()
    assert 'cobro_mensual_dia_10' in serializer.errors
