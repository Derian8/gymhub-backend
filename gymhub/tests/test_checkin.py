"""
test_checkin.py — Tests del endpoint POST /api/attendance/check-in/
"""
import pytest
from datetime import date, timedelta
from rest_framework import status


def create_active_subscription(member_profile, membership_plan, **overrides):
    from billing.models import MemberSubscription

    member_profile.is_active = True
    member_profile.save(update_fields=['is_active'])
    values = {
        'member': member_profile,
        'plan': membership_plan,
        'membership_name': membership_plan.name,
        'trainer': member_profile.trainer_asignado,
        'agreed_price': membership_plan.price,
        'start_date': date.today() - timedelta(days=5),
        'next_billing_date': date.today() + timedelta(days=25),
        'recurrence_type': 'monthly',
        'grace_period_days': 7,
        'auto_generate_next': True,
        'is_active': True,
        'status': 'active',
        'current_period_start': date.today() - timedelta(days=5),
        'current_period_end': date.today() + timedelta(days=24),
    }
    values.update(overrides)
    return MemberSubscription.objects.create(**values)


@pytest.mark.django_db
class TestCheckIn:
    def test_member_cannot_create_attendance_through_generic_crud(
        self, member_client, member_profile
    ):
        resp = member_client.post('/api/attendance/', {'member': member_profile.id})

        assert resp.status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    def test_membresia_vigente_sin_asistencia_no_habilita_rutina(self, member_client, member_profile, membership_plan):
        """La vigencia por sí sola no reemplaza la asistencia diaria."""
        create_active_subscription(member_profile, membership_plan)
        resp = member_client.post('/api/member/ver-rutina/', {})
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        assert resp.data['reason'] == 'asistencia_requerida'

    def test_checkin_with_overdue_payment_returns_403(self, member_client, member_profile, membership_plan):
        """Miembro con mora > PAYMENT_GRACE_DAYS+7 → 403."""
        from billing.models import PaymentSchedule, PaymentRecord
        create_active_subscription(
            member_profile,
            membership_plan,
            status='expired',
            current_period_end=date.today() - timedelta(days=35),
        )
        # Crear pago muy vencido (35 días > 7+7=14 días)
        schedule = PaymentSchedule.objects.create(
            member=member_profile,
            plan=membership_plan,
            due_date=date.today() - timedelta(days=35),
            grace_period_days=7,
            is_active=True,
        )
        PaymentRecord.objects.create(
            schedule=schedule,
            amount=50.00,
            status='pending',  # pending pero muy vencido
        )

        resp = member_client.post('/api/member/ver-rutina/', {})
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        assert resp.data['blocked'] is True
        assert resp.data['reason'] == 'member_inactive'
        assert 'days_overdue' in resp.data

    def test_membresia_vencida_no_habilita_rutina_durante_gracia(self, member_client, member_profile, membership_plan):
        """Una membresía vencida no habilita el entrenamiento sin pago vigente."""
        from billing.models import PaymentSchedule, PaymentRecord
        create_active_subscription(
            member_profile,
            membership_plan,
            status='expired',
            current_period_end=date.today() - timedelta(days=5),
        )
        # 5 días de mora, grace_period = 7 días → dentro del grace
        schedule = PaymentSchedule.objects.create(
            member=member_profile,
            plan=membership_plan,
            due_date=date.today() - timedelta(days=5),
            grace_period_days=7,
            is_active=True,
        )
        PaymentRecord.objects.create(
            schedule=schedule,
            amount=50.00,
            status='pending',
        )

        resp = member_client.post('/api/member/ver-rutina/', {})
        assert resp.status_code == status.HTTP_403_FORBIDDEN
        assert resp.data['reason'] == 'payment_overdue'

    def test_admin_override_creates_manual_attendance(self, admin_client, trainer_profile, member_profile, membership_plan):
        """
        Trainer con trainer_override=True → 201 con is_manual_override=True.
        """
        from billing.models import PaymentSchedule, PaymentRecord
        # Crear pago vencido
        schedule = PaymentSchedule.objects.create(
            member=member_profile,
            plan=membership_plan,
            due_date=date.today() - timedelta(days=35),
            grace_period_days=7,
            is_active=True,
        )
        PaymentRecord.objects.create(
            schedule=schedule, amount=50.00, status='late',
        )

        resp = admin_client.post('/api/attendance/check-in/', {
            'trainer_override': True,
            'member_id': member_profile.id,
            'override_reason': 'Excepción aprobada por recepción.',
            'notes': 'Excepción aprobada por recepción.',
        })
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data['is_manual_override'] is True

    def test_admin_override_creates_audit_log(self, admin_client, trainer_profile, member_profile, membership_plan):
        """trainer_override genera entrada en AuditLog."""
        from users.models import AuditLog
        from billing.models import PaymentSchedule, PaymentRecord
        schedule = PaymentSchedule.objects.create(
            member=member_profile,
            plan=membership_plan,
            due_date=date.today() - timedelta(days=35),
            grace_period_days=7,
            is_active=True,
        )
        PaymentRecord.objects.create(schedule=schedule, amount=50.00, status='late')

        initial_count = AuditLog.objects.count()
        resp = admin_client.post('/api/attendance/check-in/', {
            'trainer_override': True,
            'member_id': member_profile.id,
            'override_reason': 'Pago en revisión.',
            'notes': 'Excepción por pago en revisión.',
        })
        assert resp.status_code == status.HTTP_201_CREATED
        assert AuditLog.objects.count() == initial_count + 1
        log = AuditLog.objects.latest('created_at')
        assert log.action_type == 'ADMIN_ACCESS_EXCEPTION'

    def test_member_cannot_use_trainer_override(self, member_client, member_profile):
        """Miembro no puede usar trainer_override → 403."""
        resp = member_client.post('/api/attendance/check-in/', {
            'trainer_override': True,
            'member_id': member_profile.id,
        })
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_can_filter_attendance_by_member(self, admin_client, member_profile, membership_plan):
        from django.contrib.auth import get_user_model
        from users.models import MemberProfile
        from attendance.models import Attendance
        from billing.models import MembershipPlan

        own_attendance = Attendance.objects.create(member=member_profile)

        User = get_user_model()
        other_user = User.objects.create_user(
            username='member_attendance_other',
            email='member-attendance-other@test.com',
            password='member123!',
            role='member',
        )
        other_plan = MembershipPlan.objects.create(
            name='Plan asistencia',
            description='Plan',
            price=65.00,
        )
        other_profile, _ = MemberProfile.objects.get_or_create(
            user=other_user,
            defaults={
                'membership_plan': other_plan,
                'is_active': True,
            },
        )
        Attendance.objects.create(member=other_profile)

        resp = admin_client.get(f'/api/attendance/?member={member_profile.id}')

        assert resp.status_code == status.HTTP_200_OK
        results = resp.data.get('results', resp.data)
        assert [item['id'] for item in results] == [own_attendance.id]

    def test_attendance_list_includes_member_identity(self, admin_client, member_profile):
        from attendance.models import Attendance

        attendance = Attendance.objects.create(member=member_profile)

        resp = admin_client.get('/api/attendance/')

        assert resp.status_code == status.HTTP_200_OK
        results = resp.data.get('results', resp.data)
        payload = next(item for item in results if item['id'] == attendance.id)
        assert payload['member_name'] == (member_profile.user.get_full_name() or member_profile.user.email)
        assert payload['member_email'] == member_profile.user.email
        assert 'checked_in_by_name' in payload

    def test_admin_can_search_attendance_by_member_name_or_email(self, admin_client, trainer_profile, member_profile):
        from django.contrib.auth import get_user_model
        from users.models import MemberProfile
        from attendance.models import Attendance

        member_profile.user.first_name = 'Derian'
        member_profile.user.last_name = 'Salas'
        member_profile.user.save(update_fields=['first_name', 'last_name'])
        matching = Attendance.objects.create(member=member_profile)

        User = get_user_model()
        other_user = User.objects.create_user(
            username='attendance_search_other',
            email='attendance-search-other@test.com',
            password='member123!',
            role='member',
            first_name='Maria',
            last_name='Lopez',
        )
        other_profile, _ = MemberProfile.objects.get_or_create(user=other_user)
        other_profile.trainer_asignado = trainer_profile
        other_profile.is_active = True
        other_profile.save(update_fields=['trainer_asignado', 'is_active'])
        Attendance.objects.create(member=other_profile)

        resp = admin_client.get('/api/attendance/?search=derian')

        assert resp.status_code == status.HTTP_200_OK
        results = resp.data.get('results', resp.data)
        assert [item['id'] for item in results] == [matching.id]

    def test_admin_can_filter_attendance_by_date(self, admin_client, member_profile):
        from django.utils import timezone
        from attendance.models import Attendance

        selected_day = date.today() - timedelta(days=2)
        selected = Attendance.objects.create(
            member=member_profile,
            attendance_date=selected_day,
            check_in_time=timezone.now() - timedelta(days=2),
        )
        Attendance.objects.create(member=member_profile)

        resp = admin_client.get(f'/api/attendance/?date={selected_day.isoformat()}')

        assert resp.status_code == status.HTTP_200_OK
        results = resp.data.get('results', resp.data)
        assert [item['id'] for item in results] == [selected.id]

    def test_throttle_30_per_minute(self, member_client, member_profile, membership_plan):
        """
        Más de 30 requests/min → 429.
        Usamos override_settings para reducir el límite.
        """
        from django.test import override_settings
        create_active_subscription(member_profile, membership_plan)

        # Hacer 32 requests rápidos; con throttle de 30/min el 31+ debería dar 429
        # En tests usamos un scope personalizado con límite bajo
        with override_settings(REST_FRAMEWORK={
            **__import__('django.conf', fromlist=['settings']).settings.REST_FRAMEWORK,
            'DEFAULT_THROTTLE_RATES': {'user': '3/min', 'anon': '100/hour', 'login': '10/min'},
        }):
            responses = []
            for _ in range(5):
                resp = member_client.post('/api/member/ver-rutina/', {})
                responses.append(resp.status_code)

            # Al menos uno debe dar 429 después de superar el límite
            assert status.HTTP_429_TOO_MANY_REQUESTS in responses

    def test_abrir_rutina_no_registra_asistencia_por_el_cliente(
        self, member_client, member_profile, membership_plan
    ):
        create_active_subscription(member_profile, membership_plan)
        first = member_client.post('/api/member/ver-rutina/', {})
        second = member_client.post('/api/member/ver-rutina/', {})

        assert first.status_code == status.HTTP_403_FORBIDDEN
        assert second.status_code == status.HTTP_403_FORBIDDEN
        from attendance.models import Attendance
        assert not Attendance.objects.filter(member=member_profile).exists()

    def test_member_can_check_out_today(
        self, member_client, admin_client, member_profile, membership_plan
    ):
        create_active_subscription(member_profile, membership_plan)
        check_in = admin_client.post('/api/attendance/check-in/', {
            'member_id': member_profile.id,
        })
        assert check_in.status_code == status.HTTP_201_CREATED

        response = admin_client.post(
            f"/api/attendance/{check_in.data['id']}/check-out/"
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data['check_out_time'] is not None
        assert response.data['duration_minutes'] >= 0
