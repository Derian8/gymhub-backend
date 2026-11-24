from uuid import uuid4

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models.deletion import ProtectedError
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.throttling import UserRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView

from .audit import registrar_auditoria
from .demo import perfiles_demo, reiniciar_demo
from .permissions import IsAdministrator


class DemoView(APIView):
    permission_classes = [IsAdministrator]

    def get(self, request):
        destinos = []
        if settings.DEMO_HABILITADO:
            for correo in dict.fromkeys(settings.DEMO_CORREOS_DESTINATARIOS):
                destinos.append({'correo': correo, 'disponible': settings.RESEND_HABILITADO})
        return Response({
            'habilitado': settings.DEMO_HABILITADO,
            'clientes': [perfil.user.email for perfil in perfiles_demo()]
            if settings.DEMO_HABILITADO else [],
            'correos_prueba': destinos,
            **({'cliente_principal': settings.DEMO_CORREOS_CLIENTES[0], 'escenario': {
                'total': 100, 'atrasados': 10, 'inactivos': 5, 'al_dia': 85,
            }} if settings.DEMO_HABILITADO and settings.DEMO_CORREOS_CLIENTES else {}),
        })

    def post(self, request):
        if request.data.get('confirmado') is not True:
            raise ValidationError({'confirmado': 'Confirmá el reinicio del demo.'})
        try:
            with transaction.atomic():
                correos = reiniciar_demo()
                registrar_auditoria(
                    request.user, 'reiniciar_demo', 'demo', 'base', request=request,
                    details={'clientes': correos},
                )
        except ProtectedError as exc:
            raise ValidationError(
                'Hay registros vinculados de otros clientes; no se modificó el demo.'
            ) from exc
        return Response({'detalle': 'Demo reiniciado al estado base.', 'clientes': correos})


class CorreoDemoThrottle(UserRateThrottle):
    rate = '5/hour'
    scope = 'correo_demo'


class CorreoPruebaDemoSerializer(serializers.Serializer):
    correo = serializers.EmailField()
    confirmacion = serializers.CharField()


class CorreoPruebaDemoView(APIView):
    permission_classes = [IsAdministrator]
    throttle_classes = [CorreoDemoThrottle]

    def post(self, request):
        if not settings.DEMO_HABILITADO or not settings.RESEND_HABILITADO:
            raise PermissionDenied('Los correos de prueba están deshabilitados.')
        datos = CorreoPruebaDemoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        correo = datos.validated_data['correo']
        permitidos = set(settings.DEMO_CORREOS_DESTINATARIOS)
        if correo not in permitidos or datos.validated_data['confirmacion'] != 'ENVIAR CORREO':
            raise ValidationError('Confirmá el envío a un destinatario de prueba configurado.')
        with transaction.atomic():
            EmailMessage(
                subject='Correo de prueba del demo — PULSO',
                body='Este es un correo de prueba de PULSO para demostrar el envío de '
                     'notificaciones. No representa un cobro ni modifica tu membresía.',
                from_email=settings.DEFAULT_FROM_EMAIL, to=[correo],
                headers={'X-Pulso-Evento': f'demo:{uuid4()}'},
            ).send()
            registrar_auditoria(request.user, 'correo_prueba_demo', 'demo', 'correo',
                                request=request, details={'destinatario': correo})
        return Response({'detalle': 'Correo de prueba encolado. Revisá la bandeja de entrada.'}, status=202)
