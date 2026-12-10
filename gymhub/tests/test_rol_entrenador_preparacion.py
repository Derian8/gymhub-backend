import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


@pytest.mark.django_db
def test_alta_entrenador_solo_dueno_y_cambio_obligatorio(admin_client, member_profile):
    ruta = '/api/admin/entrenadores-asignacion/'
    datos = {'first_name': 'Ana', 'last_name': 'Rojas', 'email': 'ana-entrenadora@example.invalid'}
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(member_profile.user).access_token}')
    assert cliente.post(ruta, datos, format='json').status_code == 403
    respuesta = admin_client.post(ruta, datos, format='json')
    assert respuesta.status_code == 201
    entrenador = get_user_model().objects.get(pk=respuesta.data['entrenador']['id'])
    assert entrenador.role == 'trainer' and not entrenador.is_staff
    assert entrenador.requiere_cambio_contrasena
    assert entrenador.check_password(respuesta.data['contrasena_temporal'])
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    assert cliente.get('/api/entrenador/clientes/').status_code == 401
    assert admin_client.post(ruta, datos, format='json').status_code == 400


@pytest.mark.django_db
def test_dueno_asigna_entrenador_activo_sin_conceder_acceso_administrativo(admin_client, member_profile):
    entrenador = get_user_model().objects.create_user(
        username='responsable', email='responsable@example.invalid', role='trainer',
    )
    ruta = f'/api/members/{member_profile.id}/assign-administrator/'
    respuesta = admin_client.post(ruta, {'trainer_id': entrenador.id}, format='json')
    assert respuesta.status_code == 200
    member_profile.refresh_from_db()
    assert member_profile.trainer_asignado_id == entrenador.id
    assert entrenador.id in [item['id'] for item in admin_client.get('/api/admin/entrenadores-asignacion/').data]
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    assert cliente.get('/api/admin/entrenadores-asignacion/').status_code in (401, 403)
    assert cliente.post(ruta, {'trainer_id': entrenador.id}, format='json').status_code in (401, 403)
    entrenador.is_active = False
    entrenador.save(update_fields=['is_active'])
    assert admin_client.post(ruta, {'trainer_id': entrenador.id}, format='json').status_code == 400


@pytest.mark.django_db
def test_clientes_asignados_solo_muestra_los_del_entrenador(member_profile):
    usuario = get_user_model()
    entrenador = usuario.objects.create_user(username='lista_trainer', email='lista-trainer@example.invalid', role='trainer')
    otro = usuario.objects.create_user(username='lista_otro', email='lista-otro@example.invalid', role='trainer')
    ajeno = usuario.objects.create_user(username='cliente_ajeno', email='lista-cliente@example.invalid', role='member')
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    ajeno.memberprofile.trainer_asignado = otro
    ajeno.memberprofile.save(update_fields=['trainer_asignado'])
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    respuesta = cliente.get('/api/entrenador/clientes/')
    assert respuesta.status_code == 200
    assert [item['id'] for item in respuesta.data['results']] == [member_profile.id]
    assert set(respuesta.data['results'][0]) == {'id', 'nombre'}
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(ajeno).access_token}')
    assert cliente.get('/api/entrenador/clientes/').status_code == 403


@pytest.mark.django_db
def test_entrenador_en_preparacion_no_accede_a_datos_operativos():
    usuario = get_user_model().objects.create_user(
        username='entrenador_preparacion', email='entrenador@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    assert not usuario.is_staff
    assert not hasattr(usuario, 'memberprofile')
    cliente = APIClient()
    token = RefreshToken.for_user(usuario).access_token
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    perfil = cliente.get('/auth/me/')
    assert perfil.status_code == 200
    assert perfil.data['perfiles_disponibles'] == ['entrenador']
    assert perfil.data['contexto_predeterminado'] == 'entrenador'
    for ruta in ('/api/members/',
                 '/api/admin/dashboard/', '/api/admin/reports/overview/'):
        assert cliente.get(ruta).status_code == 401
    assert cliente.get('/api/plans/').status_code == 200
    assert cliente.get('/api/progress-logs/?member_id=999').status_code == 200
    assert cliente.post('/api/plans/', {}, format='json').status_code == 400


@pytest.mark.django_db
def test_entrenador_solo_puede_leer_planes_de_clientes_asignados(member_profile, training_plan):
    usuario = get_user_model().objects.create_user(
        username='entrenador_asignado', email='asignado@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    otro = get_user_model().objects.create_user(
        username='otro_entrenador', email='otro@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    member_profile.trainer_asignado = usuario
    member_profile.save(update_fields=['trainer_asignado'])
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(usuario).access_token}')
    assert cliente.get(f'/api/plans/{training_plan.id}/').status_code == 200
    member_profile.trainer_asignado = otro
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente.get(f'/api/plans/{training_plan.id}/').status_code == 404
    assert cliente.get('/api/plans/').data['results'] == []


@pytest.mark.django_db
def test_entrenador_edita_solo_borradores_asignados(member_profile, training_plan, mocker):
    entrenador = get_user_model().objects.create_user(
        username='editor_asignado', email='editor@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    training_plan.status = 'draft'
    training_plan.save()
    mocker.patch('plans.views.assert_member_training_eligible')
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    ruta = f'/api/plans/{training_plan.id}/'
    assert cliente.patch(ruta, {'name': 'Rutina actualizada'}, format='json').status_code == 200
    datos = {'name': 'Rutina nueva', 'member': member_profile.id, 'start_date': '2026-12-04'}
    assert cliente.post('/api/plans/', datos, format='json').status_code == 201
    member_profile.trainer_asignado = None
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente.patch(ruta, {'name': 'No autorizado'}, format='json').status_code == 404
    assert cliente.post('/api/plans/', datos, format='json').status_code == 403
    training_plan.refresh_from_db()
    assert training_plan.name == 'Rutina actualizada'


@pytest.mark.django_db
def test_entrenador_crea_borrador_con_dia_y_ejercicio(member_profile):
    from billing.services import membership_access
    from plans.models import CatalogoEjercicio

    entrenador = get_user_model().objects.create_user(
        username='creador_rutina', email='creador-rutina@example.invalid', role='trainer',
    )
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    assert not membership_access(member_profile)['allowed']
    catalogo = CatalogoEjercicio.objects.create(
        identificador_origen='test-rutina', nombre='Remo', imagen_url='https://example.invalid/remo.jpg',
    )
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    plan = cliente.post('/api/plans/', {
        'member': member_profile.id, 'name': 'Rutina', 'goal': 'general',
        'start_date': '2026-12-10', 'weeks_duration': 8,
        'days_per_week': 1, 'status': 'draft', 'is_active': False,
    }, format='json')
    assert plan.status_code == 201, plan.data
    dia = cliente.post('/api/workout-days/', {
        'plan': plan.data['id'], 'name': 'Lunes', 'day_label': 'A', 'day_of_week': 'mon', 'order': 0,
    }, format='json')
    assert dia.status_code == 201, dia.data
    ejercicio = cliente.post('/api/exercises/', {
        'workout_day': dia.data['id'], 'catalogo_ejercicio': catalogo.id,
        'name': 'Remo', 'muscle_group': 'back', 'exercise_type': 'strength',
        'sets': 4, 'reps_range': '8-10', 'target_minutes': None,
        'rest_seconds': 120, 'weight_suggestion_kg': None, 'order': 0,
    }, format='json')
    assert ejercicio.status_code == 201, ejercicio.data
    assert ejercicio.data['catalogo_ejercicio'] == catalogo.id
    assert ejercicio.data['rest_seconds'] == 120
    assert cliente.patch(f"/api/plans/{plan.data['id']}/", {'name': 'Borrador'}, format='json').status_code == 200
    assert cliente.patch(f"/api/workout-days/{dia.data['id']}/", {'name': 'Día actualizado'}, format='json').status_code == 200
    assert cliente.patch(f"/api/exercises/{ejercicio.data['id']}/", {'rest_seconds': 90}, format='json').status_code == 200
    assert cliente.post(f"/api/plans/{plan.data['id']}/publish/", {}, format='json').status_code == 403
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(member_profile.user).access_token}')
    assert cliente.get('/api/plans/').status_code == 403
    assert cliente.get('/api/workout-days/').status_code == 403
    assert cliente.get('/api/exercises/').status_code == 403
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    member_profile.trainer_asignado = None
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente.post('/api/exercises/', {
        'workout_day': dia.data['id'], 'catalogo_ejercicio': catalogo.id,
        'name': 'Remo', 'muscle_group': 'back', 'exercise_type': 'strength',
        'sets': 4, 'reps_range': '8-10', 'rest_seconds': 120,
    }, format='json').status_code in (403, 404)


@pytest.mark.django_db
def test_observaciones_tecnicas_son_aditivas_y_restringidas(member_profile, training_plan):
    from progress.models import ExerciseLog, RegistroTecnicoEjercicio, WorkoutSession

    entrenador = get_user_model().objects.create_user(username='observador', email='observador@example.invalid', role='trainer')
    otro = get_user_model().objects.create_user(username='observador_ajeno', email='observador-ajeno@example.invalid', role='trainer')
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    dia = training_plan.workout_days.first()
    sesion = WorkoutSession.objects.create(member=member_profile, workout_day=dia, is_completed=True)
    log = ExerciseLog.objects.create(session=sesion, exercise=dia.exercises.first(), sets_completed=3, reps_completed=8)
    ruta = f'/api/exercise-logs/{log.id}/observaciones/'
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    assert cliente.post(ruta, {'carga': 35}, format='json').status_code == 400
    assert cliente.post(ruta, {}, format='json').status_code == 400
    respuesta = cliente.post(ruta, {'series': 4, 'repeticiones': 10, 'carga': 35, 'unidad_carga': 'lb', 'notas': 'Por mancuerna'}, format='json')
    assert respuesta.status_code == 201, respuesta.data
    assert RegistroTecnicoEjercicio.objects.filter(registro_ejercicio=log, entrenador=entrenador).count() == 1
    log.refresh_from_db()
    assert log.sets_completed == 3 and log.reps_completed == 8 and log.weight_used_kg is None
    assert cliente.get(ruta).data['results'][0]['unidad_carga'] == 'lb'
    assert cliente.patch(ruta, {'series': 9}, format='json').status_code == 401
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(otro).access_token}')
    assert cliente.get(ruta).status_code == 403
    assert cliente.post(ruta, {'series': 4}, format='json').status_code == 403
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(member_profile.user).access_token}')
    assert cliente.get(ruta).status_code == 403
    member_profile.trainer_asignado = otro
    member_profile.save(update_fields=['trainer_asignado'])
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    assert cliente.get(ruta).status_code == 403
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(otro).access_token}')
    assert cliente.get(ruta).status_code == 200
    log.estado = 'omitido'
    log.save(update_fields=['estado'])
    assert cliente.post(ruta, {'series': 4}, format='json').status_code == 400


@pytest.mark.django_db
def test_entrenador_solo_consulta_sesiones_de_clientes_asignados(member_profile, training_plan):
    from progress.models import WorkoutSession

    entrenador = get_user_model().objects.create_user(
        username='historial_trainer', email='historial-trainer@example.invalid', role='trainer',
    )
    ajeno = get_user_model().objects.create_user(
        username='historial_ajeno', email='historial-ajeno@example.invalid', role='member',
    )
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    sesion = WorkoutSession.objects.create(member=member_profile, workout_day=training_plan.workout_days.first())
    sesion_ajena = WorkoutSession.objects.create(member=ajeno.memberprofile)
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    respuesta = cliente.get(f'/api/workout-sessions/?member_id={member_profile.id}')
    assert respuesta.status_code == 200
    assert [item['id'] for item in respuesta.data['results']] == [sesion.id]
    assert cliente.get(f'/api/workout-sessions/?member_id={ajeno.memberprofile.id}').data['results'] == []
    assert cliente.get(f'/api/workout-sessions/{sesion_ajena.id}/').status_code == 404
    assert cliente.get('/api/workout-sessions/').status_code == 401
    assert cliente.patch(f'/api/workout-sessions/{sesion.id}/', {'trainer_notes': 'Cambio'}, format='json').status_code == 401
    member_profile.trainer_asignado = None
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente.get(f'/api/workout-sessions/{sesion.id}/').status_code == 404


@pytest.mark.django_db
def test_entrenador_solo_puede_ver_progreso_asignado(member_profile):
    from progress.models import ProgressLog

    entrenador = get_user_model().objects.create_user(
        username='progreso_trainer', email='progreso@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    registro = ProgressLog.objects.create(member=member_profile, weight_kg=60)
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    assert cliente.get(f'/api/progress-logs/{registro.id}/').status_code == 200
    assert cliente.get(f'/api/progress-logs/member-summary/?member_id={member_profile.id}').status_code == 200
    assert cliente.patch(f'/api/progress-logs/{registro.id}/', {'weight_kg': 61}, format='json').status_code == 200
    assert cliente.post('/api/progress-logs/', {'member': member_profile.id, 'weight_kg': 61}, format='json').status_code == 201
    member_profile.trainer_asignado = None
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente.get(f'/api/progress-logs/{registro.id}/').status_code == 404
    assert cliente.patch(f'/api/progress-logs/{registro.id}/', {'weight_kg': 62}, format='json').status_code == 404
    assert cliente.post('/api/progress-logs/', {'member': member_profile.id, 'weight_kg': 62}, format='json').status_code == 403
    assert cliente.get(f'/api/progress-logs/member-summary/?member_id={member_profile.id}').status_code == 403


@pytest.mark.django_db
def test_entrenador_edita_dias_y_ejercicios_solo_si_esta_asignado(member_profile, training_plan, mocker):
    from plans.models import TrainingPlan, WorkoutDay

    entrenador = get_user_model().objects.create_user(
        username='instructor_dias', email='dias@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    training_plan.status = 'draft'
    training_plan.save()
    mocker.patch('plans.views.assert_member_training_eligible')
    dia = training_plan.workout_days.first()
    ejercicio = dia.exercises.first()
    otro_usuario = get_user_model().objects.create_user(
        username='otro_cliente', email='otro-cliente@example.invalid',
        password='PruebaSegura123!', role='member',
    )
    otro_plan = TrainingPlan.objects.create(
        member=otro_usuario.memberprofile, trainer=training_plan.trainer,
        name='Plan ajeno', start_date=training_plan.start_date, status='draft',
    )
    otro_dia = WorkoutDay.objects.create(plan=otro_plan, name='Día ajeno', day_label='A', day_of_week='mon')
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    assert cliente.get(f'/api/workout-days/{dia.id}/').status_code == 200
    assert cliente.patch(f'/api/workout-days/{dia.id}/', {'name': 'Día actualizado'}, format='json').status_code == 200
    assert cliente.get(f'/api/exercises/{ejercicio.id}/').status_code == 200
    assert cliente.patch(f'/api/exercises/{ejercicio.id}/', {'rest_seconds': 125}, format='json').status_code == 200
    assert cliente.patch(f'/api/workout-days/{dia.id}/', {'plan': otro_plan.id}, format='json').status_code == 400
    assert cliente.patch(f'/api/exercises/{ejercicio.id}/', {'workout_day': otro_dia.id}, format='json').status_code == 400
    member_profile.trainer_asignado = None
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente.get(f'/api/workout-days/{dia.id}/').status_code == 404
    assert cliente.patch(f'/api/exercises/{ejercicio.id}/', {'rest_seconds': 90}, format='json').status_code == 404
    ejercicio.refresh_from_db()
    assert ejercicio.rest_seconds == 125


@pytest.mark.django_db
def test_entrenador_registra_asistencia_con_qr_sin_autorizar_excepciones(member_profile, membership_plan):
    from datetime import timedelta
    from django.utils import timezone
    from attendance.models import Attendance, CredencialAccesoQr
    from billing.models import MemberSubscription

    entrenador = get_user_model().objects.create_user(
        username='recepcion_qr', email='qr@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    hoy = timezone.localdate()
    MemberSubscription.objects.create(
        member=member_profile, plan=membership_plan, trainer=member_profile.trainer_asignado,
        membership_name='Prueba', agreed_price='1000', start_date=hoy,
        current_period_start=hoy, current_period_end=hoy + timedelta(days=15),
        next_billing_date=hoy + timedelta(days=16), status='active',
    )
    qr = CredencialAccesoQr.objects.create(cliente=member_profile)
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    ruta = '/api/attendance/check-in/'
    assert cliente.post(ruta, {'member_id': member_profile.id}, format='json').status_code == 403
    assert cliente.post(ruta, {'qr_token': str(qr.codigo), 'trainer_override': True}, format='json').status_code == 403
    assert cliente.post(ruta, {'qr_token': str(qr.codigo)}, format='json').status_code == 201
    assert Attendance.objects.filter(member=member_profile).count() == 1


@pytest.mark.django_db
def test_entrenador_registra_pago_individual_sin_acceso_a_reportes(member_profile, membership_plan):
    from django.utils import timezone
    from billing.models import MemberSubscription
    from billing.services import initialize_subscription

    entrenador = get_user_model().objects.create_user(
        username='recepcion_cobros', email='cobros@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    hoy = timezone.localdate()
    suscripcion = MemberSubscription.objects.create(
        member=member_profile, plan=membership_plan, trainer=member_profile.trainer_asignado,
        membership_name='Prueba', agreed_price='1000', start_date=hoy,
        next_billing_date=hoy, status='pending',
    )
    _, cobro = initialize_subscription(suscripcion)
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    assert cliente.get('/api/payment-records/').status_code == 401
    assert cliente.get(f'/api/payment-records/?member={member_profile.id}').data['count'] == 1
    assert cliente.post(f'/api/payment-records/{cobro.id}/anular-sin-asistencias/', {'motivo': 'Prueba'}).status_code == 401
    respuesta = cliente.post(f'/api/payment-records/{cobro.id}/mark-paid/', {'method': 'cash'}, format='json')
    assert respuesta.status_code == 200
    cobro.refresh_from_db()
    assert cobro.status == 'paid'
    assert cobro.registrado_por_id == entrenador.id
    assert cliente.get('/api/admin/reports/overview/').status_code == 401


@pytest.mark.django_db
def test_busqueda_recepcion_no_expone_progreso_ni_informacion_financiera_global(member_profile, member_client):
    entrenador = get_user_model().objects.create_user(
        username='busqueda_recepcion', email='recepcion@example.invalid',
        password='PruebaSegura123!', role='trainer',
    )
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    ruta = '/api/recepcion/clientes/'
    assert cliente.get(ruta).data['results'] == []
    assert member_client.get(ruta, {'q': 'Member'}).status_code == 403
    respuesta = cliente.get(ruta, {'q': 'Member'})
    assert respuesta.status_code == 200
    assert respuesta.data['results'][0]['id'] == member_profile.id
    assert set(respuesta.data['results'][0]) == {
        'id', 'nombre', 'correo', 'esta_activo', 'acceso_permitido',
    }


@pytest.mark.django_db
def test_plantillas_se_comparten_y_se_aplican_solo_a_clientes_asignados(member_profile, mocker):
    usuario = get_user_model()
    primero = usuario.objects.create_user(username='primero', email='primero@example.invalid', password='Prueba123!', role='trainer')
    segundo = usuario.objects.create_user(username='segundo', email='segundo@example.invalid', password='Prueba123!', role='trainer')
    cliente_a, cliente_b = APIClient(), APIClient()
    cliente_a.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(primero).access_token}')
    cliente_b.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(segundo).access_token}')
    datos = {
        'nombre': 'Plantilla compartida', 'es_compartida': False,
        'dias': [{'nombre': 'Bloque', 'etiqueta_dia': 'A', 'orden': 0,
                  'ejercicios': [{'nombre': 'Ejercicio', 'grupo_muscular': 'chest',
                                  'series': 3, 'rango_repeticiones': '8-10'}]}],
    }
    creada = cliente_a.post('/api/plan-templates/', datos, format='json')
    assert creada.status_code == 201
    assert creada.data['es_compartida'] is True
    ruta = f"/api/plan-templates/{creada.data['id']}/"
    assert cliente_b.get(ruta).status_code == 200
    assert cliente_b.patch(ruta, {'nombre': 'Ajena'}, format='json').status_code == 403
    assert cliente_b.get(ruta + 'clientes/').status_code == 401
    mocker.patch('plans.views.assert_member_training_eligible')
    member_profile.trainer_asignado = primero
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente_b.post(ruta + 'apply/', {'member_id': member_profile.id}, format='json').status_code == 403
    member_profile.trainer_asignado = segundo
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente_b.post(ruta + 'apply/', {'member_id': member_profile.id}, format='json').status_code == 201


@pytest.mark.django_db
def test_conteo_plantilla_compartida_solo_incluye_clientes_asignados(member_profile, training_plan, admin_client):
    from plans.models import PlantillaEntrenamiento, TrainingPlan

    usuario = get_user_model()
    primero = usuario.objects.create_user(username='contador_primero', email='contador1@example.invalid', role='trainer')
    segundo = usuario.objects.create_user(username='contador_segundo', email='contador2@example.invalid', role='trainer')
    cliente_ajeno = usuario.objects.create_user(username='contador_cliente', email='contador-cliente@example.invalid', role='member')
    member_profile.trainer_asignado = primero
    member_profile.save(update_fields=['trainer_asignado'])
    cliente_ajeno.memberprofile.trainer_asignado = segundo
    cliente_ajeno.memberprofile.save(update_fields=['trainer_asignado'])
    plantilla = PlantillaEntrenamiento.objects.create(trainer=primero, nombre='Compartida', es_compartida=True)
    training_plan.plantilla_origen = plantilla
    training_plan.status = 'active'
    training_plan.save()
    TrainingPlan.objects.create(
        member=cliente_ajeno.memberprofile, trainer=segundo, plantilla_origen=plantilla,
        name='Otro plan', start_date=training_plan.start_date, status='active',
    )
    cliente = APIClient()
    cliente.force_authenticate(user=primero)
    ruta = f'/api/plan-templates/{plantilla.id}/'
    assert cliente.get(ruta).data['clientes_vigentes'] == 1
    cliente.force_authenticate(user=segundo)
    assert cliente.get(ruta).data['clientes_vigentes'] == 1
    assert admin_client.get(ruta).data['clientes_vigentes'] == 2


@pytest.mark.django_db
def test_catalogo_de_ejercicios_es_reutilizable_entre_entrenadores():
    usuario = get_user_model()
    primero = usuario.objects.create_user(username='creador_catalogo', email='creador@example.invalid', password='Prueba123!', role='trainer')
    segundo = usuario.objects.create_user(username='lector_catalogo', email='lector@example.invalid', password='Prueba123!', role='trainer')
    cliente_a, cliente_b = APIClient(), APIClient()
    cliente_a.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(primero).access_token}')
    cliente_b.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(segundo).access_token}')
    respuesta = cliente_a.post('/api/catalogo-ejercicios/', {'nombre': 'Ejercicio compartido'}, format='json')
    assert respuesta.status_code == 201
    ruta = f"/api/catalogo-ejercicios/{respuesta.data['id']}/"
    assert cliente_b.get(ruta).status_code == 200
    assert cliente_b.patch(ruta, {'nombre': 'Cambio ajeno'}, format='json').status_code == 401


@pytest.mark.django_db
def test_entrenador_publica_revisa_y_comparte_solo_rutinas_asignadas(member_profile, training_plan, mocker):
    entrenador = get_user_model().objects.create_user(
        username='publicador', email='publicador@example.invalid', password='Prueba123!', role='trainer',
    )
    member_profile.trainer_asignado = entrenador
    member_profile.save(update_fields=['trainer_asignado'])
    training_plan.status = 'draft'
    training_plan.save()
    for dia in training_plan.workout_days.all():
        dia.exercises.update(imagen_referencia_url='https://example.invalid/demostracion.jpg')
    mocker.patch('plans.views.assert_member_training_eligible')
    cliente = APIClient()
    cliente.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(entrenador).access_token}')
    ruta = f'/api/plans/{training_plan.id}/'
    assert cliente.post(ruta + 'publish/', {}, format='json').status_code == 200
    training_plan.refresh_from_db()
    assert training_plan.status == 'active'
    assert training_plan.publicado_por_id == entrenador.id
    respuesta = cliente.post(ruta + 'save-as-template/', {'nombre': 'Plantilla para el equipo'}, format='json')
    assert respuesta.status_code == 201
    assert respuesta.data['es_compartida'] is True
    assert cliente.post(ruta + 'create-revision/', {}, format='json').status_code == 201
    member_profile.trainer_asignado = None
    member_profile.save(update_fields=['trainer_asignado'])
    assert cliente.post(ruta + 'save-as-template/', {'nombre': 'No autorizado'}, format='json').status_code == 404
    assert cliente.post(ruta + 'create-revision/', {}, format='json').status_code == 404


@pytest.mark.django_db
def test_no_se_pueden_crear_cuentas_de_entrenador_desde_el_registro(admin_client):
    respuesta = admin_client.post('/auth/register/', {
        'email': 'nuevo@example.invalid', 'first_name': 'Prueba',
        'last_name': 'Entrenador', 'role': 'trainer',
        'password': 'PruebaSegura123!', 'password2': 'PruebaSegura123!',
    }, format='json')
    assert respuesta.status_code == 400
    assert not get_user_model().objects.filter(email='nuevo@example.invalid').exists()
