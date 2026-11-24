import io
from unittest.mock import patch

import pytest
from django.utils import timezone
from django.core.mail import EmailMessage

from billing.correos import encolar_comprobante, procesar_correos
from billing.models import CorreoPendiente


@pytest.fixture(autouse=True)
def correo_real(settings):
    settings.RESEND_HABILITADO = True
    settings.RESEND_API_KEY = 're_ficticia'
    settings.RESEND_MODO_DEMO = False
    settings.DEFAULT_FROM_EMAIL = 'PULSO <notificaciones@avisos.pulsocr.me>'
    settings.EMAIL_BACKEND = 'billing.correos.ResendEmailBackend'


@pytest.mark.django_db
def test_pago_informa_correo_del_pagador_y_adjunta_pdf(
    admin_client, payment_schedule_and_record, django_capture_on_commit_callbacks,
):
    calendario, pago = payment_schedule_and_record
    with patch('billing.correos.urlopen') as red:
        red.return_value.__enter__.return_value = io.BytesIO(b'{"id":"recibo-real"}')
        with django_capture_on_commit_callbacks(execute=True):
            respuesta = admin_client.post(f'/api/payment-records/{pago.pk}/mark-paid/', {'method': 'cash'})
    assert respuesta.status_code == 200
    assert respuesta.data['comprobante_correo']['destinatario'] == calendario.member.user.email
    correo = CorreoPendiente.objects.get(clave=f'comprobante:{pago.pk}')
    assert correo.contenido['to'] == [calendario.member.user.email]
    assert correo.contenido['attachments'][0]['filename'] == f'comprobante-{pago.pk}.pdf'
    assert correo.estado == 'aceptado'


@pytest.mark.django_db
def test_demo_no_redirige_comprobante_de_otro_cliente(payment_schedule_and_record, settings):
    settings.RESEND_MODO_DEMO = True
    settings.RESEND_DESTINATARIO_DEMO = 'administrador@example.com'
    _, pago = payment_schedule_and_record
    pago.status = 'paid'
    pago.paid_at = timezone.now()
    pago.receipt_issued_at = timezone.now()
    pago.save()
    with patch('billing.correos.urlopen') as red:
        encolar_comprobante(pago)
        procesar_correos(limite=1)
    red.assert_not_called()
    correo = CorreoPendiente.objects.get()
    assert correo.contenido['to'] == [pago.schedule.member.user.email]
    assert correo.estado == 'revisar'


@pytest.mark.django_db
def test_reenvio_no_registra_otro_pago_y_no_duplica_en_el_dia(admin_client, payment_schedule_and_record):
    _, pago = payment_schedule_and_record
    pago.status = 'paid'
    pago.paid_at = timezone.now()
    pago.receipt_issued_at = timezone.now()
    pago.save()
    ruta = f'/api/payment-records/{pago.pk}/enviar-comprobante/'
    with patch('billing.correos.procesar_correos'):
        assert admin_client.post(ruta).status_code == 200
        assert admin_client.post(ruta).status_code == 200
    assert CorreoPendiente.objects.count() == 1
    pago.refresh_from_db()
    assert pago.status == 'paid'


@pytest.mark.django_db
def test_reenvio_exige_pago_y_administrador(admin_client, member_client, payment_schedule_and_record):
    _, pago = payment_schedule_and_record
    ruta = f'/api/payment-records/{pago.pk}/enviar-comprobante/'
    assert admin_client.post(ruta).status_code == 400
    assert member_client.post(ruta).status_code == 403
    assert not CorreoPendiente.objects.exists()


@pytest.mark.django_db
def test_no_envia_comprobantes_a_direcciones_del_catalogo_demo_antiguo(payment_schedule_and_record):
    _, pago = payment_schedule_and_record
    pago.schedule.member.user.email = 'cliente.demo01@gymhub.com'
    assert encolar_comprobante(pago) is None
    assert not CorreoPendiente.objects.exists()


@pytest.mark.django_db
def test_modo_real_no_encola_recordatorios_para_cuentas_ficticias():
    assert EmailMessage(subject='Recordatorio', body='Prueba', to=['cliente@demo.invalid']).send() == 0
    assert EmailMessage(subject='Recordatorio', body='Prueba', to=['cliente.demo01@gymhub.com']).send() == 0
    assert not CorreoPendiente.objects.exists()
