from rest_framework import serializers
from math import isfinite
from .models import ProgressLog, WorkoutSession, ExerciseLog, RegistroTecnicoEjercicio


class RegistroTecnicoEjercicioSerializer(serializers.ModelSerializer):
    entrenador_nombre = serializers.SerializerMethodField()

    class Meta:
        model = RegistroTecnicoEjercicio
        fields = ('id', 'fecha_registro', 'entrenador_nombre', 'series', 'repeticiones', 'carga', 'unidad_carga', 'esfuerzo', 'notas')
        read_only_fields = ('id', 'fecha_registro', 'entrenador_nombre')

    def get_entrenador_nombre(self, obj):
        return obj.entrenador.get_full_name() or obj.entrenador.email

    def validate(self, attrs):
        if attrs.get('carga') is not None and not isfinite(attrs['carga']):
            raise serializers.ValidationError({'carga': 'Indica un número válido.'})
        if not any(attrs.get(campo) is not None for campo in ('series', 'repeticiones', 'carga', 'esfuerzo')) and not attrs.get('notas', '').strip():
            raise serializers.ValidationError('Indica al menos un dato o una observación.')
        if attrs.get('carga') is not None and not attrs.get('unidad_carga'):
            raise serializers.ValidationError({'unidad_carga': 'Indica la unidad de la carga.'})
        if attrs.get('carga') is None and attrs.get('unidad_carga'):
            raise serializers.ValidationError({'unidad_carga': 'La unidad requiere una carga.'})
        return attrs


class ProgressLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgressLog
        fields = (
            'id', 'member', 'recorded_at', 'weight_kg', 'height_cm',
            'body_fat_pct', 'muscle_mass_kg', 'waist_cm',
            'notes', 'source'
        )
        read_only_fields = ('id',)


class ExerciseLogSerializer(serializers.ModelSerializer):
    exercise_name = serializers.SerializerMethodField()

    def get_exercise_name(self, obj):
        ejercicios = obj.session.detalle_iniciado.get('ejercicios', [])
        return next(
            (item['nombre'] for item in ejercicios if item['id'] == obj.exercise_id),
            obj.exercise.name,
        )
    class Meta:
        model = ExerciseLog
        fields = (
            'id', 'session', 'exercise', 'exercise_name', 'sets_completed',
            'reps_completed', 'minutes_completed', 'weight_used_kg', 'rpe', 'notes', 'estado'
        )
        read_only_fields = ('id',)


class ExerciseLogInputSerializer(serializers.Serializer):
    exercise_id = serializers.IntegerField()
    sets_completed = serializers.IntegerField(min_value=0, required=False)
    reps_completed = serializers.IntegerField(min_value=0, required=False)
    minutes_completed = serializers.IntegerField(min_value=0, required=False)
    weight_used_kg = serializers.FloatField(required=False, allow_null=True)
    rpe = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=10)
    notes = serializers.CharField(required=False, allow_blank=True)


class BulkExerciseLogSerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    logs = ExerciseLogInputSerializer(many=True)


class WorkoutSessionSerializer(serializers.ModelSerializer):
    exercise_logs = ExerciseLogSerializer(many=True, read_only=True)
    workout_day_name = serializers.SerializerMethodField()
    plan_name = serializers.SerializerMethodField()

    def get_workout_day_name(self, obj):
        return obj.detalle_iniciado.get('dia_nombre') or (obj.workout_day.name if obj.workout_day_id else 'Rutina libre')

    def get_plan_name(self, obj):
        return obj.detalle_iniciado.get('plan_nombre') or (obj.workout_day.plan.name if obj.workout_day_id else 'Rutina libre')

    class Meta:
        model = WorkoutSession
        fields = (
            'id', 'member', 'workout_day', 'attendance',
            'started_at', 'completed_at', 'overall_feeling',
            'is_completed', 'motivo_cierre', 'trainer_notes', 'exercise_logs',
            'workout_day_name', 'plan_name', 'detalle_iniciado', 'origen', 'progreso_guiado',
        )
        read_only_fields = (
            'id', 'started_at', 'completed_at', 'is_completed',
            'motivo_cierre', 'detalle_iniciado',
            'origen', 'progreso_guiado',
        )


class CreateWorkoutSessionSerializer(serializers.Serializer):
    workout_day_id = serializers.IntegerField()
    attendance_id = serializers.IntegerField(required=False, allow_null=True)


class CompleteWorkoutSessionSerializer(serializers.Serializer):
    overall_feeling = serializers.IntegerField(required=False, min_value=1, max_value=5)
    trainer_notes = serializers.CharField(required=False, allow_blank=True)
    body_weight_kg = serializers.FloatField(required=False, allow_null=True, min_value=0)
    waist_cm = serializers.FloatField(required=False, allow_null=True, min_value=0)
    body_fat_pct = serializers.FloatField(required=False, allow_null=True, min_value=0, max_value=100)
    muscle_mass_kg = serializers.FloatField(required=False, allow_null=True, min_value=0)
    omitir_pendientes = serializers.BooleanField(required=False, default=False)


class RegistrarProgresoEjercicioSerializer(serializers.Serializer):
    exercise_id = serializers.IntegerField()
    estado = serializers.ChoiceField(choices=('realizado', 'omitido'))
