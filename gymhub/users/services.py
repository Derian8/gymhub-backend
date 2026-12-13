from datetime import date, datetime, time, timedelta, timezone as zona_horaria
from types import SimpleNamespace

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Case, CharField, Count, DateTimeField, Exists, IntegerField, OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce, Least
from django.utils import timezone

from alerts.models import InactivityAlert, Notification
from attendance.models import Attendance
from billing.models import MemberSubscription, PaymentRecord
from nutrition.models import NutritionProfile
from plans.models import TrainingPlan, WorkoutDay
from billing.services import anotar_estado_clientes, obtener_estado_cliente
from progress.models import ProgressLog, WorkoutSession


RISK_LEVEL_THRESHOLDS = (
    ('high', 70),
    ('medium', 35),
    ('low', 0),
)

RECURRENCE_MONTH_DIVISOR = {
    'daily': 1 / 30,
    'weekly': 1 / 4.345,
    'biweekly': 1 / 2,
    'monthly': 1,
    'quarterly': 3,
    'annual': 12,
}

WEEKDAY_ORDER = {
    'mon': 0,
    'tue': 1,
    'wed': 2,
    'thu': 3,
    'fri': 4,
    'sat': 5,
    'sun': 6,
}


def annotate_member_metrics(queryset):
    active_plans = TrainingPlan.objects.filter(
        member=OuterRef('pk'),
        status='active',
    ).order_by('-start_date', '-id')
    latest_attendance = Attendance.objects.filter(
        member=OuterRef('pk')
    ).order_by('-check_in_time')
    latest_session = WorkoutSession.objects.filter(
        member=OuterRef('pk'),
        is_completed=True,
    ).annotate(
        reference_at=Coalesce('completed_at', 'started_at')
    ).order_by('-reference_at', '-started_at')
    latest_progress = ProgressLog.objects.filter(
        member=OuterRef('pk')
    ).order_by('-recorded_at')
    latest_payment = PaymentRecord.objects.filter(
        schedule__member=OuterRef('pk')
    ).exclude(status='void').order_by('-schedule__due_date', '-id')
    active_nutrition = NutritionProfile.objects.filter(
        training_plan__member=OuterRef('pk'),
        training_plan__status='active',
    ).order_by('-training_plan__start_date', '-id')

    return queryset.annotate(
        active_plan_id_cached=Subquery(active_plans.values('id')[:1]),
        entrenamiento_hoy_cache=Exists(WorkoutDay.objects.filter(
            plan_id=OuterRef('active_plan_id_cached'),
            day_of_week=timezone.localdate().strftime('%a').lower()[:3],
        )),
        active_plan_name_cached=Subquery(active_plans.values('name')[:1]),
        active_plan_days_per_week_cached=Subquery(active_plans.values('days_per_week')[:1]),
        active_plan_goal_cached=Subquery(active_plans.values('goal')[:1]),
        nutrition_goal_cached=Subquery(active_nutrition.values('goal_type')[:1]),
        last_checkin_at_cached=Subquery(
            latest_attendance.values('check_in_time')[:1],
            output_field=DateTimeField(),
        ),
        last_session_at_cached=Subquery(
            latest_session.values('reference_at')[:1],
            output_field=DateTimeField(),
        ),
        last_progress_at_cached=Subquery(
            latest_progress.values('recorded_at')[:1],
            output_field=DateTimeField(),
        ),
        latest_payment_status_cached=Subquery(latest_payment.values('status')[:1]),
        latest_payment_due_date_cached=Subquery(latest_payment.values('schedule__due_date')[:1]),
        active_plan_workout_days_count_cached=Count(
            'plans__workout_days',
            filter=Q(plans__status='active'),
            distinct=True,
        ),
        active_plan_exercises_count_cached=Count(
            'plans__workout_days__exercises',
            filter=Q(plans__status='active'),
            distinct=True,
        ),
        active_plan_guides_count_cached=Count(
            'plans__nutrition_links',
            filter=Q(plans__status='active'),
            distinct=True,
        ),
        active_plan_nutrition_count_cached=Count(
            'plans__nutrition_profile',
            filter=Q(plans__status='active'),
            distinct=True,
        ),
        inactivity_alert_open_cached=Exists(
            InactivityAlert.objects.filter(member=OuterRef('pk'), status__in=['new', 'in_follow_up'])
        ),
    )


def anotar_prioridad_clientes(queryset):
    """Calcula la misma puntuacion que el resumen sin cargar todos los perfiles."""
    hoy = timezone.localdate()

    def limite(dias):
        return datetime.combine(
            hoy - timedelta(days=dias - 1), time.min, tzinfo=zona_horaria.utc,
        )

    def puntos_actividad(campo, sin_registros, umbral, puntos, segundo=None):
        condiciones = [
            When(**{f'{campo}__isnull': True}, then=Value(sin_registros)),
            When(**{f'{campo}__lt': limite(umbral)}, then=Value(puntos)),
        ]
        if segundo:
            condiciones.append(When(
                **{f'{campo}__lt': limite(segundo[0])},
                then=Value(segundo[1]),
            ))
        return Case(*condiciones, default=Value(0), output_field=IntegerField())

    incompleta = (
        Q(active_plan_workout_days_count_cached=0)
        | Q(active_plan_exercises_count_cached=0)
    )
    puntos_plan = Case(
        When(active_plan_id_cached__isnull=True, then=Value(10)),
        When(incompleta, then=Value(15)),
        default=Value(0), output_field=IntegerField(),
    )
    puntos_pago = Case(
        When(latest_payment_status_cached='late', then=Value(30)),
        When(
            latest_payment_status_cached='pending',
            latest_payment_due_date_cached__range=(
                hoy, hoy + timedelta(days=min(3, settings.MEMBERSHIP_EXPIRING_DAYS)),
            ),
            then=Value(15),
        ),
        default=Value(0), output_field=IntegerField(),
    )
    return queryset.annotate(
        puntuacion_riesgo=Least(
            puntos_plan + puntos_pago
            + puntos_actividad(
                'last_checkin_at_cached', 25,
                settings.INACTIVITY_DAYS_THRESHOLD, 35, (7, 15),
            )
            + puntos_actividad('last_session_at_cached', 15, 10, 20)
            + puntos_actividad('last_progress_at_cached', 10, 21, 15),
            Value(100),
        ),
        prioridad_prescripcion=Case(
            When(active_plan_id_cached__isnull=True, then=Value(0)),
            When(incompleta, then=Value(1)),
            default=Value(2), output_field=IntegerField(),
        ),
    )


def get_today_workout_day(plan):
    if not plan:
        return None
    weekday = timezone.localdate().strftime('%a').lower()[:3]
    return plan.workout_days.filter(day_of_week=weekday).order_by('order', 'id').first()


def get_active_plan(member):
    if hasattr(member, '_active_plan_cache'):
        return member._active_plan_cache
    if hasattr(member, 'active_plan_id_cached') and member.active_plan_id_cached is None:
        member._active_plan_cache = None
        return None
    if getattr(member, 'active_plan_id_cached', None):
        member._active_plan_cache = TrainingPlan.objects.filter(
            id=member.active_plan_id_cached
        ).first()
        return member._active_plan_cache
    return member.plans.filter(status='active').first()


def get_member_prescription_status(member):
    active_plan_id = getattr(member, 'active_plan_id_cached', None)
    if hasattr(member, 'active_plan_id_cached'):
        if active_plan_id is None:
            return {
                'tiene_plan_activo': False,
                'tiene_dias': False,
                'tiene_ejercicios': False,
                'tiene_nutricion': False,
                'tiene_guias': False,
                'esta_lista_para_member': False,
                'estado': 'sin_plan',
            }
        has_days = getattr(member, 'active_plan_workout_days_count_cached', 0) > 0
        has_exercises = getattr(member, 'active_plan_exercises_count_cached', 0) > 0
        has_nutrition = getattr(member, 'active_plan_nutrition_count_cached', 0) > 0
        has_guides = getattr(member, 'active_plan_guides_count_cached', 0) > 0
        # La publicacion deportiva depende unicamente de la estructura de
        # entrenamiento. Nutricion y guias se conservan como datos opcionales
        # para mantener compatibilidad con clientes existentes.
        is_ready = has_days and has_exercises
        return {
            'tiene_plan_activo': True,
            'tiene_dias': has_days,
            'tiene_ejercicios': has_exercises,
            'tiene_nutricion': has_nutrition,
            'tiene_guias': has_guides,
            'esta_lista_para_member': is_ready,
            'estado': 'lista' if is_ready else 'incompleta',
        }

    active_plan = get_active_plan(member)
    if not active_plan:
        return {
            'tiene_plan_activo': False,
            'tiene_dias': False,
            'tiene_ejercicios': False,
            'tiene_nutricion': False,
            'tiene_guias': False,
            'esta_lista_para_member': False,
            'estado': 'sin_plan',
        }

    try:
        nutrition_profile = active_plan.nutrition_profile
    except ObjectDoesNotExist:
        nutrition_profile = None

    workout_days = list(active_plan.workout_days.order_by('order'))
    has_exercises = any(day.exercises.exists() for day in workout_days)
    linked_guides = list(active_plan.nutrition_links.order_by('priority_order', 'id'))
    is_ready = bool(workout_days) and has_exercises

    return {
        'tiene_plan_activo': True,
        'tiene_dias': bool(workout_days),
        'tiene_ejercicios': has_exercises,
        'tiene_nutricion': nutrition_profile is not None,
        'tiene_guias': bool(linked_guides),
        'esta_lista_para_member': is_ready,
        'estado': 'lista' if is_ready else 'incompleta',
    }


def get_latest_payment_record(member):
    if hasattr(member, 'latest_payment_status_cached'):
        status_value = getattr(member, 'latest_payment_status_cached', None)
        due_date = getattr(member, 'latest_payment_due_date_cached', None)
        if status_value is None or due_date is None:
            return None
        return SimpleNamespace(
            status=status_value,
            schedule=SimpleNamespace(due_date=due_date),
        )
    return PaymentRecord.objects.filter(
        schedule__member=member
    ).exclude(status='void').select_related('schedule', 'schedule__plan').order_by('-schedule__due_date').first()


def get_member_payment_access_status(member, overdue_days_threshold=30):
    unpaid_record = PaymentRecord.objects.filter(
        schedule__member=member,
        status__in=('pending', 'late'),
    ).select_related('schedule', 'schedule__plan').order_by('-schedule__due_date', '-id').first()

    if not unpaid_record:
        return {
            'blocked': False,
            'reason': '',
            'days_overdue': 0,
            'record_id': None,
        }

    days_overdue = (date.today() - unpaid_record.schedule.due_date).days
    if days_overdue < overdue_days_threshold:
        return {
            'blocked': False,
            'reason': '',
            'days_overdue': max(days_overdue, 0),
            'record_id': unpaid_record.id,
        }

    return {
        'blocked': True,
        'reason': 'payment_overdue_30d',
        'days_overdue': days_overdue,
        'record_id': unpaid_record.id,
    }


def _days_since(value):
    if value is None:
        return None
    return (timezone.localdate() - value).days


def _get_risk_level(score):
    for level, threshold in RISK_LEVEL_THRESHOLDS:
        if score >= threshold:
            return level
    return 'low'


def _build_next_action(payment_status, days_since_last_checkin, today_has_workout, days_since_last_session):
    if payment_status == 'late':
        return 'Regulariza tu pago para evitar fricción en tu entrenamiento.'
    if today_has_workout:
        return 'Completa tu entrenamiento de hoy y registra tu sesión.'
    if days_since_last_checkin is None or days_since_last_checkin >= 3:
        return 'Haz check-in hoy para retomar consistencia.'
    if days_since_last_session is None or days_since_last_session >= 7:
        return 'Registra una nueva sesión para mantener tu progreso visible.'
    return 'Mantén tu ritmo esta semana y cuida tu adherencia.'


def _attendance_streak(member):
    attendance_dates = list(
        Attendance.objects.filter(member=member)
        .order_by('-check_in_time')
        .values_list('check_in_time__date', flat=True)
        .distinct()
    )
    if not attendance_dates:
        return 0

    streak = 0
    expected_day = timezone.localdate()
    for attendance_day in attendance_dates:
        if attendance_day == expected_day:
            streak += 1
            expected_day -= timedelta(days=1)
            continue
        if streak == 0 and attendance_day == expected_day - timedelta(days=1):
            streak += 1
            expected_day = attendance_day - timedelta(days=1)
            continue
        break
    return streak


def get_member_risk_snapshot(member):
    active_plan = None
    prescription_status = get_member_prescription_status(member)
    latest_payment = get_latest_payment_record(member)
    last_checkin_at = getattr(member, 'last_checkin_at_cached', None)
    last_session_at = getattr(member, 'last_session_at_cached', None)
    last_progress_at = getattr(member, 'last_progress_at_cached', None)

    if last_checkin_at is None and not hasattr(member, 'last_checkin_at_cached'):
        last_attendance = Attendance.objects.filter(member=member).first()
        last_checkin_at = last_attendance.check_in_time if last_attendance else None
    if last_session_at is None and not hasattr(member, 'last_session_at_cached'):
        last_session = WorkoutSession.objects.filter(
            member=member,
            is_completed=True,
        ).order_by('-completed_at', '-started_at').first()
        if last_session:
            last_session_at = last_session.completed_at or last_session.started_at
    if last_progress_at is None and not hasattr(member, 'last_progress_at_cached'):
        last_progress = ProgressLog.objects.filter(member=member).first()
        last_progress_at = last_progress.recorded_at if last_progress else None

    days_since_last_checkin = _days_since(timezone.localdate(last_checkin_at)) if last_checkin_at else None
    days_since_last_session = _days_since(timezone.localdate(last_session_at)) if last_session_at else None
    days_since_last_progress = _days_since(timezone.localdate(last_progress_at)) if last_progress_at else None

    payment_status = latest_payment.status if latest_payment else None
    days_until_due = None
    days_overdue = None
    if latest_payment:
        delta = (latest_payment.schedule.due_date - timezone.localdate()).days
        if delta >= 0:
            days_until_due = delta
        else:
            days_overdue = abs(delta)

    # Una cuota futura ya programada no debe marcar al cliente como pendiente
    # durante todo el período. Solo se muestra como alerta en la última semana.
    if (
        payment_status == 'pending'
        and days_until_due is not None
        and days_until_due > settings.MEMBERSHIP_EXPIRING_DAYS
    ):
        payment_status = 'paid'

    if hasattr(member, 'entrenamiento_hoy_cache'):
        active_plan = member.active_plan_id_cached
        today_has_workout = member.entrenamiento_hoy_cache
    else:
        active_plan = get_active_plan(member)
        workout_day = get_today_workout_day(active_plan) if active_plan else None
        today_has_workout = workout_day is not None

    score = 0
    reasons = []

    if not active_plan:
        score += 10
        reasons.append('No tiene plan activo asignado')
    elif not prescription_status['esta_lista_para_member']:
        score += 15
        reasons.append('Su prescripción activa está incompleta')

    if days_since_last_checkin is None:
        score += 25
        reasons.append('No registra asistencias recientes')
    elif days_since_last_checkin >= settings.INACTIVITY_DAYS_THRESHOLD:
        score += 35
        reasons.append(f'Lleva {days_since_last_checkin} días sin check-in')
    elif days_since_last_checkin >= 7:
        score += 15
        reasons.append(f'Acumula {days_since_last_checkin} días sin check-in')

    if payment_status == 'late':
        score += 30
        reasons.append('Tiene pagos en mora')
    elif payment_status == 'pending' and days_until_due is not None and days_until_due <= 3:
        score += 15
        reasons.append(f'Su pago vence en {days_until_due} días')

    if days_since_last_session is None:
        score += 15
        reasons.append('No ha completado sesiones')
    elif days_since_last_session >= 10:
        score += 20
        reasons.append(f'No completa sesiones hace {days_since_last_session} días')

    if days_since_last_progress is None:
        score += 10
        reasons.append('No tiene progreso registrado')
    elif days_since_last_progress >= 21:
        score += 15
        reasons.append(f'No registra progreso hace {days_since_last_progress} días')

    score = min(score, 100)
    return {
        'riesgo_adherencia': score,
        'nivel_riesgo': _get_risk_level(score),
        'motivos_riesgo': reasons[:4],
        'days_since_last_checkin': days_since_last_checkin,
        'days_since_last_session': days_since_last_session,
        'days_since_last_progress': days_since_last_progress,
        'payment_status': payment_status,
        'days_until_due': days_until_due,
        'days_overdue': days_overdue,
        'today_has_workout': today_has_workout,
        'next_action': _build_next_action(
            payment_status,
            days_since_last_checkin,
            today_has_workout,
            days_since_last_session,
        ),
    }


def get_member_dashboard_summary(member):
    active_plan = get_active_plan(member)
    active_plan_payload = None
    if active_plan:
        active_plan_payload = {
            'id': active_plan.id,
            'name': active_plan.name,
        }
    elif getattr(member, 'active_plan_id_cached', None):
        active_plan_payload = {
            'id': member.active_plan_id_cached,
            'name': getattr(member, 'active_plan_name_cached', ''),
        }

    nutrition_goal = getattr(member, 'nutrition_goal_cached', None)
    if nutrition_goal is None and active_plan:
        try:
            nutrition_goal = active_plan.nutrition_profile.goal_type
        except ObjectDoesNotExist:
            nutrition_goal = None

    risk = get_member_risk_snapshot(member)
    from billing.services import current_member_membership, membership_access, refresh_membership_status
    current_subscription = current_member_membership(member)
    if current_subscription:
        refresh_membership_status(current_subscription)
    membership_plan_name = (
        current_subscription.membership_name
        if current_subscription
        else getattr(member.membership_plan, 'name', None)
    )
    membership_expires_at = (
        current_subscription.current_period_end.isoformat()
        if current_subscription
        and current_subscription.current_period_end
        else None
    )
    last_checkin_at = getattr(member, 'last_checkin_at_cached', None)
    last_attendance = None if last_checkin_at else Attendance.objects.filter(member=member).first()
    unread_notifications = Notification.objects.filter(user=member.user, read=False).count()
    inactivity_alert = getattr(member, 'inactivity_alert_open_cached', None)
    if inactivity_alert is None:
        inactivity_alert = InactivityAlert.objects.filter(member=member, status__in=['new', 'in_follow_up']).exists()

    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    weekly_sessions_done = WorkoutSession.objects.filter(
        member=member,
        is_completed=True,
        started_at__date__gte=week_start,
    ).count()

    weekly_goal = active_plan.days_per_week if active_plan else 0
    cumplimiento_semanal = None
    if weekly_goal:
        cumplimiento_semanal = min(int((weekly_sessions_done / weekly_goal) * 100), 100)

    resumen_hoy = (
        f"Hoy toca {get_today_workout_day(active_plan).name}."
        if active_plan and risk['today_has_workout']
        else 'Hoy no hay entrenamiento programado; mantén movilidad o recuperación activa.'
    )

    from attendance.acceso_entrenamiento import estado_acceso_entrenamiento
    acceso_entrenamiento = estado_acceso_entrenamiento(member)
    return {
        'entrenamiento_habilitado': acceso_entrenamiento['habilitado'],
        'motivo_acceso_entrenamiento': acceso_entrenamiento['motivo'],
        'mensaje_acceso_entrenamiento': acceso_entrenamiento['mensaje'],
        'payment_status': risk['payment_status'],
        'days_until_due': risk['days_until_due'],
        'days_overdue': risk['days_overdue'],
        'membership_plan_name': membership_plan_name,
        'membership_expires_at': membership_expires_at,
        'membership_agreed_price': str(current_subscription.agreed_price) if current_subscription else None,
        'membership_recurrence_type': current_subscription.recurrence_type if current_subscription else None,
        'membership_next_billing_date': current_subscription.next_billing_date.isoformat() if current_subscription and current_subscription.next_billing_date else None,
        'estado_cliente': obtener_estado_cliente(member, current_subscription),
        'membership_access_allowed': membership_access(member)['allowed'] if current_subscription else False,
        'last_checkin': last_checkin_at or (last_attendance.check_in_time if last_attendance else None),
        'active_plan': active_plan_payload,
        'nutrition_goal': nutrition_goal,
        'inactivity_alert': inactivity_alert,
        'unread_notifications': unread_notifications,
        'today_has_workout': risk['today_has_workout'],
        'weekly_sessions_done': weekly_sessions_done,
        'streak_asistencia': _attendance_streak(member),
        'cumplimiento_semanal': cumplimiento_semanal,
        'siguiente_accion': risk['next_action'],
        'resumen_hoy': resumen_hoy,
        'riesgo_personal': {
            'score': risk['riesgo_adherencia'],
            'level': risk['nivel_riesgo'],
            'reasons': risk['motivos_riesgo'],
        },
    }


def get_active_prescription(member):
    from nutrition.serializers import NutritionProfileSerializer, PlanNutritionLinkSerializer
    from plans.serializers import TodayWorkoutSerializer, TrainingPlanSerializer, WorkoutDaySerializer

    active_plan = get_active_plan(member)
    if not active_plan:
        return {
            'member': member.id,
            'trainer': None,
            'plan_activo': None,
            'dias': [],
            'entrenamiento_hoy': None,
            'perfil_nutricional': None,
            'guias_vinculadas': [],
            'estado_prescripcion': {
                'tiene_plan_activo': False,
                'tiene_dias': False,
                'tiene_ejercicios': False,
                'tiene_nutricion': False,
                'tiene_guias': False,
                'esta_lista_para_member': False,
            },
        }

    try:
        nutrition_profile = active_plan.nutrition_profile
    except ObjectDoesNotExist:
        nutrition_profile = None

    workout_days = sorted(
        active_plan.workout_days.all(),
        key=lambda day: (WEEKDAY_ORDER.get(day.day_of_week, 99), day.order, day.id),
    )
    linked_guides = list(active_plan.nutrition_links.order_by('priority_order', 'id'))
    today_workout = get_today_workout_day(active_plan)
    trainer = active_plan.trainer
    estado_prescripcion = get_member_prescription_status(member)

    trainer_name = trainer.get_full_name() or trainer.email

    return {
        'member': member.id,
        'trainer': {
            'id': active_plan.trainer.id,
            'nombre': trainer_name,
            'correo': trainer.email,
        },
        'plan_activo': TrainingPlanSerializer(active_plan).data,
        'dias': WorkoutDaySerializer(workout_days, many=True).data,
        'entrenamiento_hoy': TodayWorkoutSerializer(today_workout, context={'member': member}).data if today_workout else None,
        'perfil_nutricional': NutritionProfileSerializer(nutrition_profile).data if nutrition_profile else None,
        'guias_vinculadas': PlanNutritionLinkSerializer(linked_guides, many=True).data,
        'estado_prescripcion': estado_prescripcion,
    }


def get_admin_overview(user, incluir_indicadores=False):
    from users.models import MemberProfile
    from billing.models import MemberSubscription

    today = date.today()
    month_start = today.replace(day=1)
    week_start = today - timedelta(days=today.weekday())
    cutoff_30d = today - timedelta(days=30)

    miembros = annotate_member_metrics(
        MemberProfile.objects.select_related(
        'user', 'membership_plan', 'trainer_asignado'
    ).filter(is_active=True).order_by('id'))
    miembros = anotar_estado_clientes(miembros).exclude(
        estado_cliente_cache='cliente_inactivo',
    )
    member_ids = list(miembros.values_list('id', flat=True))
    total_active = len(member_ids)
    checked_in_today = Attendance.objects.filter(
        member_id__in=member_ids,
        check_in_time__date=today,
    ).count()

    members_in_mora = PaymentRecord.objects.filter(
        schedule__member_id__in=member_ids,
        status='late',
    ).values('schedule__member').distinct().count()

    active_ids = Attendance.objects.filter(
        member_id__in=member_ids,
        check_in_time__date__gte=cutoff_30d,
    ).values_list('member_id', flat=True).distinct()
    active_ids = set(active_ids)
    members_inactive_30d = len(set(member_ids) - active_ids)

    pending_alerts = InactivityAlert.objects.filter(
        member_id__in=member_ids,
        status__in=['new', 'in_follow_up'],
    ).count()

    from users.identificacion_muestra import excluir_ficticios

    revenue_this_month = float(excluir_ficticios(PaymentRecord.objects.filter(
        schedule__member_id__in=member_ids,
        status='paid',
        paid_at__date__gte=month_start,
    ), 'schedule__member_id').aggregate(total=Sum('amount'))['total'] or 0)
    active_subscriptions = list(
        excluir_ficticios(MemberSubscription.objects.filter(
            member_id__in=member_ids,
            is_active=True,
        ), 'member_id').select_related('plan')
    )
    active_subscriptions_count = len(active_subscriptions)
    estimated_mrr = round(sum(
        float(subscription.agreed_price) / RECURRENCE_MONTH_DIVISOR.get(subscription.recurrence_type, 1)
        for subscription in active_subscriptions
    ), 2)
    expected_revenue_this_month = round(sum(
        float(record.amount)
        for record in excluir_ficticios(PaymentRecord.objects.filter(
            schedule__member_id__in=member_ids,
            schedule__due_date__gte=month_start,
            schedule__due_date__lte=today,
            status__in=['pending', 'late'],
        ), 'schedule__member_id')
    ), 2)

    new_members_this_month = miembros.filter(join_date__gte=month_start).count()
    sessions_this_week = WorkoutSession.objects.filter(
        member_id__in=member_ids,
        is_completed=True,
        started_at__date__gte=week_start,
    ).count()

    members_without_progress_recently = 0
    members_at_risk = []
    payments_due_soon = 0
    payments_overdue = 0
    members_without_active_plan = 0
    incomplete_prescriptions = 0
    members_missing_plan_items = []
    members_incomplete_prescription_items = []
    indicadores = {
        'cobros_vencidos': {'titulo': 'Clientes con cobros vencidos', 'criterio': 'Al menos un cobro pendiente o vencido, de calendario activo, con fecha anterior a hoy. Cada cliente cuenta una vez aunque deba varias cuotas.'},
        'vencen_pronto': {'titulo': 'Clientes con cobro próximo', 'criterio': 'Al menos un cobro pendiente de calendario activo que vence entre hoy y los próximos 3 días. Cada cliente cuenta una vez.'},
        'sin_asistencia': {'titulo': 'Sin asistencia en 30 días', 'criterio': 'Clientes operativos sin entrada desde hace 30 días, incluidos quienes nunca han asistido.'},
        'sin_plan': {'titulo': 'Sin rutina activa', 'criterio': 'Clientes operativos sin plan activo. Abre la prescripción para asignarlo.'},
        'prescripcion_incompleta': {'titulo': 'Prescripciones incompletas', 'criterio': 'Plan activo que aún no reúne los requisitos para mostrarse al cliente. Completa su prescripción.'},
        'sin_progreso': {'titulo': 'Sin mediciones recientes', 'criterio': 'Última medición hace 21 días o más, o sin ninguna medición. Abre la ficha para registrar una.'},
    }
    for indicador in indicadores.values():
        indicador['casos'] = []

    def agregar_caso(codigo, cliente, detalle, destino=None):
        if not incluir_indicadores:
            return
        indicadores[codigo]['casos'].append({
            'cliente_id': cliente.id,
            'nombre': cliente.user.get_full_name() or cliente.user.email,
            'detalle': detalle,
            'url': destino or f'/members/{cliente.id}',
        })

    for member in miembros:
        risk = get_member_risk_snapshot(member)
        prescription_status = get_member_prescription_status(member)
        if member.id not in active_ids:
            dias = risk['days_since_last_checkin']
            agregar_caso('sin_asistencia', member, f'{dias} días sin entrada' if dias is not None else 'Sin entradas registradas')
        if risk['days_since_last_progress'] is None or risk['days_since_last_progress'] >= 21:
            members_without_progress_recently += 1
            dias = risk['days_since_last_progress']
            agregar_caso('sin_progreso', member, f'{dias} días desde la última medición' if dias is not None else 'Sin mediciones registradas')
        if risk['payment_status'] == 'late':
            payments_overdue += 1
        elif risk['payment_status'] == 'pending' and risk['days_until_due'] is not None and risk['days_until_due'] <= 3:
            payments_due_soon += 1
        if not prescription_status['tiene_plan_activo']:
            members_without_active_plan += 1
            agregar_caso('sin_plan', member, 'Sin plan activo asignado', f'/routines/assign?member={member.id}')
            members_missing_plan_items.append({
                'id': member.id,
                'full_name': member.user.get_full_name() or member.user.email,
                'riesgo_adherencia': risk['riesgo_adherencia'],
                'nivel_riesgo': risk['nivel_riesgo'],
                'motivos_riesgo': risk['motivos_riesgo'],
                'next_action': 'Asigna un plan activo para iniciar su prescripción.',
                'estado_prescripcion': prescription_status['estado'],
            })
        elif not prescription_status['esta_lista_para_member']:
            incomplete_prescriptions += 1
            agregar_caso('prescripcion_incompleta', member, 'Prescripción pendiente de completar', f'/plans/{member.active_plan_id_cached}')
            members_incomplete_prescription_items.append({
                'id': member.id,
                'full_name': member.user.get_full_name() or member.user.email,
                'riesgo_adherencia': risk['riesgo_adherencia'],
                'nivel_riesgo': risk['nivel_riesgo'],
                'motivos_riesgo': risk['motivos_riesgo'],
                'next_action': 'Completa los días y ejercicios para publicar el entrenamiento.',
                'estado_prescripcion': prescription_status['estado'],
            })

        if risk['riesgo_adherencia'] >= 35:
            members_at_risk.append({
                'id': member.id,
                'full_name': member.user.get_full_name() or member.user.email,
                'payment_status': risk['payment_status'],
                'riesgo_adherencia': risk['riesgo_adherencia'],
                'nivel_riesgo': risk['nivel_riesgo'],
                'motivos_riesgo': risk['motivos_riesgo'],
                'days_since_last_checkin': risk['days_since_last_checkin'],
                'next_action': risk['next_action'],
                'estado_prescripcion': prescription_status['estado'],
            })

    members_at_risk.sort(key=lambda member: member['riesgo_adherencia'], reverse=True)
    members_missing_plan_items.sort(key=lambda member: member['riesgo_adherencia'], reverse=True)
    members_incomplete_prescription_items.sort(key=lambda member: member['riesgo_adherencia'], reverse=True)
    late_rate = round((payments_overdue / active_subscriptions_count) * 100, 1) if active_subscriptions_count else 0

    payload = {
        'total_active_members': total_active,
        'active_subscriptions_count': active_subscriptions_count,
        'checked_in_today': checked_in_today,
        'members_in_mora': members_in_mora,
        'members_inactive_30d': members_inactive_30d,
        'pending_alerts': pending_alerts,
        'revenue_this_month': revenue_this_month,
        'estimated_mrr': estimated_mrr,
        'expected_revenue_this_month': expected_revenue_this_month,
        'late_rate_pct': late_rate,
        'new_members_this_month': new_members_this_month,
        'sessions_completed_this_week': sessions_this_week,
        'payments_due_soon': payments_due_soon,
        'payments_overdue': payments_overdue,
        'members_without_progress_recently': members_without_progress_recently,
        'members_without_active_plan': members_without_active_plan,
        'incomplete_prescriptions': incomplete_prescriptions,
        'miembros_en_riesgo': members_at_risk[:5],
        'miembros_sin_plan_activo': members_missing_plan_items[:3],
        'miembros_con_prescripcion_incompleta': members_incomplete_prescription_items[:3],
    }
    if incluir_indicadores and user.is_staff:
        # Revisar todas las cuotas abiertas evita ocultar una deuda anterior
        # cuando ya existe una cuota futura programada.
        clientes_por_id = {cliente.id: cliente for cliente in miembros}
        cobros = PaymentRecord.objects.filter(
            schedule__member_id__in=member_ids,
            schedule__is_active=True,
        ).filter(
            Q(status__in=['pending', 'late'], schedule__due_date__lt=today)
            | Q(status='pending', schedule__due_date__range=(today, today + timedelta(days=3)))
        ).values('id', 'schedule__member_id', 'schedule__due_date', 'amount')
        agrupados = {}
        for cobro in cobros:
            codigo = 'cobros_vencidos' if cobro['schedule__due_date'] < today else 'vencen_pronto'
            agrupados.setdefault((codigo, cobro['schedule__member_id']), []).append(cobro)
        for (codigo, cliente_id), cuotas in sorted(agrupados.items()):
            primera_cuota = min(cuotas, key=lambda cuota: (cuota['schedule__due_date'], cuota['id']))
            fecha = primera_cuota['schedule__due_date']
            monto = f"{sum(cuota['amount'] for cuota in cuotas):,.2f}".replace(',', ' ').replace('.', ',')
            agregar_caso(codigo, clientes_por_id[cliente_id],
                         f"{len(cuotas)} cobro(s) · ₡{monto} · primer vencimiento {fecha:%d/%m/%Y}",
                         f"/billing?member={cliente_id}&payment={primera_cuota['id']}")
        payload['payments_overdue'] = len(indicadores['cobros_vencidos']['casos'])
        payload['payments_due_soon'] = len(indicadores['vencen_pronto']['casos'])
        payload['importe_cobros_vencidos'] = float(sum(
            cobro['amount'] for cobro in cobros if cobro['schedule__due_date'] < today
        ))
        payload['late_rate_pct'] = round(payload['payments_overdue'] / total_active * 100, 1) if total_active else 0
        payload['indicadores_operativos'] = [
            dict(id=clave, valor=len(valor['casos']), **valor)
            for clave, valor in indicadores.items()
        ]
    if not user.is_staff:
        for item in payload['miembros_en_riesgo']:
            item.pop('payment_status', None)
            item['motivos_riesgo'] = [
                reason for reason in item.get('motivos_riesgo', [])
                if 'pago' not in reason.lower()
            ]
        for field in (
            'active_subscriptions_count', 'members_in_mora',
            'revenue_this_month', 'estimated_mrr',
            'expected_revenue_this_month', 'late_rate_pct',
            'payments_due_soon', 'payments_overdue',
        ):
            payload.pop(field, None)
    return payload
