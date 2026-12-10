import re

from django.conf import settings
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from rest_framework.authentication import SessionAuthentication
from .models import requiere_cambio_contrasena_efectivo


class JWTCookieAuthentication(JWTAuthentication):
    """
    Autenticación JWT que lee el token desde:
    1. El header Authorization: Bearer <token>
    2. La cookie httpOnly 'access_token'
    """

    def authenticate(self, request):
        # Intentar con el header Authorization primero
        header = self.get_header(request)
        authenticated_with_cookie = header is None
        if header is not None:
            raw_token = self.get_raw_token(header)
        else:
            # Leer desde cookie httpOnly
            raw_token = request.COOKIES.get(
                getattr(settings, 'ACCESS_TOKEN_COOKIE_NAME', 'access_token')
            )
            if raw_token is None:
                return None
            raw_token = raw_token.encode('utf-8') if isinstance(raw_token, str) else raw_token

        if raw_token is None:
            return None

        try:
            validated_token = self.get_validated_token(raw_token)
        except (TokenError, InvalidToken):
            return None

        try:
            user = self.get_user(validated_token)
        except (AuthenticationFailed, InvalidToken, TokenError):
            return None

        # El rol está en preparación: no conceder acceso a ningún endpoint
        # operativo hasta implementar y verificar sus permisos explícitos.
        consulta_planes_asignados = (
            (request.method in {'GET', 'HEAD'}
             and re.fullmatch(r'/api/plans/(?:[0-9]+/)?', request.path))
            or (request.method == 'POST' and request.path == '/api/plans/')
            or (request.method in {'PUT', 'PATCH'}
                and re.fullmatch(r'/api/plans/[0-9]+/', request.path))
            or (request.method == 'POST'
                and re.fullmatch(r'/api/plans/[0-9]+/(?:publish|create-revision|save-as-template)/', request.path))
        )
        consulta_progreso_asignado = (
            (request.method in {'GET', 'HEAD'}
             and re.fullmatch(r'/api/progress-logs/(?:[0-9]+/|member-summary/)?', request.path))
            or (request.method == 'POST' and request.path == '/api/progress-logs/')
            or (request.method == 'PATCH' and re.fullmatch(r'/api/progress-logs/[0-9]+/', request.path))
        )
        sesiones_asignadas = request.method in {'GET', 'HEAD'} and (
            (request.path == '/api/workout-sessions/' and bool(request.query_params.get('member_id')))
            or re.fullmatch(r'/api/workout-sessions/[0-9]+/', request.path)
        )
        observaciones_tecnicas = request.method in {'GET', 'HEAD', 'POST'} and re.fullmatch(
            r'/api/exercise-logs/[0-9]+/observaciones/', request.path,
        )
        gestion_ejercicios_asignados = (
            (request.method in {'GET', 'HEAD', 'POST'}
             and re.fullmatch(r'/api/(?:workout-days|exercises)/', request.path))
            or (request.method in {'GET', 'HEAD', 'PUT', 'PATCH'}
                and re.fullmatch(r'/api/(?:workout-days|exercises)/[0-9]+/', request.path))
        )
        registro_asistencia = request.method == 'POST' and request.path == '/api/attendance/check-in/'
        cobro_operativo = (
            (request.method in {'GET', 'HEAD'} and request.path == '/api/payment-records/' and bool(request.query_params.get('member')))
            or (request.method in {'GET', 'HEAD'} and re.fullmatch(r'/api/payment-records/[0-9]+/', request.path))
            or (request.method == 'POST' and re.fullmatch(r'/api/payment-records/[0-9]+/mark-paid/', request.path))
            or (request.method == 'POST' and re.fullmatch(r'/api/payment-records/[0-9]+/solicitar-anulacion/', request.path))
        )
        busqueda_recepcion = request.method in {'GET', 'HEAD'} and request.path == '/api/recepcion/clientes/'
        clientes_asignados = request.method in {'GET', 'HEAD'} and request.path == '/api/entrenador/clientes/'
        biblioteca_compartida = (
            (request.method in {'GET', 'HEAD', 'POST'} and request.path == '/api/plan-templates/')
            or (request.method in {'GET', 'HEAD', 'PUT', 'PATCH'}
                and re.fullmatch(r'/api/plan-templates/[0-9]+/', request.path))
            or (request.method == 'POST' and re.fullmatch(r'/api/plan-templates/[0-9]+/apply/', request.path))
        )
        catalogo_compartido = (
            (request.method in {'GET', 'HEAD', 'POST'} and request.path == '/api/catalogo-ejercicios/')
            or (request.method in {'GET', 'HEAD'} and re.fullmatch(r'/api/(?:catalogo-ejercicios|gym-machines)/(?:[0-9]+/)?', request.path))
        )
        if user.role == 'trainer' and request.path not in {
            '/auth/me/', '/auth/change-password/', '/auth/logout/', '/auth/token/refresh/',
        } and not consulta_planes_asignados and not consulta_progreso_asignado and not sesiones_asignadas and not observaciones_tecnicas and not gestion_ejercicios_asignados and not registro_asistencia and not cobro_operativo and not busqueda_recepcion and not clientes_asignados and not biblioteca_compartida and not catalogo_compartido:
            raise AuthenticationFailed(
                'El acceso de entrenador aún no está habilitado.',
                code='trainer_access_not_enabled',
            )

        allowed_password_paths = {
            '/auth/me/',
            '/auth/change-password/',
            '/auth/logout/',
            '/auth/token/refresh/',
            '/auth/csrf/',
        }
        if (
            requiere_cambio_contrasena_efectivo(user)
            and request.path not in allowed_password_paths
        ):
            raise AuthenticationFailed(
                'Debes cambiar la contraseña temporal antes de continuar.',
                code='password_change_required',
            )

        if authenticated_with_cookie:
            SessionAuthentication().enforce_csrf(request)

        return user, validated_token
