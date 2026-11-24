from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone

from billing.models import CorreoPendiente, PaymentRecord, PaymentSchedule, SeguimientoCobro


@pytest.fixture
def cobro_atrasado(member_profile, membership_plan, settings):
    settings.RESEND_HABILITADO = True
    settings.RESEND_API_KEY = 're_ficticia'
    settings.RESEND_MODO_DEMO = False
    calendario = PaymentSchedule.objects.create(
        member=member_profile, plan=membership_plan,
        due_date=timezone.localdate() - timedelta(days=10),
    )
    return PaymentRecord.objects.create(schedule=calendario, amount='15000.00')


def ruta(cobro):
    return f'/api/admin/clientes/{cobro.schedule.member_id}/contactar-atraso/'


@pytest.mark.django_db
def test_contacto_real_deduplicado_y_auditado(
    admin_client, cobro_atrasado, django_capture_on_commit_callbacks,
):
    with patch('billing.contactos.procesar_correos') as procesar:
        with django_capture_on_commit_callbacks(execute=True):
            respuesta = admin_client.post(ruta(cobro_atrasado))
            assert respuesta.status_code == 202
            procesar.assert_not_called()
        procesar.assert_called_once()
        repetida = admin_client.post(ruta(cobro_atrasado))
    assert repetida.data['creado'] is False
    assert CorreoPendiente.objects.count() == 1
    correo = CorreoPendiente.objects.get()
    assert correo.contenido['to'] == [cobro_atrasado.schedule.member.user.email]
    assert '₡15 000,00' in correo.contenido['text']
    assert SeguimientoCobro.objects.get().estado == 'en_seguimiento'
    assert SeguimientoCobro.objects.get().medio_contacto == 'correo'


@pytest.mark.django_db
def test_cliente_no_puede_contactar(member_client, cobro_atrasado):
    assert member_client.post(ruta(cobro_atrasado)).status_code == 403
    assert not CorreoPendiente.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize('motivo', ['pagado', 'futuro', 'baja', 'ficticio', 'demo', 'sin_clave', 'calendario_inactivo'])
def test_rechaza_contactos_sin_deuda_o_destino_real(admin_client, cobro_atrasado, settings, motivo):
    cobro = cobro_atrasado
    cliente = cobro.schedule.member
    if motivo == 'pagado':
        cobro.status = 'paid'
        cobro.save()
    elif motivo == 'futuro':
        cobro.schedule.due_date = timezone.localdate() + timedelta(days=1)
        cobro.schedule.save()
    elif motivo == 'baja':
        cliente.is_active = False
        cliente.save()
    elif motivo == 'ficticio':
        cliente.user.email = 'cliente@simulacro.invalid'
        cliente.user.save()
    elif motivo == 'demo':
        settings.RESEND_MODO_DEMO = True
        settings.RESEND_DESTINATARIO_DEMO = 'otro@example.com'
    elif motivo == 'sin_clave':
        settings.RESEND_API_KEY = ''
    else:
        cobro.schedule.is_active = False
        cobro.schedule.save()
    assert admin_client.post(ruta(cobro)).status_code == 400
    assert not CorreoPendiente.objects.exists()
    assert not SeguimientoCobro.objects.exists()


@pytest.mark.django_db
def test_contacto_conserva_nota_y_reporta_rechazo(admin_client, cobro_atrasado):
    cliente = cobro_atrasado.schedule.member
    seguimiento = SeguimientoCobro.objects.create(cliente=cliente, nota='Llamar por la tarde')
    with patch('billing.contactos.procesar_correos'):
        admin_client.post(ruta(cobro_atrasado))
    seguimiento.refresh_from_db()
    assert seguimiento.nota.startswith('Llamar por la tarde\n')
    CorreoPendiente.objects.update(estado='revisar')
    respuesta = admin_client.post(ruta(cobro_atrasado))
    assert respuesta.data['estado'] == 'revisar'
    assert 'no aceptó' in respuesta.data['detalle']


@pytest.mark.django_db
def test_cliente_inexistente(admin_client):
    assert admin_client.post('/api/admin/clientes/999999/contactar-atraso/').status_code == 404
