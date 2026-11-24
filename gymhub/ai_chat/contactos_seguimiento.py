"""Datos de contacto locales para retención; no se comparten con la IA."""
from datetime import timedelta

from django.db.models import Max, Q
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import MemberProfile
from users.permissions import IsAdministrator
from users.validators import es_correo_demostracion


class ContactosSeguimientoView(APIView):
    permission_classes = [IsAdministrator]

    def get(self, request):
        hoy = timezone.localdate()
        limite = hoy - timedelta(days=30)
        clientes = MemberProfile.objects.filter(
            is_active=True, user__is_active=True, user__is_staff=False,
        ).select_related('user').annotate(
            ultima_asistencia=Max('attendances__check_in_time'),
        ).filter(
            Q(ultima_asistencia__date__lt=limite)
            | Q(ultima_asistencia__isnull=True, join_date__lt=limite),
        ).order_by('ultima_asistencia', 'id')
        resultados = []
        for cliente in clientes:
            fecha = timezone.localdate(cliente.ultima_asistencia) if cliente.ultima_asistencia else None
            resultados.append({
                'cliente_id': cliente.pk,
                'nombre': cliente.user.get_full_name() or cliente.user.email,
                'correo': cliente.user.email,
                'telefono': cliente.phone,
                'es_demostracion': es_correo_demostracion(cliente.user.email),
                'ultima_asistencia': fecha.isoformat() if fecha else None,
                'dias_sin_asistir': (hoy - (fecha or cliente.join_date)).days,
                'url': f'/members/{cliente.pk}',
            })
        return Response({'clientes': resultados, 'generado_en': timezone.now().isoformat()})
