from django.conf import settings
from django.db.models import Count
from django.http import Http404
from rest_framework.throttling import UserRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView

from users.permissions import IsAdministrator
from .correos import procesar_correos
from .models import CorreoPendiente


def estado_correos():
    configurado = bool(
        settings.RESEND_HABILITADO and settings.RESEND_API_KEY
        and (not settings.RESEND_MODO_DEMO or settings.RESEND_DESTINATARIO_DEMO)
    )
    return {
        'configurado': configurado,
        'modo_demo': settings.RESEND_MODO_DEMO,
        'cantidades': dict(CorreoPendiente.objects.values_list('estado').annotate(
            cantidad=Count('pk'),
        ).order_by()),
    }


class EstadoCorreosView(APIView):
    permission_classes = [IsAdministrator]

    def get(self, request):
        return Response(estado_correos())

    def post(self, request):
        if not estado_correos()['configurado']:
            return Response(
                {'error': 'Configura Resend y el destinatario demo en el backend.'},
                status=503,
            )
        resultado = procesar_correos()
        return Response({**estado_correos(), **resultado})


class ContactoAtrasoThrottle(UserRateThrottle):
    scope = 'contacto_atraso'
    rate = '30/hour'


class ContactarAtrasoView(APIView):
    permission_classes = [IsAdministrator]
    throttle_classes = [ContactoAtrasoThrottle]

    def post(self, request, cliente_id):
        from users.models import MemberProfile
        from .contactos import contactar_atraso

        try:
            correo, creado = contactar_atraso(cliente_id, request.user, request)
        except MemberProfile.DoesNotExist as exc:
            raise Http404 from exc
        correo.refresh_from_db()
        mensajes = {
            'aceptado': 'Aviso aceptado por Resend. La entrega está pendiente de confirmar.',
            'pendiente': 'Aviso en cola de envío.',
            'fallido': 'Aviso pendiente de reintento por un fallo de envío.',
            'revisar': 'El proveedor no aceptó el aviso. Revisa la configuración de correo.',
        }
        return Response({
            'estado': correo.estado, 'creado': creado,
            'detalle': mensajes[correo.estado],
        }, status=202 if correo.estado in ('pendiente', 'fallido') else 200)
