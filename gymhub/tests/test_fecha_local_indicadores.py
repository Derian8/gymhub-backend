from datetime import timedelta

import pytest
from django.utils import timezone
from freezegun import freeze_time

from progress.models import ProgressLog
from users.services import get_member_risk_snapshot


@pytest.mark.django_db
@freeze_time('2026-12-22 00:30:00+00:00')
def test_antiguedad_progreso_usa_fecha_local_de_costa_rica(member_profile):
    with timezone.override('America/Costa_Rica'):
        progreso = ProgressLog.objects.create(member=member_profile)
        ProgressLog.objects.filter(pk=progreso.pk).update(recorded_at=timezone.now() - timedelta(days=21))
        assert get_member_risk_snapshot(member_profile)['days_since_last_progress'] == 21
