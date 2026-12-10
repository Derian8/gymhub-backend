from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework import status


def crear_suscripcion_vigente(member, trainer, plan):
    from billing.models import MemberSubscription

    return MemberSubscription.objects.create(
        member=member,
        trainer=trainer,
        plan=plan,
        membership_name=plan.name,
        agreed_price=plan.price,
        start_date=date.today() - timedelta(days=10),
        next_billing_date=date.today() + timedelta(days=20),
        recurrence_type='monthly',
        grace_period_days=7,
        is_active=True,
        status='active',
        current_period_start=date.today() - timedelta(days=10),
        current_period_end=date.today() + timedelta(days=20),
    )


def crear_plantilla(trainer):
    from plans.models import PlantillaDiaEntrenamiento, PlantillaEjercicio, PlantillaEntrenamiento

    plantilla = PlantillaEntrenamiento.objects.create(
        trainer=trainer,
        nombre='Rutina base rápida',
        objetivo='general',
        dias_por_semana_sugeridos=3,
        modo_ejecucion='cycle',
    )
    dia = PlantillaDiaEntrenamiento.objects.create(
        plantilla=plantilla,
        nombre='Cuerpo completo',
        etiqueta_dia='A',
        orden=0,
    )
    PlantillaEjercicio.objects.create(
        dia=dia,
        nombre='Sentadilla goblet',
        grupo_muscular='legs',
        tipo_ejercicio='strength',
        series=3,
        rango_repeticiones='10-12',
        descanso_segundos=60,
        orden=0,
    )
    return plantilla


@pytest.mark.django_db
class TestAdminDashboardOperations:
    def test_future_pending_payment_keeps_client_current(
        self, admin_client, trainer_client, member_profile, trainer_profile, membership_plan,
    ):
        from billing.models import PaymentRecord, PaymentSchedule

        subscription = crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        schedule = PaymentSchedule.objects.create(
            member=member_profile,
            subscription=subscription,
            plan=membership_plan,
            due_date=date.today() + timedelta(days=5),
            period_start=date.today() + timedelta(days=20),
            period_end=date.today() + timedelta(days=50),
            is_active=True,
        )
        PaymentRecord.objects.create(schedule=schedule, amount=Decimal('25000'), status='pending')

        response = admin_client.get('/api/admin/dashboard/')

        assert response.status_code == status.HTTP_200_OK
        assert response.data['commercial']['current_clients'] == 1
        assert response.data['commercial']['due_soon_count'] == 1
        assert response.data['training']['without_routine_count'] == 1
        assert trainer_client.get('/api/admin/dashboard/').status_code == status.HTTP_200_OK

    def test_cobro_vencido_se_muestra_sin_bloquear_membresia_vigente(
        self, admin_client, member_profile, trainer_profile, membership_plan,
    ):
        from billing.models import PaymentRecord, PaymentSchedule

        subscription = crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        schedule = PaymentSchedule.objects.create(
            member=member_profile,
            subscription=subscription,
            plan=membership_plan,
            due_date=date.today() - timedelta(days=2),
            period_start=date.today() - timedelta(days=30),
            period_end=date.today(),
            is_active=True,
        )
        PaymentRecord.objects.create(schedule=schedule, amount=Decimal('25000'), status='late')

        response = admin_client.get('/api/admin/dashboard/')

        assert response.data['commercial']['current_clients'] == 1
        assert response.data['commercial']['overdue_count'] == 1
        assert response.data['payments']['overdue'][0]['member_id'] == member_profile.id

    def test_cobro_pendiente_vencido_no_bloquea_membresia_vigente(
        self, admin_client, member_profile, trainer_profile, membership_plan,
    ):
        from billing.models import PaymentRecord, PaymentSchedule

        subscription = crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        schedule = PaymentSchedule.objects.create(
            member=member_profile,
            subscription=subscription,
            plan=membership_plan,
            due_date=date.today() - timedelta(days=1),
            grace_period_days=7,
            is_active=True,
        )
        PaymentRecord.objects.create(schedule=schedule, amount=Decimal('25000'), status='pending')

        response = admin_client.get('/api/admin/dashboard/')

        assert response.data['commercial']['current_clients'] == 1
        assert response.data['commercial']['overdue_count'] == 1


@pytest.mark.django_db
class TestQuickRoutineAssignment:
    def test_admin_lists_all_plan_statuses_as_reusable_sources(
        self, admin_client, member_profile, trainer_profile,
    ):
        from plans.models import TrainingPlan

        statuses = ('draft', 'active', 'scheduled', 'finished', 'archived')
        plans = [TrainingPlan.objects.create(
            member=member_profile,
            trainer=trainer_profile,
            name=f'Fuente {plan_status}',
            goal='general',
            start_date=date.today(),
            weeks_duration=8,
            days_per_week=3,
            status=plan_status,
            is_active=plan_status == 'active',
        ) for plan_status in statuses]

        response = admin_client.get('/api/plans/reusable-sources/?page=1')

        assert response.status_code == status.HTTP_200_OK
        returned_ids = {item['id'] for item in response.data['results']}
        assert {plan.id for plan in plans}.issubset(returned_ids)

    def test_admin_publishes_existing_client_draft_without_copying_it(
        self, admin_client, member_profile, trainer_profile, membership_plan,
    ):
        from plans.models import Exercise, TrainingPlan, WorkoutDay

        crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        draft = TrainingPlan.objects.create(
            member=member_profile,
            trainer=trainer_profile,
            name='Plan creado independientemente',
            goal='muscle_gain',
            start_date=date.today(),
            weeks_duration=8,
            days_per_week=3,
            status='draft',
            is_active=False,
        )
        day = WorkoutDay.objects.create(
            plan=draft, name='Día personalizado', day_label='A', order=0,
        )
        exercise = Exercise.objects.create(
            workout_day=day,
            name='Ejercicio personalizado',
            muscle_group='legs',
            imagen_referencia_url='https://example.invalid/demostracion.jpg',
            sets=5,
            reps_range='5-8',
            rest_seconds=120,
            order=0,
        )

        response = admin_client.post('/api/plans/assign-template/', {
            'source_type': 'draft',
            'plan_id': draft.id,
            'member_id': member_profile.id,
            'trainer_id': trainer_profile.id,
            'start_date': date.today().isoformat(),
            'weeks_duration': 6,
            'confirm_trainer_change': False,
        }, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        draft.refresh_from_db()
        exercise.refresh_from_db()
        assert response.data['id'] == draft.id
        assert draft.status == 'active'
        assert draft.weeks_duration == 6
        assert draft.end_date == date.today() + timedelta(weeks=6)
        assert exercise.name == 'Ejercicio personalizado'

    def test_asignacion_rechaza_borrador_sin_demostracion(
        self, admin_client, member_profile, trainer_profile, membership_plan,
    ):
        from plans.models import Exercise, TrainingPlan, WorkoutDay

        crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        draft = TrainingPlan.objects.create(
            member=member_profile, trainer=trainer_profile, name='Borrador',
            start_date=date.today(), status='draft', is_active=False,
        )
        dia = WorkoutDay.objects.create(plan=draft, name='Día', day_label='A', day_of_week='mon')
        Exercise.objects.create(workout_day=dia, name='Ejercicio', muscle_group='legs', sets=4, reps_range='8-10')
        respuesta = admin_client.post('/api/plans/assign-template/', {
            'source_type': 'draft', 'plan_id': draft.id, 'member_id': member_profile.id,
            'trainer_id': trainer_profile.id, 'start_date': date.today().isoformat(),
            'weeks_duration': 6,
        }, format='json')
        assert respuesta.status_code == 400
        draft.refresh_from_db()
        assert draft.status == 'draft'

    def test_admin_copies_finished_plan_without_copying_execution_history(
        self, admin_client, member_profile, trainer_profile, membership_plan,
    ):
        from plans.models import Exercise, TrainingPlan, WorkoutDay

        crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        source = TrainingPlan.objects.create(
            member=member_profile,
            trainer=trainer_profile,
            name='Plan histórico de fuerza',
            goal='muscle_gain',
            start_date=date.today() - timedelta(weeks=8),
            weeks_duration=8,
            days_per_week=3,
            status='finished',
            is_active=False,
            finished_at=timezone.now(),
        )
        day = WorkoutDay.objects.create(plan=source, name='Día histórico', day_label='A', order=0)
        Exercise.objects.create(
            workout_day=day,
            name='Press histórico',
            muscle_group='chest',
            sets=4,
            reps_range='8-10',
            rest_seconds=90,
            order=0,
        )

        response = admin_client.post('/api/plans/assign-template/', {
            'source_type': 'plan',
            'plan_id': source.id,
            'member_id': member_profile.id,
            'trainer_id': trainer_profile.id,
            'start_date': date.today().isoformat(),
            'weeks_duration': 8,
            'confirm_trainer_change': False,
        }, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        copied = TrainingPlan.objects.get(id=response.data['id'])
        assert copied.id != source.id
        assert copied.plan_origen_id == source.id
        assert copied.status == 'active'
        assert source.status == 'finished'
        assert copied.workout_days.first().exercises.first().name == 'Press histórico'

    def test_admin_copies_finished_plan_from_another_client(
        self, admin_client, member_profile, trainer_profile, membership_plan,
    ):
        from django.contrib.auth import get_user_model
        from plans.models import Exercise, TrainingPlan, WorkoutDay
        from users.models import MemberProfile

        User = get_user_model()
        target_user = User.objects.create_user(
            username='target_client',
            email='target-client@test.com',
            password='member123!',
            role='member',
            first_name='Cliente',
            last_name='Destino',
        )
        target = MemberProfile.objects.get(user=target_user)
        target.trainer_asignado = trainer_profile
        target.membership_plan = membership_plan
        target.is_active = True
        target.save(update_fields=['trainer_asignado', 'membership_plan', 'is_active'])
        crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        crear_suscripcion_vigente(target, trainer_profile, membership_plan)
        source = TrainingPlan.objects.create(
            member=member_profile,
            trainer=trainer_profile,
            name='Plan de otro cliente',
            goal='endurance',
            start_date=date.today() - timedelta(weeks=8),
            weeks_duration=8,
            days_per_week=3,
            status='finished',
            is_active=False,
        )
        day = WorkoutDay.objects.create(plan=source, name='Día compartible', day_label='A', order=0)
        Exercise.objects.create(
            workout_day=day,
            name='Circuito base',
            muscle_group='full_body',
            sets=3,
            reps_range='10-12',
            rest_seconds=60,
            order=0,
        )

        response = admin_client.post('/api/plans/assign-template/', {
            'source_type': 'plan',
            'plan_id': source.id,
            'member_id': target.id,
            'trainer_id': trainer_profile.id,
            'start_date': date.today().isoformat(),
            'weeks_duration': 8,
            'confirm_trainer_change': False,
        }, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        copied = TrainingPlan.objects.get(id=response.data['id'])
        assert copied.member_id == target.id
        assert copied.trainer_id == trainer_profile.id
        assert copied.plan_origen_id == source.id
        assert copied.goal == source.goal
        assert copied.workout_days.first().exercises.first().name == 'Circuito base'
        source.refresh_from_db()
        assert source.status == 'finished'

    def test_admin_publishes_template_for_client_without_routine(
        self, admin_client, member_profile, trainer_profile, membership_plan,
    ):
        from plans.models import GymMachine, TrainingPlan

        crear_suscripcion_vigente(member_profile, trainer_profile, membership_plan)
        plantilla = crear_plantilla(trainer_profile)
        maquina = GymMachine.objects.create(name='Máquina de asignación')
        ejercicio_plantilla = plantilla.dias.first().ejercicios.first()
        ejercicio_plantilla.maquina = maquina
        ejercicio_plantilla.url_video = 'https://www.youtube.com/watch?v=abc123def45'
        ejercicio_plantilla.save(update_fields=['maquina', 'url_video'])

        response = admin_client.post('/api/plans/assign-template/', {
            'member_id': member_profile.id,
            'trainer_id': trainer_profile.id,
            'template_id': plantilla.id,
            'start_date': date.today().isoformat(),
            'weeks_duration': 6,
            'confirm_trainer_change': False,
        }, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        plan = TrainingPlan.objects.get(id=response.data['id'])
        assert plan.status == 'active'
        assert plan.publicado_en is not None
        assert plan.workout_days.first().exercises.count() == 1
        ejercicio = plan.workout_days.first().exercises.first()
        assert ejercicio.machine_id == maquina.id
        assert ejercicio.video_url == ejercicio_plantilla.url_video
        assert plan.end_date == date.today() + timedelta(weeks=6)

    def test_ending_plan_schedules_replacement_and_daily_task_activates_it(
        self, admin_client, training_plan, trainer_profile, membership_plan,
    ):
        from plans.models import TrainingPlan
        from plans.tasks import activar_planes_programados

        member = training_plan.member
        crear_suscripcion_vigente(member, trainer_profile, membership_plan)
        training_plan.end_date = date.today() + timedelta(days=5)
        training_plan.save(update_fields=['end_date'])
        plantilla = crear_plantilla(trainer_profile)
        start_date = training_plan.end_date + timedelta(days=1)

        response = admin_client.post('/api/plans/assign-template/', {
            'member_id': member.id,
            'trainer_id': trainer_profile.id,
            'template_id': plantilla.id,
            'start_date': start_date.isoformat(),
            'weeks_duration': 8,
            'confirm_trainer_change': False,
        }, format='json')

        assert response.status_code == status.HTTP_201_CREATED
        replacement = TrainingPlan.objects.get(id=response.data['id'])
        assert replacement.status == 'scheduled'
        assert training_plan.status == 'active'

        result = activar_planes_programados(start_date)

        replacement.refresh_from_db()
        training_plan.refresh_from_db()
        assert result['activated'] == 1
        assert replacement.status == 'active'
        assert training_plan.status == 'finished'

    def test_blocked_client_cannot_receive_published_template(
        self, admin_client, member_profile, trainer_profile,
    ):
        plantilla = crear_plantilla(trainer_profile)

        response = admin_client.post('/api/plans/assign-template/', {
            'member_id': member_profile.id,
            'trainer_id': trainer_profile.id,
            'template_id': plantilla.id,
            'start_date': date.today().isoformat(),
            'weeks_duration': 8,
            'confirm_trainer_change': False,
        }, format='json')

        assert response.status_code == status.HTTP_403_FORBIDDEN
