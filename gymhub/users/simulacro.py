"""Estado base del simulacro: 100 clientes, 10 atrasados y 5 inactivos."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.contrib.auth.models import Group
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import MemberProfile, User


TOTAL_CLIENTES = 100
TOTAL_ATRASADOS = 10
TOTAL_INACTIVOS = 5
GRUPO_SIMULACRO = 'clientes_sinteticos_simulacro'
DOMINIO_SIMULACRO = 'demo.invalid'
MARCA_SIMULACRO = '[SIMULACRO]'


def asegurar_clientes_simulacro():
    correos = [correo.strip().lower() for correo in settings.DEMO_CORREOS_CLIENTES]
    principales = list(MemberProfile.objects.select_related('user').annotate(
        correo_demo_normalizado=Lower('user__email'),
    ).filter(
        correo_demo_normalizado__in=correos, user__role='member',
        user__is_staff=False, user__is_superuser=False, user__is_active=True,
    ))
    principales.sort(key=lambda perfil: correos.index(perfil.user.email.lower()))
    if not principales:
        raise ValidationError('No existe el cliente principal del simulacro configurado.')
    if len(principales) != 1:
        raise ValidationError('Configurá un solo cliente principal para este simulacro.')
    grupo, _ = Group.objects.get_or_create(name=GRUPO_SIMULACRO)
    perfiles = list(principales)
    nombres = ['Ana', 'Luis', 'María', 'Carlos', 'Elena', 'José', 'Laura', 'Diego', 'Paola']
    apellidos = ['Mora', 'Vargas', 'Rojas', 'Solís', 'Castro', 'Vega', 'Arias', 'Chaves']
    existentes = {
        usuario.email: usuario for usuario in User.objects.filter(
            Q(email__endswith=f'@{DOMINIO_SIMULACRO}')
            | Q(username__startswith='simulacro_cliente_'),
        ).prefetch_related('groups')
    }
    nombres_ocupados = {usuario.username for usuario in existentes.values()}
    nuevos = []
    correos_sinteticos = []
    for numero in range(1, TOTAL_CLIENTES - len(principales) + 1):
        correo = f'cliente.simulacro{numero:03d}@{DOMINIO_SIMULACRO}'
        nombre_usuario = f'simulacro_cliente_{numero:03d}'
        correos_sinteticos.append(correo)
        usuario = existentes.get(correo)
        if usuario is None and nombre_usuario in nombres_ocupados:
            raise ValidationError('Una cuenta ajena ocupa un identificador del simulacro.')
        if usuario is not None:
            if (usuario.email != correo or usuario.username != nombre_usuario
                    or usuario.is_staff or usuario.is_superuser
                    or usuario.role != 'member'
                    or grupo not in usuario.groups.all()):
                raise ValidationError('Una cuenta ajena ocupa un identificador del simulacro.')
        else:
            usuario = User(
                username=nombre_usuario, email=correo,
                first_name=nombres[(numero - 1) % len(nombres)],
                last_name=f'{apellidos[(numero - 1) % len(apellidos)]} Demo {numero:03d}',
                role='member',
            )
            usuario.set_unusable_password()
            nuevos.append(usuario)
    User.objects.bulk_create(nuevos)
    User.groups.through.objects.bulk_create([
        User.groups.through(user_id=usuario.pk, group_id=grupo.pk) for usuario in nuevos
    ])
    usuarios_sinteticos = list(User.objects.filter(
        email__in=correos_sinteticos,
    ).values_list('pk', flat=True))
    con_perfil = set(MemberProfile.objects.filter(
        user_id__in=usuarios_sinteticos,
    ).values_list('user_id', flat=True))
    MemberProfile.objects.bulk_create([
        MemberProfile(user_id=identificador)
        for identificador in usuarios_sinteticos if identificador not in con_perfil
    ])
    perfiles.extend(MemberProfile.objects.select_related('user').filter(
        user__email__in=correos_sinteticos,
    ).order_by('user__email'))
    return perfiles


def preparar_perfiles_simulacro(perfiles, administrador, fichas=None):
    from plans.models import TrainingPlan
    from .management.commands.completar_clientes_demo import Command

    preparados = set(TrainingPlan.objects.filter(
        member_id__in=[perfil.pk for perfil in perfiles], notes__contains=MARCA_SIMULACRO,
    ).values_list('member_id', flat=True))
    carga = Command()
    sinteticos = []
    for indice, perfil in enumerate(perfiles):
        # Poblar es repetible y conserva la demostración ya realizada.
        if perfil.pk in preparados:
            continue
        if indice:
            sinteticos.append((indice, perfil))
            continue
        carga.completar(perfil, administrador, indice % 2, fichas_medios=fichas)
        configurar_estado_inicial(perfil, indice)
        if indice == 0:
            completar_historial_principal(perfil)
            from .historial_demo import completar_cliente_recurrente
            completar_cliente_recurrente(perfil, administrador)
        plan = TrainingPlan.objects.get(member=perfil, status='active')
        plan.start_date = timezone.localdate() - timedelta(days=28)
        plan.end_date = plan.start_date + timedelta(weeks=8)
        plan.publicado_en = timezone.now() - timedelta(days=28)
        plan.notes += f' {MARCA_SIMULACRO} Datos ficticios para presentación.'
        plan.save(update_fields=['notes', 'start_date', 'end_date', 'publicado_en'])
    if sinteticos:
        preparar_clientes_sinteticos(sinteticos, perfiles[0], administrador)
    # La selección del principal no cambia los planes de los 99 sintéticos.
    from .rutina_demo import asignar_rutina_principal
    asignar_rutina_principal(perfiles[0], administrador)


def preparar_clientes_sinteticos(clientes, principal, administrador):
    """Inserta el volumen ficticio por lotes para que el reinicio web sea viable."""
    from alerts.models import InactivityAlert
    from attendance.models import Attendance
    from billing.models import MemberSubscription, PaymentRecord, PaymentSchedule
    from billing.services import period_end
    from nutrition.models import NutritionProfile, PlanNutritionLink
    from plans.models import Exercise, TrainingPlan, WorkoutDay
    from progress.models import ExerciseLog, ProgressLog, WorkoutSession

    hoy = timezone.localdate()
    ahora = timezone.now()
    plan_base = TrainingPlan.objects.get(member=principal, status='active')
    suscripcion_base = MemberSubscription.objects.get(member=principal, is_active=True)
    ids = [perfil.pk for _, perfil in clientes]
    if MemberSubscription.objects.filter(member_id__in=ids).exists():
        raise ValidationError('Hay datos sintéticos incompletos. Usá Reiniciar simulacro.')
    planes = []
    suscripciones = []
    for indice, perfil in clientes:
        perfil.trainer_asignado = administrador
        perfil.membership_plan_id = suscripcion_base.plan_id
        perfil.is_active = not TOTAL_ATRASADOS <= indice < TOTAL_ATRASADOS + TOTAL_INACTIVOS
        perfil.phone = '+506 0000-0000'
        perfil.emergency_contact = 'Contacto ficticio de demostración'
        perfil.join_date = hoy - timedelta(days=60)
        planes.append(TrainingPlan(
            member=perfil, trainer=administrador,
            name=f'{MARCA_SIMULACRO} Plan de {perfil.user.get_full_name()}',
            goal=plan_base.goal,
            start_date=plan_base.start_date if perfil.is_active else hoy - timedelta(days=56),
            end_date=plan_base.end_date, weeks_duration=8 if perfil.is_active else 12,
            days_per_week=3,
            notes=f'{MARCA_SIMULACRO} Datos ficticios para presentación.',
            publicado_en=plan_base.publicado_en, publicado_por=administrador,
        ))
        inicio = hoy if indice >= TOTAL_ATRASADOS else hoy - timedelta(days=6) - relativedelta(months=1)
        fin = period_end(inicio, 'monthly') if indice >= TOTAL_ATRASADOS else hoy - timedelta(days=7)
        suscripciones.append(MemberSubscription(
            member=perfil, trainer=administrador, plan_id=suscripcion_base.plan_id,
            membership_name=suscripcion_base.membership_name,
            agreed_price=suscripcion_base.agreed_price,
            start_date=inicio, current_period_start=inicio, current_period_end=fin,
            next_billing_date=fin + timedelta(days=1), renewal_date=fin,
            status='active' if indice >= TOTAL_ATRASADOS else 'expired',
            auto_generate_next=False, commercial_notes=MARCA_SIMULACRO,
        ))
    MemberProfile.objects.bulk_update([perfil for _, perfil in clientes], [
        'trainer_asignado', 'membership_plan', 'is_active', 'phone',
        'emergency_contact', 'join_date',
    ])
    TrainingPlan.objects.bulk_create(planes)
    MemberSubscription.objects.bulk_create(suscripciones)

    dias_base = list(plan_base.workout_days.prefetch_related('exercises').order_by('order'))
    dias = [WorkoutDay(
        plan=plan, name=dia.name, day_label=dia.day_label,
        day_of_week=dia.day_of_week, order=dia.order,
    ) for plan in planes for dia in dias_base]
    WorkoutDay.objects.bulk_create(dias)
    ejercicios = []
    ejercicios_por_dia = {}
    for posicion, dia in enumerate(dias):
        ejercicios_dia = []
        for base in dias_base[posicion % len(dias_base)].exercises.all():
            datos = {
                campo.attname: getattr(base, campo.attname)
                for campo in Exercise._meta.concrete_fields if not campo.primary_key
            }
            datos['workout_day_id'] = dia.pk
            ejercicio = Exercise(**datos)
            ejercicios.append(ejercicio)
            ejercicios_dia.append(ejercicio)
        ejercicios_por_dia[dia.pk] = ejercicios_dia
    Exercise.objects.bulk_create(ejercicios)
    calendarios = []
    for (indice, _), suscripcion in zip(clientes, suscripciones):
        calendarios.append(PaymentSchedule(
            member_id=suscripcion.member_id, subscription=suscripcion,
            plan_id=suscripcion.plan_id, due_date=suscripcion.start_date,
            period_start=suscripcion.current_period_start, period_end=suscripcion.current_period_end,
            auto_generate_next=False, is_active=False,
        ))
        if indice < TOTAL_ATRASADOS:
            inicio = suscripcion.current_period_end + timedelta(days=1)
            calendarios.append(PaymentSchedule(
                member_id=suscripcion.member_id, subscription=suscripcion,
                plan_id=suscripcion.plan_id, due_date=inicio, period_start=inicio,
                period_end=period_end(inicio, 'monthly'), auto_generate_next=False,
            ))
    PaymentSchedule.objects.bulk_create(calendarios)
    PaymentRecord.objects.bulk_create([PaymentRecord(
        schedule=calendario, amount=suscripcion_base.agreed_price,
        status='late' if calendario.is_active else 'paid',
        paid_at=None if calendario.is_active else ahora - timedelta(days=(hoy - calendario.period_start).days),
        metodo_registrado='' if calendario.is_active else 'other',
        notes=f'{MARCA_SIMULACRO} Pago ficticio; no se realizó ningún cobro.',
    ) for calendario in calendarios])

    asistencias = []
    for indice, perfil in clientes:
        for orden in range(2):
            dias_atras = 6 - orden * 4 + (40 if not perfil.is_active else 0)
            momento = ahora - timedelta(days=dias_atras)
            asistencias.append(Attendance(
                member=perfil, attendance_date=timezone.localdate(momento),
                check_in_time=momento, check_out_time=momento + timedelta(minutes=35),
                notes=f'{MARCA_SIMULACRO} Asistencia ficticia',
            ))
    Attendance.objects.bulk_create(asistencias)
    sesiones = []
    for posicion, asistencia in enumerate(asistencias):
        dia = dias[(posicion // 2) * len(dias_base) + posicion % 2]
        sesiones.append(WorkoutSession(
            member_id=asistencia.member_id, attendance=asistencia, workout_day=dia,
            completed_at=asistencia.check_out_time, is_completed=True, overall_feeling=4,
            trainer_notes=f'{MARCA_SIMULACRO} Sesión ficticia',
            detalle_iniciado={'plan_nombre': dia.plan.name, 'dia_nombre': dia.name},
        ))
    WorkoutSession.objects.bulk_create(sesiones)
    WorkoutSession.objects.filter(pk__in=[sesion.pk for sesion in sesiones]).update(
        started_at=F('completed_at') - timedelta(minutes=35),
    )
    ExerciseLog.objects.bulk_create([ExerciseLog(
        session=sesion, exercise=ejercicio, sets_completed=ejercicio.sets,
        reps_completed=10 if ejercicio.exercise_type == 'strength' else 0,
        rpe=6, notes=f'{MARCA_SIMULACRO} Registro ficticio',
    ) for sesion in sesiones for ejercicio in ejercicios_por_dia[sesion.workout_day_id]])
    ProgressLog.objects.bulk_create([ProgressLog(
        member=perfil, recorded_at=ahora - timedelta(days=28 - orden * 14),
        weight_kg=60 + indice % 30, height_cm=160 + indice % 25,
        notes=f'{MARCA_SIMULACRO} Medición ficticia {orden + 1}',
    ) for indice, perfil in clientes for orden in range(2)])
    InactivityAlert.objects.bulk_create([InactivityAlert(
        member=perfil, status='new', days_inactive=42,
        last_checkin_date=hoy - timedelta(days=42),
    ) for _, perfil in clientes if not perfil.is_active])
    NutritionProfile.objects.bulk_create([NutritionProfile(
        training_plan=plan, goal_type=plan.goal,
        hydration_recommendation='Ejemplo educativo: tener agua disponible al entrenar.',
    ) for plan in planes])
    guias = list(plan_base.nutrition_links.all())
    PlanNutritionLink.objects.bulk_create([PlanNutritionLink(
        plan=plan, guideline_id=guia.guideline_id, priority_order=guia.priority_order,
    ) for plan in planes for guia in guias])


def configurar_estado_inicial(perfil, indice):
    from billing.models import MemberSubscription
    from billing.services import create_pending_charge

    hoy = timezone.localdate()
    perfil.is_active = not TOTAL_ATRASADOS <= indice < TOTAL_ATRASADOS + TOTAL_INACTIVOS
    perfil.save(update_fields=['is_active'])
    if not perfil.is_active:
        from alerts.models import InactivityAlert
        from progress.models import WorkoutSession

        # La inactividad también se ve en el historial y en la cola de seguimiento.
        for asistencia in perfil.attendances.all():
            asistencia.attendance_date -= timedelta(days=40)
            asistencia.check_in_time -= timedelta(days=40)
            if asistencia.check_out_time:
                asistencia.check_out_time -= timedelta(days=40)
            asistencia.save()
        for sesion in perfil.workout_sessions.all():
            WorkoutSession.objects.filter(pk=sesion.pk).update(
                started_at=sesion.started_at - timedelta(days=40),
                completed_at=sesion.completed_at - timedelta(days=40),
            )
        InactivityAlert.objects.get_or_create(
            member=perfil, status='new',
            defaults={'days_inactive': 42, 'last_checkin_date': hoy - timedelta(days=42)},
        )
    if indice >= TOTAL_ATRASADOS:
        return
    suscripcion = MemberSubscription.objects.get(member=perfil, is_active=True)
    vencimiento = hoy - timedelta(days=7)
    siguiente_inicio = vencimiento + timedelta(days=1)
    inicio_anterior = siguiente_inicio - relativedelta(months=1)
    calendario = suscripcion.payment_schedules.get()
    calendario.due_date = inicio_anterior
    calendario.period_start = inicio_anterior
    calendario.period_end = vencimiento
    calendario.save(update_fields=['due_date', 'period_start', 'period_end'])
    calendario.records.update(
        paid_at=timezone.now() - timedelta(days=(hoy - inicio_anterior).days),
        receipt_issued_at=timezone.now() - timedelta(days=(hoy - inicio_anterior).days),
    )
    suscripcion.start_date = inicio_anterior
    suscripcion.current_period_start = inicio_anterior
    suscripcion.current_period_end = vencimiento
    suscripcion.next_billing_date = siguiente_inicio
    suscripcion.renewal_date = vencimiento
    suscripcion.status = 'expired'
    suscripcion.save()
    _, cargo = create_pending_charge(suscripcion, siguiente_inicio)
    cargo.status = 'late'
    cargo.notes = f'{MARCA_SIMULACRO} Cargo atrasado inicial; registrar pago durante la presentación.'
    cargo.save(update_fields=['status', 'notes'])


def completar_historial_principal(perfil):
    from attendance.models import Attendance
    from plans.models import TrainingPlan
    from progress.models import ExerciseLog, WorkoutSession

    plan = TrainingPlan.objects.get(member=perfil, status='active')
    dias = list(plan.workout_days.prefetch_related('exercises').order_by('order'))
    WorkoutSession.objects.filter(
        member=perfil, trainer_notes='[DEMO DOS CLIENTES] Sesión ficticia',
    ).delete()
    # Doce sesiones A/B/C; la última es C para que el simulacro retome A.
    ahora = timezone.now()
    momentos = [ahora - timedelta(days=dias_atras)
                for dias_atras in [28, 26, 24, 22, 20, 18, 16, 14, 12, 10, 6, 2]]
    asistencias = {
        asistencia.attendance_date: asistencia
        for asistencia in Attendance.objects.filter(
            member=perfil, attendance_date__in=[timezone.localdate(m) for m in momentos],
        )
    }
    nuevas = []
    modificadas = []
    for momento in momentos:
        fecha = timezone.localdate(momento)
        asistencia = asistencias.get(fecha)
        if asistencia is None:
            asistencia = Attendance(member=perfil, attendance_date=fecha)
            nuevas.append(asistencia)
            asistencias[fecha] = asistencia
        else:
            modificadas.append(asistencia)
        asistencia.check_in_time = momento
        asistencia.check_out_time = momento + timedelta(minutes=45)
        asistencia.notes = f'{MARCA_SIMULACRO} Asistencia histórica ficticia'
    Attendance.objects.bulk_create(nuevas)
    if modificadas:
        Attendance.objects.bulk_update(modificadas, ['check_in_time', 'check_out_time', 'notes'])
    existentes = set(WorkoutSession.objects.filter(
        member=perfil, trainer_notes__startswith=f'{MARCA_SIMULACRO} Historial ',
    ).values_list('trainer_notes', flat=True))
    sesiones = []
    registros = []
    for indice, momento in enumerate(momentos):
        dia = dias[indice % len(dias)]
        notas = f'{MARCA_SIMULACRO} Historial {indice + 1}'
        if notas in existentes:
            continue
        sesion = WorkoutSession(
            member=perfil, trainer_notes=notas, workout_day=dia,
            attendance=asistencias[timezone.localdate(momento)],
            is_completed=True, completed_at=momento + timedelta(minutes=45),
            overall_feeling=3 + indice % 3, motivo_cierre='automatica',
        )
        sesiones.append(sesion)
        for ejercicio in dia.exercises.all():
            registros.append(ExerciseLog(
                session=sesion, exercise=ejercicio, sets_completed=ejercicio.sets,
                reps_completed=10 if ejercicio.exercise_type == 'strength' else 0,
                rpe=6 + indice % 3, notes=f'{MARCA_SIMULACRO} Registro ficticio',
            ))
    WorkoutSession.objects.bulk_create(sesiones)
    for sesion in sesiones:
        sesion.started_at = sesion.attendance.check_in_time
    if sesiones:
        WorkoutSession.objects.bulk_update(sesiones, ['started_at'])
    ExerciseLog.objects.bulk_create(registros)
