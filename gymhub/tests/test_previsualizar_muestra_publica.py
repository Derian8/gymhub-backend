import json
from io import StringIO

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.utils import timezone

from attendance.models import Attendance
from plans.models import TrainingPlan, WorkoutDay
from progress.models import WorkoutSession
from users.models import User
from users.simulacro import GRUPO_SIMULACRO


@pytest.mark.django_db
def test_previsualizacion_detecta_colisiones_y_relaciones_sin_modificar_datos(admin_user):
    sintetico = User.objects.create_user(
        username='simulacro_cliente_001', email='cliente.simulacro001@demo.invalid', role='member',
    )
    sintetico.groups.add(Group.objects.create(name=GRUPO_SIMULACRO))
    real = User.objects.create_user(username='real', email='real@example.com', role='member')
    plan = TrainingPlan.objects.create(
        member=sintetico.memberprofile, trainer=admin_user, name='Plan', start_date=timezone.localdate(),
    )
    dia = WorkoutDay.objects.create(plan=plan, name='Día', day_label='A')
    WorkoutSession.objects.create(member=real.memberprofile, workout_day=dia)
    Attendance.objects.create(member=sintetico.memberprofile)
    User.objects.create_user(username='piloto_ficticio_cliente_01', email='otro@example.invalid')
    User.objects.create_user(username='otro', email='PILOTO_FICTICIO_CLIENTE_02@example.invalid')
    antes = list(User.objects.order_by('id').values())
    salida = StringIO()

    call_command('previsualizar_muestra_publica', correo_dueno=admin_user.email,
                 correo_cliente=real.email, stdout=salida)

    resumen = json.loads(salida.getvalue())
    assert resumen['solo_lectura'] is True
    assert resumen['dueno_administrador_activo'] is True
    assert resumen['cuentas_cliente_existentes'] == 1
    assert resumen['identificadores_muestra_ocupados'] == 2
    assert resumen['perfiles_simulacro'] == 1
    assert resumen['planes_simulacro'] == 1
    assert resumen['asistencias_simulacro'] == 1
    assert resumen['sesiones_ajenas_en_planes_simulacro'] == 1
    assert list(User.objects.order_by('id').values()) == antes
    assert WorkoutSession.objects.count() == 1
