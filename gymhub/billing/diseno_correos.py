"""Presentación compartida de los correos transaccionales de PULSO."""
from django.template.loader import render_to_string


def monto_crc(monto):
    return '₡' + f'{monto:,.2f}'.replace(',', ' ').replace('.', ',')


def renderizar_correo(asunto, texto, **datos):
    contexto = {
        'asunto': asunto,
        'titulo': asunto.removesuffix(' — PULSO'),
        'etiqueta': 'TU GIMNASIO, CONTIGO',
        'preencabezado': ' '.join(texto.split())[:180],
        'parrafos': texto.split('\n\n'),
        'url_aplicacion': 'https://www.pulsocr.me',
        'texto_boton': 'Abrir PULSO',
        **datos,
    }
    return render_to_string('billing/correos/mensaje.html', contexto)
