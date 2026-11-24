from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from billing.models import MemberSubscription, PaymentRecord, PaymentSchedule
from billing.reports import _datos_dashboard_administrador
from billing.services import membership_access
from users.models import MemberProfile, User


@pytest.mark.django_db
@pytest.mark.parametrize('cantidad', [1, 100])
def test_consultas_panel_no_crecen_por_cliente(
    cantidad, trainer_profile, membership_plan, django_assert_max_num_queries,
):
    hoy = timezone.localdate()
    usuarios = User.objects.bulk_create([
        User(username=f'cliente_{indice}', email=f'cliente_{indice}@test.com')
        for indice in range(cantidad)
    ])
    clientes = MemberProfile.objects.bulk_create([
        MemberProfile(user=usuario, trainer_asignado=trainer_profile)
        for usuario in usuarios
    ])
    MemberSubscription.objects.bulk_create([
        MemberSubscription(
            member=cliente, trainer=trainer_profile, plan=membership_plan,
            membership_name='Mensual', agreed_price=Decimal('25000'),
            start_date=hoy - timedelta(days=10),
            next_billing_date=hoy + timedelta(days=20),
            current_period_end=hoy + timedelta(days=20), status='active',
        )
        for cliente in clientes
    ])

    with django_assert_max_num_queries(10):
        datos = _datos_dashboard_administrador()

    assert datos['commercial']['active_clients'] == cantidad
    assert datos['commercial']['current_clients'] == cantidad
    assert datos['training']['without_routine_count'] == cantidad
    assert len(datos['payments']['current']) == min(cantidad, 8)


@pytest.mark.django_db
def test_panel_limita_cobros_sin_perder_totales_ni_repetir_clientes(
    member_profile, trainer_profile, membership_plan,
):
    hoy = timezone.localdate()
    for indice in range(12):
        calendario = PaymentSchedule.objects.create(
            member=member_profile, plan=membership_plan,
            due_date=hoy - timedelta(days=indice + 1), is_active=True,
        )
        PaymentRecord.objects.create(
            schedule=calendario, amount=Decimal('1000'), status='pending',
        )
    datos = _datos_dashboard_administrador()

    assert datos['commercial']['overdue_count'] == 12
    assert Decimal(datos['commercial']['overdue_amount']) == Decimal('12000')
    assert len(datos['payments']['overdue']) == 1
    assert datos['payments']['overdue'][0]['days_overdue'] == 12


@pytest.mark.django_db
@pytest.mark.parametrize('estado,dias', [
    ('pending', None), ('active', 20), ('expiring', 2),
    ('expired', -5), ('suspended', 20), ('cancelled', 20),
])
def test_panel_conserva_reglas_de_acceso_con_membresias_precargadas(
    estado, dias, member_profile, trainer_profile, membership_plan,
):
    hoy = timezone.localdate()
    MemberSubscription.objects.create(
        member=member_profile, trainer=trainer_profile, plan=membership_plan,
        membership_name='Mensual', agreed_price=Decimal('25000'),
        start_date=hoy - timedelta(days=10), next_billing_date=hoy,
        current_period_end=hoy + timedelta(days=dias) if dias is not None else None,
        status=estado,
    )
    permitido = membership_access(member_profile)['allowed']

    datos = _datos_dashboard_administrador()

    assert datos['commercial']['current_clients'] == int(permitido)
    assert datos['training']['without_routine'][0]['can_publish'] == permitido


@pytest.mark.django_db
def test_panel_rechaza_cliente_autenticado(member_client):
    assert member_client.get('/api/admin/dashboard/').status_code == 403


@pytest.mark.django_db
def test_panel_exige_autenticacion(api_client):
    assert api_client.get('/api/admin/dashboard/').status_code == 401
