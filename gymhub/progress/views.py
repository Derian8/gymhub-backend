from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.utils import timezone
from datetime import datetime
from rest_framework.exceptions import MethodNotAllowed, PermissionDenied, ValidationError
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import get_object_or_404
from users.permissions import usa_contexto_cliente

from .models import ProgressLog, WorkoutSession, ExerciseLog
from .services import build_member_physical_summary, user_can_manage_member_progress
from .serializers import (
    ProgressLogSerializer, WorkoutSessionSerializer,
    CreateWorkoutSessionSerializer, CompleteWorkoutSessionSerializer,
    BulkExerciseLogSerializer, ExerciseLogSerializer, RegistrarProgresoEjercicioSerializer,
    RegistroTecnicoEjercicioSerializer,
)


class RegistroTecnicoEjercicioView(APIView):
    """Observaciones aditivas del personal; no modifica la sesión original."""

    permission_classes = [IsAuthenticated]

    def _ejercicio_autorizado(self, request, pk, bloquear=False):
        from users.models import MemberProfile

        if not (request.user.is_staff or request.user.role == 'trainer'):
            raise PermissionDenied('Solo el personal autorizado puede consultar este registro.')
        ejercicio = get_object_or_404(ExerciseLog.objects.select_related('session'), pk=pk)
        consulta = MemberProfile.objects
        if bloquear:
            consulta = consulta.select_for_update()
        miembro = consulta.get(pk=ejercicio.session.member_id)
        if not user_can_manage_member_progress(request.user, miembro):
            raise PermissionDenied('El cliente no está asignado a este entrenador.')
        return ejercicio

    def get(self, request, pk):
        ejercicio = self._ejercicio_autorizado(request, pk)
        registros = ejercicio.observaciones_tecnicas.select_related('entrenador').all()
        paginador = PageNumberPagination()
        paginador.page_size = 20
        pagina = paginador.paginate_queryset(registros, request, view=self)
        return paginador.get_paginated_response(RegistroTecnicoEjercicioSerializer(pagina, many=True).data)

    @transaction.atomic
    def post(self, request, pk):
        ejercicio = self._ejercicio_autorizado(request, pk, bloquear=True)
        if ejercicio.estado != 'realizado':
            raise ValidationError({'ejercicio': 'Solo se registran observaciones de ejercicios realizados.'})
        serializer = RegistroTecnicoEjercicioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(registro_ejercicio=ejercicio, entrenador=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


def assert_workout_access(member, attendance=None, exigir_registro_diario=False):
    from billing.services import membership_access

    access = membership_access(member)
    if access['allowed']:
        if exigir_registro_diario:
            from attendance.acceso_entrenamiento import exigir_acceso_entrenamiento
            exigir_acceso_entrenamiento(member)
        return
    raise PermissionDenied({
        'error': 'La ejecución del entrenamiento requiere una membresía al día.',
        'reason': access['reason'],
        'days_overdue': access['days_overdue'],
    })


def assert_client_current_workout_day(workout_day):
    """Impide que un cliente registre un bloque distinto al vigente."""
    from plans.views import get_today_workout_day

    current_workout_day = get_today_workout_day(workout_day.plan)
    if not current_workout_day or current_workout_day.id != workout_day.id:
        raise ValidationError({
            'workout_day_id': 'Solo puedes registrar el bloque actual de tu rutina.',
        })


def completar_sesion(session, datos=None):
    """Completa una sesión bloqueada y avanza la secuencia de bloques."""
    datos = datos or {}
    session.is_completed = True
    if not session.motivo_cierre:
        session.motivo_cierre = 'manual'
    session.completed_at = timezone.now()
    if datos.get('overall_feeling'):
        session.overall_feeling = datos['overall_feeling']
    if datos.get('trainer_notes'):
        session.trainer_notes = datos['trainer_notes']
    session.save()
    if not session.workout_day_id or session.origen == 'libre':
        return
    plan = session.workout_day.plan
    plan = type(plan).objects.select_for_update().get(pk=plan.pk)
    bloques = list(plan.workout_days.order_by('order', 'id').values_list('id', flat=True))
    if bloques:
        plan.indice_bloque_actual = (bloques.index(session.workout_day_id) + 1) % len(bloques)
        plan.save(update_fields=['indice_bloque_actual'])


class ProgressLogViewSet(viewsets.ModelViewSet):
    serializer_class = ProgressLogSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        if usa_contexto_cliente(self.request):
            return ProgressLog.objects.filter(member__user=user)
        queryset = ProgressLog.objects.select_related('member__user').order_by('-recorded_at', '-id')
        if user.is_staff:
            member_id = self.request.query_params.get('member_id')
            return queryset.filter(member_id=member_id) if member_id else queryset

        try:
            trainer_profile = user
        except ObjectDoesNotExist:
            return ProgressLog.objects.none()
        queryset = queryset.filter(member__trainer_asignado=trainer_profile)
        member_id = self.request.query_params.get('member_id')
        if member_id:
            queryset = queryset.filter(member_id=member_id)
        return queryset

    def _resolve_target_member(self, request):
        user = request.user
        if usa_contexto_cliente(request):
            return user.memberprofile

        member_id = request.data.get('member') or request.data.get('member_id')
        if not member_id:
            raise ValidationError({'member': 'Este campo es requerido.'})

        from users.models import MemberProfile

        try:
            member = MemberProfile.objects.get(id=member_id)
        except MemberProfile.DoesNotExist as exc:
            raise ValidationError({'member': 'Miembro no encontrado.'}) from exc

        if not user_can_manage_member_progress(user, member):
            raise PermissionDenied('Solo puedes registrar progreso físico de clientes asignados a ti.')

        return member

    def list(self, request, *args, **kwargs):
        if usa_contexto_cliente(request):
            return super().list(request, *args, **kwargs)
        if not request.user.is_staff and not request.query_params.get('member_id'):
            return Response(
                {'error': 'Se requiere member_id para consultar progreso físico como trainer.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        member = self._resolve_target_member(self.request)
        user = self.request.user
        if usa_contexto_cliente(self.request):
            raise PermissionDenied('Solo el trainer puede registrar mediciones físicas.')
        source = serializer.validated_data.get('source')
        serializer.save(member=member, source=source or 'manual')

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        user = request.user
        if usa_contexto_cliente(request):
            return Response({'error': 'No puedes editar mediciones físicas.'}, status=status.HTTP_403_FORBIDDEN)
        if not user_can_manage_member_progress(user, instance.member):
            raise PermissionDenied('Solo puedes editar progreso físico de clientes asignados a ti.')

        payload = request.data.copy()
        payload['member'] = instance.member_id
        serializer = self.get_serializer(instance, data=payload, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='member-summary')
    def member_summary(self, request):
        from users.models import MemberProfile

        if usa_contexto_cliente(request):
            member = request.user.memberprofile
        else:
            member_id = request.query_params.get('member_id')
            if not member_id:
                return Response({'error': 'Se requiere member_id.'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                member = MemberProfile.objects.get(id=member_id)
            except MemberProfile.DoesNotExist:
                return Response({'error': 'Miembro no encontrado.'}, status=status.HTTP_404_NOT_FOUND)
            if not user_can_manage_member_progress(request.user, member):
                raise PermissionDenied('No tienes permiso para consultar este resumen físico.')

        return Response(build_member_physical_summary(member))


class WorkoutSessionViewSet(viewsets.ModelViewSet):
    """
    POST /api/workout-sessions/ — Crea sesión.
    PATCH /api/workout-sessions/{id}/complete/ — Marca como completada.
    """
    serializer_class = WorkoutSessionSerializer
    permission_classes = [IsAuthenticated]

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed(request.method)

    def get_queryset(self):
        user = self.request.user
        if usa_contexto_cliente(self.request):
            queryset = WorkoutSession.objects.filter(member__user=user).select_related('workout_day__plan').prefetch_related('exercise_logs__exercise')
            return self._filter_month(queryset)
        member_id = self.request.query_params.get('member_id')
        queryset = WorkoutSession.objects.select_related(
            'member__trainer_asignado', 'workout_day__plan'
        ).prefetch_related('exercise_logs__exercise')
        if user.is_staff:
            queryset = queryset.filter(member_id=member_id) if member_id else queryset
            return self._filter_month(queryset)
        try:
            queryset = queryset.filter(member__trainer_asignado=user)
            queryset = queryset.filter(member_id=member_id) if member_id else queryset
            return self._filter_month(queryset)
        except ObjectDoesNotExist:
            return WorkoutSession.objects.none()

    def _filter_month(self, queryset):
        month_value = self.request.query_params.get('month')
        if not month_value:
            return queryset
        try:
            month_start = datetime.strptime(month_value, '%Y-%m').replace(day=1)
            if month_start.strftime('%Y-%m') != month_value:
                raise ValueError
        except ValueError as exc:
            raise ValidationError({'month': 'Usa el formato YYYY-MM.'}) from exc
        if month_start.month == 12:
            next_month = month_start.replace(year=month_start.year + 1, month=1)
        else:
            next_month = month_start.replace(month=month_start.month + 1)
        start = timezone.make_aware(month_start, timezone.get_current_timezone())
        end = timezone.make_aware(next_month, timezone.get_current_timezone())
        return queryset.filter(started_at__gte=start, started_at__lt=end)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        input_ser = CreateWorkoutSessionSerializer(data=request.data)
        if not input_ser.is_valid():
            return Response(input_ser.errors, status=status.HTTP_400_BAD_REQUEST)

        workout_day_id = input_ser.validated_data['workout_day_id']
        attendance_id = input_ser.validated_data.get('attendance_id')

        from plans.models import WorkoutDay
        from attendance.models import Attendance

        try:
            workout_day = WorkoutDay.objects.get(id=workout_day_id)
        except WorkoutDay.DoesNotExist:
            return Response({'error': 'WorkoutDay no encontrado.'}, status=status.HTTP_404_NOT_FOUND)

        attendance = None
        if attendance_id:
            try:
                attendance = Attendance.objects.get(id=attendance_id)
            except Attendance.DoesNotExist:
                pass

        user = request.user
        if usa_contexto_cliente(request):
            member = user.memberprofile
            type(member).objects.select_for_update().get(pk=member.pk)
            if attendance is None:
                attendance = Attendance.objects.filter(
                    member=member,
                    attendance_date=timezone.localdate(),
                ).first()
        else:
            member_id = request.data.get('member_id')
            if not member_id:
                return Response({'error': 'Se requiere member_id.'}, status=status.HTTP_400_BAD_REQUEST)
            from users.models import MemberProfile
            try:
                member = MemberProfile.objects.get(id=member_id)
            except MemberProfile.DoesNotExist:
                return Response({'error': 'Miembro no encontrado.'}, status=status.HTTP_404_NOT_FOUND)
            if not user_can_manage_member_progress(user, member):
                raise PermissionDenied('El miembro no está asignado a este trainer.')

        if workout_day.plan.member_id != member.id:
            raise PermissionDenied('El día de entrenamiento no pertenece al miembro.')
        if workout_day.plan.status != 'active':
            raise ValidationError({'workout_day_id': 'Solo se ejecutan planes publicados.'})
        if usa_contexto_cliente(request):
            assert_client_current_workout_day(workout_day)
        if attendance and attendance.member_id != member.id:
            raise ValidationError({'attendance_id': 'La asistencia no corresponde al miembro.'})
        assert_workout_access(member, attendance, exigir_registro_diario=usa_contexto_cliente(request))

        if usa_contexto_cliente(request):
            abierta = WorkoutSession.objects.filter(member=member, is_completed=False).first()
            if abierta:
                return Response(WorkoutSessionSerializer(abierta).data)

        existing_session = WorkoutSession.objects.filter(
            member=member,
            workout_day=workout_day,
            started_at__date=timezone.localdate(),
        ).order_by('-started_at', '-id').first()

        if existing_session:
            if existing_session.is_completed:
                return Response(
                    {
                        'error': (
                        'Este bloque ya fue completado hoy. '
                        'Consulta el siguiente bloque de tu rutina.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return Response(WorkoutSessionSerializer(existing_session).data, status=status.HTTP_200_OK)

        session = WorkoutSession.objects.create(
            member=member,
            workout_day=workout_day,
            attendance=attendance,
        )
        return Response(WorkoutSessionSerializer(session).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        raise MethodNotAllowed(request.method)

    @action(detail=True, methods=['patch'], url_path='complete')
    def complete(self, request, pk=None):
        """PATCH /api/workout-sessions/{id}/complete/"""
        session = self.get_object()
        if session.progreso_guiado or not session.workout_day_id:
            raise ValidationError('Usa los controles de ejecución guiada de esta sesión.')
        assert_workout_access(session.member, session.attendance, exigir_registro_diario=usa_contexto_cliente(request))
        if usa_contexto_cliente(request):
            assert_client_current_workout_day(session.workout_day)
        if session.is_completed:
            return Response({'error': 'La sesión ya fue completada.'}, status=status.HTTP_400_BAD_REQUEST)

        ser = CompleteWorkoutSessionSerializer(data=request.data)
        if not ser.is_valid():
            return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            session = WorkoutSession.objects.select_for_update().select_related(
                'workout_day__plan'
            ).get(pk=session.pk)
            if usa_contexto_cliente(request):
                assert_client_current_workout_day(session.workout_day)
            if session.is_completed:
                return Response({'error': 'La sesión ya fue completada.'}, status=status.HTTP_400_BAD_REQUEST)
            if usa_contexto_cliente(request):
                ejercicios = session.workout_day.exercises.all()
                registrados = set(ExerciseLog.objects.filter(session=session).values_list('exercise_id', flat=True))
                pendientes = [ejercicio for ejercicio in ejercicios if ejercicio.id not in registrados]
                session.motivo_cierre = 'anticipada' if pendientes else 'manual'
                # Para clientes, cerrar una sesión siempre resuelve pendientes como omitidos.
                # La interfaz pide confirmación antes de usar esta acción.
                if pendientes:
                    ExerciseLog.objects.bulk_create([
                        ExerciseLog(session=session, exercise=ejercicio, estado='omitido')
                        for ejercicio in pendientes
                    ])
            completar_sesion(session, ser.validated_data)

        physical_payload = {
            'weight_kg': ser.validated_data.get('body_weight_kg'),
            'waist_cm': ser.validated_data.get('waist_cm'),
            'body_fat_pct': ser.validated_data.get('body_fat_pct'),
            'muscle_mass_kg': ser.validated_data.get('muscle_mass_kg'),
        }
        if any(value is not None for value in physical_payload.values()):
            ProgressLog.objects.create(
                member=session.member,
                source='manual',
                notes=f'Registro físico al completar sesión #{session.id}.',
                **physical_payload,
            )

        return Response(WorkoutSessionSerializer(session).data)

    @action(detail=True, methods=['post'], url_path='progreso-ejercicio')
    def progreso_ejercicio(self, request, pk=None):
        """Registra una decisión simple del cliente para un ejercicio de su sesión."""
        session = self.get_object()
        if session.progreso_guiado or not session.workout_day_id:
            raise ValidationError('Usa los controles de ejecución guiada de esta sesión.')
        assert_workout_access(session.member, session.attendance, exigir_registro_diario=usa_contexto_cliente(request))
        if usa_contexto_cliente(request):
            assert_client_current_workout_day(session.workout_day)
        if session.is_completed:
            return Response({'error': 'La sesión ya fue completada.'}, status=status.HTTP_400_BAD_REQUEST)

        ser = RegistrarProgresoEjercicioSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        from plans.models import Exercise
        try:
            exercise = Exercise.objects.get(id=ser.validated_data['exercise_id'])
        except Exercise.DoesNotExist:
            raise ValidationError({'exercise_id': 'Ejercicio no encontrado.'})
        if exercise.workout_day_id != session.workout_day_id:
            raise ValidationError({'exercise_id': 'El ejercicio no pertenece a esta rutina.'})

        with transaction.atomic():
            session = WorkoutSession.objects.select_for_update().select_related('workout_day__plan').get(pk=session.pk)
            if usa_contexto_cliente(request):
                assert_client_current_workout_day(session.workout_day)
            if session.is_completed:
                return Response({'error': 'La sesión ya fue completada.'}, status=status.HTTP_400_BAD_REQUEST)
            estado = ser.validated_data['estado']
            valores = {'estado': estado}
            if estado == 'realizado':
                if exercise.exercise_type == 'timed':
                    minutos = exercise.target_minutes or ((exercise.duracion_trabajo_segundos or 0) * (exercise.sets or 1) + 59) // 60
                    valores.update(sets_completed=exercise.sets or 1, reps_completed=0, minutes_completed=minutos, weight_used_kg=None)
                else:
                    primera_repeticion = (exercise.reps_range or '0').split('-')[0].strip()
                    valores.update(
                        sets_completed=exercise.sets or 0,
                        reps_completed=int(primera_repeticion) if primera_repeticion.isdigit() else 0,
                        minutes_completed=None,
                    )
            else:
                valores.update(sets_completed=0, reps_completed=0, minutes_completed=None, weight_used_kg=None, rpe=None)
            log = ExerciseLog.objects.filter(session=session, exercise=exercise).order_by('-id').first()
            if log:
                for campo, valor in valores.items():
                    setattr(log, campo, valor)
                log.save()
            else:
                log = ExerciseLog.objects.create(session=session, exercise=exercise, **valores)

            resueltos = set(ExerciseLog.objects.filter(session=session).values_list('exercise_id', flat=True))
            completada = session.workout_day.exercises.count() > 0 and len(resueltos) >= session.workout_day.exercises.count()
            if completada:
                session.motivo_cierre = 'automatica'
                completar_sesion(session)

        return Response({
            'exercise_log': ExerciseLogSerializer(log).data,
            'session': WorkoutSessionSerializer(session).data,
            'session_completed': session.is_completed,
        })


class BulkExerciseLogView(APIView):
    """POST /api/exercise-logs/bulk/ — Registra múltiples logs en transacción atómica."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = BulkExerciseLogSerializer(data=request.data)
        if not ser.is_valid():
            return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

        session_id = ser.validated_data['session_id']
        logs_data = ser.validated_data['logs']

        try:
            session = WorkoutSession.objects.get(id=session_id)
        except WorkoutSession.DoesNotExist:
            return Response({'error': 'Sesión no encontrada.'}, status=status.HTTP_404_NOT_FOUND)

        # Verificar dueño, staff o trainer asignado.
        if session.progreso_guiado or not session.workout_day_id:
            raise ValidationError('Usa los controles de ejecución guiada de esta sesión.')
        user = request.user
        contexto_cliente = usa_contexto_cliente(request)
        if contexto_cliente and session.member.user != user:
            return Response({'error': 'No tienes permiso para esta sesión.'}, status=status.HTTP_403_FORBIDDEN)
        if not contexto_cliente and not user_can_manage_member_progress(user, session.member):
            raise PermissionDenied('La sesión no pertenece a un cliente asignado.')
        assert_workout_access(session.member, session.attendance, exigir_registro_diario=usa_contexto_cliente(request))
        if contexto_cliente:
            assert_client_current_workout_day(session.workout_day)

        from plans.models import Exercise

        with transaction.atomic():
            session = WorkoutSession.objects.select_for_update().select_related(
                'workout_day__plan'
            ).get(pk=session.pk)
            if session.is_completed:
                raise ValidationError({'session': 'El historial de una sesión completada no se puede modificar.'})
            if contexto_cliente:
                assert_client_current_workout_day(session.workout_day)
            created_logs = []
            for log_data in logs_data:
                exercise_id = log_data.pop('exercise_id')
                try:
                    exercise = Exercise.objects.get(id=exercise_id)
                except Exercise.DoesNotExist:
                    raise ValidationError({
                        'logs': [f'Ejercicio {exercise_id} no encontrado.']
                    })

                if exercise.workout_day_id != session.workout_day_id:
                    raise ValidationError({
                        'logs': [f'El ejercicio {exercise_id} no pertenece a la sesión indicada.']
                    })

                if exercise.exercise_type == 'timed':
                    if 'minutes_completed' not in log_data:
                        raise ValidationError({
                            'logs': [f'El ejercicio {exercise_id} requiere minutes_completed.']
                        })
                    log_data['sets_completed'] = 0
                    log_data['reps_completed'] = 0
                    log_data['weight_used_kg'] = None
                else:
                    if contexto_cliente:
                        repeticiones_objetivo = 0
                        reps_range = (exercise.reps_range or '').split('-')[0].strip()
                        if reps_range.isdigit():
                            repeticiones_objetivo = int(reps_range)
                        log_data['sets_completed'] = exercise.sets
                        log_data['reps_completed'] = repeticiones_objetivo
                    elif 'sets_completed' not in log_data or 'reps_completed' not in log_data:
                        raise ValidationError({
                            'logs': ['Series y repeticiones son requeridas para registros operativos del trainer.']
                        })

                log = ExerciseLog.objects.create(
                    session=session,
                    exercise=exercise,
                    **log_data
                )
                created_logs.append(log)

        return Response(
            ExerciseLogSerializer(created_logs, many=True).data,
            status=status.HTTP_201_CREATED
        )
