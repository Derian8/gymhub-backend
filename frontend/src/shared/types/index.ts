// ============================================================
// Shared TypeScript Types for GymHub
// ============================================================

// --- Auth ---
export type PerfilUsuario = 'administrador' | 'cliente' | 'entrenador'

export interface User {
  id: number
  email: string
  username: string
  first_name: string
  last_name: string
  role: 'admin' | 'member' | 'trainer'
  is_staff: boolean
  memberprofile_id: number | null
  requiere_cambio_contrasena?: boolean
  perfiles_disponibles?: PerfilUsuario[]
  contexto_predeterminado?: PerfilUsuario
}

export interface LoginCredentials {
  email: string
  password: string
}

export interface RegisterData {
  email: string
  username?: string
  first_name: string
  last_name: string
  role?: 'admin' | 'member'
  password: string
  password2: string
}

export interface UpdateProfileData {
  email?: string
  username?: string
  first_name?: string
  last_name?: string
}

// --- Member ---
export interface MembershipPlan {
  id: number
  trainer?: number | null
  trainer_nombre?: string | null
  name: string
  description: string
  price: string
  recurrence_type: 'daily' | 'weekly' | 'biweekly' | 'monthly' | 'quarterly' | 'annual'
  grace_period_days: number
  features: string
  is_active?: boolean
}

export interface MemberSubscription {
  estado_cliente?: EstadoCliente
  id: number
  member: number
  plan: number | null
  membership_name: string
  description: string
  trainer: number
  agreed_price: string
  start_date: string
  next_billing_date: string
  recurrence_type: 'daily' | 'weekly' | 'biweekly' | 'monthly' | 'quarterly' | 'annual'
  grace_period_days: number
  auto_generate_next: boolean
  is_active: boolean
  status: 'pending' | 'active' | 'expiring' | 'expired' | 'suspended' | 'cancelled'
  renewal_date: string | null
  current_period_start: string | null
  current_period_end: string | null
  access_allowed: boolean
  days_overdue: number
  cancellation_date: string | null
  cancellation_reason: string
  commercial_notes: string
  motivo_ajuste_precio: string
}

export type EstadoCliente = 'membresia_activa' | 'membresia_inactiva' | 'cliente_inactivo'

export interface MemberMembershipSummary {
  estado_cliente?: EstadoCliente
  subscription_id: number
  plan_id: number
  plan_name: string
  agreed_price: string
  recurrence_type: MemberSubscription['recurrence_type']
  status: MemberSubscription['status']
  is_active: boolean
  start_date: string | null
  next_billing_date: string | null
  renewal_date: string | null
  current_period_start: string | null
  current_period_end: string | null
  grace_period_days: number
  payment_status: 'paid' | 'pending' | 'late' | null
  days_until_due: number | null
  days_overdue: number | null
  access_allowed: boolean
  access_reason: 'member_inactive' | 'payment_required' | 'payment_overdue' | null
}

export interface MemberMembership {
  estado_cliente?: EstadoCliente
  cobro_mensual_dia_10?: boolean
  id: number
  member: number
  membership_plan: number | null
  plan_name: string | null
  membership_name?: string
  description?: string
  start_date: string
  end_date: string | null
  agreed_price: string
  status: MemberSubscription['status']
  auto_renew: boolean
  created_at: string
  updated_at: string
  cancelled_at: string | null
  notes: string
  days_remaining: number | null
  can_check_in: boolean
  next_payment: {
    id: number
    amount: string
    status: 'paid' | 'pending' | 'late' | 'void'
    due_date: string
    paid_at: string | null
    receipt_number: string | null
  } | null
  last_payment: {
    id: number
    amount: string
    status: 'paid' | 'pending' | 'late' | 'void'
    due_date: string
    paid_at: string | null
    receipt_number: string | null
  } | null
  recurrence_type: MemberSubscription['recurrence_type']
  grace_period_days: number
  motivo_ajuste_precio?: string
}

export interface MemberProfile {
  id: number
  user: User
  email: string
  full_name: string
  membership_plan: number | null
  membership_plan_nombre?: string | null
  phone: string
  birth_date: string | null
  emergency_contact: string
  join_date: string
  is_active: boolean
  photo: string | null
  trainer_asignado?: number | null
  trainer_asignado_nombre?: string | null
  riesgo_adherencia?: number
  nivel_riesgo?: 'low' | 'medium' | 'high'
  motivos_riesgo?: string[]
  days_since_last_checkin?: number | null
  days_since_last_session?: number | null
  days_since_last_progress?: number | null
  estado_prescripcion?: 'sin_plan' | 'incompleta' | 'lista'
  tiene_plan_activo?: boolean
  prescripcion_lista_para_member?: boolean
  suscripcion_activa_id?: number | null
  precio_suscripcion_actual?: string | null
  membresia_actual?: MemberMembershipSummary | null
  estado_cliente?: EstadoCliente
  id_cobro_abierto?: number | null
  estado_comercial?: 'al_dia' | 'por_vencer' | 'bloqueado'
  accion_comercial?: 'contactar_administrador' | null
}

export interface RegistroClientePagoPayload {
  nombres: string
  apellidos: string
  correo_electronico: string
  telefono: string
  fecha_nacimiento?: string
  contacto_emergencia?: string
  entrenador: number | null
  tipo_membresia: 'catalogo' | 'personalizada'
  plan_membresia?: number | null
  nombre_membresia?: string
  precio_acordado?: string
  tipo_recurrencia?: MembershipPlan['recurrence_type']
  dias_gracia?: number
  renovacion_automatica: boolean
  motivo_ajuste_precio?: string
  notas_comerciales?: string
  metodo_pago: 'cash' | 'sinpe' | 'transfer' | 'other'
  referencia_pago?: string
  notas_pago?: string
}

export interface RegistroClientePagoResponse {
  member: MemberProfile
  membership: MemberMembership
  payment: PaymentRecord
  contrasena_temporal: string
  receipt_url: string
  message: string
}

export interface AdministratorAssignment {
  id: number
  user: User
}

export interface AdminReportOverview {
  period: { start_date: string; end_date: string }
  commercial: {
    collected: string
    expected: string
    pending: string
    overdue: string
    payments_count: number
    active_memberships: number
    cancelled_memberships: number
    new_members: number
    blocked_clients: number
    expiring_clients: number
    by_method: Array<{ method: string; total: string; cantidad: number }>
  }
  access: {
    entries: number
    entries_today: number
    unique_clients: number
    currently_inside: number
    check_outs: number
    exceptions: number
    denied_attempts: number
    daily: Array<{ date: string; total: number; clientes: number }>
  }
  alerts: Array<{
    payment_id: number
    member_id: number
    member_name: string
    amount: string
    due_date: string
    days_overdue: number
    follow_up_id: number | null
    follow_up_status: string
  }>
}

export interface AdminDashboardOverview {
  generated_at: string
  commercial: {
    current_clients: number
    current_clients_pct: number
    active_clients: number
    collected_this_month: string
    pagos_ficticios_mes?: string
    due_soon_count: number
    due_soon_amount: string
    overdue_count: number
    overdue_amount: string
  }
  payments: {
    overdue: Array<{
      payment_id: number
      member_id: number
      member_name: string
      amount: string
      due_date: string
      days_overdue: number
      days_until_due: number
    }>
    due_soon: Array<{
      payment_id: number
      member_id: number
      member_name: string
      amount: string
      due_date: string
      days_overdue: number
      days_until_due: number
    }>
    current: Array<{
      member_id: number
      member_name: string
      access_allowed: boolean
    }>
  }
  training: {
    without_routine_count: number
    without_routine: AdminRoutineQueueItem[]
    ending_soon_count: number
    ending_soon: AdminRoutineQueueItem[]
  }
}

export interface AdminRoutineQueueItem {
  member_id: number
  member_name: string
  trainer_id: number | null
  trainer_name: string | null
  can_publish: boolean
  plan_id?: number
  plan_name?: string
  end_date?: string
  days_until_end?: number
}

export type QuickRoutineAssignmentPayload = {
  member_id: number
  trainer_id: number
  start_date: string
  weeks_duration: number
  confirm_trainer_change: boolean
  conflict_strategy?: 'schedule_after_active' | 'replace_active'
} & (
  | { source_type: 'template'; template_id: number }
  | { source_type: 'draft'; plan_id: number }
  | { source_type: 'plan'; plan_id: number }
)

export interface MemberDashboardSummary {
  entrenamiento_habilitado?: boolean
  motivo_acceso_entrenamiento?: string
  mensaje_acceso_entrenamiento?: string
  estado_cliente?: EstadoCliente
  payment_status: 'paid' | 'pending' | 'late' | null
  days_until_due: number | null
  days_overdue: number | null
  membership_plan_name: string | null
  membership_expires_at: string | null
  membership_agreed_price?: string | null
  membership_recurrence_type?: MemberSubscription['recurrence_type'] | null
  membership_next_billing_date?: string | null
  membership_access_allowed?: boolean
  last_checkin: string | null
  active_plan: { id: number; name: string } | null
  nutrition_goal: string | null
  inactivity_alert: boolean
  unread_notifications: number
  today_has_workout: boolean
  weekly_sessions_done: number
  streak_asistencia: number
  cumplimiento_semanal: number | null
  siguiente_accion: string
  resumen_hoy: string
  riesgo_personal: {
    score: number
    level: 'low' | 'medium' | 'high'
    reasons: string[]
  }
}

// --- Trainer Overview ---
export interface TrainerOverview {
  total_active_members: number
  active_subscriptions_count: number
  checked_in_today: number
  members_in_mora: number
  members_inactive_30d: number
  pending_alerts: number
  revenue_this_month: number
  estimated_mrr: number
  expected_revenue_this_month: number
  late_rate_pct: number
  new_members_this_month: number
  sessions_completed_this_week: number
  payments_due_soon: number
  payments_overdue: number
  members_without_progress_recently: number
  members_without_active_plan: number
  incomplete_prescriptions: number
  miembros_sin_plan_activo: Array<{
    id: number
    full_name: string
    riesgo_adherencia: number
    nivel_riesgo: 'low' | 'medium' | 'high'
    motivos_riesgo: string[]
    next_action: string
    estado_prescripcion: 'sin_plan' | 'incompleta' | 'lista'
  }>
  miembros_con_prescripcion_incompleta: Array<{
    id: number
    full_name: string
    riesgo_adherencia: number
    nivel_riesgo: 'low' | 'medium' | 'high'
    motivos_riesgo: string[]
    next_action: string
    estado_prescripcion: 'sin_plan' | 'incompleta' | 'lista'
  }>
  miembros_en_riesgo: Array<{
    id: number
    full_name: string
    payment_status: 'paid' | 'pending' | 'late' | null
    riesgo_adherencia: number
    nivel_riesgo: 'low' | 'medium' | 'high'
    motivos_riesgo: string[]
    days_since_last_checkin: number | null
    next_action: string
    estado_prescripcion: 'sin_plan' | 'incompleta' | 'lista'
  }>
}

export interface ChartSeriesPoint {
  label: string
  value: number
  week_start?: string
  date?: string
  month?: string
}

export interface MemberChartProgressPoint {
  date: string
  label: string
  weight_kg: number | null
  height_cm: number | null
  body_fat_pct: number | null
  waist_cm: number | null
  muscle_mass_kg: number | null
}

export interface MemberPhysicalSummary {
  latest_log_id: number | null
  latest_recorded_at: string | null
  current_weight_kg: number | null
  previous_weight_kg: number | null
  weight_change_kg: number | null
  height_cm: number | null
  body_fat_pct: number | null
  muscle_mass_kg: number | null
  waist_cm: number | null
  bmi: number | null
  notes: string
}

export interface MemberExerciseProgressPoint {
  date: string
  label: string
  weight_used_kg: number
  sets_completed: number
  reps_completed: number
}

export interface MemberChartsOverview {
  role: 'member'
  summary: {
    current_weight: number | null
    weight_change_30d: number | null
    current_height_cm: number | null
    current_bmi: number | null
    sessions_this_week: number
    streak_asistencia: number
    cumplimiento_semanal: number | null
    payment_status: 'paid' | 'pending' | 'late' | null
    days_until_due: number | null
    days_overdue: number | null
    riesgo_personal: {
      score: number
      level: 'low' | 'medium' | 'high'
      reasons: string[]
    }
    siguiente_accion: string
    resumen_hoy: string
    estado_prescripcion: {
      tiene_plan_activo: boolean
      tiene_dias: boolean
      tiene_ejercicios: boolean
      tiene_nutricion: boolean
      tiene_guias: boolean
      esta_lista_para_member: boolean
      estado?: 'sin_plan' | 'incompleta' | 'lista'
    }
  }
  physical_progress: MemberChartProgressPoint[]
  attendance_weekly: ChartSeriesPoint[]
  sessions_weekly: Array<ChartSeriesPoint & { goal: number }>
  plan_completion: Array<{ label: string; name: string; completed: number }>
  exercise_progress: {
    exercise_name: string | null
    series: MemberExerciseProgressPoint[]
  }
  insights: string[]
}

export interface TrainerChartsOverview {
  role: 'admin'
  filters?: {
    period: string
    start_date: string
    end_date: string
    membership_status: string
    followup_status: string
    search: string
  }
  summary: {
    members_count: number
    high_risk_count?: number
    active_attendance_count?: number
    inactive_count?: number
    active_membership_count?: number
    inactive_membership_count?: number
    inactive_client_count?: number
    expiring_membership_count?: number
    expired_membership_count?: number
    pending_payment_count?: number
    late_payment_count: number
    ready_prescriptions_count?: number
    urgent_followup_count?: number
    attention_followup_count?: number
    average_weekly_completion: number | null
  }
  risk_distribution: ChartSeriesPoint[]
  payment_distribution: ChartSeriesPoint[]
  membership_distribution?: ChartSeriesPoint[]
  followup_distribution?: ChartSeriesPoint[]
  prescription_distribution: ChartSeriesPoint[]
  inactivity_distribution: ChartSeriesPoint[]
  attendance_trend: ChartSeriesPoint[]
  sessions_trend: ChartSeriesPoint[]
  revenue_monthly: ChartSeriesPoint[]
  plan_distribution: ChartSeriesPoint[]
  top_risk_members: Array<{
    id: number
    full_name: string
    riesgo_adherencia: number
    nivel_riesgo: 'low' | 'medium' | 'high'
    payment_status: 'paid' | 'pending' | 'late' | null
    days_since_last_checkin: number | null
    next_action: string
  }>
  members_needing_followup?: Array<{
    id: number
    full_name: string
    email: string
    followup_status: 'ok' | 'attention' | 'urgent'
    membership_status: EstadoCliente | 'pending' | 'active' | 'expiring' | 'expired' | 'suspended' | 'cancelled' | 'none'
    membership_name: string | null
    membership_end_date: string | null
    payment_status: 'paid' | 'pending' | 'late' | null
    days_since_last_checkin: number | null
    weekly_completion: number | null
    reason: string
    next_action: string
  }>
  insights: string[]
}

export type ChartsOverview = MemberChartsOverview | TrainerChartsOverview

// --- Plans ---
export type GoalType = 'fat_loss' | 'muscle_gain' | 'endurance' | 'flexibility' | 'maintenance' | 'general'
export type MuscleGroup = 'chest' | 'back' | 'lats' | 'shoulders' | 'traps' | 'biceps' | 'triceps' | 'forearms' | 'legs' | 'quadriceps' | 'hamstrings' | 'glutes' | 'calves' | 'adductors' | 'abductors' | 'hip_flexors' | 'core' | 'abs' | 'obliques' | 'lower_back' | 'full_body' | 'cardio'
export type DayLabel = 'A' | 'B' | 'C' | 'D' | 'E' | 'F' | 'G'
export type DayOfWeek = 'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun'
export type ExerciseType = 'strength' | 'timed'
export type WeightSuggestionUnit = 'kg' | 'lb'

export interface GymMachine {
  id: number
  name: string
  category: string
  notes: string
  is_active: boolean
  es_catalogo_base?: boolean
}

export interface Exercise {
  id: number
  workout_day: number
  catalogo_ejercicio?: number | null
  catalogo_detalle?: CatalogExercise | null
  imagen_referencia_url?: string
  imagen_visual_url?: string
  video_url?: string
  video_display_url?: string
  video_pendiente?: boolean
  name: string
  muscle_group: MuscleGroup
  exercise_type: ExerciseType
  sets: number | null
  reps_range: string
  target_minutes: number | null
  duracion_trabajo_segundos?: number | null
  machine: number | null
  machine_detail?: GymMachine | null
  weight_suggestion_kg: number | null
  weight_suggestion_unit?: WeightSuggestionUnit
  rest_seconds: number
  descanso_entre_ejercicios_segundos?: number
  technique_notes: string
  order: number
  previous_log?: PreviousExerciseLog | null
}

export interface PreviousExerciseLog {
  session_id: number
  date: string
  sets_completed: number
  reps_completed: number
  minutes_completed: number | null
  weight_used_kg: number | null
  rpe: number | null
  weight_delta_kg: number | null
}

export interface WorkoutDay {
  id: number
  plan: number
  name: string
  day_label: DayLabel
  day_of_week: DayOfWeek
  order: number
  exercises: Exercise[]
}

export interface TrainingPlan {
  id: number
  member: number
  trainer: number
  member_name?: string
  member_email?: string
  member_photo?: string | null
  name: string
  goal: GoalType
  start_date: string
  end_date: string | null
  weeks_duration: number
  days_per_week: number
  is_active: boolean
  status?: TrainingPlanStatus
  level?: TrainingPlanLevel
  notes?: string
  archived_at?: string | null
  finished_at?: string | null
  numero_version?: number
  publicado_en?: string | null
  publicado_por?: number | null
  plan_origen?: number | null
  plantilla_origen?: number | null
  modo_ejecucion?: 'weekly' | 'cycle'
  indice_bloque_actual?: number
  workout_days?: WorkoutDay[]
}

export type TrainingPlanStatus = 'draft' | 'active' | 'scheduled' | 'finished' | 'archived'
export type TrainingPlanLevel = 'beginner' | 'intermediate' | 'advanced' | 'custom'

export interface PrescriptionSummary {
  situacion_prescriptiva: string
  riesgo_adherencia: number
  nivel_riesgo: 'low' | 'medium' | 'high'
  motivos_riesgo: string[]
  recommended_goal: string
  recommended_days_per_week: number
  recommended_calories: {
    min: number
    max: number
  }
  recomendaciones: string[]
  advertencias: string[]
  active_plan_id: number | null
  active_nutrition_profile_id: number | null
}

export interface ActivePrescription {
  member: number
  trainer: {
    id: number
    nombre: string
    correo: string
  } | null
  plan_activo: TrainingPlan | null
  dias: WorkoutDay[]
  entrenamiento_hoy: TodayWorkout | null
  perfil_nutricional: NutritionProfile | null
  guias_vinculadas: PlanNutritionLink[]
  estado_prescripcion: {
    tiene_plan_activo: boolean
    tiene_dias: boolean
    tiene_ejercicios: boolean
    tiene_nutricion: boolean
    tiene_guias: boolean
    esta_lista_para_member: boolean
  }
}

export interface TrainingTemplateExercise {
  id: number
  dia: number
  catalogo_ejercicio?: number | null
  catalogo_detalle?: CatalogExercise | null
  imagen_referencia_url?: string
  url_video?: string
  maquina?: number | null
  maquina_detalle?: GymMachine | null
  imagen_visual_url?: string
  video_display_url?: string
  nombre: string
  grupo_muscular: MuscleGroup
  tipo_ejercicio: ExerciseType
  series: number | null
  rango_repeticiones: string
  minutos_objetivo: number | null
  duracion_trabajo_segundos?: number | null
  peso_sugerido_kg: number | null
  unidad_peso_sugerido?: WeightSuggestionUnit
  descanso_segundos: number
  descanso_entre_ejercicios_segundos?: number
  notas_tecnicas: string
  orden: number
}

export interface TrainingTemplateDay {
  id: number
  plantilla: number
  nombre: string
  etiqueta_dia: DayLabel
  dia_semana?: DayOfWeek | null
  orden: number
  ejercicios: TrainingTemplateExercise[]
}

export interface TrainingTemplate {
  id: number
  clientes_vigentes?: number
  trainer: number
  trainer_nombre: string
  nombre: string
  descripcion: string
  objetivo: GoalType
  nivel_adherencia_recomendado: 'low' | 'medium' | 'high'
  dias_por_semana_sugeridos: number
  esta_activa: boolean
  es_compartida?: boolean
  disponible_clientes?: boolean
  modo_ejecucion?: 'weekly' | 'cycle'
  creada_en: string
  dias: TrainingTemplateDay[]
}

export type TrainingTemplateSummary = Pick<TrainingTemplate,
  'id' | 'nombre' | 'descripcion' | 'objetivo' | 'esta_activa' | 'clientes_vigentes'
> & { dias_count: number; ejercicios_count: number }

export interface RoutineAssignmentState {
  puede_publicar: boolean
  motivo_bloqueo: 'membresia' | null
  plan_vigente: { id: number; nombre: string; fecha_fin: string | null } | null
  plan_programado: { id: number; nombre: string; fecha_inicio: string } | null
}

export interface TrainingTemplateUpdatePayload {
  disponible_clientes?: boolean
  nombre: string
  descripcion: string
  objetivo: GoalType
  nivel_adherencia_recomendado: 'low' | 'medium' | 'high'
  dias_por_semana_sugeridos: number
  esta_activa: boolean
  modo_ejecucion?: 'weekly' | 'cycle'
  dias?: TrainingTemplateDayPayload[]
}

export type TrainingTemplateDayPayload = Pick<TrainingTemplateDay, 'nombre' | 'etiqueta_dia' | 'dia_semana' | 'orden'> & {
  ejercicios: TrainingTemplateExercisePayload[]
}

export type TrainingTemplateExercisePayload = Pick<TrainingTemplateExercise,
  'catalogo_ejercicio' | 'imagen_referencia_url' | 'url_video' | 'maquina' | 'nombre' |
  'grupo_muscular' | 'tipo_ejercicio' | 'series' | 'rango_repeticiones' | 'minutos_objetivo' | 'duracion_trabajo_segundos' |
  'peso_sugerido_kg' | 'unidad_peso_sugerido' | 'descanso_segundos' | 'descanso_entre_ejercicios_segundos' | 'notas_tecnicas' | 'orden'
>

export type TrainingTemplatePayload = Pick<TrainingTemplateUpdatePayload,
  'nombre' | 'descripcion' | 'objetivo' | 'nivel_adherencia_recomendado' |
  'dias_por_semana_sugeridos' | 'esta_activa' | 'disponible_clientes'
> & {
  modo_ejecucion: 'weekly' | 'cycle'
  dias: TrainingTemplateDayPayload[]
}

export interface TrainingPlanPayload {
  member: number
  name: string
  goal: GoalType
  start_date: string
  end_date?: string | null
  weeks_duration: number
  days_per_week: number
  is_active: boolean
  status?: TrainingPlanStatus
  level?: TrainingPlanLevel
  notes?: string
}

export interface CompleteTrainingPlanPayload {
  member: number
  name: string
  goal: GoalType
  start_date: string
  end_date?: string | null
  weeks_duration: number
  days_per_week: number
  status: TrainingPlanStatus
  level: TrainingPlanLevel
  notes?: string
  conflict_strategy: 'keep' | 'replace_active' | 'schedule_after_active'
  modo_ejecucion?: 'weekly' | 'cycle'
  days: Array<{
    name: string
    day_label: DayLabel
    day_of_week?: DayOfWeek | null
    order: number
    exercises: Array<Omit<ExercisePayload, 'workout_day'>>
  }>
}

export interface TrainingPlansSummary {
  active: number
  draft: number
  ending_soon: number
  members_without_active_plan: number
}

export interface WorkoutDayPayload {
  plan: number
  name: string
  day_label: DayLabel
  day_of_week: DayOfWeek
  order: number
}

export interface DuplicateWorkoutDayPayload {
  name: string
  day_label: DayLabel
  day_of_week?: DayOfWeek | null
}

export interface ExercisePayload {
  descanso_entre_ejercicios_segundos?: number
  workout_day: number
  catalogo_ejercicio?: number | null
  imagen_referencia_url?: string
  video_url?: string
  name: string
  muscle_group: MuscleGroup
  exercise_type: ExerciseType
  sets: number | null
  reps_range: string
  target_minutes: number | null
  duracion_trabajo_segundos?: number | null
  machine?: number | null
  weight_suggestion_kg?: number | null
  weight_suggestion_unit?: WeightSuggestionUnit
  rest_seconds: number
  technique_notes?: string
  order: number
}

export interface TodayWorkout {
  id: number
  name: string
  day_label: DayLabel
  day_of_week: DayOfWeek
  exercises: Exercise[]
  today_session_id: number | null
  today_session_completed: boolean
  today_session_started: boolean
  descripcion_general?: string
  progreso_sesion?: {
    total: number
    realizados: number
    omitidos: number
    pendientes: number
    ejercicios: Array<{ exercise_id: number; estado: 'realizado' | 'omitido' }>
  }
  modo_ejecucion?: 'weekly' | 'cycle'
  posicion_ciclo?: number
  total_bloques_ciclo?: number
}

export interface ExerciseProgressPayload {
  exercise_id: number
  estado: 'realizado' | 'omitido'
}

export interface CatalogExercise {
  id: number
  identificador_origen: string
  nombre: string
  categoria: string
  parte_cuerpo: string
  equipo: string
  musculo_objetivo: string
  grupo_muscular: string
  musculos_secundarios: string[]
  instrucciones_es: string
  pasos_es: string[]
  imagen_url: string
  animacion_url: string
  video_url?: string
  atribucion_media: string
  version_origen: string
  esta_activo: boolean
  es_catalogo_base?: boolean
  grupo_muscular_plan?: MuscleGroup | ''
  maquina_recomendada?: number | null
}

export interface WeeklyWorkoutStatus {
  date: string
  workout_day_name: string | null
  workout_day_id: number | null
  day_of_week: DayOfWeek
  day_label: DayLabel | null
  has_workout: boolean
  is_rest_day: boolean
  session_id: number | null
  is_completed: boolean
}

// --- Attendance ---
export interface Attendance {
  id: number
  member: number
  member_name?: string
  member_email?: string
  check_in_time: string
  attendance_date: string
  check_out_time: string | null
  duration_minutes: number | null
  gym_class?: number | null
  checked_in_by?: number | null
  checked_in_by_name?: string | null
  is_manual_override?: boolean
  notes: string
  es_excepcion_comercial: boolean
  motivo_excepcion: string
}

export interface CheckInBlockedResponse {
  blocked: true
  reason: 'payment_overdue' | 'payment_required' | 'member_inactive'
  days_overdue: number
}

// --- Progress ---
export interface ProgressLog {
  id: number
  member: number
  recorded_at: string
  weight_kg: number | null
  height_cm: number | null
  body_fat_pct: number | null
  muscle_mass_kg: number | null
  waist_cm: number | null
  notes: string
  source: string
}

export interface WorkoutSession {
  origen?: 'plan' | 'libre'
  progreso_guiado?: ProgresoGuiado
  id: number
  motivo_cierre?: 'automatica' | 'anticipada' | 'manual' | ''
  detalle_iniciado?: {
    prescripcion?: Exercise[]
    plan_nombre?: string
    dia_nombre?: string
    ejercicios?: Array<{ id: number; nombre: string; tipo?: string; series?: number | null; repeticiones?: string; minutos?: number | null; duracion_trabajo_segundos?: number | null; descanso_segundos?: number; catalogo?: Partial<CatalogExercise> }>
  }
  member: number
  workout_day: number | null
  attendance: number | null
  started_at: string
  completed_at: string | null
  is_completed: boolean
  overall_feeling: number | null
  trainer_notes: string
  exercise_logs?: ExerciseLog[]
  workout_day_name?: string
  plan_name?: string
}

export interface ProgresoGuiado {
  revision: number
  indice: number
  fase: 'previa' | 'preparacion' | 'trabajo' | 'descanso' | 'descanso_ejercicio' | 'terminado'
  registros: Record<string, Array<'realizado' | 'omitido'>>
  restante: number
  fin_fase: string | null
  pausado: boolean
  ultima_accion: string | null
}

export interface ExerciseLog {
  id: number
  session: number
  exercise: number
  exercise_name?: string
  sets_completed: number
  reps_completed: number
  minutes_completed: number | null
  weight_used_kg: number | null
  rpe: number | null
  notes: string
  estado: 'realizado' | 'omitido'
}

export interface ExerciseLogPayload {
  exercise_id: number
  sets_completed?: number
  reps_completed?: number
  minutes_completed?: number
  weight_used_kg?: number
  rpe?: number
  notes?: string
}

export interface CompleteWorkoutSessionPayload {
  overall_feeling?: number
  trainer_notes?: string
  body_weight_kg?: number
  waist_cm?: number
  body_fat_pct?: number
  muscle_mass_kg?: number
  omitir_pendientes?: boolean
}

export interface ProgressByExercise {
  exercise_name: string
  data_points: Array<{
    date: string
    exercise_type?: ExerciseType
    weight_used_kg: number | null
    sets: number
    reps_completed: number
    minutes_completed?: number | null
    rpe: number | null
  }>
}

// --- Billing ---
export type PaymentStatus = 'paid' | 'pending' | 'late' | 'void'

export interface PaymentSchedule {
  id: number
  member: number
  subscription?: number | null
  plan: number | null
  due_date: string
  period_start: string | null
  period_end: string | null
  recurrence_type: string
  grace_period_days: number
  auto_generate_next?: boolean
  is_active: boolean
  subscription_detail?: MemberSubscription | null
}

export interface PaymentRecord {
  revision_sin_asistencias?: boolean
  periodo_inicio?: string | null
  periodo_fin?: string | null
  comprobante_correo?: { estado: string; destinatario: string }
  vigencia_pago?: { inicio: string; fin: string; reinicia: boolean } | null
  membresia_confirmada?: { can_check_in: boolean; end_date: string | null; estado_cliente: string }
  asistencia_automatica?: { estado: 'registrada' | 'existente' | 'salida_registrada' | 'ingreso_vencido' | 'sin_ingreso_pendiente'; asistencia_id: number | null } | null
  id: number
  schedule: number
  subscription_id?: number | null
  member_id?: number
  member_name?: string
  due_date: string
  amount: string
  paid_at: string | null
  status: PaymentStatus
  method_used: number | null
  payment_reference: string
  receipt_issued_at: string | null
  receipt_number: string | null
  metodo_registrado: 'cash' | 'sinpe' | 'transfer' | 'other' | ''
  registrado_por: number | null
  notes: string
  days_overdue: number
  plan_name?: string | null
}

export interface PaymentMethod {
  id: number
  member: number
  type: 'cash' | 'sinpe' | 'transfer' | 'card' | 'other'
  details: string
  is_default: boolean
  is_active: boolean
}

// --- Alerts ---
export interface InactivityAlert {
  id: number
  member: number
  created_at: string
  last_checkin_date: string | null
  days_inactive: number
  status: 'new' | 'in_follow_up' | 'resolved' | 'dismissed'
  resolved: boolean
  resolved_by: number | null
  resolved_at: string | null
  status_changed_by: number | null
  status_changed_at: string | null
  status_change_reason: string
  reopened_at: string | null
  member_name: string
  member_email: string
  member_phone: string
  member_photo: string | null
  membership_status: EstadoCliente | 'none' | 'pending' | 'active' | 'expiring' | 'expired' | 'suspended' | 'cancelled'
  membership_name: string | null
  membership_end_date: string | null
  weekly_attendance_average: number
  priority: 'low' | 'medium' | 'high' | 'urgent' | null
  last_contact: InactivityAlertContact | null
  latest_note: string
  recommended_action: string
  whatsapp_url: string | null
}

export interface InactivityAlertContact {
  id: number
  member: number
  trainer: number
  trainer_name: string
  alert: number
  contacted_at: string
  method: 'whatsapp' | 'call' | 'email' | 'in_person'
  result: string
  note: string
  next_follow_up_date: string | null
  created_at: string
}

export interface InactivityAlertSummary {
  new_alerts: number
  in_follow_up: number
  resolved_this_month: number
  recovered_this_month: number
  attention_message: string
}

export interface MemberWithoutInactivityAlert {
  id: number
  full_name: string
  email: string
  photo: string | null
  message: string
}

export interface Notification {
  id: number
  user: number
  message: string
  type?: 'inactivity' | 'payment_due' | 'payment_overdue' | 'plan_assigned' | 'trainer_message' | 'system'
  read: boolean
  created_at: string
}

// --- Nutrition ---
export interface NutritionProfile {
  id: number
  training_plan: number
  goal_type: string
  calorie_range_min: number | null
  calorie_range_max: number | null
  protein_focus: string
  carb_strategy: string
  hydration_recommendation: string
}

export interface NutritionTemplate {
  id: number
  trainer: number
  trainer_nombre: string
  nombre: string
  descripcion: string
  goal_type: string
  nivel_adherencia_recomendado: 'low' | 'medium' | 'high'
  calorie_range_min: number
  calorie_range_max: number
  protein_focus: string
  carb_strategy: string
  hydration_recommendation: string
  esta_activa: boolean
  creada_en: string
}

export interface NutritionProfilePayload {
  training_plan: number
  goal_type: string
  calorie_range_min: number | null
  calorie_range_max: number | null
  protein_focus: string
  carb_strategy: string
  hydration_recommendation: string
}

export interface NutritionGuideline {
  id: number
  title: string
  goal_type: string
  description: string
  recommended_foods: string
  foods_to_limit: string
  timing_suggestions: string
}

export interface PlanNutritionLink {
  id: number
  plan: number
  guideline: NutritionGuideline
  priority_order: number
}

export interface PlanNutritionLinkPayload {
  plan: number
  guideline_id: number
  priority_order: number
}

// --- AI Chat ---
export type AIChatMode = 'member' | 'trainer_member'

export interface AIChatMessage {
  id: number
  member: number
  conversation_id: number
  mode: AIChatMode
  role: 'user' | 'assistant'
  content: string
  tokens_used: number
  created_at: string
}

export interface AIChatRequest {
  message: string
  member_id?: number
  conversation_id?: number
}

export interface AIChatResponse {
  role: 'assistant'
  content: string
  tokens_used?: number
  message_id?: number
  conversation_id?: number
  mode?: AIChatMode
  fallback_used?: boolean
  engine_mode?: 'deterministic' | 'local_hybrid' | 'gemini_hybrid' | 'openrouter_hybrid' | 'copilot_hybrid'
  local_llm_used?: boolean
  response_source?: 'rules' | 'local_model' | 'gemini' | 'openrouter' | 'copilot'
  suggested_prompts?: string[]
  remaining_messages?: number
  limit?: number
  limit_reached?: boolean
  sendable?: boolean
  message_text?: string
  priority_detected?: 'payment' | 'adherence' | 'workout' | 'nutrition' | 'general' | ''
  intent_detected?: 'payment' | 'adherence' | 'workout' | 'nutrition' | 'client_message' | 'full_analysis' | 'general' | ''
  error?: boolean
}

export interface AgenteAdministracionRequest {
  pregunta: string
}

export interface AgenteAdministracionResponse {
  duracion_ms?: number
  desde_cache?: boolean
  generado_en?: string
  respuesta: string
  fuente: 'gemini' | 'openrouter' | 'copilot' | 'rules'
  respaldo_activo: boolean
  codigo_proveedor: number | null
  agentes_consultados: string[]
  agentes: Array<{
    id: string
    nombre: string
    prioridad: 'alta' | 'media' | 'normal'
    hallazgo: string
    siguiente_paso: string
    acciones?: Array<{ etiqueta: string; url: string; criterio: string }>
  }>
}

export interface IndicadoresAdministrativos {
  generado_en: string
  indicadores: Array<{
    id: string
    titulo: string
    valor: number
    criterio: string
    casos: Array<{ cliente_id: number; nombre: string; detalle: string; url: string }>
  }>
}

export interface AIChatSendMessageRequest {
  member_id: number
  message_text: string
  conversation_id?: number
  source_message_id?: number
}

export interface AIChatSendMessageResponse {
  sent: boolean
  already_sent: boolean
  notification_id: number
  message_text: string
}

export interface AIChatContext {
  mode: AIChatMode
  conversation_id: number | null
  limit: number | null
  remaining_messages: number | null
  requires_member_selection: boolean
  fallback_available: boolean
  engine_mode: 'deterministic' | 'local_hybrid' | 'gemini_hybrid' | 'openrouter_hybrid' | 'copilot_hybrid'
  local_llm_available: boolean
  response_source: 'rules' | 'local_model' | 'gemini' | 'openrouter' | 'copilot'
  suggested_prompts: string[]
  member: {
    id: number
    full_name: string
    email: string
    riesgo_adherencia: number
    nivel_riesgo: 'low' | 'medium' | 'high'
    siguiente_accion: string
    estado_prescripcion: 'sin_plan' | 'incompleta' | 'lista'
    trainer_asignado_nombre: string | null
    last_checkin: string | null
    unread_notifications: number
  } | null
  summary: {
    active_plan_name: string | null
    active_plan_id: number | null
    today_has_workout: boolean
    today_workout_name: string | null
    resumen_hoy: string
    payment_status: 'paid' | 'pending' | 'late' | null
    days_until_due: number | null
    days_overdue: number | null
    nutrition_goal: string | null
    weekly_sessions_done: number
    streak_asistencia: number
    cumplimiento_semanal: number | null
    inactivity_alert: boolean
    tiene_plan_activo: boolean
    prescripcion_lista: boolean
    risk_reasons: string[]
  } | null
  analysis_context: {
    trainer_name: string | null
    risk_level: 'low' | 'medium' | 'high'
    risk_reasons: string[]
    next_action: string
    payment_status: 'paid' | 'pending' | 'late' | null
    days_until_due: number | null
    days_overdue: number | null
    last_checkin: string | null
    unread_notifications: number
    today_has_workout: boolean
    today_workout_name: string | null
    active_plan_name: string | null
    weekly_sessions_done: number
    streak_asistencia: number
    cumplimiento_semanal: number | null
    nutrition_goal: string | null
    inactivity_alert: boolean
    prescription_status: 'sin_plan' | 'incompleta' | 'lista'
    prescription_readiness: {
      tiene_plan_activo: boolean
      tiene_dias: boolean
      tiene_ejercicios: boolean
      tiene_nutricion: boolean
      tiene_guias: boolean
      esta_lista_para_member: boolean
      estado?: 'sin_plan' | 'incompleta' | 'lista'
    }
    has_today_workout: boolean
  } | null
  trainer_assistant?: {
    overall_status: 'excellent' | 'needs_follow_up' | 'immediate_attention'
    detected_insights: Array<{
      code: string
      title: string
      detail: string
      severity: 'positive' | 'neutral' | 'info' | 'warning' | 'critical'
    }>
    quick_questions: Array<{
      label: string
      prompt: string
    }>
    missing_data: string[]
    dossier: {
      member: {
        id: number
        full_name: string
        email: string
        phone: string
        join_date: string | null
        is_active: boolean
        trainer_name: string | null
      }
      membership: {
        membership_id: number | null
        plan_name: string | null
        status: string | null
        start_date: string | null
        end_date: string | null
        days_remaining: number | null
        price: string | null
        can_check_in: boolean
        access_reason: string | null
      }
      payments: {
        pending_count: number
        late_count: number
        next_pending: Record<string, unknown> | null
        last_paid: Record<string, unknown> | null
        recent_records: Array<Record<string, unknown>>
      }
      attendance: {
        last_attendance_date: string | null
        days_since_last_attendance: number | null
        checkins_last_30_days: number
        checkins_previous_30_days: number
        checkins_last_90_days: number
        weekly_average_last_30_days: number
        weekly_average_previous_30_days: number
        trend: 'increasing' | 'decreasing' | 'stable'
        recent_notes: string[]
      }
      training: {
        active_plan: Record<string, unknown> | null
        days_count: number
        exercise_count: number
        today_workout_name: string | null
        completed_sessions_last_30_days: number
        latest_session_date: string | null
        latest_session_completed: boolean | null
        latest_trainer_notes: string
        exercise_highlights: Array<Record<string, unknown>>
      }
      progress: {
        physical_summary: Record<string, unknown>
        days_since_last_measurement: number | null
        recent_measurements: Array<Record<string, unknown>>
      }
      alerts: {
        has_open_alert: boolean
        open_alert_status: string | null
        open_alert_days_inactive: number | null
        latest_alert_status: string | null
        latest_alert_reason: string
        latest_contact: Record<string, unknown> | null
      }
    }
  } | null
}

// --- Classes ---
export interface GymClass {
  id: number
  name: string
  description: string
  trainer: number
  capacity: number
  scheduled_at: string
  duration_minutes: number
  location: string
  is_active: boolean
}

// --- Pagination ---
export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

// --- API Error ---
export interface ApiError {
  message: string
  status: number
  data?: Record<string, unknown>
}

export interface AuthBlockedResponse {
  error: string
  code: 'payment_access_blocked'
  reason: 'payment_overdue_30d'
  days_overdue: number
}
