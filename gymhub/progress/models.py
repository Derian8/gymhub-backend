from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone

SOURCE_CHOICES = [
    ('manual', 'Manual'),
    ('fitbit_export', 'Fitbit Export'),
    ('garmin_export', 'Garmin Export'),
]

FEELING_CHOICES = [(i, str(i)) for i in range(1, 6)]
ESTADO_EJERCICIO_CHOICES = [
    ('realizado', 'Realizado'),
    ('omitido', 'Omitido'),
]


class ProgressLog(models.Model):
    member = models.ForeignKey(
        'users.MemberProfile',
        on_delete=models.CASCADE,
        related_name='progress_logs'
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    weight_kg = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0)])
    height_cm = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0)])
    body_fat_pct = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])
    muscle_mass_kg = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0)])
    waist_cm = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0)])
    notes = models.TextField(blank=True)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='manual')

    class Meta:
        ordering = ['-recorded_at']
        indexes = [
            models.Index(fields=['member', 'recorded_at']),
        ]

    def __str__(self):
        return f"{self.member} — {self.recorded_at.date()}"


class WorkoutSession(models.Model):
    member = models.ForeignKey(
        'users.MemberProfile',
        on_delete=models.CASCADE,
        related_name='workout_sessions'
    )
    workout_day = models.ForeignKey(
        'plans.WorkoutDay',
        null=True, blank=True,
        on_delete=models.PROTECT,
        related_name='sessions'
    )
    attendance = models.ForeignKey(
        'attendance.Attendance',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='sessions'
    )
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    overall_feeling = models.PositiveSmallIntegerField(
        null=True, blank=True,
        choices=FEELING_CHOICES,
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    is_completed = models.BooleanField(default=False)
    motivo_cierre = models.CharField(
        max_length=12, blank=True,
        choices=[
            ('automatica', 'Automática'),
            ('anticipada', 'Anticipada'),
            ('manual', 'Manual'),
        ],
    )
    detalle_iniciado = models.JSONField(default=dict, blank=True)
    origen = models.CharField(max_length=10, default='plan', choices=[('plan', 'Plan'), ('libre', 'Libre')])
    progreso_guiado = models.JSONField(default=dict, blank=True)
    trainer_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['member', 'is_completed', 'started_at']),
            models.Index(fields=['workout_day', 'started_at']),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding and self.workout_day_id and not self.detalle_iniciado:
            dia = self.workout_day
            self.detalle_iniciado = {
                'plan_nombre': dia.plan.name,
                'dia_nombre': dia.name,
                'ejercicios': [
                    {
                        'id': ejercicio.id,
                        'nombre': ejercicio.name,
                        'tipo': ejercicio.exercise_type,
                        'series': ejercicio.sets,
                        'repeticiones': ejercicio.reps_range,
                        'minutos': ejercicio.target_minutes,
                        'duracion_trabajo_segundos': ejercicio.duracion_trabajo_segundos,
                        'descanso_segundos': ejercicio.rest_seconds,
                        'peso_sugerido_kg': ejercicio.weight_suggestion_kg,
                        'notas_tecnicas': ejercicio.technique_notes,
                        'catalogo': ejercicio.detalle_catalogo_asignado,
                    }
                    for ejercicio in dia.exercises.order_by('order', 'id')
                ],
            }
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.member} — {self.workout_day} @ {self.started_at.date()}"


class ExerciseLog(models.Model):
    session = models.ForeignKey(
        WorkoutSession,
        on_delete=models.CASCADE,
        related_name='exercise_logs'
    )
    exercise = models.ForeignKey(
        'plans.Exercise',
        on_delete=models.PROTECT,
        related_name='logs'
    )
    sets_completed = models.PositiveIntegerField(default=0)
    reps_completed = models.PositiveIntegerField(default=0)
    minutes_completed = models.PositiveIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(0)]
    )
    weight_used_kg = models.FloatField(
        null=True, blank=True,
        validators=[MinValueValidator(0)]
    )
    rpe = models.PositiveSmallIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    notes = models.TextField(blank=True)
    estado = models.CharField(
        max_length=12,
        choices=ESTADO_EJERCICIO_CHOICES,
        default='realizado',
    )

    def __str__(self):
        if self.minutes_completed is not None:
            return f"{self.exercise.name} — {self.minutes_completed} min"
        return f"{self.exercise.name} — {self.sets_completed}×{self.reps_completed} @ {self.weight_used_kg}kg"


class RegistroTecnicoEjercicio(models.Model):
    """Observación independiente que conserva intacto el resultado de la sesión."""

    registro_ejercicio = models.ForeignKey(
        ExerciseLog, on_delete=models.PROTECT, related_name='observaciones_tecnicas',
    )
    entrenador = models.ForeignKey(
        'users.User', on_delete=models.PROTECT, related_name='observaciones_tecnicas',
    )
    fecha_registro = models.DateTimeField(auto_now_add=True)
    series = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(100)])
    repeticiones = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(1000)])
    carga = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0)])
    unidad_carga = models.CharField(max_length=2, choices=[('kg', 'kg'), ('lb', 'lb')], blank=True)
    esfuerzo = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(10)])
    notas = models.TextField(blank=True, max_length=2000)

    class Meta:
        db_table = 'registros_tecnicos_ejercicio'
        ordering = ['-fecha_registro', '-id']
