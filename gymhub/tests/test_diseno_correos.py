import io
import json
from unittest.mock import patch

import pytest
from django.core.mail import EmailMessage, EmailMultiAlternatives

from billing.correos import encolar_comprobante, procesar_correos
from billing.diseno_correos import monto_crc, renderizar_correo
from billing.models import CorreoPendiente
from billing.services import mark_payment_paid


@pytest.fixture(autouse=True)
def configurar(settings):
    settings.RESEND_HABILITADO = True
    settings.RESEND_API_KEY = 're_ficticia'
    settings.RESEND_MODO_DEMO = False
    settings.DEFAULT_FROM_EMAIL = 'PULSO <avisos@pulsocr.me>'
    settings.EMAIL_BACKEND = 'billing.correos.ResendEmailBackend'


@pytest.mark.django_db
def test_comprobante_incluye_html_texto_pdf_y_remitente_unico(payment_schedule_and_record):
    _, pago = payment_schedule_and_record
    with patch('billing.correos.procesar_correos'):
        mark_payment_paid(pago)
    correo = CorreoPendiente.objects.get(clave=f'comprobante:{pago.pk}')
    assert correo.contenido['from'] == 'PULSO <avisos@pulsocr.me>'
    assert 'Todo listo. Pago recibido.' in correo.contenido['html']
    assert 'Pago confirmado' in correo.contenido['html']
    assert 'Medio de pago' in correo.contenido['html']
    assert 'Efectivo' in correo.contenido['html']
    assert 'Confirmamos tu pago' in correo.contenido['text']
    assert correo.contenido['attachments'][0]['filename'].endswith('.pdf')
    with patch('billing.correos.urlopen') as solicitud:
        solicitud.return_value.__enter__.return_value = io.BytesIO(b'{"id":"html-real"}')
        procesar_correos(identificador=correo.pk)
    cuerpo = json.loads(solicitud.call_args.args[0].data)
    assert cuerpo['html'] == correo.contenido['html']
    assert cuerpo['text'] == correo.contenido['text']


@pytest.mark.django_db
def test_avisos_simples_reciben_diseno_sin_perder_texto():
    EmailMessage(subject='Recordatorio de pago — PULSO', body='Hola Ana,\n\nTu pago vence mañana.', from_email='otro@correo.cr', to=['ana@correo.cr']).send()
    correo = CorreoPendiente.objects.get()
    assert correo.contenido['from'] == 'PULSO <avisos@pulsocr.me>'
    assert correo.contenido['text'] == 'Hola Ana,\n\nTu pago vence mañana.'
    assert 'Tu pago vence mañana.' in correo.contenido['html']
    assert 'Abrir PULSO' in correo.contenido['html']


@pytest.mark.django_db
def test_conserva_alternativa_html_proporcionada():
    mensaje = EmailMultiAlternatives(subject='Aviso', body='Texto accesible', to=['ana@correo.cr'])
    mensaje.attach_alternative('<p>Diseño específico</p>', 'text/html')
    mensaje.send()
    assert CorreoPendiente.objects.get().contenido['html'] == '<p>Diseño específico</p>'


def test_diseno_escapa_datos_del_cliente():
    html = renderizar_correo('Aviso', '<img src=x onerror=alert(1)>', detalles=[('Cliente', '<script>robar()</script>')])
    assert '<script>' not in html
    assert '<img src=x' not in html
    assert '&lt;script&gt;' in html


def test_formato_costarricense_en_colones():
    from decimal import Decimal

    assert monto_crc(Decimal('20000')) == '₡20 000,00'
    assert monto_crc(Decimal('1250.50')) == '₡1 250,50'


@pytest.mark.django_db
@pytest.mark.parametrize('intentos', [0, 1])
def test_cola_anterior_no_envia_desde_un_remitente_antiguo(intentos):
    correo = CorreoPendiente.objects.create(
        clave='anterior', intentos=intentos,
        contenido={'from': 'PULSO <anterior@avisos.pulsocr.me>', 'to': ['ana@correo.cr'], 'subject': 'Aviso', 'text': 'Prueba'},
    )
    with patch('billing.correos.urlopen') as solicitud:
        solicitud.return_value.__enter__.return_value = io.BytesIO(b'{"id":"remitente-correcto"}')
        procesar_correos(identificador=correo.pk)
        if intentos:
            solicitud.assert_not_called()
        else:
            assert json.loads(solicitud.call_args.args[0].data)['from'] == 'PULSO <avisos@pulsocr.me>'
    correo.refresh_from_db()
    assert correo.estado == ('revisar' if intentos else 'aceptado')
