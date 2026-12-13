from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.utils import timezone

from billing.models import PaymentRecord, PaymentSchedule
from billing.reports import _datos_dashboard_administrador, _datos_reporte
from users.casos_muestra import crear_casos_muestra
from users.models import User
from users.services import get_admin_overview
from users.simulacro import GRUPO_SIMULACRO


@pytest.mark.django_db
def test_finanzas_excluyen_muestra_identificada_sin_ocultar_pagos_reales(admin_user, admin_client):
    crear_casos_muestra()
    hoy = timezone.localdate()
    real = User.objects.create_user(username='real', email='real@example.invalid', role='member')
    calendario = PaymentSchedule.objects.create(member=real.memberprofile, due_date=hoy)
    pago = PaymentRecord.objects.create(schedule=calendario, amount=12345, status='paid', paid_at=timezone.now())

    antiguo = User.objects.create_user(
        username='simulacro_cliente_999', email='cliente.simulacro999@demo.invalid', role='member',
    )
    antiguo.groups.add(Group.objects.create(name=GRUPO_SIMULACRO))
    calendario_ficticio = PaymentSchedule.objects.create(member=antiguo.memberprofile, due_date=hoy)
    ficticio = PaymentRecord.objects.create(schedule=calendario_ficticio, amount=77777, status='paid', paid_at=timezone.now())
    calendario_pendiente = PaymentSchedule.objects.create(member=real.memberprofile, due_date=hoy)
    PaymentRecord.objects.create(schedule=calendario_pendiente, amount=9000, status='pending')
    calendario_muestra_pendiente = PaymentSchedule.objects.create(member=antiguo.memberprofile, due_date=hoy)
    PaymentRecord.objects.create(schedule=calendario_muestra_pendiente, amount=80000, status='pending')

    panel = _datos_dashboard_administrador()['commercial']
    assert Decimal(panel['collected_this_month']) == Decimal('12345')
    assert Decimal(panel['pagos_ficticios_mes']) == Decimal('127777')
    reporte = _datos_reporte(hoy, hoy)
    assert Decimal(reporte['commercial']['collected']) == Decimal('12345')
    assert Decimal(reporte['commercial']['pending']) == Decimal('9000')
    assert reporte['commercial']['payments_count'] == 1
    resumen = get_admin_overview(admin_user)
    assert resumen['revenue_this_month'] == 12345.0
    assert resumen['estimated_mrr'] == 0
    assert resumen['expected_revenue_this_month'] == 9000.0
    grafica = admin_client.get('/api/charts/overview/')
    assert grafica.status_code == 200
    assert grafica.data['revenue_monthly'][-1]['value'] == 12345.0
    respuesta = admin_client.get('/api/admin/reports/export/', {'formato': 'csv', 'seccion': 'pagos'})
    assert respuesta.status_code == 200
    contenido = respuesta.content.decode('utf-8-sig')
    assert real.email in contenido
    assert antiguo.email not in contenido
    assert PaymentRecord.objects.filter(pk__in=[pago.pk, ficticio.pk]).count() == 2
    antiguo.is_active = False
    antiguo.save(update_fields=['is_active'])
    panel = _datos_dashboard_administrador()['commercial']
    assert Decimal(panel['collected_this_month']) == Decimal('12345')
    assert Decimal(panel['pagos_ficticios_mes']) == Decimal('50000')
