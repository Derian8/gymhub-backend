import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class CorreoPendiente(models.Model):
    """Aceptado significa recibido por Resend, no entregado al destinatario."""
    clave = models.CharField(max_length=120, unique=True)
    identificador = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    contenido = models.JSONField()
    estado = models.CharField(max_length=20, default='pendiente', choices=[
        ('pendiente', 'Pendiente'), ('aceptado', 'Aceptado por Resend'),
        ('fallido', 'Fallido'), ('revisar', 'Revisión manual'),
    ])
    intentos = models.PositiveIntegerField(default=0)
    primer_intento = models.DateTimeField(null=True, blank=True)
    proximo_intento = models.DateTimeField(null=True, blank=True)
    identificador_proveedor = models.CharField(max_length=120, blank=True)
    ultimo_error = models.CharField(max_length=120, blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_aceptacion = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'correos_pendientes'
        ordering = ['fecha_creacion']
        indexes = [models.Index(
            fields=['estado', 'proximo_intento'],
            name='correo_estado_intento_idx',
        )]

PAYMENT_STATUS_CHOICES = [
    ('paid', 'Paid'),
    ('pending', 'Pending'),
    ('late', 'Late'),
    ('void', 'Void'),
]

SUBSCRIPTION_STATUS_CHOICES = [
    ('pending', 'Pending'),
    ('active', 'Active'),
    ('expiring', 'Expiring'),
    ('expired', 'Expired'),
    ('suspended', 'Suspended'),
    ('cancelled', 'Cancelled'),
]

PAYMENT_METHOD_TYPE_CHOICES = [
    ('cash', 'Cash'),
    ('sinpe', 'SINPE Móvil'),
    ('transfer', 'Transfer'),
    ('card', 'Card'),
    ('other', 'Other'),
]

RECURRENCE_TYPE_CHOICES = [
    ('daily', 'Daily'),
    ('weekly', 'Weekly'),
    ('biweekly', 'Biweekly'),
    ('monthly', 'Monthly'),
    ('quarterly', 'Quarterly'),
    ('annual', 'Annual'),
]


class MembershipPlan(models.Model):
    trainer = models.ForeignKey(
        'users.User',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='membership_plans'
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    recurrence_type = models.CharField(
        max_length=20,
        choices=RECURRENCE_TYPE_CHOICES,
        default='monthly',
    )
    grace_period_days = models.PositiveIntegerField(default=7)
    features = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name', 'id']
        indexes = [
            models.Index(fields=['trainer', 'is_active']),
        ]

    def __str__(self):
        return f"{self.name} ({self.price} / {self.get_recurrence_type_display()})"


class MemberSubscription(models.Model):
    member = models.ForeignKey(
        'users.MemberProfile',
        on_delete=models.CASCADE,
        related_name='subscriptions'
    )
    plan = models.ForeignKey(
        MembershipPlan,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='subscriptions'
    )
    membership_name = models.CharField(max_length=200, default='Membresía')
    description = models.TextField(blank=True)
    trainer = models.ForeignKey(
        'users.User',
        on_delete=models.CASCADE,
        related_name='member_subscriptions'
    )
    agreed_price = models.DecimalField(max_digits=10, decimal_places=2)
    start_date = models.DateField()
    next_billing_date = models.DateField()
    recurrence_type = models.CharField(
        max_length=20,
        choices=RECURRENCE_TYPE_CHOICES,
        default='monthly'
    )
    cobro_mensual_dia_10 = models.BooleanField(default=False)
    grace_period_days = models.PositiveIntegerField(default=7)
    auto_generate_next = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20,
        choices=SUBSCRIPTION_STATUS_CHOICES,
        default='pending',
    )
    renewal_date = models.DateField(null=True, blank=True)
    current_period_start = models.DateField(null=True, blank=True)
    current_period_end = models.DateField(null=True, blank=True)
    cancellation_date = models.DateField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True)
    commercial_notes = models.TextField(blank=True)
    motivo_ajuste_precio = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_active', '-start_date', '-id']
        constraints = [
            models.CheckConstraint(
                condition=Q(cobro_mensual_dia_10=False) | Q(recurrence_type='monthly'),
                name='cobro_dia_10_requiere_mensual',
            ),
            models.UniqueConstraint(
                fields=['member'],
                condition=Q(is_active=True) & Q(status__in=['pending', 'active', 'expiring', 'suspended']),
                name='billing_unique_operational_member_membership',
            ),
        ]
        indexes = [
            models.Index(fields=['member', 'is_active']),
            models.Index(fields=['trainer', 'is_active']),
            models.Index(fields=['plan', 'is_active']),
            models.Index(fields=['status', 'is_active']),
        ]

    def clean(self):
        super().clean()
        if not self.is_active or self.status not in {'pending', 'active', 'expiring', 'suspended'}:
            return
        qs = MemberSubscription.objects.filter(
            member=self.member,
            is_active=True,
            status__in=['pending', 'active', 'expiring', 'suspended'],
        )
        if self.pk:
            qs = qs.exclude(pk=self.pk)
        if qs.exists():
            raise ValidationError({'member': 'El miembro ya tiene una membresía operativa.'})

    @property
    def end_date(self):
        return self.current_period_end

    @property
    def days_remaining(self):
        if not self.current_period_end:
            return None
        from django.utils import timezone
        return (self.current_period_end - timezone.localdate()).days

    def __str__(self):
        return f"{self.member} — {self.membership_name} (${self.agreed_price})"


class PaymentMethod(models.Model):
    member = models.ForeignKey(
        'users.MemberProfile',
        on_delete=models.CASCADE,
        related_name='payment_methods'
    )
    type = models.CharField(max_length=20, choices=PAYMENT_METHOD_TYPE_CHOICES)
    details = models.CharField(max_length=500, blank=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.member} — {self.type}"


class PaymentSchedule(models.Model):
    member = models.ForeignKey(
        'users.MemberProfile',
        on_delete=models.CASCADE,
        related_name='payment_schedules'
    )
    subscription = models.ForeignKey(
        MemberSubscription,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='payment_schedules'
    )
    plan = models.ForeignKey(
        MembershipPlan,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='schedules'
    )
    due_date = models.DateField()
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    recurrence_type = models.CharField(
        max_length=20,
        choices=RECURRENCE_TYPE_CHOICES,
        default='monthly'
    )
    grace_period_days = models.PositiveIntegerField(default=7)
    auto_generate_next = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-due_date']
        constraints = [
            models.UniqueConstraint(
                fields=['subscription', 'period_start'],
                name='billing_unique_subscription_period',
            ),
        ]
        indexes = [
            models.Index(fields=['member', 'is_active', 'due_date']),
            models.Index(fields=['plan', 'is_active']),
        ]

    def __str__(self):
        return f"{self.member} — {self.resolved_plan} due {self.due_date}"

    @property
    def resolved_plan(self):
        if self.subscription_id:
            return self.subscription.plan
        return self.plan

    @property
    def resolved_membership_name(self):
        if self.subscription_id:
            return self.subscription.membership_name
        if self.plan_id:
            return self.plan.name
        return None


class PaymentRecord(models.Model):
    schedule = models.ForeignKey(
        PaymentSchedule,
        on_delete=models.CASCADE,
        related_name='records'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='pending'
    )
    method_used = models.ForeignKey(
        PaymentMethod,
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='payment_records'
    )
    payment_reference = models.CharField(max_length=120, blank=True)
    receipt_issued_at = models.DateTimeField(null=True, blank=True)
    metodo_registrado = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_TYPE_CHOICES,
        blank=True,
    )
    registrado_por = models.ForeignKey(
        'users.User',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='pagos_registrados',
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-schedule__due_date']
        indexes = [
            models.Index(fields=['status', 'paid_at']),
            models.Index(fields=['schedule', 'status']),
        ]

    def __str__(self):
        return f"{self.schedule.member} — {self.status} ${self.amount}"


class SolicitudAnulacionCobro(models.Model):
    cobro = models.ForeignKey(PaymentRecord, on_delete=models.PROTECT, related_name='solicitudes_anulacion')
    solicitante = models.ForeignKey('users.User', on_delete=models.PROTECT, related_name='solicitudes_anulacion')
    motivo = models.CharField(max_length=500)
    estado = models.CharField(max_length=16, choices=[('pendiente', 'Pendiente'), ('aprobada', 'Aprobada'), ('rechazada', 'Rechazada')], default='pendiente')
    creado_en = models.DateTimeField(auto_now_add=True)
    resuelto_en = models.DateTimeField(null=True, blank=True)
    resuelto_por = models.ForeignKey('users.User', on_delete=models.PROTECT, null=True, blank=True, related_name='solicitudes_anulacion_resueltas')
    motivo_resolucion = models.CharField(max_length=500, blank=True)

    class Meta:
        db_table = 'solicitudes_anulacion_cobro'
        constraints = [models.UniqueConstraint(fields=['cobro'], condition=Q(estado='pendiente'), name='solicitud_anulacion_pendiente_unica')]


class PaymentInstruction(models.Model):
    plan = models.ForeignKey(
        MembershipPlan,
        on_delete=models.CASCADE,
        related_name='instructions'
    )
    title = models.CharField(max_length=200)
    steps_text = models.TextField()
    bank_info = models.TextField(blank=True)
    qr_image = models.ImageField(upload_to='payment_qr/', null=True, blank=True)

    def __str__(self):
        return f"Instrucción: {self.title}"


class SeguimientoCobro(models.Model):
    ESTADOS = [
        ('nuevo', 'Nuevo'),
        ('en_seguimiento', 'En seguimiento'),
        ('resuelto', 'Resuelto'),
        ('baja', 'Baja'),
    ]
    MEDIOS = [
        ('whatsapp', 'WhatsApp'),
        ('llamada', 'Llamada'),
        ('correo', 'Correo'),
        ('presencial', 'Presencial'),
    ]

    cliente = models.ForeignKey(
        'users.MemberProfile',
        on_delete=models.CASCADE,
        related_name='seguimientos_cobro',
    )
    administrador = models.ForeignKey(
        'users.User',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='seguimientos_cobro',
    )
    estado = models.CharField(max_length=20, choices=ESTADOS, default='nuevo')
    medio_contacto = models.CharField(max_length=20, choices=MEDIOS, blank=True)
    nota = models.TextField(blank=True)
    proxima_fecha = models.DateField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'seguimientos_cobro'
        ordering = ['-actualizado_en', '-id']
        indexes = [
            models.Index(fields=['estado', 'proxima_fecha'], name='seguimiento_estado_fecha_idx'),
            models.Index(fields=['cliente', 'estado'], name='seguimiento_cliente_estado_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['cliente'],
                condition=Q(estado__in=['nuevo', 'en_seguimiento']),
                name='seguimiento_cobro_abierto_unico',
            ),
        ]

    def __str__(self):
        return f'{self.cliente} — {self.estado}'
