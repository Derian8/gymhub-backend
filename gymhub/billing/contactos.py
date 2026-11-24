"""Avisos de atraso solicitados por administración, sin redirección de destinatario."""
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from users.audit import registrar_auditoria
from users.models import MemberProfile
from users.validators import es_correo_demostracion
from .correos import procesar_correos
from .models import CorreoPendiente, PaymentRecord, SeguimientoCobro
from .diseno_correos import monto_crc, renderizar_correo


@transaction.atomic
def contactar_atraso(cliente_id, administrador, request=None):
    cliente = MemberProfile.objects.select_for_update().select_related('user').get(
        pk=cliente_id,
    )
    correo = cliente.user.email.strip().lower()
    if not cliente.is_active or not cliente.user.is_active:
        raise ValidationError('El cliente está dado de baja.')
    if es_correo_demostracion(correo):
        raise ValidationError('El cliente tiene un correo ficticio; actualiza su dirección.')
    hoy = timezone.localdate()
    cobros = list(PaymentRecord.objects.filter(
        schedule__member=cliente, schedule__is_active=True,
        status__in=['pending', 'late'], schedule__due_date__lt=hoy,
    ).select_related('schedule').order_by('schedule__due_date', 'id'))
    if not cobros:
        raise ValidationError('El cliente no tiene cobros vencidos pendientes.')
    if not settings.RESEND_HABILITADO or not settings.RESEND_API_KEY:
        raise ValidationError('Configura Resend antes de contactar por correo.')
    if settings.RESEND_MODO_DEMO and correo != settings.RESEND_DESTINATARIO_DEMO.lower():
        raise ValidationError(
            'El modo demo solo permite contactar al buzón de prueba. '
            'Verifica el dominio en Resend y habilita el envío a clientes reales.'
        )
    total = sum(cobro.amount for cobro in cobros)
    contenido = {
        'from': settings.DEFAULT_FROM_EMAIL, 'to': [correo],
        'subject': 'Recordatorio de pago pendiente — PULSO',
        'text': (
            f'Hola {cliente.user.get_full_name() or correo},\n\n'
            f'Tienes {len(cobros)} cobro(s) vencido(s) pendiente(s) por {monto_crc(total)}. '
            f'El vencimiento más antiguo es del {cobros[0].schedule.due_date:%d/%m/%Y}.\n\n'
            'Contacta con la administración del gimnasio para revisar el saldo '
            'y coordinar tu pago. Si ya pagaste, comparte tu comprobante para revisarlo.\n\n'
            'Gracias por entrenar con PULSO.'
        ),
    }
    contenido['html'] = renderizar_correo(
        contenido['subject'], contenido['text'],
        titulo='Retomemos tu ritmo.', etiqueta='RECORDATORIO DE MEMBRESÍA',
        monto=monto_crc(total), etiqueta_monto='Saldo pendiente',
        titulo_detalles='Detalle del saldo',
        detalles=[('Cobros pendientes', str(len(cobros))),
                  ('Primer vencimiento', cobros[0].schedule.due_date.strftime('%d/%m/%Y'))],
    )
    pendiente, creado = CorreoPendiente.objects.get_or_create(
        clave=f'contacto_atraso:{cliente.pk}:{hoy.isoformat()}',
        defaults={'contenido': contenido},
    )
    if creado:
        seguimiento, _ = SeguimientoCobro.objects.get_or_create(
            cliente=cliente, estado__in=['nuevo', 'en_seguimiento'],
            defaults={'estado': 'nuevo'},
        )
        seguimiento.administrador = administrador
        seguimiento.estado = 'en_seguimiento'
        seguimiento.medio_contacto = 'correo'
        seguimiento.nota = '\n'.join(filter(None, [
            seguimiento.nota, f'Aviso de atraso encolado el {hoy.isoformat()}.',
        ]))
        seguimiento.save()
        registrar_auditoria(
            administrador, 'contacto_atraso_encolado', 'MemberProfile', cliente.pk,
            request=request, details={'correo_id': pendiente.pk, 'cobros': [c.pk for c in cobros]},
        )
        transaction.on_commit(
            lambda: procesar_correos(identificador=pendiente.pk, limite=1), robust=True,
        )
    return pendiente, creado
