from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.middleware.csrf import get_token
from django.db.models import Q, Case, When, IntegerField, Prefetch, OuterRef, Subquery, Exists, Value
from django.utils import timezone
from django.utils.text import slugify
import secrets
from rest_framework import status, viewsets, filters
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.authentication import SessionAuthentication
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from progress.services import build_member_physical_summary
from billing.models import MemberSubscription
from billing.serializers import MemberMembershipSerializer, PaymentRecordSerializer
from billing.services import default_grace_days, initialize_subscription, mark_payment_paid
from .models import ConfiguracionSistema, MemberProfile, PerfilGimnasio
from .audit import registrar_auditoria
from .permissions import (
    IsAdministrator,
    IsAdministradorOEntrenador,
    IsMember,
    tiene_perfil_administrador,
    usa_contexto_cliente,
)
from .serializers import (
    UserSerializer, RegisterSerializer, LoginSerializer, MeUpdateSerializer,
    MemberProfileSerializer, AdministradorAsignacionSerializer, PerfilGimnasioSerializer,
    AltaMiembroSerializer, RegistroClientePagoSerializer,
    CambioContrasenaSerializer, AuditLogSerializer,
)
from .prescription_services import get_member_prescription_summary
from .services import (
    annotate_member_metrics,
    anotar_prioridad_clientes,
    anotar_estado_clientes,
    get_active_prescription,
    get_member_dashboard_summary,
    get_admin_overview,
)

User = get_user_model()


class BuscarClientesRecepcionView(APIView):
    permission_classes = [IsAuthenticated, IsAdministradorOEntrenador]

    def get(self, request):
        from billing.services import membership_access

        busqueda = request.query_params.get('q', '').strip()
        if len(busqueda) < 2:
            return Response({'results': []})
        clientes = MemberProfile.objects.select_related('user').prefetch_related('subscriptions').filter(
            Q(user__first_name__icontains=busqueda)
            | Q(user__last_name__icontains=busqueda)
            | Q(user__email__icontains=busqueda)
        ).order_by('user__first_name', 'user__last_name', 'id')[:20]
        return Response({'results': [{
            'id': cliente.id,
            'nombre': cliente.user.get_full_name() or cliente.user.email,
            'correo': cliente.user.email,
            'esta_activo': cliente.is_active,
            'acceso_permitido': membership_access(cliente)['allowed'],
        } for cliente in clientes]})


class PaginacionClientes(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class ClientesAsignadosEntrenadorView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'trainer' or request.user.is_staff:
            raise PermissionDenied('Se requiere una cuenta de entrenador.')
        clientes = MemberProfile.objects.filter(
            trainer_asignado=request.user,
        ).select_related('user').order_by('user__first_name', 'user__last_name', 'id')
        paginador = PaginacionClientes()
        pagina = paginador.paginate_queryset(clientes, request, view=self)
        return paginador.get_paginated_response([{
            'id': cliente.id,
            'nombre': cliente.user.get_full_name() or cliente.user.email,
        } for cliente in pagina])


class LoginThrottle(AnonRateThrottle):
    rate = '10/min'
    scope = 'login'


class RegisterThrottle(AnonRateThrottle):
    scope = 'register'


class RefreshThrottle(AnonRateThrottle):
    scope = 'refresh'


def _enforce_csrf(request):
    if request.META.get('HTTP_AUTHORIZATION'):
        return
    SessionAuthentication().enforce_csrf(request)


def _get_administrator(user):
    if not user or not user.is_authenticated or not user.is_staff:
        raise PermissionDenied('Se requiere una cuenta administradora.')
    return user


def _set_auth_cookies(response, refresh_token):
    access_token = str(refresh_token.access_token)
    refresh_str = str(refresh_token)

    cookie_opts = {
        'httponly': True,
        'samesite': settings.AUTH_COOKIE_SAMESITE,
        'secure': settings.AUTH_COOKIE_SECURE,
        'path': settings.AUTH_COOKIE_PATH,
    }
    if settings.AUTH_COOKIE_DOMAIN:
        cookie_opts['domain'] = settings.AUTH_COOKIE_DOMAIN
    response.set_cookie(
        settings.ACCESS_TOKEN_COOKIE_NAME, access_token,
        max_age=int(settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'].total_seconds()),
        **cookie_opts
    )
    response.set_cookie(
        settings.REFRESH_TOKEN_COOKIE_NAME, refresh_str,
        max_age=int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()),
        **cookie_opts
    )


def _clear_auth_cookies(response):
    delete_opts = {
        'path': settings.AUTH_COOKIE_PATH,
        'samesite': settings.AUTH_COOKIE_SAMESITE,
    }
    if settings.AUTH_COOKIE_DOMAIN:
        delete_opts['domain'] = settings.AUTH_COOKIE_DOMAIN
    response.delete_cookie(settings.ACCESS_TOKEN_COOKIE_NAME, **delete_opts)
    response.delete_cookie(settings.REFRESH_TOKEN_COOKIE_NAME, **delete_opts)


class RegisterView(APIView):
    """
    POST /auth/register/
    Alta administrativa de cuentas. No inicia sesión como la cuenta creada.
    """
    permission_classes = []
    throttle_classes = [RegisterThrottle]

    def post(self, request):
        _enforce_csrf(request)
        role = request.data.get('role', 'member')

        if not request.user or not request.user.is_authenticated:
            return Response(
                {'error': 'El alta de cuentas se realiza desde el panel administrativo.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not request.user.is_staff:
            return Response(
                {'error': 'Solo el administrador puede crear cuentas.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.save()
        return Response(
            {'user': UserSerializer(user).data, 'message': 'Registro exitoso.'},
            status=status.HTTP_201_CREATED
        )


class LoginView(APIView):
    """POST /auth/login/ — Devuelve tokens en httpOnly cookies."""
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        _enforce_csrf(request)
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return Response(
                {'error': 'Credenciales inválidas.'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not user.check_password(password) or not user.is_active:
            return Response(
                {'error': 'Credenciales inválidas.'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        refresh = RefreshToken.for_user(user)
        response = Response({
            'user': UserSerializer(user).data,
            'message': 'Login exitoso.',
        })
        _set_auth_cookies(response, refresh)
        return response


class LogoutView(APIView):
    """POST /auth/logout/ — Blacklist el refresh token y limpia cookies."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.COOKIES.get(settings.REFRESH_TOKEN_COOKIE_NAME)
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except (TokenError, Exception):
                pass

        response = Response({'message': 'Logout exitoso.'})
        _clear_auth_cookies(response)
        return response


class TokenRefreshCookieView(APIView):
    """POST /auth/token/refresh/ — Renueva access token desde cookie."""
    permission_classes = [AllowAny]
    throttle_classes = [RefreshThrottle]

    def post(self, request):
        _enforce_csrf(request)
        refresh_token = request.COOKIES.get(settings.REFRESH_TOKEN_COOKIE_NAME)
        if not refresh_token:
            return Response(
                {'error': 'No refresh token found.'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        try:
            token = RefreshToken(refresh_token)
            user = User.objects.get(id=token['user_id'], is_active=True)
            new_refresh = RefreshToken.for_user(user)
            token.blacklist()
        except TokenError:
            return Response(
                {'error': 'Token inválido o expirado.'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        except User.DoesNotExist:
            return Response(
                {'error': 'Usuario inválido o inactivo.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        response = Response({'message': 'Token renovado.'})
        _set_auth_cookies(response, new_refresh)
        return response


class CsrfTokenView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        return Response({'csrf_token': get_token(request)})


class MeView(APIView):
    """GET /auth/me/ — Perfil del usuario autenticado."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        payload = {
            key: value
            for key, value in request.data.items()
            if key in {'email', 'username', 'first_name', 'last_name'}
        }
        serializer = MeUpdateSerializer(request.user, data=payload, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        user = serializer.save()
        return Response(UserSerializer(user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CambioContrasenaSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data['contrasena_nueva'])
        user.requiere_cambio_contrasena = False
        user.save(update_fields=['password', 'requiere_cambio_contrasena'])
        registrar_auditoria(
            user,
            'password_changed',
            'User',
            user.id,
            request=request,
        )
        return Response({'message': 'Contraseña actualizada correctamente.'})


def _temporary_password():
    return secrets.token_urlsafe(18)


def _unique_username(email):
    base = slugify(email.split('@', 1)[0])[:140] or 'miembro'
    candidate = base
    suffix = 1
    while User.objects.filter(username=candidate).exists():
        text = f'-{suffix}'
        candidate = f'{base[:150-len(text)]}{text}'
        suffix += 1
    return candidate


class MemberViewSet(viewsets.ModelViewSet):
    """
    /api/members/ — CRUD de perfiles de miembros.
    Filtros: ?search= ?payment_status= ?inactivity=
    """
    serializer_class = MemberProfileSerializer
    pagination_class = PaginacionClientes
    filter_backends = [filters.SearchFilter]
    search_fields = ['user__email', 'user__first_name', 'user__last_name', 'phone']

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        raise MethodNotAllowed(
            'POST',
            detail='Usa registro-con-pago para crear clientes con membresía activa.',
        )

    @action(detail=False, methods=['post'], url_path='registro-con-pago')
    @transaction.atomic
    def registro_con_pago(self, request):
        serializer = RegistroClientePagoSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        trainer = data['entrenador']
        plan = data.get('plan_membresia')

        password = _temporary_password()
        user = User.objects.create_user(
            email=data['correo_electronico'],
            username=_unique_username(data['correo_electronico']),
            first_name=data['nombres'].strip(),
            last_name=data['apellidos'].strip(),
            role='member',
            password=password,
            requiere_cambio_contrasena=True,
        )
        member = user.memberprofile
        member.trainer_asignado = trainer
        member.phone = data['telefono'].strip()
        member.birth_date = data.get('fecha_nacimiento')
        member.emergency_contact = data.get('contacto_emergencia', '').strip()
        member.is_active = True
        member.save(update_fields=[
            'trainer_asignado', 'phone', 'birth_date',
            'emergency_contact', 'is_active',
        ])

        recurrence_type = (
            plan.recurrence_type
            if plan
            else data.get('tipo_recurrencia', 'monthly')
        )
        grace_period_days = (
            plan.grace_period_days
            if plan
            else data.get('dias_gracia', default_grace_days(recurrence_type))
        )
        agreed_price = data.get('precio_acordado') or plan.price
        today = timezone.localdate()
        subscription = MemberSubscription.objects.create(
            member=member,
            plan=plan,
            membership_name=(
                plan.name if plan else data['nombre_membresia'].strip()
            ),
            description=plan.description if plan else 'Membresía comercial personalizada.',
            trainer=trainer,
            agreed_price=agreed_price,
            start_date=today,
            next_billing_date=today,
            recurrence_type=recurrence_type,
            grace_period_days=grace_period_days,
            auto_generate_next=data['renovacion_automatica'],
            status='pending',
            is_active=True,
            commercial_notes=data.get('notas_comerciales', '').strip(),
            motivo_ajuste_precio=data.get('motivo_ajuste_precio', '').strip(),
        )
        _, payment = initialize_subscription(subscription)
        try:
            payment, _ = mark_payment_paid(
                payment,
                reference=data.get('referencia_pago', '').strip(),
                notes=data.get('notas_pago', '').strip(),
                method=data['metodo_pago'],
                recorded_by=request.user,
            )
        except ValueError as exc:
            raise ValidationError({'pago': str(exc)}) from exc

        subscription.refresh_from_db()
        registrar_auditoria(
            request.user,
            'client_registered_with_payment',
            'MemberProfile',
            member.id,
            request=request,
            details={
                'member_id': member.id,
                'subscription_id': subscription.id,
                'payment_id': payment.id,
                'amount': str(payment.amount),
                'method': payment.metodo_registrado,
                'payment_reference': payment.payment_reference,
            },
        )
        return Response({
            'member': MemberProfileSerializer(member, context={'request': request}).data,
            'membership': MemberMembershipSerializer(
                subscription,
                context={'request': request},
            ).data,
            'payment': PaymentRecordSerializer(payment).data,
            'contrasena_temporal': password,
            'receipt_url': f'/api/payment-records/{payment.id}/receipt/',
            'message': 'Cliente registrado, pago confirmado y acceso activado.',
        }, status=status.HTTP_201_CREATED)

    def get_queryset(self):
        user = self.request.user
        qs = annotate_member_metrics(MemberProfile.objects.select_related(
            'user', 'membership_plan', 'trainer_asignado'
        ).prefetch_related(
            Prefetch(
                'subscriptions',
                queryset=MemberSubscription.objects.select_related('plan').order_by('-is_active', '-start_date', '-id'),
            ),
        ).annotate(
            exigir_cambio_contrasena_cliente_cache=Subquery(
                ConfiguracionSistema.objects.filter(pk=1).values(
                    'exigir_cambio_contrasena_cliente',
                )[:1],
            ),
        ).order_by('id'))

        qs = anotar_estado_clientes(qs)

        # El contexto cliente siempre queda limitado al perfil personal.
        if usa_contexto_cliente(self.request):
            return qs.filter(user=user)

        if not user.is_staff and tiene_perfil_administrador(user):
            trainer_profile = _get_administrator(user)
            qs = qs.filter(trainer_asignado=trainer_profile)
        elif not user.is_staff:
            return qs.none()

        # Filtros adicionales para trainers/staff
        payment_status = self.request.query_params.get('payment_status')
        commercial_status = self.request.query_params.get('commercial_status')
        inactivity = self.request.query_params.get('inactivity')
        risk_level = self.request.query_params.get('risk_level')
        prescription_status = self.request.query_params.get('prescription_status')
        ordering = self.request.query_params.get('ordering')

        estado_cliente = self.request.query_params.get('estado_cliente')
        if estado_cliente in (
            'membresia_activa', 'membresia_inactiva', 'cliente_inactivo',
        ):
            qs = qs.filter(estado_cliente_cache=estado_cliente)

        if payment_status:
            from billing.models import PaymentRecord
            cobros = PaymentRecord.objects.filter(schedule__is_active=True)
            if payment_status == 'overdue':
                cobros = cobros.filter(
                    status__in=['pending', 'late'],
                    schedule__due_date__lt=timezone.localdate(),
                )
            elif payment_status == 'due_soon':
                from datetime import timedelta
                cobros = cobros.filter(
                    status='pending',
                    schedule__due_date__range=(
                        timezone.localdate(),
                        timezone.localdate() + timedelta(days=7),
                    ),
                )
            else:
                cobros = cobros.filter(status=payment_status)
            member_ids = cobros.values_list('schedule__member_id', flat=True).distinct()
            qs = qs.filter(id__in=member_ids)

        if commercial_status == 'al_dia':
            from billing.models import PaymentRecord
            from billing.services import membership_access
            overdue_ids = set(PaymentRecord.objects.filter(
                status__in=['pending', 'late'],
                schedule__is_active=True,
                schedule__due_date__lt=timezone.localdate(),
            ).values_list('schedule__member_id', flat=True))
            current_ids = [
                member.id for member in qs
                if member.id not in overdue_ids and membership_access(member)['allowed']
            ]
            qs = qs.filter(id__in=current_ids)
        elif commercial_status == 'sin_membresia':
            qs = qs.exclude(subscriptions__is_active=True).distinct()

        if inactivity == 'true':
            from attendance.models import Attendance
            from datetime import date, timedelta
            cutoff = date.today() - timedelta(days=settings.INACTIVITY_DAYS_THRESHOLD)
            active_member_ids = Attendance.objects.filter(
                check_in_time__date__gte=cutoff
            ).values_list('member_id', flat=True).distinct()
            qs = qs.exclude(id__in=active_member_ids)

        if (
            risk_level in ('low', 'medium', 'high')
            or prescription_status in ('sin_plan', 'incompleta', 'lista')
            or ordering in ('riesgo_desc', 'riesgo_asc', 'prescripcion')
        ):
            qs = anotar_prioridad_clientes(qs)

        if risk_level == 'high':
            qs = qs.filter(puntuacion_riesgo__gte=70)
        elif risk_level == 'medium':
            qs = qs.filter(puntuacion_riesgo__gte=35, puntuacion_riesgo__lt=70)
        elif risk_level == 'low':
            qs = qs.filter(puntuacion_riesgo__lt=35)

        if prescription_status in ('sin_plan', 'incompleta', 'lista'):
            prioridad = {'sin_plan': 0, 'incompleta': 1, 'lista': 2}
            qs = qs.filter(prioridad_prescripcion=prioridad[prescription_status])

        if ordering == 'cobro':
            from datetime import timedelta
            from billing.models import PaymentRecord

            siguiente_cobro = PaymentRecord.objects.filter(
                schedule__member_id=OuterRef('pk'),
                schedule__is_active=True,
                status__in=['pending', 'late'],
            ).order_by('schedule__due_date', 'id')
            qs = qs.annotate(
                id_cobro_abierto=Subquery(siguiente_cobro.values('id')[:1]),
                fecha_cobro=Subquery(siguiente_cobro.values('schedule__due_date')[:1]),
                estado_cobro=Subquery(siguiente_cobro.values('status')[:1]),
                tiene_suscripcion=Exists(MemberSubscription.objects.filter(
                    member_id=OuterRef('pk'), is_active=True,
                )),
            ).annotate(
                prioridad_cobro=Case(
                    When(Q(estado_cobro='late') | Q(fecha_cobro__lt=timezone.localdate()), then=Value(0)),
                    When(fecha_cobro__lte=timezone.localdate() + timedelta(days=7), then=Value(1)),
                    When(fecha_cobro__isnull=False, then=Value(2)),
                    When(tiene_suscripcion=False, then=Value(3)),
                    default=Value(4),
                    output_field=IntegerField(),
                ),
            ).order_by('prioridad_cobro', 'fecha_cobro', 'id')
        elif ordering == 'prescripcion':
            qs = qs.order_by('prioridad_prescripcion', '-puntuacion_riesgo', 'id')
        elif ordering == 'riesgo_desc':
            qs = qs.order_by('-puntuacion_riesgo', 'id')
        elif ordering == 'riesgo_asc':
            qs = qs.order_by('puntuacion_riesgo', 'id')

        return qs

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'dashboard_summary', 'membership_summary', 'active_prescription', 'progress_by_exercise', 'physical_summary'):
            return [IsAuthenticated()]
        if self.action in {
            'create', 'registro_con_pago', 'assign_trainer', 'activate',
            'temporary_password', 'deactivate_member', 'reactivate_member',
            'update', 'partial_update', 'destroy',
        }:
            return [IsAuthenticated(), IsAdministrator()]
        return [IsAuthenticated()]

    @action(detail=True, methods=['patch', 'delete'], url_path='foto')
    def foto(self, request, pk=None):
        """Actualiza únicamente la foto propia o la de un cliente administrado."""
        miembro = self.get_object()
        if request.method == 'DELETE':
            miembro.photo = None
        else:
            if set(request.data) != {'photo'}:
                raise ValidationError({'photo': 'Enviá únicamente la foto del cliente.'})
            serializer = self.get_serializer(miembro, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            miembro.photo = serializer.validated_data['photo']
        with transaction.atomic():
            miembro.save(update_fields=['photo'])
            registrar_auditoria(
                request.user, 'actualizar_foto', 'MemberProfile', miembro.pk,
                request=request, details={'tiene_foto': bool(miembro.photo)},
            )
        return Response(self.get_serializer(miembro).data)

    @action(detail=True, methods=['get'], url_path='dashboard-summary')
    def dashboard_summary(self, request, pk=None):
        """GET /api/members/{id}/dashboard-summary/"""
        member = self.get_object()
        summary = get_member_dashboard_summary(member)
        if (
            tiene_perfil_administrador(request.user)
            and not request.user.is_staff
            and not usa_contexto_cliente(request)
        ):
            for field in (
                'payment_status', 'days_until_due', 'days_overdue',
                'membership_plan_name', 'membership_expires_at',
                'membership_agreed_price', 'membership_recurrence_type',
                'membership_next_billing_date',
            ):
                summary.pop(field, None)
            from billing.services import membership_access
            summary['estado_comercial'] = (
                'al_dia' if membership_access(member)['allowed'] else 'bloqueado'
            )
        return Response(summary)

    @action(detail=True, methods=['get'], url_path='membership-summary')
    def membership_summary(self, request, pk=None):
        """GET /api/members/{id}/membership-summary/"""
        if (
            tiene_perfil_administrador(request.user)
            and not request.user.is_staff
            and not usa_contexto_cliente(request)
        ):
            raise PermissionDenied('El entrenador no puede consultar información financiera.')
        from billing.services import membership_summary
        member = self.get_object()
        return Response(membership_summary(member))

    @action(detail=True, methods=['get'], url_path='prescription-summary')
    def prescription_summary(self, request, pk=None):
        member = self.get_object()
        return Response(get_member_prescription_summary(member))

    @action(detail=True, methods=['get'], url_path='active-prescription')
    def active_prescription(self, request, pk=None):
        member = self.get_object()
        if usa_contexto_cliente(request):
            from billing.services import membership_access
            access = membership_access(member)
            if not access['allowed']:
                raise PermissionDenied({
                    'error': 'Tu acceso está bloqueado. Contacta al administrador.',
                    'reason': access['reason'],
                })
        return Response(get_active_prescription(member))

    @action(detail=True, methods=['get'], url_path='physical-summary')
    def physical_summary(self, request, pk=None):
        member = self.get_object()
        return Response(build_member_physical_summary(member))

    @action(detail=True, methods=['post'], url_path='assign-administrator')
    def assign_trainer(self, request, pk=None):
        member = self.get_object()

        if request.user.is_staff:
            trainer_id = request.data.get('trainer_id')
            if not trainer_id:
                raise ValidationError({'trainer_id': 'Este campo es requerido.'})
            try:
                trainer_profile = User.objects.get(
                    id=trainer_id,
                    is_active=True,
                    role__in=['admin', 'trainer'],
                )
            except User.DoesNotExist as exc:
                raise ValidationError({'trainer_id': 'Entrenador no encontrado o inactivo.'}) from exc
        else:
            trainer_profile = _get_administrator(request.user)
            if member.trainer_asignado and member.trainer_asignado_id != trainer_profile.id:
                raise PermissionDenied('El cliente ya está asignado a otro trainer.')

        member.trainer_asignado = trainer_profile
        member.save(update_fields=['trainer_asignado'])
        registrar_auditoria(
            request.user,
            'trainer_assigned',
            'MemberProfile',
            member.id,
            request=request,
            details={
                'member_id': member.id,
                'trainer_id': trainer_profile.id,
            },
        )
        return Response(MemberProfileSerializer(member, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='activate')
    def activate(self, request, pk=None):
        """POST /api/members/{id}/activate/ — Activa el perfil sin crear membresía."""
        member = self.get_object()

        member.is_active = True
        member.user.is_active = True
        member.save(update_fields=['is_active'])
        member.user.save(update_fields=['is_active'])

        registrar_auditoria(
            request.user,
            'member_activated',
            'MemberProfile',
            member.id,
            request=request,
            details={
                'member_id': member.id,
            },
        )

        return Response({
            'message': 'Miembro activado.',
            'member': MemberProfileSerializer(member).data
        })

    @action(detail=True, methods=['post'], url_path='temporary-password')
    def temporary_password(self, request, pk=None):
        member = self.get_object()
        password = _temporary_password()
        member.user.set_password(password)
        member.user.requiere_cambio_contrasena = True
        member.user.is_active = True
        member.user.save(update_fields=['password', 'requiere_cambio_contrasena', 'is_active'])
        registrar_auditoria(
            request.user,
            'temporary_password_generated',
            'User',
            member.user_id,
            request=request,
            details={'member_id': member.id},
        )
        return Response({
            'contrasena_temporal': password,
            'message': 'Contraseña temporal generada. Solo se muestra una vez.',
        })

    @action(detail=True, methods=['post'], url_path='deactivate')
    @transaction.atomic
    def deactivate_member(self, request, pk=None):
        member = self.get_object()
        reason = (request.data.get('reason') or '').strip()
        if not reason:
            raise ValidationError({'reason': 'Indica el motivo de la baja.'})
        from billing.models import SeguimientoCobro
        from billing.services import cancel_membership, current_member_membership
        from plans.models import TrainingPlan
        subscription = current_member_membership(member)
        if subscription:
            cancel_membership(subscription, reason=reason)
        TrainingPlan.objects.filter(member=member, status='active').update(
            status='finished', is_active=False, finished_at=timezone.now(),
        )
        member.is_active = False
        member.user.is_active = False
        member.save(update_fields=['is_active'])
        member.user.save(update_fields=['is_active'])
        SeguimientoCobro.objects.filter(
            cliente=member,
            estado__in=['nuevo', 'en_seguimiento'],
        ).update(
            estado='baja',
            administrador=request.user,
            nota=reason,
            proxima_fecha=None,
        )
        registrar_auditoria(request.user, 'member_deactivated', 'MemberProfile', member.id, request=request, details={'reason': reason})
        return Response(MemberProfileSerializer(member, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='reactivate')
    def reactivate_member(self, request, pk=None):
        member = self.get_object()
        member.is_active = True
        member.user.is_active = True
        member.save(update_fields=['is_active'])
        member.user.save(update_fields=['is_active'])
        registrar_auditoria(request.user, 'member_reactivated', 'MemberProfile', member.id, request=request)
        return Response(MemberProfileSerializer(member, context={'request': request}).data)

    @action(detail=True, methods=['get'], url_path=r'progress-by-exercise/(?P<exercise_id>\d+)')
    def progress_by_exercise(self, request, pk=None, exercise_id=None):
        """GET /api/members/{id}/progress-by-exercise/{exercise_id}/"""
        member = self.get_object()
        from progress.models import ExerciseLog
        from plans.models import Exercise

        try:
            exercise = Exercise.objects.get(id=exercise_id)
        except Exercise.DoesNotExist:
            return Response({'error': 'Ejercicio no encontrado.'}, status=status.HTTP_404_NOT_FOUND)

        logs = ExerciseLog.objects.filter(
            exercise=exercise,
            session__member=member
        ).select_related('session').order_by('session__started_at')

        data_points = [
            {
                'date': log.session.started_at.date(),
                'exercise_type': exercise.exercise_type,
                'weight_used_kg': log.weight_used_kg,
                'sets': log.sets_completed,
                'reps_completed': log.reps_completed,
                'minutes_completed': log.minutes_completed,
                'rpe': log.rpe,
            }
            for log in logs
        ]

        return Response({
            'exercise_name': exercise.name,
            'data_points': data_points
        })


class AdminOverviewView(APIView):
    """GET /api/admin/gym-overview/"""
    permission_classes = [IsAuthenticated, IsAdministrator]

    def get(self, request):
        return Response(get_admin_overview(request.user))


class AdministradorListView(APIView):
    """Catálogo de administradores activos para asignaciones del gimnasio."""

    permission_classes = [IsAuthenticated, IsAdministrator]

    def get(self, request):
        administrators = User.objects.filter(
            is_active=True,
            is_staff=True,
            role='admin',
        ).order_by('first_name', 'last_name', 'id')
        return Response(AdministradorAsignacionSerializer(administrators, many=True).data)


class EntrenadoresAsignacionView(APIView):
    """Responsables activos disponibles para asignar desde administración."""

    permission_classes = [IsAuthenticated, IsAdministrator]

    def get(self, request):
        entrenadores = User.objects.filter(
            is_active=True, role__in=['admin', 'trainer'],
        ).order_by('first_name', 'last_name', 'id')
        return Response(AdministradorAsignacionSerializer(entrenadores, many=True).data)

    @transaction.atomic
    def post(self, request):
        contrasena = _temporary_password()
        nombre = str(request.data.get('first_name') or '').strip()
        apellido = str(request.data.get('last_name') or '').strip()
        if not nombre or not apellido:
            raise ValidationError({'nombre': 'Indica nombre y apellido del entrenador.'})
        serializer = RegisterSerializer(data={
            'email': request.data.get('email', ''),
            'first_name': nombre,
            'last_name': apellido,
            'role': 'trainer',
            'password': contrasena,
            'password2': contrasena,
        }, context={'alta_entrenador_autorizada': True})
        serializer.is_valid(raise_exception=True)
        entrenador = serializer.save(requiere_cambio_contrasena=True)
        registrar_auditoria(request.user, 'trainer_created', 'User', entrenador.id, request=request)
        return Response({
            'entrenador': UserSerializer(entrenador).data,
            'contrasena_temporal': contrasena,
        }, status=status.HTTP_201_CREATED)


class AdminUserListView(APIView):
    """Lista de cuentas y capacidades para administración de perfiles."""

    permission_classes = [IsAuthenticated, IsAdministrator]

    def get(self, request):
        users = User.objects.select_related('memberprofile').order_by(
            'first_name', 'last_name', 'email'
        )
        return Response(UserSerializer(users, many=True).data)


class PerfilGimnasioView(APIView):
    permission_classes = [IsAuthenticated, IsAdministrator]

    def get_object(self, user):
        trainer = _get_administrator(user)
        profile, _ = PerfilGimnasio.objects.get_or_create(
            administrador=trainer,
            defaults={
                'nombre': trainer.get_full_name() or 'Mi gimnasio',
                'correo': trainer.email,
            },
        )
        return profile

    def get(self, request):
        return Response(PerfilGimnasioSerializer(self.get_object(request.user)).data)

    def patch(self, request):
        profile = self.get_object(request.user)
        serializer = PerfilGimnasioSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        registrar_auditoria(request.user, 'gym_profile_updated', 'PerfilGimnasio', profile.id, request=request)
        return Response(serializer.data)
