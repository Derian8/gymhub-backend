from datetime import date, timedelta
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

from .models import (
    TrainingPlan, WorkoutDay, Exercise, GymMachine,
    PlantillaEntrenamiento, PlantillaDiaEntrenamiento, PlantillaEjercicio, CatalogoEjercicio,
)
from .serializers import (
    TrainingPlanSerializer, WorkoutDaySerializer,
    ExerciseSerializer, TodayWorkoutSerializer, PlantillaEntrenamientoSerializer,
    PlantillaResumenSerializer,
    CompleteTrainingPlanSerializer,
    DuplicateWorkoutDaySerializer,
    GymMachineSerializer, CatalogoEjercicioSerializer,
)
from users.permissions import (
    IsAdministrator,
    IsAdministradorOEntrenador,
    tiene_perfil_administrador,
    usa_contexto_cliente,
)
from users.models import MemberProfile
from users.views import _get_administrator

User = get_user_model()


class CatalogPagination(PageNumberPagination):
    page_size = 500
    max_page_size = 500


class PaginacionCatalogoEjercicios(CatalogPagination):
    page_size_query_param = 'page_size'


class PaginacionBibliotecaRutinas(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


def get_today_workout_day(plan):
    """Retoma el bloque en curso o propone el siguiente bloque de la secuencia."""
    if not plan:
        return None
    from progress.models import WorkoutSession

    bloques = list(plan.workout_days.order_by('order', 'id'))
    if not bloques:
        return None
    pendiente = WorkoutSession.objects.filter(
        member=plan.member, workout_day__plan=plan, is_completed=False,
    ).order_by('-started_at', '-id').first()
    if pendiente:
        return pendiente.workout_day
    ultimo = WorkoutSession.objects.filter(
        member=plan.member, workout_day__plan=plan, is_completed=True,
    ).order_by('-completed_at', '-id').first()
    if ultimo:
        posicion = next((i for i, bloque in enumerate(bloques) if bloque.id == ultimo.workout_day_id), -1)
        return bloques[(posicion + 1) % len(bloques)]
    return bloques[0]


def assert_plan_editable(plan):
    if plan.status != 'draft':
        raise ValidationError({
            'plan': 'Solo se editan borradores. Crea una revisión del plan publicado.',
        })


def assert_ejercicios_con_referencia(dias):
    for dia in dias:
        for ejercicio in dia.exercises.select_related('catalogo_ejercicio'):
            catalogo = ejercicio.detalle_catalogo_asignado or {}
            referencia = (ejercicio.imagen_referencia_url or ejercicio.video_url
                          or catalogo.get('imagen_url') or catalogo.get('animacion_url')
                          or catalogo.get('video_url'))
            if not referencia and ejercicio.catalogo_ejercicio_id and not catalogo:
                referencia = (ejercicio.catalogo_ejercicio.imagen_url
                              or ejercicio.catalogo_ejercicio.animacion_url
                              or ejercicio.catalogo_ejercicio.video_url)
            if not referencia:
                raise ValidationError({'days': f'Agrega una demostración para {ejercicio.name} antes de publicar.'})


def assert_member_training_eligible(member):
    from billing.services import membership_access

    access = membership_access(member)
    if not access['allowed']:
        raise PermissionDenied({
            'error': 'El cliente está bloqueado. Contacta al administrador.',
            'commercial_status': 'bloqueado',
        })


class TrainingPlanViewSet(viewsets.ModelViewSet):
    serializer_class = TrainingPlanSerializer
    lookup_value_regex = r'\d+'

    def get_queryset(self):
        user = self.request.user
        member_id = self.request.query_params.get('member')
        status_filter = self.request.query_params.get('status')
        goal_filter = self.request.query_params.get('goal')
        search = (self.request.query_params.get('search') or '').strip()
        if usa_contexto_cliente(self.request):
            assert_member_training_eligible(user.memberprofile)
            return TrainingPlan.objects.filter(member__user=user, status='active')
        queryset = TrainingPlan.objects.select_related('member__user', 'trainer').prefetch_related('workout_days').all()
        if user.role == 'trainer' and not user.is_staff:
            queryset = queryset.filter(member__trainer_asignado=user)
        elif not user.is_staff and tiene_perfil_administrador(user):
            trainer_profile = _get_administrator(user)
            queryset = queryset.filter(member__trainer_asignado=trainer_profile)
        elif not user.is_staff:
            return queryset.none()
        if member_id:
            queryset = queryset.filter(member_id=member_id)
        if status_filter and status_filter != 'all':
            queryset = queryset.filter(status=status_filter)
        if goal_filter and goal_filter != 'all':
            queryset = queryset.filter(goal=goal_filter)
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(goal__icontains=search)
                | Q(member__user__first_name__icontains=search)
                | Q(member__user__last_name__icontains=search)
                | Q(member__user__email__icontains=search)
            )
        return queryset

    def _assert_member_allowed(self, member, *, exigir_membresia=True):
        user = self.request.user
        if user.role == 'trainer' and not user.is_staff:
            if member.trainer_asignado_id != user.id:
                raise PermissionDenied('Solo puedes gestionar rutinas de clientes asignados.')
            administrador = user
        else:
            administrador = _get_administrator(user)
        if exigir_membresia:
            assert_member_training_eligible(member)
        return administrador

    def _deactivate_other_plans(self, member, current_plan):
        now = timezone.now()
        TrainingPlan.objects.filter(member=member, status='active').exclude(id=current_plan.id).update(
            is_active=False,
            status='finished',
            finished_at=now,
        )

    def perform_create(self, serializer):
        member = serializer.validated_data['member']
        trainer_profile = self._assert_member_allowed(member, exigir_membresia=False)
        serializer.save(trainer=trainer_profile, status='draft', is_active=False)

    def perform_update(self, serializer):
        member = serializer.instance.member
        self._assert_member_allowed(member, exigir_membresia=False)
        assert_plan_editable(serializer.instance)
        serializer.save(member=member, status='draft', is_active=False)

    def perform_destroy(self, instance):
        instance.delete()

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'publish', 'create_revision', 'save_as_template') and getattr(self.request.user, 'role', None) == 'trainer':
            return [IsAuthenticated()]
        if self.action in ('create', 'update', 'partial_update', 'destroy', 'create_complete', 'assign_template', 'assignment_state', 'duplicate', 'finish', 'archive', 'summary', 'create_revision', 'publish'):
            return [IsAuthenticated(), IsAdministrator()]
        return [IsAuthenticated()]

    @action(detail=True, methods=['get'], url_path='today-workout')
    def today_workout(self, request, pk=None):
        """GET /api/plans/{id}/today-workout/"""
        plan = self.get_object()
        workout_day = get_today_workout_day(plan)
        if not workout_day:
            return Response(
                {'message': 'No hay entrenamiento programado para hoy.'},
                status=status.HTTP_200_OK
            )
        serializer = TodayWorkoutSerializer(workout_day, context={'request': request, 'member': plan.member})
        data = serializer.data
        data['descripcion_general'] = plan.notes
        data['modo_ejecucion'] = plan.modo_ejecucion
        if plan.modo_ejecucion == 'cycle':
            bloques = list(plan.workout_days.order_by('order', 'id').values_list('id', flat=True))
            total = len(bloques)
            data['posicion_ciclo'] = bloques.index(workout_day.id) + 1 if total else 0
            data['total_bloques_ciclo'] = total
        return Response(data)

    @action(detail=True, methods=['get'], url_path='weekly-view')
    def weekly_view(self, request, pk=None):
        """GET /api/plans/{id}/weekly-view/"""
        plan = self.get_object()
        workout_days = list(plan.workout_days.order_by('order'))

        if not workout_days:
            return Response({'week_days': []})

        from progress.models import WorkoutSession

        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        result = []

        for i in range(7):
            day_date = week_start + timedelta(days=i)
            weekday = day_date.strftime('%a').lower()[:3]
            workout_day = next((day for day in workout_days if day.day_of_week == weekday), None)
            sesion_del_dia = WorkoutSession.objects.filter(
                member=plan.member, workout_day__plan=plan, started_at__date=day_date,
            ).select_related('workout_day').order_by('-started_at', '-id').first()
            if sesion_del_dia:
                workout_day = sesion_del_dia.workout_day
            elif day_date == today:
                workout_day = get_today_workout_day(plan)

            session = None
            is_completed = False
            if sesion_del_dia:
                session = sesion_del_dia.id
                is_completed = sesion_del_dia.is_completed

            result.append({
                'date': day_date,
                'workout_day_name': workout_day.name if workout_day else None,
                'workout_day_id': workout_day.id if workout_day else None,
                'day_of_week': weekday,
                'day_label': workout_day.day_label if workout_day else None,
                'has_workout': bool(workout_day),
                'is_rest_day': not bool(workout_day),
                'session_id': session,
                'is_completed': is_completed,
            })

        return Response({'week_days': result})

    @action(detail=True, methods=['post'], url_path='save-as-template')
    def save_as_template(self, request, pk=None):
        plan = self.get_object()
        user = request.user
        trainer_profile = plan.trainer if user.is_staff else user if user.role == 'trainer' else _get_administrator(user)
        if not user.is_staff and plan.member.trainer_asignado_id != trainer_profile.id:
            raise PermissionDenied('Solo puedes convertir en plantilla planes de clientes asignados.')

        nombre = request.data.get('nombre') or f'Plantilla — {plan.name}'
        descripcion = request.data.get('descripcion', '')
        nivel = request.data.get('nivel_adherencia_recomendado', 'medium')
        workout_days = list(plan.workout_days.prefetch_related('exercises').order_by('order'))
        if not workout_days or any(not day.exercises.all() for day in workout_days):
            raise ValidationError({
                'plan': 'Completa todos los días y ejercicios del plan antes de guardarlo como plantilla.',
            })

        with transaction.atomic():
            plantilla = PlantillaEntrenamiento.objects.create(
                trainer=trainer_profile,
                nombre=nombre,
                descripcion=descripcion,
                objetivo=plan.goal,
                nivel_adherencia_recomendado=nivel,
                dias_por_semana_sugeridos=plan.days_per_week,
                modo_ejecucion=plan.modo_ejecucion,
            )
            for day in workout_days:
                template_day = PlantillaDiaEntrenamiento.objects.create(
                    plantilla=plantilla,
                    nombre=day.name,
                    etiqueta_dia=day.day_label,
                    dia_semana=day.day_of_week if plan.modo_ejecucion == 'weekly' else None,
                    orden=day.order,
                )
                for exercise in day.exercises.order_by('order'):
                    PlantillaEjercicio.objects.create(
                        dia=template_day,
                        catalogo_ejercicio=exercise.catalogo_ejercicio,
                        imagen_referencia_url=exercise.imagen_referencia_url,
                        url_video=exercise.video_url,
                        maquina=exercise.machine,
                        nombre=exercise.name,
                        grupo_muscular=exercise.muscle_group,
                        tipo_ejercicio=exercise.exercise_type,
                        series=exercise.sets,
                        rango_repeticiones=exercise.reps_range,
                        minutos_objetivo=exercise.target_minutes,
                        duracion_trabajo_segundos=exercise.duracion_trabajo_segundos,
                        peso_sugerido_kg=exercise.weight_suggestion_kg,
                        unidad_peso_sugerido=exercise.weight_suggestion_unit,
                        descanso_segundos=exercise.rest_seconds,
                        descanso_entre_ejercicios_segundos=exercise.descanso_entre_ejercicios_segundos,
                        notas_tecnicas=exercise.technique_notes,
                        orden=exercise.order,
                    )

        return Response(PlantillaEntrenamientoSerializer(plantilla).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'], url_path='summary')
    def summary(self, request):
        queryset = self.get_queryset()
        today = timezone.localdate()
        soon = today + timedelta(days=14)
        members_qs = MemberProfile.objects.select_related('user', 'trainer_asignado')
        if not request.user.is_staff and tiene_perfil_administrador(request.user):
            members_qs = members_qs.filter(trainer_asignado=_get_administrator(request.user))
        active_member_ids = TrainingPlan.objects.filter(
            member__in=members_qs,
            status='active',
        ).values_list('member_id', flat=True)
        return Response({
            'active': queryset.filter(status='active').count(),
            'draft': queryset.filter(status='draft').count(),
            'ending_soon': queryset.filter(status='active', end_date__gte=today, end_date__lte=soon).count(),
            'members_without_active_plan': members_qs.exclude(id__in=active_member_ids).count(),
        })

    @action(detail=False, methods=['get'], url_path='reusable-sources')
    def reusable_sources(self, request):
        """Lista todos los planes visibles que pueden reutilizarse como fuente."""
        queryset = TrainingPlan.objects.select_related(
            'member__user', 'trainer',
        ).prefetch_related('workout_days').order_by('-id')
        if not request.user.is_staff:
            if not tiene_perfil_administrador(request.user):
                return Response({'count': 0, 'next': None, 'previous': None, 'results': []})
            queryset = queryset.filter(member__trainer_asignado=_get_administrator(request.user))

        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['get'], url_path='assignment-state')
    def assignment_state(self, request):
        """Expone las condiciones de publicación antes de elegir una rutina."""
        from billing.services import membership_access

        member_id = request.query_params.get('member_id')
        if not member_id:
            raise ValidationError({'member_id': 'Este campo es requerido.'})
        try:
            member = MemberProfile.objects.get(pk=member_id)
        except (MemberProfile.DoesNotExist, ValueError) as exc:
            raise ValidationError({'member_id': 'Cliente no encontrado.'}) from exc

        active_plan = TrainingPlan.objects.filter(
            member=member, status='active',
        ).order_by('-start_date', '-id').first()
        scheduled_plan = TrainingPlan.objects.filter(
            member=member, status='scheduled', publicado_en__isnull=False,
        ).order_by('start_date', 'id').first()
        access = membership_access(member)
        return Response({
            'puede_publicar': bool(member.is_active and access['allowed']),
            'motivo_bloqueo': None if member.is_active and access['allowed'] else 'membresia',
            'plan_vigente': {
                'id': active_plan.id,
                'nombre': active_plan.name,
                'fecha_fin': active_plan.end_date,
            } if active_plan else None,
            'plan_programado': {
                'id': scheduled_plan.id,
                'nombre': scheduled_plan.name,
                'fecha_inicio': scheduled_plan.start_date,
            } if scheduled_plan else None,
        })

    @action(detail=False, methods=['post'], url_path='assign-template')
    def assign_template(self, request):
        """Asigna una plantilla o publica un borrador del cliente."""
        source_type = request.data.get('source_type', 'template')
        member_id = request.data.get('member_id')
        trainer_id = request.data.get('trainer_id')
        template_id = request.data.get('template_id')
        plan_id = request.data.get('plan_id')
        weeks_duration = request.data.get('weeks_duration', 8)
        start_date_value = request.data.get('start_date')
        conflict_strategy = request.data.get('conflict_strategy', 'schedule_after_active')

        errors = {}
        if not member_id:
            errors['member_id'] = 'Este campo es requerido.'
        if not trainer_id:
            errors['trainer_id'] = 'Este campo es requerido.'
        if source_type not in {'template', 'draft', 'plan'}:
            errors['source_type'] = 'El origen debe ser template, draft o plan.'
        if source_type == 'template' and not template_id:
            errors['template_id'] = 'Este campo es requerido.'
        if source_type in {'draft', 'plan'} and not plan_id:
            errors['plan_id'] = 'Este campo es requerido.'
        if conflict_strategy not in {'schedule_after_active', 'replace_active'}:
            errors['conflict_strategy'] = 'Estrategia de asignación inválida.'
        try:
            weeks_duration = int(weeks_duration)
            if not 1 <= weeks_duration <= 52:
                raise ValueError
        except (TypeError, ValueError):
            errors['weeks_duration'] = 'La duración debe estar entre 1 y 52 semanas.'
        if errors:
            raise ValidationError(errors)

        try:
            member = MemberProfile.objects.select_related('trainer_asignado').get(id=member_id, is_active=True)
        except MemberProfile.DoesNotExist as exc:
            raise ValidationError({'member_id': 'Cliente activo no encontrado.'}) from exc
        try:
            trainer = User.objects.get(
                id=trainer_id,
                is_active=True,
                is_staff=True,
                role='admin',
            )
        except User.DoesNotExist as exc:
            raise ValidationError({'trainer_id': 'Administrador activo no encontrado.'}) from exc
        template = None
        draft = None
        source_plan = None
        if source_type == 'template':
            try:
                template = PlantillaEntrenamiento.objects.prefetch_related(
                    'dias__ejercicios'
                ).get(id=template_id, esta_activa=True)
            except PlantillaEntrenamiento.DoesNotExist as exc:
                raise ValidationError({'template_id': 'Plantilla activa no encontrada.'}) from exc
        elif source_type == 'draft':
            try:
                draft = TrainingPlan.objects.prefetch_related(
                    'workout_days__exercises'
                ).get(id=plan_id, member=member, status='draft')
            except TrainingPlan.DoesNotExist as exc:
                raise ValidationError({'plan_id': 'Borrador del cliente no encontrado.'}) from exc
        else:
            try:
                source_plan = TrainingPlan.objects.select_related(
                    'member__trainer_asignado',
                ).prefetch_related(
                    'workout_days__exercises'
                ).get(id=plan_id)
            except TrainingPlan.DoesNotExist as exc:
                raise ValidationError({'plan_id': 'Plan reutilizable del cliente no encontrado.'}) from exc

        if not request.user.is_staff:
            own_trainer = _get_administrator(request.user)
            if trainer.id != own_trainer.id or member.trainer_asignado_id != own_trainer.id:
                raise PermissionDenied('Solo puedes asignar planes a tus clientes.')
            if source_type == 'plan' and source_plan.member.trainer_asignado_id != own_trainer.id:
                raise PermissionDenied('Solo puedes reutilizar planes de tus clientes.')
        elif (
            member.trainer_asignado_id
            and member.trainer_asignado_id != trainer.id
            and request.data.get('confirm_trainer_change') is not True
        ):
            raise ValidationError({
                'confirm_trainer_change': 'Confirma explícitamente el cambio de entrenador.',
            })

        assert_member_training_eligible(member)
        if source_type == 'template':
            source_days = list(template.dias.order_by('orden').prefetch_related('ejercicios'))
            if not source_days or any(not list(day.ejercicios.all()) for day in source_days):
                raise ValidationError({'template_id': 'La plantilla debe tener días y ejercicios completos.'})
        else:
            plan_source = draft if source_type == 'draft' else source_plan
            source_days = list(plan_source.workout_days.order_by('order').prefetch_related('exercises'))
            if not source_days or any(not list(day.exercises.all()) for day in source_days):
                raise ValidationError({'plan_id': 'El plan debe tener días y ejercicios completos.'})
            if source_type == 'draft':
                assert_ejercicios_con_referencia(source_days)

        today = timezone.localdate()
        active_plan = TrainingPlan.objects.filter(
            member=member, status='active'
        ).order_by('-start_date', '-id').first()
        if start_date_value:
            try:
                start_date = date.fromisoformat(start_date_value)
            except (TypeError, ValueError) as exc:
                raise ValidationError({'start_date': 'Fecha inválida.'}) from exc
        elif active_plan and active_plan.end_date and active_plan.end_date >= today:
            start_date = active_plan.end_date + timedelta(days=1)
        else:
            start_date = today

        if start_date < today:
            raise ValidationError({'start_date': 'La fecha de inicio no puede estar en el pasado.'})
        if conflict_strategy == 'replace_active':
            if not active_plan:
                raise ValidationError({'conflict_strategy': 'El cliente no tiene una rutina activa que reemplazar.'})
            if start_date != today:
                raise ValidationError({'start_date': 'El reemplazo inmediato debe comenzar hoy.'})
        elif active_plan and active_plan.end_date and active_plan.end_date >= today:
            if start_date <= active_plan.end_date:
                raise ValidationError({
                    'start_date': 'La nueva rutina debe iniciar después de la rutina vigente.',
                })
        elif active_plan and not active_plan.end_date:
            raise ValidationError({
                'start_date': 'La rutina vigente no tiene fecha final. Reemplázala explícitamente.',
            })

        scheduled_plans = TrainingPlan.objects.filter(
            member=member,
            status='scheduled',
            publicado_en__isnull=False,
        )
        if source_type == 'plan':
            scheduled_plans = scheduled_plans.exclude(id=source_plan.id)
        if scheduled_plans.exists():
            raise ValidationError({'member_id': 'El cliente ya tiene una rutina programada.'})

        status_value = 'active' if start_date <= today else 'scheduled'
        with transaction.atomic():
            if member.trainer_asignado_id != trainer.id:
                member.trainer_asignado = trainer
                member.save(update_fields=['trainer_asignado'])
            if status_value == 'active':
                TrainingPlan.objects.filter(member=member, status='active').update(
                    status='finished', is_active=False, finished_at=timezone.now(),
                )
            if source_type == 'draft':
                plan = TrainingPlan.objects.select_for_update().get(pk=draft.id)
                plan.trainer = trainer
                plan.start_date = start_date
                plan.end_date = start_date + timedelta(weeks=weeks_duration)
                plan.weeks_duration = weeks_duration
                plan.status = status_value
                plan.is_active = status_value == 'active'
                plan.publicado_en = timezone.now()
                plan.publicado_por = request.user
                plan.save(update_fields=[
                    'trainer', 'start_date', 'end_date', 'weeks_duration',
                    'status', 'is_active', 'publicado_en', 'publicado_por',
                ])
            elif source_type == 'plan':
                if source_plan.status == 'scheduled' and source_plan.member_id == member.id:
                    source_plan.status = 'archived'
                    source_plan.is_active = False
                    source_plan.archived_at = timezone.now()
                    source_plan.save(update_fields=['status', 'is_active', 'archived_at'])
                plan = TrainingPlan.objects.create(
                    member=member,
                    trainer=trainer,
                    name=f'{source_plan.name} — copia',
                    goal=source_plan.goal,
                    start_date=start_date,
                    weeks_duration=weeks_duration,
                    days_per_week=source_plan.days_per_week,
                    status=status_value,
                    is_active=status_value == 'active',
                    level=source_plan.level,
                    notes=source_plan.notes,
                    numero_version=(TrainingPlan.objects.filter(member=member).order_by('-numero_version', '-id').values_list('numero_version', flat=True).first() or 0) + 1,
                    plan_origen=source_plan,
                    plantilla_origen=source_plan.plantilla_origen,
                    modo_ejecucion=source_plan.modo_ejecucion,
                    indice_bloque_actual=source_plan.indice_bloque_actual,
                    publicado_en=timezone.now(),
                    publicado_por=request.user,
                )
                for source_day in source_days:
                    day = WorkoutDay.objects.create(
                        plan=plan,
                        name=source_day.name,
                        day_label=source_day.day_label,
                        day_of_week=source_day.day_of_week,
                        order=source_day.order,
                    )
                    for source_exercise in source_day.exercises.order_by('order'):
                        Exercise.objects.create(
                            workout_day=day,
                            catalogo_ejercicio=source_exercise.catalogo_ejercicio,
                            detalle_catalogo_asignado=source_exercise.detalle_catalogo_asignado,
                            imagen_referencia_url=source_exercise.imagen_referencia_url,
                            video_url=source_exercise.video_url,
                            name=source_exercise.name,
                            muscle_group=source_exercise.muscle_group,
                            exercise_type=source_exercise.exercise_type,
                            sets=source_exercise.sets,
                            reps_range=source_exercise.reps_range,
                            target_minutes=source_exercise.target_minutes,
                            duracion_trabajo_segundos=source_exercise.duracion_trabajo_segundos,
                            machine=source_exercise.machine,
                            weight_suggestion_kg=source_exercise.weight_suggestion_kg,
                            weight_suggestion_unit=source_exercise.weight_suggestion_unit,
                            rest_seconds=source_exercise.rest_seconds,
                            descanso_entre_ejercicios_segundos=source_exercise.descanso_entre_ejercicios_segundos,
                            technique_notes=source_exercise.technique_notes,
                            order=source_exercise.order,
                        )
            else:
                plan = TrainingPlan.objects.create(
                    member=member,
                    trainer=trainer,
                    name=f'{template.nombre} — {member.user.first_name or member.user.email}',
                    plantilla_origen=template,
                    goal=template.objetivo,
                    start_date=start_date,
                    weeks_duration=weeks_duration,
                    days_per_week=template.dias_por_semana_sugeridos,
                    status=status_value,
                    is_active=status_value == 'active',
                    modo_ejecucion=template.modo_ejecucion,
                    publicado_en=timezone.now(),
                    publicado_por=request.user,
                )
                for template_day in source_days:
                    day = WorkoutDay.objects.create(
                        plan=plan,
                        name=template_day.nombre,
                        day_label=template_day.etiqueta_dia,
                        day_of_week=template_day.dia_semana if template.modo_ejecucion == 'weekly' else None,
                        order=template_day.orden,
                    )
                    for template_exercise in template_day.ejercicios.order_by('orden'):
                        Exercise.objects.create(
                            workout_day=day,
                            catalogo_ejercicio=template_exercise.catalogo_ejercicio,
                            imagen_referencia_url=template_exercise.imagen_referencia_url,
                            video_url=template_exercise.url_video,
                            machine=template_exercise.maquina,
                            name=template_exercise.nombre,
                            muscle_group=template_exercise.grupo_muscular,
                            exercise_type=template_exercise.tipo_ejercicio,
                            sets=template_exercise.series,
                            reps_range=template_exercise.rango_repeticiones,
                            target_minutes=template_exercise.minutos_objetivo,
                            duracion_trabajo_segundos=template_exercise.duracion_trabajo_segundos,
                            weight_suggestion_kg=template_exercise.peso_sugerido_kg,
                            weight_suggestion_unit=template_exercise.unidad_peso_sugerido,
                            rest_seconds=template_exercise.descanso_segundos,
                            descanso_entre_ejercicios_segundos=template_exercise.descanso_entre_ejercicios_segundos,
                            technique_notes=template_exercise.notas_tecnicas,
                            order=template_exercise.orden,
                        )
        return Response(TrainingPlanSerializer(plan).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'], url_path='create-complete')
    def create_complete(self, request):
        serializer = CompleteTrainingPlanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            member = MemberProfile.objects.select_related('trainer_asignado').get(id=data['member'])
        except MemberProfile.DoesNotExist as exc:
            raise ValidationError({'member': 'Miembro no encontrado.'}) from exc

        trainer_profile = self._assert_member_allowed(member)
        start_date = data['start_date']
        end_date = data['end_date']
        status_value = data['status']
        conflict_strategy = data.get('conflict_strategy', 'keep')

        with transaction.atomic():
            active_plan = TrainingPlan.objects.select_for_update().filter(
                member=member,
                status='active',
            ).order_by('-numero_version', '-id').first()
            if status_value == 'active' and active_plan and conflict_strategy != 'replace_active':
                raise ValidationError({
                    'conflict_strategy': 'Este miembro ya tiene una rutina activa. Confirma su reemplazo para activar la nueva.',
                })
            if status_value == 'active' and active_plan:
                active_plan.status = 'finished'
                active_plan.is_active = False
                active_plan.finished_at = timezone.now()
                active_plan.save(update_fields=['status', 'is_active', 'finished_at', 'end_date'])

            plan = TrainingPlan.objects.create(
                member=member,
                trainer=trainer_profile,
                name=data['name'],
                goal=data['goal'],
                start_date=start_date,
                end_date=end_date,
                weeks_duration=data['weeks_duration'],
                days_per_week=data['days_per_week'],
                status=status_value,
                level=data.get('level', 'intermediate'),
                notes=data.get('notes', ''),
                modo_ejecucion=data.get('modo_ejecucion', 'weekly'),
                numero_version=(active_plan.numero_version + 1 if status_value == 'active' and active_plan else 1),
                publicado_en=timezone.now() if status_value in {'active', 'scheduled'} else None,
                publicado_por=request.user if status_value in {'active', 'scheduled'} else None,
            )
            for day_data in data.get('days', []):
                exercises = day_data.get('exercises', [])
                day = WorkoutDay.objects.create(
                    plan=plan,
                    name=day_data['name'],
                    day_label=day_data['day_label'],
                    day_of_week=day_data.get('day_of_week'),
                    order=day_data.get('order', 0),
                )
                for exercise_data in exercises:
                    Exercise.objects.create(
                        workout_day=day,
                        machine_id=exercise_data.get('machine'),
                        catalogo_ejercicio_id=exercise_data.get('catalogo_ejercicio'),
                        imagen_referencia_url=exercise_data.get('imagen_referencia_url', ''),
                        video_url=exercise_data.get('video_url', ''),
                        name=exercise_data['name'],
                        muscle_group=exercise_data['muscle_group'],
                        exercise_type=exercise_data.get('exercise_type', 'strength'),
                        sets=exercise_data.get('sets'),
                        reps_range=exercise_data.get('reps_range', ''),
                        target_minutes=exercise_data.get('target_minutes'),
                        duracion_trabajo_segundos=exercise_data.get('duracion_trabajo_segundos'),
                        weight_suggestion_kg=exercise_data.get('weight_suggestion_kg'),
                        weight_suggestion_unit=exercise_data.get('weight_suggestion_unit', 'kg'),
                        rest_seconds=exercise_data.get('rest_seconds', 60),
                        descanso_entre_ejercicios_segundos=exercise_data.get('descanso_entre_ejercicios_segundos', 0),
                        technique_notes=exercise_data.get('technique_notes', ''),
                        order=exercise_data.get('order', 0),
                    )

        return Response(TrainingPlanSerializer(plan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='create-revision')
    def create_revision(self, request, pk=None):
        source = self.get_object()
        assert_member_training_eligible(source.member)
        if source.status != 'active':
            raise ValidationError({'plan': 'Solo un plan publicado puede originar una revisión.'})
        existing = TrainingPlan.objects.filter(
            member=source.member,
            status='draft',
            plan_origen=source,
        ).order_by('-id').first()
        if existing:
            return Response(TrainingPlanSerializer(existing).data)
        with transaction.atomic():
            draft = TrainingPlan.objects.create(
                member=source.member,
                trainer=source.trainer,
                name=source.name,
                goal=source.goal,
                start_date=timezone.localdate(),
                weeks_duration=source.weeks_duration,
                days_per_week=source.days_per_week,
                status='draft',
                level=source.level,
                notes=source.notes,
                numero_version=source.numero_version + 1,
                plan_origen=source,
                plantilla_origen=source.plantilla_origen,
                modo_ejecucion=source.modo_ejecucion,
                indice_bloque_actual=source.indice_bloque_actual,
            )
            for source_day in source.workout_days.order_by('order'):
                day = WorkoutDay.objects.create(
                    plan=draft,
                    name=source_day.name,
                    day_label=source_day.day_label,
                    day_of_week=source_day.day_of_week,
                    order=source_day.order,
                )
                for exercise in source_day.exercises.order_by('order'):
                    Exercise.objects.create(
                        workout_day=day,
                        catalogo_ejercicio=exercise.catalogo_ejercicio,
                        detalle_catalogo_asignado=exercise.detalle_catalogo_asignado,
                        imagen_referencia_url=exercise.imagen_referencia_url,
                        video_url=exercise.video_url,
                        name=exercise.name,
                        muscle_group=exercise.muscle_group,
                        exercise_type=exercise.exercise_type,
                        sets=exercise.sets,
                        reps_range=exercise.reps_range,
                        target_minutes=exercise.target_minutes,
                        duracion_trabajo_segundos=exercise.duracion_trabajo_segundos,
                        machine=exercise.machine,
                        weight_suggestion_kg=exercise.weight_suggestion_kg,
                        weight_suggestion_unit=exercise.weight_suggestion_unit,
                        rest_seconds=exercise.rest_seconds,
                        descanso_entre_ejercicios_segundos=exercise.descanso_entre_ejercicios_segundos,
                        technique_notes=exercise.technique_notes,
                        order=exercise.order,
                    )
        return Response(TrainingPlanSerializer(draft).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='publish')
    def publish(self, request, pk=None):
        plan = self.get_object()
        # La prescripción puede quedar lista antes del cobro. El cliente sigue
        # sujeto a membresía vigente y asistencia para consultar o entrenar.
        if not plan.member.is_active or not plan.member.user.is_active:
            raise PermissionDenied('Activa el perfil del cliente antes de publicar su rutina.')
        assert_plan_editable(plan)
        days = plan.workout_days.prefetch_related('exercises').all()
        if not days:
            raise ValidationError({'days': 'Agrega al menos un día antes de publicar.'})
        if any(not day.exercises.exists() for day in days):
            raise ValidationError({'days': 'Cada día debe tener al menos un ejercicio.'})
        assert_ejercicios_con_referencia(days)
        with transaction.atomic():
            plan = TrainingPlan.objects.select_for_update().get(pk=plan.pk)
            current = TrainingPlan.objects.select_for_update().filter(
                member=plan.member,
                status='active',
            ).exclude(pk=plan.pk).order_by('-numero_version', '-id').first()
            if current:
                current.status = 'finished'
                current.is_active = False
                current.finished_at = timezone.now()
                current.save(update_fields=['status', 'is_active', 'finished_at'])
                plan.numero_version = max(plan.numero_version, current.numero_version + 1)
                plan.plan_origen = plan.plan_origen or current
            plan.status = 'active'
            plan.is_active = True
            plan.publicado_en = timezone.now()
            plan.publicado_por = request.user
            plan.save(update_fields=[
                'status', 'is_active', 'publicado_en', 'publicado_por',
                'numero_version', 'plan_origen', 'end_date',
            ])
        return Response(TrainingPlanSerializer(plan).data)

    @action(detail=True, methods=['post'], url_path='duplicate')
    def duplicate(self, request, pk=None):
        source = self.get_object()
        assert_member_training_eligible(source.member)
        name = request.data.get('name') or f'{source.name} (copia)'
        start_date = request.data.get('start_date')
        if start_date:
            try:
                start_date = date.fromisoformat(start_date)
            except ValueError as exc:
                raise ValidationError({'start_date': 'Fecha inválida.'}) from exc
        else:
            start_date = timezone.localdate()

        with transaction.atomic():
            plan = TrainingPlan.objects.create(
                member=source.member,
                trainer=source.trainer,
                name=name,
                goal=source.goal,
                start_date=start_date,
                weeks_duration=source.weeks_duration,
                days_per_week=source.days_per_week,
                status='draft',
                level=source.level,
                notes=source.notes,
                numero_version=source.numero_version + 1,
                plan_origen=source,
                plantilla_origen=source.plantilla_origen,
                modo_ejecucion=source.modo_ejecucion,
                indice_bloque_actual=source.indice_bloque_actual,
            )
            for source_day in source.workout_days.order_by('order'):
                day = WorkoutDay.objects.create(
                    plan=plan,
                    name=source_day.name,
                    day_label=source_day.day_label,
                    day_of_week=source_day.day_of_week,
                    order=source_day.order,
                )
                for source_exercise in source_day.exercises.order_by('order'):
                    Exercise.objects.create(
                        workout_day=day,
                        catalogo_ejercicio=source_exercise.catalogo_ejercicio,
                        detalle_catalogo_asignado=source_exercise.detalle_catalogo_asignado,
                        imagen_referencia_url=source_exercise.imagen_referencia_url,
                        video_url=source_exercise.video_url,
                        name=source_exercise.name,
                        muscle_group=source_exercise.muscle_group,
                        exercise_type=source_exercise.exercise_type,
                        sets=source_exercise.sets,
                        reps_range=source_exercise.reps_range,
                        target_minutes=source_exercise.target_minutes,
                        duracion_trabajo_segundos=source_exercise.duracion_trabajo_segundos,
                        machine=source_exercise.machine,
                        weight_suggestion_kg=source_exercise.weight_suggestion_kg,
                        weight_suggestion_unit=source_exercise.weight_suggestion_unit,
                        rest_seconds=source_exercise.rest_seconds,
                        descanso_entre_ejercicios_segundos=source_exercise.descanso_entre_ejercicios_segundos,
                        technique_notes=source_exercise.technique_notes,
                        order=source_exercise.order,
                    )

        return Response(TrainingPlanSerializer(plan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='finish')
    def finish(self, request, pk=None):
        plan = self.get_object()
        plan.status = 'finished'
        plan.is_active = False
        plan.finished_at = timezone.now()
        plan.save(update_fields=['status', 'is_active', 'finished_at', 'end_date'])
        return Response(TrainingPlanSerializer(plan).data)

    @action(detail=True, methods=['post'], url_path='archive')
    def archive(self, request, pk=None):
        plan = self.get_object()
        plan.status = 'archived'
        plan.is_active = False
        plan.archived_at = timezone.now()
        plan.save(update_fields=['status', 'is_active', 'archived_at', 'end_date'])
        return Response(TrainingPlanSerializer(plan).data)


class WorkoutDayViewSet(viewsets.ModelViewSet):
    serializer_class = WorkoutDaySerializer

    def get_queryset(self):
        user = self.request.user
        plan_id = self.request.query_params.get('plan')
        if usa_contexto_cliente(self.request):
            assert_member_training_eligible(user.memberprofile)
            queryset = WorkoutDay.objects.filter(plan__member__user=user, plan__status='active')
            if plan_id:
                queryset = queryset.filter(plan_id=plan_id)
            return queryset
        queryset = WorkoutDay.objects.select_related('plan__member__trainer_asignado').all()
        if user.role == 'trainer' and not user.is_staff:
            queryset = queryset.filter(plan__member__trainer_asignado=user)
        elif not user.is_staff and tiene_perfil_administrador(user):
            trainer_profile = _get_administrator(user)
            queryset = queryset.filter(plan__member__trainer_asignado=trainer_profile)
        elif not user.is_staff:
            return queryset.none()
        if plan_id:
            queryset = queryset.filter(plan_id=plan_id)
        return queryset

    def perform_create(self, serializer):
        plan = serializer.validated_data['plan']
        assert_plan_editable(plan)
        user = self.request.user
        if not user.is_staff:
            trainer_profile = user if user.role == 'trainer' else _get_administrator(user)
            if plan.member.trainer_asignado_id != trainer_profile.id:
                raise PermissionDenied('Solo puedes editar días de clientes asignados.')
        serializer.save()

    def perform_update(self, serializer):
        assert_plan_editable(serializer.instance.plan)
        if (self.request.user.role == 'trainer'
                and serializer.validated_data.get('plan', serializer.instance.plan) != serializer.instance.plan):
            raise ValidationError({'plan': 'No puedes mover un día a otro plan.'})
        serializer.save()

    def perform_destroy(self, instance):
        assert_plan_editable(instance.plan)
        assert_member_training_eligible(instance.plan.member)
        instance.delete()

    @action(detail=True, methods=['post'], url_path='duplicate')
    def duplicate(self, request, pk=None):
        source = self.get_object()
        plan = source.plan
        assert_plan_editable(plan)
        self._assert_plan_editor_allowed(plan)
        assert_member_training_eligible(plan.member)

        serializer = DuplicateWorkoutDaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        target_weekday = data.get('day_of_week')
        if plan.modo_ejecucion == 'weekly':
            if not target_weekday:
                raise ValidationError({'day_of_week': 'Selecciona el día de la semana para la copia.'})
            if plan.workout_days.filter(day_of_week=target_weekday).exists():
                raise ValidationError({'day_of_week': 'Ya existe un bloque asignado para este día de la semana.'})
        else:
            target_weekday = None

        with transaction.atomic():
            duplicated = WorkoutDay.objects.create(
                plan=plan,
                name=data['name'],
                day_label=data['day_label'],
                day_of_week=target_weekday,
                order=(plan.workout_days.order_by('-order').values_list('order', flat=True).first() or 0) + 1,
            )
            for exercise in source.exercises.order_by('order'):
                Exercise.objects.create(
                    workout_day=duplicated,
                    catalogo_ejercicio=exercise.catalogo_ejercicio,
                    detalle_catalogo_asignado=exercise.detalle_catalogo_asignado,
                    imagen_referencia_url=exercise.imagen_referencia_url,
                    video_url=exercise.video_url,
                    name=exercise.name,
                    muscle_group=exercise.muscle_group,
                    exercise_type=exercise.exercise_type,
                    sets=exercise.sets,
                    reps_range=exercise.reps_range,
                    target_minutes=exercise.target_minutes,
                    duracion_trabajo_segundos=exercise.duracion_trabajo_segundos,
                    machine=exercise.machine,
                    weight_suggestion_kg=exercise.weight_suggestion_kg,
                    weight_suggestion_unit=exercise.weight_suggestion_unit,
                    rest_seconds=exercise.rest_seconds,
                    descanso_entre_ejercicios_segundos=exercise.descanso_entre_ejercicios_segundos,
                    technique_notes=exercise.technique_notes,
                    order=exercise.order,
                )
        return Response(WorkoutDaySerializer(duplicated).data, status=status.HTTP_201_CREATED)

    def _assert_plan_editor_allowed(self, plan):
        if self.request.user.is_staff:
            return
        trainer_profile = _get_administrator(self.request.user)
        if plan.member.trainer_asignado_id != trainer_profile.id:
            raise PermissionDenied('Solo puedes editar días de clientes asignados.')

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update') and getattr(self.request.user, 'role', None) == 'trainer':
            return [IsAuthenticated()]
        if self.action in ('create', 'update', 'partial_update', 'destroy', 'duplicate'):
            return [IsAuthenticated(), IsAdministrator()]
        return [IsAuthenticated()]


class GymMachineViewSet(viewsets.ModelViewSet):
    serializer_class = GymMachineSerializer
    pagination_class = CatalogPagination

    def get_queryset(self):
        queryset = GymMachine.objects.all()
        if self.request.query_params.get('base') == 'true':
            queryset = queryset.filter(es_catalogo_base=True)
        if usa_contexto_cliente(self.request):
            return queryset.filter(is_active=True)
        return queryset

    def get_permissions(self):
        return [IsAuthenticated()]

    def _validate_manager(self):
        user = self.request.user
        if not user.is_staff and not tiene_perfil_administrador(user):
            raise PermissionDenied('Solo trainers o staff pueden modificar máquinas del gimnasio.')

    def perform_create(self, serializer):
        self._validate_manager()
        serializer.save()

    def perform_update(self, serializer):
        self._validate_manager()
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        self._validate_manager()
        return super().destroy(request, *args, **kwargs)


class ExerciseViewSet(viewsets.ModelViewSet):
    serializer_class = ExerciseSerializer

    def get_queryset(self):
        user = self.request.user
        if usa_contexto_cliente(self.request):
            assert_member_training_eligible(user.memberprofile)
            return Exercise.objects.filter(
                workout_day__plan__member__user=user,
                workout_day__plan__status='active',
            )
        queryset = Exercise.objects.select_related('workout_day__plan__member__trainer_asignado').all()
        if user.role == 'trainer' and not user.is_staff:
            queryset = queryset.filter(workout_day__plan__member__trainer_asignado=user)
        elif not user.is_staff and tiene_perfil_administrador(user):
            trainer_profile = _get_administrator(user)
            queryset = queryset.filter(workout_day__plan__member__trainer_asignado=trainer_profile)
        elif not user.is_staff:
            return queryset.none()
        return queryset

    def perform_create(self, serializer):
        workout_day = serializer.validated_data['workout_day']
        assert_plan_editable(workout_day.plan)
        user = self.request.user
        if not user.is_staff:
            trainer_profile = user if user.role == 'trainer' else _get_administrator(user)
            if workout_day.plan.member.trainer_asignado_id != trainer_profile.id:
                raise PermissionDenied('Solo puedes editar ejercicios de clientes asignados.')
        serializer.save()

    def perform_update(self, serializer):
        assert_plan_editable(serializer.instance.workout_day.plan)
        if (self.request.user.role == 'trainer'
                and serializer.validated_data.get('workout_day', serializer.instance.workout_day) != serializer.instance.workout_day):
            raise ValidationError({'workout_day': 'No puedes mover un ejercicio a otro día.'})
        serializer.save()

    def perform_destroy(self, instance):
        assert_plan_editable(instance.workout_day.plan)
        assert_member_training_eligible(instance.workout_day.plan.member)
        instance.delete()

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update') and getattr(self.request.user, 'role', None) == 'trainer':
            return [IsAuthenticated()]
        if self.action in ('create', 'update', 'partial_update', 'destroy'):
            return [IsAuthenticated(), IsAdministrator()]
        return [IsAuthenticated()]


class PlantillaEntrenamientoViewSet(viewsets.ModelViewSet):
    serializer_class = PlantillaEntrenamientoSerializer
    pagination_class = PaginacionBibliotecaRutinas

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'create', 'update', 'partial_update', 'apply'):
            return [IsAuthenticated(), IsAdministradorOEntrenador()]
        return [IsAuthenticated(), IsAdministrator()]

    def _operador(self):
        user = self.request.user
        return user if user.role == 'trainer' and not user.is_staff else _get_administrator(user)

    def get_serializer_class(self):
        if self.action == 'list' and self.request.query_params.get('resumen') == '1':
            return PlantillaResumenSerializer
        return PlantillaEntrenamientoSerializer

    def get_queryset(self):
        trainer_profile = self._operador()
        resumen = self.action == 'list' and self.request.query_params.get('resumen') == '1'
        queryset = PlantillaEntrenamiento.objects.all()
        if resumen:
            search = (self.request.query_params.get('search') or '').strip()
            goal = self.request.query_params.get('goal')
            state = self.request.query_params.get('state')
            if search:
                matching_exercises = PlantillaEjercicio.objects.filter(
                    nombre__icontains=search,
                ).values('dia__plantilla_id')
                queryset = queryset.filter(
                    Q(nombre__icontains=search)
                    | Q(descripcion__icontains=search)
                    | Q(pk__in=matching_exercises)
                )
            if goal:
                queryset = queryset.filter(objetivo=goal)
            if state in {'active', 'inactive'}:
                queryset = queryset.filter(esta_activa=state == 'active')
            queryset = queryset.annotate(
                dias_count=Count('dias', distinct=True),
                ejercicios_count=Count('dias__ejercicios', distinct=True),
            )
        else:
            queryset = queryset.prefetch_related(
                'dias__ejercicios__catalogo_ejercicio',
                'dias__ejercicios__maquina',
            )
        filtro_clientes = Q(planes_asignados__status__in=['active', 'scheduled'])
        if not self.request.user.is_staff:
            filtro_clientes &= Q(planes_asignados__member__trainer_asignado=self.request.user)
        queryset = queryset.annotate(
            clientes_vigentes=Count(
                'planes_asignados__member',
                filter=filtro_clientes,
                distinct=True,
            ),
        )
        if self.request.user.is_staff:
            return queryset.order_by('nombre', 'id')
        return queryset.filter(Q(trainer=trainer_profile) | Q(es_compartida=True)).order_by('nombre', 'id')

    def _assert_can_edit(self, plantilla):
        if not self.request.user.is_staff and plantilla.trainer_id != self._operador().id:
            raise PermissionDenied('Solo puedes editar tus propias plantillas.')

    def perform_create(self, serializer):
        if self.request.user.role == 'trainer':
            serializer.save(trainer=self._operador(), es_compartida=True)
        else:
            serializer.save(trainer=self._operador())

    def perform_update(self, serializer):
        self._assert_can_edit(serializer.instance)
        if self.request.user.role == 'trainer':
            serializer.save(trainer=self._operador(), es_compartida=True)
        else:
            serializer.save(trainer=self._operador())

    def perform_destroy(self, instance):
        raise ValidationError({'detail': 'Desactiva la rutina para conservar sus asignaciones e historial.'})

    @action(detail=True, methods=['get'], url_path='clientes')
    def clientes(self, request, pk=None):
        plantilla = self.get_object()
        historial = request.query_params.get('historial') == '1'
        estados = ['finished', 'archived'] if historial else ['active', 'scheduled']
        planes = TrainingPlan.objects.filter(
            plantilla_origen=plantilla, status__in=estados,
        ).select_related('member__user').order_by('-start_date', '-id')
        pagina = self.paginate_queryset(planes)
        if pagina is not None:
            return self.get_paginated_response(TrainingPlanSerializer(pagina, many=True).data)
        return Response(TrainingPlanSerializer(planes, many=True).data)

    @action(detail=True, methods=['post'], url_path='refresh-from-plan')
    def refresh_from_plan(self, request, pk=None):
        plantilla = self.get_object()
        self._assert_can_edit(plantilla)
        trainer_profile = _get_administrator(request.user)
        plan_id = request.data.get('plan_id')
        if not plan_id:
            raise ValidationError({'plan_id': 'Este campo es requerido.'})

        try:
            plan = TrainingPlan.objects.select_related('member__trainer_asignado').prefetch_related(
                'workout_days__exercises'
            ).get(id=plan_id)
        except TrainingPlan.DoesNotExist as exc:
            raise ValidationError({'plan_id': 'Plan no encontrado.'}) from exc

        if not request.user.is_staff and plan.member.trainer_asignado_id != trainer_profile.id:
            raise PermissionDenied('Solo puedes refrescar plantillas desde clientes asignados.')

        with transaction.atomic():
            plantilla.objetivo = plan.goal
            plantilla.dias_por_semana_sugeridos = plan.days_per_week
            plantilla.save(update_fields=['objetivo', 'dias_por_semana_sugeridos'])
            plantilla.dias.all().delete()

            for day in plan.workout_days.order_by('order'):
                template_day = PlantillaDiaEntrenamiento.objects.create(
                    plantilla=plantilla,
                    nombre=day.name,
                    etiqueta_dia=day.day_label,
                    dia_semana=day.day_of_week if plan.modo_ejecucion == 'weekly' else None,
                    orden=day.order,
                )
                for exercise in day.exercises.order_by('order'):
                    PlantillaEjercicio.objects.create(
                        dia=template_day,
                        catalogo_ejercicio=exercise.catalogo_ejercicio,
                        imagen_referencia_url=exercise.imagen_referencia_url,
                        url_video=exercise.video_url,
                        maquina=exercise.machine,
                        nombre=exercise.name,
                        grupo_muscular=exercise.muscle_group,
                        tipo_ejercicio=exercise.exercise_type,
                        series=exercise.sets,
                        rango_repeticiones=exercise.reps_range,
                        minutos_objetivo=exercise.target_minutes,
                        duracion_trabajo_segundos=exercise.duracion_trabajo_segundos,
                        peso_sugerido_kg=exercise.weight_suggestion_kg,
                        unidad_peso_sugerido=exercise.weight_suggestion_unit,
                        descanso_segundos=exercise.rest_seconds,
                        descanso_entre_ejercicios_segundos=exercise.descanso_entre_ejercicios_segundos,
                        notas_tecnicas=exercise.technique_notes,
                        orden=exercise.order,
                    )

        return Response(PlantillaEntrenamientoSerializer(plantilla).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='apply')
    def apply(self, request, pk=None):
        plantilla = self.get_object()
        if not plantilla.esta_activa:
            raise ValidationError({'plantilla': 'La rutina está desactivada y no admite nuevas asignaciones.'})
        trainer_profile = self._operador()
        member_id = request.data.get('member_id')
        start_date_value = request.data.get('start_date')
        if not member_id:
            raise ValidationError({'member_id': 'Este campo es requerido.'})

        from users.models import MemberProfile
        try:
            member = MemberProfile.objects.get(id=member_id)
        except MemberProfile.DoesNotExist as exc:
            raise ValidationError({'member_id': 'Miembro no encontrado.'}) from exc

        if not request.user.is_staff and member.trainer_asignado_id != trainer_profile.id:
            raise PermissionDenied('Solo puedes aplicar plantillas a clientes asignados.')
        assert_member_training_eligible(member)

        if start_date_value:
            try:
                start_date_parsed = date.fromisoformat(start_date_value)
            except ValueError as exc:
                raise ValidationError({'start_date': 'Fecha inválida.'}) from exc
        else:
            start_date_parsed = date.today()

        with transaction.atomic():
            plan = TrainingPlan.objects.create(
                member=member,
                trainer=trainer_profile,
                name=f'{plantilla.nombre} — {member.user.first_name}',
                plantilla_origen=plantilla,
                goal=plantilla.objetivo,
                start_date=start_date_parsed,
                weeks_duration=8,
                days_per_week=plantilla.dias_por_semana_sugeridos,
                status='draft',
                is_active=False,
                modo_ejecucion=plantilla.modo_ejecucion,
            )

            for index, template_day in enumerate(plantilla.dias.order_by('orden')):
                day = WorkoutDay.objects.create(
                    plan=plan,
                    name=template_day.nombre,
                    day_label=template_day.etiqueta_dia,
                    day_of_week=template_day.dia_semana if plantilla.modo_ejecucion == 'weekly' else None,
                    order=template_day.orden,
                )
                for template_exercise in template_day.ejercicios.order_by('orden'):
                    Exercise.objects.create(
                        workout_day=day,
                        catalogo_ejercicio=template_exercise.catalogo_ejercicio,
                        imagen_referencia_url=template_exercise.imagen_referencia_url,
                        video_url=template_exercise.url_video,
                        machine=template_exercise.maquina,
                        name=template_exercise.nombre,
                        muscle_group=template_exercise.grupo_muscular,
                        exercise_type=template_exercise.tipo_ejercicio,
                        sets=template_exercise.series,
                        reps_range=template_exercise.rango_repeticiones,
                        target_minutes=template_exercise.minutos_objetivo,
                        duracion_trabajo_segundos=template_exercise.duracion_trabajo_segundos,
                        weight_suggestion_kg=template_exercise.peso_sugerido_kg,
                        weight_suggestion_unit=template_exercise.unidad_peso_sugerido,
                        rest_seconds=template_exercise.descanso_segundos,
                        descanso_entre_ejercicios_segundos=template_exercise.descanso_entre_ejercicios_segundos,
                        technique_notes=template_exercise.notas_tecnicas,
                        order=template_exercise.orden,
                    )

        return Response(TrainingPlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class CatalogoEjercicioViewSet(viewsets.ModelViewSet):
    serializer_class = CatalogoEjercicioSerializer
    pagination_class = PaginacionCatalogoEjercicios
    filter_backends = []

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'create'):
            return [IsAuthenticated(), IsAdministradorOEntrenador()]
        return [IsAuthenticated(), IsAdministrator()]

    def get_queryset(self):
        queryset = CatalogoEjercicio.objects.all()
        if self.action == 'list' and (self.request.user.role == 'trainer' or self.request.query_params.get('incluir_inactivos') != '1'):
            queryset = queryset.filter(esta_activo=True)
        if self.action == 'retrieve' and self.request.user.role == 'trainer':
            queryset = queryset.filter(esta_activo=True)
        if self.request.query_params.get('base') == 'true':
            queryset = queryset.filter(es_catalogo_base=True)
        search = (self.request.query_params.get('search') or '').strip()
        for field in ('categoria', 'equipo', 'parte_cuerpo'):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        if search:
            queryset = queryset.filter(Q(nombre__icontains=search) | Q(musculo_objetivo__icontains=search))
        orden = self.request.query_params.get('ordering', 'nombre')
        campo = orden.lstrip('-')
        campos_ordenables = ('nombre', 'musculo_objetivo', 'equipo', 'esta_activo')
        if campo not in campos_ordenables or orden not in (campo, f'-{campo}'):
            orden = 'nombre'
        return queryset.order_by(orden, 'nombre', 'id')

    def perform_create(self, serializer):
        from uuid import uuid4

        serializer.save(identificador_origen=f'manual:{uuid4().hex}')

    def perform_destroy(self, instance):
        raise ValidationError({'ejercicio': 'Desactiva el ejercicio para conservar las rutinas y el historial.'})
