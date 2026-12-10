import pytest
from rest_framework import status
from rest_framework.test import APIClient


@pytest.fixture
def trainer_profile(db):
    from django.contrib.auth import get_user_model
    return get_user_model().objects.create_user(
        username='entrenador_real_prueba', email='entrenador-real@example.invalid', role='trainer',
    )


@pytest.fixture
def trainer_client(trainer_profile):
    cliente = APIClient()
    cliente.force_authenticate(user=trainer_profile)
    return cliente


@pytest.mark.django_db
class TestTrainerClients:
    def test_trainer_cannot_activate_member(self, trainer_client, trainer_profile, membership_plan):
        from billing.models import MemberSubscription, PaymentRecord, PaymentSchedule
        from django.contrib.auth import get_user_model

        member_user = get_user_model().objects.create_user(
            username='cliente_por_activar',
            email='cliente-por-activar@test.com',
            password='member123!',
            role='member',
        )
        member = member_user.memberprofile
        member.trainer_asignado = trainer_profile
        member.is_active = False
        member.save(update_fields=['trainer_asignado', 'is_active'])

        response = trainer_client.post(f'/api/members/{member.id}/activate/', {
            'plan_id': membership_plan.id,
            'agreed_price': '64.90',
        })

        assert response.status_code == status.HTTP_403_FORBIDDEN
        member.refresh_from_db()

        assert member.is_active is False
        assert member.membership_plan_id is None
        assert not MemberSubscription.objects.filter(member=member).exists()
        assert not PaymentSchedule.objects.filter(member=member).exists()
        assert not PaymentRecord.objects.filter(schedule__member=member).exists()

    def test_trainer_cannot_assign_self_to_unassigned_member(self, trainer_client, membership_plan):
        from django.contrib.auth import get_user_model
        from users.models import MemberProfile

        user_model = get_user_model()
        member_user = user_model.objects.create_user(
            username='cliente_libre',
            email='cliente-libre@test.com',
            password='member123!',
            role='member',
        )
        member = member_user.memberprofile
        member.membership_plan = membership_plan
        member.is_active = True
        member.save(update_fields=['membership_plan', 'is_active'])

        response = trainer_client.post(f'/api/members/{member.id}/assign-administrator/')

        assert response.status_code == status.HTTP_403_FORBIDDEN
        member.refresh_from_db()
        assert member.trainer_asignado is None

    def test_trainer_only_lists_assigned_clients_even_with_unassigned_filter(self, trainer_client, trainer_profile, member_profile, membership_plan):
        from django.contrib.auth import get_user_model

        free_user = get_user_model().objects.create_user(
            username='cliente_pendiente_trainer',
            email='cliente-pendiente-trainer@test.com',
            password='member123!',
            role='member',
        )
        free_member = free_user.memberprofile
        free_member.membership_plan = membership_plan
        free_member.is_active = True
        free_member.save(update_fields=['membership_plan', 'is_active'])

        response = trainer_client.get('/api/entrenador/clientes/?assignment=unassigned')

        assert response.status_code == status.HTTP_200_OK
        results = response.data.get('results', response.data)
        ids = {item['id'] for item in results}
        assert free_member.id not in ids
        assert member_profile.id in ids

    def test_trainer_available_members_excludes_other_trainer_clients(self, trainer_client, trainer_profile, member_profile, membership_plan):
        from django.contrib.auth import get_user_model

        other_trainer_user = get_user_model().objects.create_user(
            username='trainer_otro_available',
            email='trainer-otro-available@test.com',
            password='trainer123!',
            role='trainer',
        )
        other_trainer = other_trainer_user

        free_user = get_user_model().objects.create_user(
            username='cliente_available_libre',
            email='cliente-available-libre@test.com',
            password='member123!',
            role='member',
        )
        free_member = free_user.memberprofile
        free_member.membership_plan = membership_plan
        free_member.is_active = True
        free_member.save(update_fields=['membership_plan', 'is_active'])

        other_user = get_user_model().objects.create_user(
            username='cliente_available_oculto',
            email='cliente-available-oculto@test.com',
            password='member123!',
            role='member',
        )
        other_member = other_user.memberprofile
        other_member.trainer_asignado = other_trainer
        other_member.membership_plan = membership_plan
        other_member.is_active = True
        other_member.save(update_fields=['trainer_asignado', 'membership_plan', 'is_active'])

        response = trainer_client.get('/api/entrenador/clientes/?assignment=available')

        assert response.status_code == status.HTTP_200_OK
        results = response.data.get('results', response.data)
        ids = {item['id'] for item in results}
        assert member_profile.id in ids
        assert free_member.id not in ids
        assert other_member.id not in ids

    def test_trainer_only_sees_assigned_members_plans(self, trainer_client, member_profile, trainer_profile, membership_plan):
        from datetime import date
        from django.contrib.auth import get_user_model
        from users.models import MemberProfile
        from plans.models import TrainingPlan
        from billing.models import MembershipPlan

        TrainingPlan.objects.create(
            member=member_profile,
            trainer=trainer_profile,
            name='Plan visible',
            goal='muscle_gain',
            start_date=date.today(),
            weeks_duration=8,
            days_per_week=3,
            is_active=True,
        )

        other_user = get_user_model().objects.create_user(
            username='cliente_otro_trainer',
            email='cliente-otro-trainer@test.com',
            password='member123!',
            role='member',
        )
        other_membership = MembershipPlan.objects.create(
            name='Plan externo trainer',
            description='Plan',
            price=60.00,
        )
        other_member = other_user.memberprofile
        other_member.membership_plan = other_membership
        other_member.is_active = True
        other_member.save(update_fields=['membership_plan', 'is_active'])
        TrainingPlan.objects.create(
            member=other_member,
            trainer=trainer_profile,
            name='Plan oculto',
            goal='fat_loss',
            start_date=date.today(),
            weeks_duration=6,
            days_per_week=4,
            is_active=True,
        )

        response = trainer_client.get('/api/plans/')

        assert response.status_code == status.HTTP_200_OK
        results = response.data.get('results', response.data)
        assert all(plan['member'] == member_profile.id for plan in results)

    def test_trainer_only_sees_assigned_members_nutrition(self, trainer_client, training_plan, trainer_profile, membership_plan):
        from django.contrib.auth import get_user_model
        from users.models import MemberProfile
        from plans.models import TrainingPlan
        from nutrition.models import NutritionProfile
        from billing.models import MembershipPlan

        NutritionProfile.objects.create(
            training_plan=training_plan,
            goal_type='muscle_gain',
            calorie_range_min=2200,
            calorie_range_max=2600,
        )

        other_user = get_user_model().objects.create_user(
            username='cliente_nutri_oculto',
            email='cliente-nutri-oculto@test.com',
            password='member123!',
            role='member',
        )
        other_membership = MembershipPlan.objects.create(
            name='Plan nutri externo',
            description='Plan',
            price=65.00,
        )
        other_member = other_user.memberprofile
        other_member.membership_plan = other_membership
        other_member.is_active = True
        other_member.save(update_fields=['membership_plan', 'is_active'])
        other_plan = TrainingPlan.objects.create(
            member=other_member,
            trainer=trainer_profile,
            name='Plan oculto nutricion',
            goal='fat_loss',
            start_date=training_plan.start_date,
            weeks_duration=8,
            days_per_week=3,
            is_active=True,
        )
        NutritionProfile.objects.create(
            training_plan=other_plan,
            goal_type='fat_loss',
            calorie_range_min=1700,
            calorie_range_max=2000,
        )

        response = trainer_client.get('/api/nutrition-profiles/')

        assert response.status_code == status.HTTP_200_OK
        results = response.data.get('results', response.data)
        assert [profile['training_plan'] for profile in results] == [training_plan.id]

    def test_filtros_administrativos_no_exponen_clientes_al_entrenador(self, trainer_client, trainer_profile, membership_plan):
        from datetime import date
        from django.contrib.auth import get_user_model
        from plans.models import TrainingPlan

        member_user = get_user_model().objects.create_user(
            username='cliente_sin_plan',
            email='cliente-sin-plan@test.com',
            password='member123!',
            role='member',
        )
        member = member_user.memberprofile
        member.trainer_asignado = trainer_profile
        member.membership_plan = membership_plan
        member.is_active = True
        member.save(update_fields=['trainer_asignado', 'membership_plan', 'is_active'])

        response = trainer_client.get('/api/members/?prescription_status=sin_plan')

        assert response.status_code == status.HTTP_200_OK
        assert response.data['results'] == []

        TrainingPlan.objects.create(
            member=member,
            trainer=trainer_profile,
            name='Plan incompleto',
            goal='muscle_gain',
            start_date=date.today(),
            weeks_duration=8,
            days_per_week=3,
            is_active=True,
        )

        response = trainer_client.get('/api/members/?prescription_status=incompleta')

        assert response.status_code == status.HTTP_200_OK
        assert response.data['results'] == []
