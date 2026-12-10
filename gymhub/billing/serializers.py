from rest_framework import serializers
from users.validators import validate_image_upload
from .models import MembershipPlan, MemberSubscription, PaymentSchedule, PaymentRecord, PaymentMethod, PaymentInstruction, SeguimientoCobro
from .services import (
    calcular_vigencia_pago, default_grace_days, membership_access, membership_summary,
    refresh_membership_status, current_member_membership, obtener_estado_cliente,
)
from users.permissions import tiene_perfil_administrador


class MembershipPlanSerializer(serializers.ModelSerializer):
    trainer_nombre = serializers.SerializerMethodField()

    class Meta:
        model = MembershipPlan
        fields = (
            'id', 'trainer', 'trainer_nombre', 'name', 'description',
            'price', 'recurrence_type', 'grace_period_days',
            'features', 'is_active',
        )

    def validate(self, attrs):
        recurrence_type = attrs.get(
            'recurrence_type',
            getattr(self.instance, 'recurrence_type', 'monthly'),
        )
        if 'grace_period_days' not in attrs and self.instance is None:
            attrs['grace_period_days'] = default_grace_days(recurrence_type)
        return attrs

    def get_trainer_nombre(self, obj):
        if not obj.trainer_id:
            return None
        return obj.trainer.get_full_name() or obj.trainer.email


class EstadoClienteMixin(serializers.Serializer):
    estado_cliente = serializers.SerializerMethodField()

    def get_estado_cliente(self, obj):
        return obtener_estado_cliente(obj.member, current_member_membership(obj.member))


class MemberSubscriptionSerializer(EstadoClienteMixin, serializers.ModelSerializer):
    access_allowed = serializers.SerializerMethodField()
    days_overdue = serializers.SerializerMethodField()

    class Meta:
        model = MemberSubscription
        fields = (
            'id', 'member', 'plan', 'membership_name', 'description', 'trainer',
            'agreed_price', 'start_date', 'next_billing_date',
            'recurrence_type', 'grace_period_days',
            'auto_generate_next', 'is_active', 'status',
            'renewal_date', 'cancellation_date',
            'cancellation_reason', 'commercial_notes',
            'motivo_ajuste_precio',
            'current_period_start', 'current_period_end',
            'access_allowed', 'days_overdue', 'estado_cliente',
        )
        read_only_fields = (
            'trainer', 'next_billing_date', 'renewal_date',
            'current_period_start', 'current_period_end',
        )
        extra_kwargs = {
            'plan': {'required': False, 'allow_null': True},
            'membership_name': {'required': False, 'allow_blank': True},
        }

    def get_access_allowed(self, obj):
        return membership_access(obj.member)['allowed']

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if self.instance and self.instance.cobro_mensual_dia_10 and any(
            campo in attrs and attrs[campo] != getattr(self.instance, campo)
            for campo in ('start_date', 'recurrence_type')
        ):
            raise serializers.ValidationError('Para cambiar el ciclo, crea otra membresía.')
        return attrs

    def get_days_overdue(self, obj):
        return membership_access(obj.member)['days_overdue']


class MemberMembershipSerializer(EstadoClienteMixin, serializers.ModelSerializer):
    membership_plan = serializers.PrimaryKeyRelatedField(
        source='plan',
        queryset=MembershipPlan.objects.all(),
        required=False,
        allow_null=True,
    )
    plan_name = serializers.CharField(source='membership_name', read_only=True)
    membership_name = serializers.CharField(required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    end_date = serializers.DateField(source='current_period_end', read_only=True)
    auto_renew = serializers.BooleanField(source='auto_generate_next', required=False)
    cancelled_at = serializers.DateField(source='cancellation_date', read_only=True)
    notes = serializers.CharField(source='commercial_notes', required=False, allow_blank=True)
    days_remaining = serializers.SerializerMethodField()
    can_check_in = serializers.SerializerMethodField()
    next_payment = serializers.SerializerMethodField()
    last_payment = serializers.SerializerMethodField()

    class Meta:
        model = MemberSubscription
        fields = (
            'id', 'member', 'membership_plan', 'plan_name', 'membership_name',
            'description', 'start_date', 'end_date', 'agreed_price', 'status',
            'auto_renew', 'created_at', 'updated_at', 'cancelled_at', 'notes',
            'motivo_ajuste_precio',
            'days_remaining', 'can_check_in', 'next_payment', 'last_payment',
            'estado_cliente',
            'recurrence_type', 'grace_period_days',
            'cobro_mensual_dia_10',
        )
        read_only_fields = (
            'id', 'end_date', 'created_at', 'updated_at', 'cancelled_at',
            'days_remaining', 'can_check_in', 'next_payment', 'last_payment',
        )
        extra_kwargs = {
            'agreed_price': {'required': False},
            'recurrence_type': {'required': False},
            'grace_period_days': {'required': False},
        }

    def validate(self, attrs):
        attrs = super().validate(attrs)
        member = attrs.get('member') or getattr(self.instance, 'member', None)
        plan = attrs.get('plan') or getattr(self.instance, 'plan', None)
        fijo = attrs.get('cobro_mensual_dia_10', getattr(self.instance, 'cobro_mensual_dia_10', False))
        recurrencia = attrs.get('recurrence_type', getattr(self.instance, 'recurrence_type', None) or (plan.recurrence_type if plan else 'monthly'))
        inicio = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        if self.instance and 'cobro_mensual_dia_10' in attrs and fijo != self.instance.cobro_mensual_dia_10:
            raise serializers.ValidationError({'cobro_mensual_dia_10': 'Para cambiar el ciclo, crea otra membresía.'})
        if fijo and (recurrencia != 'monthly' or not inicio or inicio.day != 10):
            raise serializers.ValidationError({'cobro_mensual_dia_10': 'El ciclo fijo requiere recurrencia mensual e inicio un día 10.'})
        if self.instance and self.instance.cobro_mensual_dia_10 and any(
            campo in attrs and attrs[campo] != getattr(self.instance, campo)
            for campo in ('start_date', 'recurrence_type')
        ):
            raise serializers.ValidationError('Para cambiar el ciclo, crea otra membresía.')
        if self.instance is None and not plan:
            if not attrs.get('membership_name', '').strip():
                raise serializers.ValidationError({'membership_name': 'Escribe el nombre de la membresía.'})
            if attrs.get('agreed_price') in (None, ''):
                raise serializers.ValidationError({'agreed_price': 'Escribe el precio acordado.'})
        agreed_price = attrs.get('agreed_price', getattr(self.instance, 'agreed_price', None))
        adjustment_reason = attrs.get(
            'motivo_ajuste_precio',
            getattr(self.instance, 'motivo_ajuste_precio', ''),
        ).strip()
        if plan and agreed_price is not None and agreed_price != plan.price and not adjustment_reason:
            raise serializers.ValidationError({
                'motivo_ajuste_precio': 'Explica por qué el precio difiere del catálogo.',
            })
        if self.instance is None and member:
            existing = MemberSubscription.objects.filter(
                member=member,
                is_active=True,
                status__in=['pending', 'active', 'expiring', 'suspended'],
            )
            if existing.exists():
                raise serializers.ValidationError({'member': 'El miembro ya tiene una membresía operativa.'})
        request = self.context.get('request')
        if request and tiene_perfil_administrador(request.user) and not request.user.is_staff:
            trainer = request.user
            if member and member.trainer_asignado_id != trainer.id:
                raise serializers.ValidationError({'member': 'Solo puedes administrar miembros asignados.'})
            if plan and plan.trainer_id and plan.trainer_id != trainer.id:
                raise serializers.ValidationError({'membership_plan': 'Solo puedes usar tus propios planes.'})
        return attrs

    def create(self, validated_data):
        plan = validated_data.get('plan')
        if plan:
            validated_data.setdefault('membership_name', plan.name)
            validated_data.setdefault('description', plan.description)
            validated_data.setdefault('agreed_price', plan.price)
            validated_data.setdefault('recurrence_type', plan.recurrence_type)
            validated_data.setdefault('grace_period_days', plan.grace_period_days)
        return super().create(validated_data)

    def get_days_remaining(self, obj):
        refresh_membership_status(obj)
        return obj.days_remaining

    def get_can_check_in(self, obj):
        return membership_access(obj.member)['allowed']

    def get_next_payment(self, obj):
        return membership_summary(obj.member)['next_payment']

    def get_last_payment(self, obj):
        return membership_summary(obj.member)['last_payment']


class PaymentMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMethod
        fields = ('id', 'member', 'type', 'details', 'is_default', 'is_active')
        extra_kwargs = {
            'member': {'required': False},
        }


class PaymentScheduleSerializer(serializers.ModelSerializer):
    subscription_detail = MemberSubscriptionSerializer(source='subscription', read_only=True)

    class Meta:
        model = PaymentSchedule
        fields = (
            'id', 'member', 'subscription', 'subscription_detail', 'plan', 'due_date',
            'period_start', 'period_end',
            'recurrence_type', 'grace_period_days',
            'auto_generate_next', 'is_active'
        )


class PaymentRecordSerializer(serializers.ModelSerializer):
    revision_sin_asistencias = serializers.SerializerMethodField()
    periodo_inicio = serializers.DateField(source='schedule.period_start', read_only=True)
    periodo_fin = serializers.DateField(source='schedule.period_end', read_only=True)
    vigencia_pago = serializers.SerializerMethodField()
    days_overdue = serializers.SerializerMethodField()
    due_date = serializers.DateField(source='schedule.due_date', read_only=True)
    subscription_id = serializers.IntegerField(source='schedule.subscription_id', read_only=True)
    member_id = serializers.IntegerField(source='schedule.member_id', read_only=True)
    member_name = serializers.SerializerMethodField()
    plan_name = serializers.SerializerMethodField()
    receipt_number = serializers.SerializerMethodField()

    class Meta:
        model = PaymentRecord
        fields = (
            'id', 'schedule', 'subscription_id', 'member_id', 'member_name',
            'due_date', 'amount', 'paid_at',
            'status', 'method_used', 'payment_reference',
            'metodo_registrado', 'registrado_por',
            'receipt_issued_at', 'receipt_number', 'notes',
            'days_overdue', 'plan_name', 'vigencia_pago', 'revision_sin_asistencias',
            'periodo_inicio', 'periodo_fin'
        )
        read_only_fields = (
            'paid_at', 'receipt_issued_at', 'metodo_registrado', 'registrado_por',
        )

    def get_revision_sin_asistencias(self, obj):
        from django.utils import timezone
        calendario = obj.schedule
        if (obj.status not in ('pending', 'late') or not calendario.is_active
                or not calendario.period_start or not calendario.period_end
                or calendario.period_end < calendario.period_start
                or calendario.period_end >= timezone.localdate()):
            return False
        if hasattr(obj, 'tiene_asistencias_periodo'):
            return not obj.tiene_asistencias_periodo
        from attendance.models import Attendance
        return not Attendance.objects.filter(
            member_id=calendario.member_id,
            attendance_date__range=(calendario.period_start, calendario.period_end),
        ).exists()

    def get_vigencia_pago(self, obj):
        if obj.status not in ('pending', 'late'):
            return None
        vigencia = calcular_vigencia_pago(obj)
        if not vigencia:
            return None
        return {
            **vigencia,
            'inicio': vigencia['inicio'].isoformat(),
            'fin': vigencia['fin'].isoformat(),
        }

    def get_days_overdue(self, obj):
        from django.utils import timezone
        today = timezone.localdate()
        if obj.status in ('pending', 'late') and obj.schedule.due_date < today:
            return (today - obj.schedule.due_date).days
        return 0

    def get_plan_name(self, obj):
        return obj.schedule.resolved_membership_name

    def get_member_name(self, obj):
        usuario = obj.schedule.member.user
        return usuario.get_full_name() or usuario.email

    def get_receipt_number(self, obj):
        if not obj.receipt_issued_at:
            return None
        return f"REC-{obj.receipt_issued_at:%Y%m%d}-{obj.id}"


class PaymentInstructionSerializer(serializers.ModelSerializer):
    qr_image = serializers.ImageField(
        required=False,
        allow_null=True,
        validators=[validate_image_upload],
    )

    class Meta:
        model = PaymentInstruction
        fields = ('id', 'plan', 'title', 'steps_text', 'bank_info', 'qr_image')


class SeguimientoCobroSerializer(serializers.ModelSerializer):
    cliente_nombre = serializers.SerializerMethodField()
    administrador_nombre = serializers.SerializerMethodField()

    class Meta:
        model = SeguimientoCobro
        fields = (
            'id', 'cliente', 'cliente_nombre', 'administrador',
            'administrador_nombre', 'estado', 'medio_contacto', 'nota',
            'proxima_fecha', 'creado_en', 'actualizado_en',
        )
        read_only_fields = (
            'id', 'administrador', 'administrador_nombre',
            'creado_en', 'actualizado_en',
        )

    def get_cliente_nombre(self, obj):
        return obj.cliente.user.get_full_name() or obj.cliente.user.email

    def get_administrador_nombre(self, obj):
        if not obj.administrador:
            return None
        return obj.administrador.get_full_name() or obj.administrador.email

    def validate(self, attrs):
        cliente = attrs.get('cliente') or getattr(self.instance, 'cliente', None)
        estado = attrs.get('estado', getattr(self.instance, 'estado', 'nuevo'))
        if cliente and estado in ('nuevo', 'en_seguimiento'):
            abiertos = SeguimientoCobro.objects.filter(
                cliente=cliente,
                estado__in=['nuevo', 'en_seguimiento'],
            )
            if self.instance:
                abiertos = abiertos.exclude(pk=self.instance.pk)
            if abiertos.exists():
                raise serializers.ValidationError({
                    'cliente': 'El cliente ya tiene un seguimiento de cobro abierto.',
                })
        return attrs
