from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.db import transaction
from django.db.models import Case, CharField, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import MemberSubscription, PaymentRecord, PaymentSchedule

VISIBLE_MEMBERSHIP_STATUSES = {'pending', 'active', 'expiring', 'expired', 'suspended'}
OPERATIVE_MEMBERSHIP_STATUSES = {'pending', 'active', 'expiring', 'suspended'}
BLOCKED_ACCESS_STATUSES = {'pending', 'expired', 'suspended', 'cancelled'}


DEFAULT_GRACE_DAYS = {
    'daily': 0,
    'weekly': 1,
    'biweekly': 2,
    'monthly': 7,
    'quarterly': 7,
    'annual': 7,
}


DIAS_ATRASO_CLIENTE_INACTIVO = 30


def obtener_estado_cliente(cliente, suscripcion, on_date=None):
    if not cliente.is_active:
        return 'cliente_inactivo'
    hoy = on_date or timezone.localdate()
    vencimiento = suscripcion.current_period_end if suscripcion else None
    if vencimiento and (hoy - vencimiento).days > DIAS_ATRASO_CLIENTE_INACTIVO:
        return 'cliente_inactivo'
    if (
        vencimiento and vencimiento >= hoy
        and suscripcion.is_active
        and suscripcion.status not in ('suspended', 'cancelled')
    ):
        return 'membresia_activa'
    return 'membresia_inactiva'


def anotar_estado_clientes(queryset):
    suscripcion = MemberSubscription.objects.filter(
        member_id=OuterRef('pk'), is_active=True,
    ).exclude(status='cancelled').order_by('-start_date', '-id')
    hoy = timezone.localdate()
    return queryset.annotate(
        vencimiento_membresia_cache=Subquery(
            suscripcion.values('current_period_end')[:1],
        ),
        estado_suscripcion_cache=Subquery(suscripcion.values('status')[:1]),
        inicio_membresia_cache=Subquery(
            suscripcion.annotate(inicio_pagado=Coalesce(
                'current_period_start', 'start_date',
            )).values('inicio_pagado')[:1],
        ),
    ).annotate(
        estado_cliente_cache=Case(
            When(is_active=False, then=Value('cliente_inactivo')),
            When(
                vencimiento_membresia_cache__lt=hoy - timedelta(days=DIAS_ATRASO_CLIENTE_INACTIVO),
                then=Value('cliente_inactivo'),
            ),
            When(
                Q(vencimiento_membresia_cache__gte=hoy)
                & ~Q(estado_suscripcion_cache__in=('suspended', 'cancelled')),
                then=Value('membresia_activa'),
            ),
            default=Value('membresia_inactiva'),
            output_field=CharField(),
        ),
    )


def default_grace_days(recurrence_type):
    return DEFAULT_GRACE_DAYS.get(recurrence_type, 7)


def next_period_start(period_start, recurrence_type):
    if recurrence_type == 'daily':
        return period_start + timedelta(days=1)
    if recurrence_type == 'weekly':
        return period_start + timedelta(days=7)
    if recurrence_type == 'biweekly':
        return period_start + timedelta(days=14)
    if recurrence_type == 'quarterly':
        return period_start + relativedelta(months=3)
    if recurrence_type == 'annual':
        return period_start + relativedelta(years=1)
    return period_start + relativedelta(months=1)


def period_end(period_start, recurrence_type):
    return next_period_start(period_start, recurrence_type) - timedelta(days=1)


def create_pending_charge(subscription, period_start_date):
    if subscription.cobro_mensual_dia_10 and period_start_date.day != 10:
        raise ValueError('Esta membresía solo admite períodos que comiencen el día 10.')
    period_end_date = period_end(period_start_date, subscription.recurrence_type)
    schedule, _ = PaymentSchedule.objects.get_or_create(
        subscription=subscription,
        period_start=period_start_date,
        defaults={
            'member': subscription.member,
            'plan': subscription.plan,
            'due_date': period_start_date,
            'period_end': period_end_date,
            'recurrence_type': subscription.recurrence_type,
            'grace_period_days': subscription.grace_period_days,
            'auto_generate_next': subscription.auto_generate_next,
            'is_active': True,
        },
    )
    if schedule.period_end is None:
        schedule.period_end = period_end_date
        schedule.save(update_fields=['period_end'])
    record = (
        PaymentRecord.objects
        .filter(schedule=schedule)
        .exclude(status='void')
        .first()
    )
    if record is None:
        record = PaymentRecord.objects.create(
            schedule=schedule,
            amount=subscription.agreed_price,
            status='pending',
        )
    return schedule, record


def void_non_collectable_charges(subscription, reason='Cobro anulado: la membresía ya no está cobrable.'):
    schedules = PaymentSchedule.objects.filter(subscription=subscription)
    schedules.update(is_active=False)
    return PaymentRecord.objects.filter(
        schedule__in=schedules,
        status__in=['pending', 'late'],
    ).update(status='void', notes=reason)


def initialize_subscription(subscription):
    subscription.current_period_start = None
    subscription.current_period_end = None
    subscription.next_billing_date = subscription.start_date
    subscription.renewal_date = None
    subscription.status = 'pending'
    subscription.save(update_fields=[
        'current_period_start', 'current_period_end', 'next_billing_date',
        'renewal_date', 'status',
    ])
    return create_pending_charge(subscription, subscription.start_date)


def current_member_membership(member):
    suscripciones = getattr(member, '_prefetched_objects_cache', {}).get('subscriptions')
    if suscripciones is not None:
        vigentes = (
            suscripcion for suscripcion in suscripciones
            if suscripcion.is_active and suscripcion.status in VISIBLE_MEMBERSHIP_STATUSES
        )
        return max(vigentes, key=lambda item: (item.start_date, item.id), default=None)
    return (
        member.subscriptions
        .filter(is_active=True, status__in=VISIBLE_MEMBERSHIP_STATUSES)
        .order_by('-start_date', '-id')
        .first()
    )


def refresh_membership_status(subscription, today=None, save=True):
    today = today or timezone.localdate()
    if not subscription.is_active or subscription.status in ('cancelled', 'suspended'):
        return subscription.status
    if not subscription.current_period_end:
        target = 'pending'
    elif subscription.current_period_end < today:
        target = 'expired'
    elif (subscription.current_period_end - today).days <= settings.MEMBERSHIP_EXPIRING_DAYS:
        target = 'expiring'
    else:
        target = 'active'
    if subscription.status != target:
        subscription.status = target
        if save:
            subscription.save(update_fields=['status'])
    return target


def _payment_summary(record):
    if not record:
        return None
    return {
        'id': record.id,
        'amount': str(record.amount),
        'status': record.status,
        'due_date': record.schedule.due_date.isoformat(),
        'paid_at': record.paid_at.isoformat() if record.paid_at else None,
        'receipt_number': f"REC-{record.receipt_issued_at:%Y%m%d}-{record.id}" if record.receipt_issued_at else None,
    }


def membership_summary(member):
    subscription = current_member_membership(member)
    if subscription:
        refresh_membership_status(subscription)
    last_record = (
        PaymentRecord.objects
        .filter(schedule__member=member, status='paid')
        .select_related('schedule')
        .order_by('-paid_at', '-id')
        .first()
    )
    next_record = (
        PaymentRecord.objects
        .filter(schedule__member=member, schedule__is_active=True, status__in=['pending', 'late'])
        .select_related('schedule')
        .order_by('schedule__due_date', 'id')
        .first()
    )
    access = membership_access(member)
    if not subscription:
        return {
            'estado_cliente': obtener_estado_cliente(member, subscription),
            'membership_id': None,
            'plan_name': None,
            'status': None,
            'start_date': None,
            'end_date': None,
            'days_remaining': None,
            'price': None,
            'next_payment': _payment_summary(next_record),
            'last_payment': _payment_summary(last_record),
            'can_check_in': False,
            'access_reason': access['reason'],
        }
    return {
        'estado_cliente': obtener_estado_cliente(member, subscription),
        'membership_id': subscription.id,
        'plan_name': subscription.membership_name,
        'status': subscription.status,
        'start_date': (
            subscription.current_period_start or subscription.start_date
        ).isoformat(),
        'end_date': subscription.current_period_end.isoformat() if subscription.current_period_end else None,
        'days_remaining': subscription.days_remaining,
        'price': str(subscription.agreed_price),
        'next_payment': _payment_summary(next_record),
        'last_payment': _payment_summary(last_record),
        'can_check_in': access['allowed'],
        'access_reason': access['reason'],
    }


def calcular_vigencia_pago(cobro, hoy=None):
    """Previsualiza el periodo que se confirma al cobrar una membresía."""
    hoy = hoy or timezone.localdate()
    calendario = cobro.schedule
    suscripcion = calendario.subscription
    if not suscripcion:
        return None
    inicio = calendario.period_start or calendario.due_date
    fin = calendario.period_end or period_end(inicio, suscripcion.recurrence_type)
    if suscripcion.cobro_mensual_dia_10:
        return {'inicio': inicio, 'fin': fin, 'reinicia': False}
    reinicia = fin < hoy or (hoy - inicio).days > suscripcion.grace_period_days
    if reinicia:
        inicio = hoy
        if suscripcion.current_period_end and suscripcion.current_period_end >= hoy:
            inicio = suscripcion.current_period_end + timedelta(days=1)
        fin = period_end(inicio, suscripcion.recurrence_type)
    elif inicio > hoy and not (
        suscripcion.current_period_end and suscripcion.current_period_end >= hoy
    ):
        inicio = hoy
        fin = period_end(inicio, suscripcion.recurrence_type)
    return {'inicio': inicio, 'fin': fin, 'reinicia': reinicia}


@transaction.atomic
def mark_payment_paid(record, reference='', notes='', method='cash', recorded_by=None,
                      aplicacion='activar', enviar_comprobante=True):
    record = PaymentRecord.objects.select_for_update().get(pk=record.pk)
    record = PaymentRecord.objects.select_related(
        'schedule__subscription', 'schedule__member', 'schedule__plan'
    ).get(pk=record.pk)
    if record.status == 'paid':
        return record, None
    if record.status == 'void':
        raise ValueError('Este cobro fue anulado y no debe registrarse como pagado.')
    if not isinstance(aplicacion, str) or aplicacion not in {'activar', 'deuda'}:
        raise ValueError('Selecciona cómo aplicar el pago.')
    subscription = record.schedule.subscription
    if subscription:
        subscription = MemberSubscription.objects.select_for_update().get(pk=subscription.pk)
        record.schedule.subscription = subscription
        if subscription.status == 'cancelled':
            raise ValueError('No puedes registrar pagos en una suscripción cancelada.')
        if aplicacion == 'activar':
            if subscription.cobro_mensual_dia_10 and (record.schedule.period_end or period_end(record.schedule.due_date, 'monthly')) < timezone.localdate():
                raise ValueError('Este cobro corresponde a un período terminado. Revisa la deuda o crea el cobro del período actual antes de activar.')
            if not record.schedule.member.is_active:
                raise ValueError('Reactiva el perfil del cliente antes de cobrar y activar su membresía.')
            if MemberSubscription.objects.filter(
                member=record.schedule.member, is_active=True,
            ).filter(
                Q(start_date__gt=subscription.start_date)
                | Q(start_date=subscription.start_date, id__gt=subscription.pk),
            ).exclude(status='cancelled').exists():
                raise ValueError('Este cargo pertenece a una membresía anterior. Selecciona solo pagar deuda.')
    valid_methods = {'cash', 'sinpe', 'transfer', 'other'}
    if method not in valid_methods:
        raise ValueError('Selecciona un método de pago válido.')
    if method != 'cash' and not reference.strip():
        raise ValueError('La referencia es obligatoria para pagos que no sean en efectivo.')

    now = timezone.now()
    record.status = 'paid'
    record.paid_at = now
    record.payment_reference = reference
    record.metodo_registrado = method
    record.registrado_por = recorded_by
    record.receipt_issued_at = now
    if notes:
        record.notes = notes
    record.save()

    schedule = record.schedule
    schedule.is_active = False
    schedule.save(update_fields=['is_active'])
    next_schedule = None
    if subscription and aplicacion == 'activar':
        vigencia = calcular_vigencia_pago(record)
        start, end = vigencia['inicio'], vigencia['fin']
        schedule.period_start = start
        schedule.period_end = end
        schedule.save(update_fields=['period_start', 'period_end'])
        if subscription.current_period_end is None or end > subscription.current_period_end:
            subscription.current_period_start = start
            subscription.current_period_end = end
        subscription.status = 'active'
        subscription.is_active = True
        subscription.renewal_date = subscription.current_period_end
        next_start = subscription.current_period_end + timedelta(days=1)
        subscription.next_billing_date = next_start
        subscription.save(update_fields=[
            'current_period_start', 'current_period_end', 'status', 'is_active',
            'renewal_date', 'next_billing_date',
        ])
        if subscription.auto_generate_next:
            next_schedule, _ = create_pending_charge(subscription, next_start)

    from billing.models import SeguimientoCobro
    if aplicacion == 'activar':
        SeguimientoCobro.objects.filter(
            cliente=schedule.member,
            estado__in=['nuevo', 'en_seguimiento'],
        ).update(estado='resuelto', administrador=recorded_by)

    # Solo un escaneo presencial reciente puede convertirse en asistencia;
    # pagar por sí solo no implica que el cliente haya llegado al gimnasio.
    record.asistencia_automatica = None
    if (
        aplicacion == 'activar' and subscription and recorded_by
        and recorded_by.is_active and (recorded_by.is_staff or recorded_by.role == 'trainer')
        and membership_access(schedule.member)['allowed']
    ):
        from attendance.ingreso_pendiente import resolver_ingreso_pendiente
        record.asistencia_automatica = resolver_ingreso_pendiente(
            schedule.member, vigencia=timedelta(minutes=15), ahora=now,
        )
        if record.asistencia_automatica['estado'] == 'registrada':
            from users.audit import registrar_auditoria
            registrar_auditoria(
                recorded_by, 'asistencia_automatica_pago', 'Attendance',
                record.asistencia_automatica['asistencia_id'],
                details={'pago_id': record.pk, 'cliente_id': schedule.member_id},
            )

    from .correos import encolar_comprobante
    if enviar_comprobante:
        encolar_comprobante(record)
    return record, next_schedule


def membership_access(member, on_date=None):
    today = on_date or timezone.localdate()
    subscription = current_member_membership(member)
    estado = obtener_estado_cliente(member, subscription, on_date=today)
    vencimiento = subscription.current_period_end if subscription else None
    atraso = max(0, (today - vencimiento).days) if vencimiento else 0
    if estado == 'membresia_activa':
        return {'allowed': True, 'reason': None, 'days_overdue': 0}
    if not member.is_active or estado == 'cliente_inactivo':
        motivo = 'member_inactive'
    elif not subscription:
        motivo = 'no_membership'
    elif atraso:
        motivo = 'payment_overdue'
    else:
        motivo = 'payment_required'
    return {'allowed': False, 'reason': motivo, 'days_overdue': atraso}


@transaction.atomic
def renew_membership(subscription, start_date=None):
    subscription = MemberSubscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status == 'cancelled':
        raise ValueError('No puedes renovar una membresía cancelada.')
    start = start_date or subscription.next_billing_date or timezone.localdate()
    if subscription.current_period_end and start <= subscription.current_period_end:
        start = subscription.current_period_end + timedelta(days=1)
    if subscription.cobro_mensual_dia_10:
        hoy = timezone.localdate()
        inicio_actual = hoy.replace(day=10)
        if hoy.day < 10:
            inicio_actual -= relativedelta(months=1)
        if start.day != 10:
            raise ValueError('Selecciona un inicio de período que sea día 10.')
        if start < inicio_actual:
            if start_date:
                raise ValueError('Selecciona el período actual o uno posterior; revisa los cobros anteriores por separado.')
            start = inicio_actual
    schedule, record = create_pending_charge(subscription, start)
    while record.status == 'paid':
        start = (schedule.period_end or period_end(start, subscription.recurrence_type)) + timedelta(days=1)
        if not subscription.cobro_mensual_dia_10:
            start = max(start, timezone.localdate())
        schedule, record = create_pending_charge(subscription, start)
    subscription.is_active = True
    subscription.status = 'pending'
    subscription.next_billing_date = start
    subscription.save(update_fields=['is_active', 'status', 'next_billing_date'])
    return subscription, schedule, record


@transaction.atomic
def suspend_membership(subscription, reason=''):
    subscription = MemberSubscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status != 'cancelled':
        subscription.status = 'suspended'
        subscription.is_active = True
        if reason:
            subscription.cancellation_reason = reason
        subscription.save(update_fields=['status', 'is_active', 'cancellation_reason'])
    return subscription


@transaction.atomic
def resume_membership(subscription):
    subscription = MemberSubscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status != 'suspended':
        raise ValueError('Solo puedes reanudar una membresía suspendida.')
    subscription.is_active = True
    subscription.cancellation_reason = ''
    today = timezone.localdate()
    if not subscription.current_period_end:
        subscription.status = 'pending'
    elif subscription.current_period_end < today:
        subscription.status = 'expired'
    elif (subscription.current_period_end - today).days <= settings.MEMBERSHIP_EXPIRING_DAYS:
        subscription.status = 'expiring'
    else:
        subscription.status = 'active'
    subscription.save(update_fields=['is_active', 'status', 'cancellation_reason'])
    if not PaymentRecord.objects.filter(
        schedule__subscription=subscription,
        status__in=['pending', 'late'],
    ).exists() and subscription.status in {'pending', 'expired'}:
        subscription.status = 'pending'
        subscription.save(update_fields=['status'])
        create_pending_charge(subscription, subscription.next_billing_date or timezone.localdate())
    return subscription


@transaction.atomic
def cancel_membership(subscription, reason=''):
    subscription = MemberSubscription.objects.select_for_update().get(pk=subscription.pk)
    subscription.status = 'cancelled'
    subscription.is_active = False
    subscription.cancellation_date = timezone.localdate()
    if reason:
        subscription.cancellation_reason = reason
    subscription.save(update_fields=['status', 'is_active', 'cancellation_date', 'cancellation_reason'])
    void_non_collectable_charges(subscription)
    return subscription


def run_daily_billing_maintenance(today=None):
    today = today or timezone.localdate()
    subscriptions_updated = 0
    for subscription in MemberSubscription.objects.filter(
        is_active=True,
    ).exclude(status__in=('suspended', 'cancelled')).iterator():
        previous = subscription.status
        refresh_membership_status(subscription, today=today)
        if subscription.status != previous:
            subscriptions_updated += 1
    return {
        'subscriptions_updated': subscriptions_updated,
        'records_updated': 0,
    }
