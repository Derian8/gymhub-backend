import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { plansApi } from '../api/plansApi'
import { extractApiError, pesoSugeridoEnKg, pesoSugeridoParaMostrar } from '@/shared/lib/utils'
import type { DayLabel, DayOfWeek, MuscleGroup, TrainingPlan, WorkoutDay } from '@/shared/types'

export function NuevaRutinaEntrenador({ cliente, creada }: { cliente: { id: number; nombre: string }; creada: (plan: TrainingPlan) => void }) {
  const [abierto, setAbierto] = useState(false)
  const [nombre, setNombre] = useState('')
  const [fecha, setFecha] = useState('')
  const [semanas, setSemanas] = useState('')
  const [dias, setDias] = useState('')
  const guardar = useMutation({
    mutationFn: () => plansApi.createPlan({ member: cliente.id, name: nombre.trim(), goal: 'general', start_date: fecha, weeks_duration: Number(semanas), days_per_week: Number(dias), status: 'draft', is_active: false }),
    onSuccess: (plan) => { creada(plan); setAbierto(false); toast.success('Borrador creado; añade sus días y ejercicios') },
    onError: (error) => toast.error(extractApiError(error)),
  })
  if (!abierto) return <button type="button" className="btn-secondary" onClick={() => setAbierto(true)}>Crear rutina desde cero</button>
  return <form className="space-y-2 rounded border p-3" onSubmit={(event) => { event.preventDefault(); guardar.mutate() }}>
    <h3 className="font-semibold">Nueva rutina para {cliente.nombre}</h3>
    <label className="block">Nombre de la rutina<input className="input" required maxLength={200} value={nombre} onChange={(event) => setNombre(event.target.value)} /></label>
    <label className="block">Fecha inicial<input className="input" type="date" required value={fecha} onChange={(event) => setFecha(event.target.value)} /></label>
    <label className="block">Duración en semanas<input className="input" type="number" min="1" max="52" required value={semanas} onChange={(event) => setSemanas(event.target.value)} /></label>
    <label className="block">Días por semana<input className="input" type="number" min="1" max="7" required value={dias} onChange={(event) => setDias(event.target.value)} /></label>
    <button className="btn-primary" disabled={guardar.isPending}>Crear borrador</button>{' '}<button type="button" className="btn-secondary" onClick={() => setAbierto(false)}>Cancelar</button>
  </form>
}

const diasSemana: { valor: DayOfWeek; nombre: string }[] = [
  { valor: 'mon', nombre: 'Lunes' }, { valor: 'tue', nombre: 'Martes' }, { valor: 'wed', nombre: 'Miércoles' },
  { valor: 'thu', nombre: 'Jueves' }, { valor: 'fri', nombre: 'Viernes' }, { valor: 'sat', nombre: 'Sábado' }, { valor: 'sun', nombre: 'Domingo' },
]

export function NuevoDiaEntrenador({ plan, dias, actualizar }: { plan: TrainingPlan; dias: WorkoutDay[]; actualizar: () => void }) {
  const [nombre, setNombre] = useState('')
  const [dia, setDia] = useState<DayOfWeek>('mon')
  const guardar = useMutation({
    mutationFn: () => plansApi.createWorkoutDay({ plan: plan.id, name: nombre.trim(), day_label: ('ABCDEFG'[dias.length] || 'G') as DayLabel, day_of_week: dia, order: Math.max(-1, ...dias.map((item) => item.order)) + 1 }),
    onSuccess: () => { setNombre(''); actualizar(); toast.success('Día agregado') },
    onError: (error) => toast.error(extractApiError(error)),
  })
  return <form className="space-y-2 border-t pt-4" onSubmit={(event) => { event.preventDefault(); guardar.mutate() }}>
    <h3 className="font-semibold">Agregar día de entrenamiento</h3>
    <label className="block">Nombre del día<input className="input" maxLength={200} required value={nombre} onChange={(event) => setNombre(event.target.value)} /></label>
    <label className="block">Día de la semana<select className="input" value={dia} onChange={(event) => setDia(event.target.value as DayOfWeek)}>{diasSemana.map((item) => <option value={item.valor} key={item.valor}>{item.nombre}</option>)}</select></label>
    <button className="btn-secondary" disabled={guardar.isPending || dias.length >= 7}>Agregar día</button>
  </form>
}

const grupos: { valor: MuscleGroup; nombre: string }[] = [
  { valor: 'chest', nombre: 'Pecho' }, { valor: 'back', nombre: 'Espalda' }, { valor: 'shoulders', nombre: 'Hombros' },
  { valor: 'biceps', nombre: 'Bíceps' }, { valor: 'triceps', nombre: 'Tríceps' }, { valor: 'legs', nombre: 'Piernas' },
  { valor: 'lats', nombre: 'Dorsales' }, { valor: 'traps', nombre: 'Trapecios' }, { valor: 'forearms', nombre: 'Antebrazos' },
  { valor: 'quadriceps', nombre: 'Cuádriceps' }, { valor: 'hamstrings', nombre: 'Isquiotibiales' }, { valor: 'glutes', nombre: 'Glúteos' },
  { valor: 'calves', nombre: 'Pantorrillas' }, { valor: 'adductors', nombre: 'Aductores' }, { valor: 'abductors', nombre: 'Abductores' },
  { valor: 'hip_flexors', nombre: 'Flexores de cadera' }, { valor: 'core', nombre: 'Zona media' }, { valor: 'abs', nombre: 'Abdominales' },
  { valor: 'obliques', nombre: 'Oblicuos' }, { valor: 'lower_back', nombre: 'Zona lumbar' }, { valor: 'full_body', nombre: 'Cuerpo completo' }, { valor: 'cardio', nombre: 'Cardio' },
]

export function NuevoEjercicioEntrenador({ dia, actualizar }: { dia: WorkoutDay; actualizar: () => void }) {
  const [abierto, setAbierto] = useState(false)
  const [busqueda, setBusqueda] = useState('')
  const [catalogoId, setCatalogoId] = useState('')
  const [grupo, setGrupo] = useState<MuscleGroup | ''>('')
  const [tipo, setTipo] = useState<'strength' | 'timed'>('strength')
  const [series, setSeries] = useState('')
  const [reps, setReps] = useState('')
  const [segundos, setSegundos] = useState('')
  const [descanso, setDescanso] = useState('')
  const [descansoEjercicios, setDescansoEjercicios] = useState('0')
  const [peso, setPeso] = useState('')
  const [unidad, setUnidad] = useState<'kg' | 'lb'>('kg')
  const [notas, setNotas] = useState('')
  const catalogo = useQuery({ queryKey: ['catalogo-entrenador', busqueda], queryFn: () => plansApi.catalogExercises({ search: busqueda }), enabled: abierto && busqueda.trim().length >= 2 })
  const seleccionado = catalogo.data?.results.find((item) => item.id === Number(catalogoId))
  const guardar = useMutation({
    mutationFn: () => plansApi.createExercise({ workout_day: dia.id, catalogo_ejercicio: seleccionado!.id, name: seleccionado!.nombre, muscle_group: grupo as MuscleGroup, exercise_type: tipo, sets: Number(series), reps_range: tipo === 'strength' ? reps : '', target_minutes: null, duracion_trabajo_segundos: tipo === 'timed' ? Number(segundos) : null, rest_seconds: Number(descanso), descanso_entre_ejercicios_segundos: Number(descansoEjercicios), weight_suggestion_kg: peso.trim() === '' ? null : pesoSugeridoEnKg(Number(peso), unidad), weight_suggestion_unit: unidad, technique_notes: notas.trim(), order: Math.max(-1, ...dia.exercises.map((item) => item.order)) + 1 }),
    onSuccess: () => { setAbierto(false); setBusqueda(''); setCatalogoId(''); setGrupo(''); setTipo('strength'); setSeries(''); setReps(''); setSegundos(''); setPeso(''); setUnidad('kg'); setNotas(''); setDescanso(''); setDescansoEjercicios('0'); actualizar(); toast.success('Ejercicio agregado') },
    onError: (error) => toast.error(extractApiError(error)),
  })
  if (!abierto) return <button type="button" className="btn-secondary" onClick={() => setAbierto(true)}>Agregar ejercicio</button>
  return <form className="space-y-2 rounded border p-3" onSubmit={(event) => { event.preventDefault(); if (seleccionado) guardar.mutate() }}>
    <h4 className="font-semibold">Agregar ejercicio a {dia.name}</h4>
    <label className="block">Buscar en el catálogo<input className="input" value={busqueda} onChange={(event) => { setBusqueda(event.target.value); setCatalogoId('') }} /></label>
    {catalogo.isError && <p role="alert">No se pudo consultar el catálogo.</p>}
    {catalogo.data?.next && <p className="text-sm">Hay más resultados; especifica la búsqueda.</p>}
    <label className="block">Ejercicio con demostración<select className="input" required value={catalogoId} onChange={(event) => setCatalogoId(event.target.value)}><option value="">Selecciona un ejercicio</option>{catalogo.data?.results.filter((item) => item.imagen_url || item.animacion_url).map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}</select></label>
    <label className="block">Grupo muscular<select className="input" required value={grupo} onChange={(event) => setGrupo(event.target.value as MuscleGroup)}><option value="">Selecciona un grupo</option>{grupos.map((item) => <option key={item.valor} value={item.valor}>{item.nombre}</option>)}</select></label>
    <label className="block">Tipo<select className="input" value={tipo} onChange={(event) => setTipo(event.target.value as 'strength' | 'timed')}><option value="strength">Por repeticiones</option><option value="timed">Por tiempo</option></select></label>
    <label className="block">Series<input className="input" type="number" min="1" max="20" required value={series} onChange={(event) => setSeries(event.target.value)} /></label>
    {tipo === 'strength' ? <label className="block">Repeticiones<input className="input" required pattern="[0-9]{1,3}(-[0-9]{1,3})?" placeholder="Ej. 8-10" value={reps} onChange={(event) => setReps(event.target.value)} /></label> : <label className="block">Trabajo en segundos<input className="input" type="number" min="1" max="36000" required value={segundos} onChange={(event) => setSegundos(event.target.value)} /></label>}
    <label className="block">Descanso entre series (segundos)<input className="input" type="number" min="0" max="600" required value={descanso} onChange={(event) => setDescanso(event.target.value)} /></label>
    <label className="block">Descanso después del ejercicio (segundos)<input className="input" type="number" min="0" max="600" required value={descansoEjercicios} onChange={(event) => setDescansoEjercicios(event.target.value)} /></label>
    <label className="block">Carga indicada (opcional)<input className="input" type="number" min="0" step="any" value={peso} onChange={(event) => setPeso(event.target.value)} /></label>
    <label className="block">Unidad<select className="input" value={unidad} onChange={(event) => { const nuevaUnidad = event.target.value as 'kg' | 'lb'; if (peso.trim()) setPeso(String(pesoSugeridoParaMostrar(pesoSugeridoEnKg(Number(peso), unidad), nuevaUnidad))); setUnidad(nuevaUnidad) }}><option value="kg">kg</option><option value="lb">lb</option></select></label>
    <label className="block">Indicaciones del entrenador<textarea className="input" value={notas} onChange={(event) => setNotas(event.target.value)} /></label>
    <button className="btn-primary" disabled={!seleccionado || guardar.isPending}>Guardar ejercicio nuevo</button>{' '}<button type="button" className="btn-secondary" onClick={() => setAbierto(false)}>Cancelar</button>
  </form>
}
