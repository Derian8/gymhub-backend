import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { plansApi } from '../api/plansApi'
import { apiClient } from '@/shared/api/client'
import { extractApiError, formatPesoSugerido, pesoSugeridoEnKg, pesoSugeridoParaMostrar } from '@/shared/lib/utils'
import type { Exercise, TrainingPlan } from '@/shared/types'
import { NuevaRutinaEntrenador, NuevoDiaEntrenador, NuevoEjercicioEntrenador } from './formulariosRutinaEntrenador'
import { HistorialEntrenador } from './HistorialEntrenador'

export function RutinasEntrenadorPage() {
  const [pagina, setPagina] = useState(1)
  const [paginaClientes, setPaginaClientes] = useState(1)
  const [cliente, setCliente] = useState<{ id: number; nombre: string } | null>(null)
  const [plan, setPlan] = useState<TrainingPlan | null>(null)
  const consultas = useQueryClient()
  const planes = useQuery({ queryKey: ['planes-entrenador', pagina], queryFn: () => plansApi.list({ page: String(pagina) }) })
  const clientes = useQuery({ queryKey: ['clientes-asignados', paginaClientes], queryFn: async () => (await apiClient.get<{ results: { id: number; nombre: string }[]; previous: string | null; next: string | null }>('/api/entrenador/clientes/', { params: { page: paginaClientes } })).data })
  const plantillas = useQuery({ queryKey: ['plantillas-entrenador'], queryFn: plansApi.trainingTemplates })
  const dias = useQuery({ queryKey: ['dias-entrenador', plan?.id], queryFn: () => plansApi.workoutDaysByPlan(plan!.id), enabled: Boolean(plan) })
  const accion = useMutation({
    mutationFn: async ({ tipo, id }: { tipo: 'publish' | 'revision' | 'compartir'; id: number }): Promise<TrainingPlan | null> => {
      if (tipo === 'publish') return plansApi.publishPlan(id)
      if (tipo === 'revision') return plansApi.createRevision(id)
      await plansApi.savePlanAsTemplate(id)
      return null
    },
    onSuccess: (resultado, variables) => {
      consultas.invalidateQueries({ queryKey: ['planes-entrenador'] })
      if (resultado) setPlan(resultado)
      toast.success(variables.tipo === 'publish' ? 'Rutina publicada' : variables.tipo === 'revision' ? 'Borrador creado' : 'Plantilla compartida con el equipo')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
  const aplicar = useMutation({
    mutationFn: (id: number) => plansApi.applyTrainingTemplate(id, { member_id: cliente!.id }),
    onSuccess: (borrador) => { consultas.invalidateQueries({ queryKey: ['planes-entrenador'] }); setPlan(borrador); toast.success('Plantilla copiada como borrador') },
    onError: (error) => toast.error(extractApiError(error)),
  })
  return <div className="space-y-6">
    <header><p className="label-base">Entrenamiento</p><h1 className="font-heading text-2xl font-bold">Rutinas asignadas</h1><p className="text-sm text-neutral-500">Consulta las rutinas de tus clientes asignados.</p></header>
    <section className="card space-y-3 p-5">
      {planes.isError && <p role="alert">No se pudieron cargar las rutinas.</p>}
      {planes.isLoading && <p>Cargando rutinas…</p>}
      {planes.data?.results.length === 0 && <p>No tienes rutinas asignadas.</p>}
      {planes.data?.results.map((item) => <button key={item.id} type="button" className="btn-secondary mr-2" onClick={() => { setPlan(item); setCliente({ id: item.member, nombre: item.member_name || 'Cliente' }) }}>{item.member_name || 'Cliente'} · {item.name}</button>)}
      {planes.data && (planes.data.previous || planes.data.next) && <div className="flex gap-2"><button className="btn-secondary" disabled={!planes.data.previous} onClick={() => { setPlan(null); setPagina(pagina - 1) }}>Anterior</button><span>Página {pagina}</span><button className="btn-secondary" disabled={!planes.data.next} onClick={() => { setPlan(null); setPagina(pagina + 1) }}>Siguiente</button></div>}
    </section>
    {plan && <section className="card space-y-4 p-5">
      <h2 className="font-heading text-xl font-bold">{plan.name} · {plan.member_name}</h2><p className="text-sm">Estado: {plan.status === 'draft' ? 'Borrador' : plan.status === 'active' ? 'Publicada' : plan.status}</p>
      <div className="flex flex-wrap gap-2">
        {plan.status === 'draft' && <button className="btn-primary" disabled={accion.isPending} onClick={() => { if (window.confirm('¿Publicar esta rutina? Se reemplazará la rutina activa del cliente.')) accion.mutate({ tipo: 'publish', id: plan.id }) }}>Publicar rutina</button>}
        {plan.status === 'active' && <button className="btn-secondary" disabled={accion.isPending} onClick={() => accion.mutate({ tipo: 'revision', id: plan.id })}>Crear borrador de revisión</button>}
        <button className="btn-secondary" disabled={accion.isPending} onClick={() => { if (window.confirm('La plantilla se compartirá con los demás entrenadores. Revisa que no contenga información privada del cliente. ¿Continuar?')) accion.mutate({ tipo: 'compartir', id: plan.id }) }}>Compartir como plantilla</button>
      </div>
      {dias.isError && <p role="alert">No se pudieron cargar los ejercicios.</p>}
      {dias.isLoading && <p>Cargando ejercicios…</p>}
      {dias.data?.results.map((dia) => <div key={dia.id} className="space-y-3 border-t border-neutral-200 pt-4 dark:border-neutral-800"><h3 className="font-semibold">{dia.name}</h3>{dia.exercises.map((ejercicio) => <EjercicioEntrenador key={ejercicio.id} ejercicio={ejercicio} editable={plan.status === 'draft'} actualizar={() => consultas.invalidateQueries({ queryKey: ['dias-entrenador', plan.id] })} />)}{plan.status === 'draft' && <NuevoEjercicioEntrenador dia={dia} actualizar={() => consultas.invalidateQueries({ queryKey: ['dias-entrenador', plan.id] })} />}</div>)}
      {dias.data?.next && <p>Esta rutina tiene más días; la vista completa de todos los días está pendiente.</p>}
      {plan.status === 'draft' && dias.data && !dias.data.next && <NuevoDiaEntrenador plan={plan} dias={dias.data.results} actualizar={() => consultas.invalidateQueries({ queryKey: ['dias-entrenador', plan.id] })} />}
    </section>}
    <section className="card space-y-3 p-5"><h2 className="font-heading text-xl font-bold">Biblioteca compartida</h2><p className="text-sm text-neutral-500">Selecciona un cliente asignado para copiar una plantilla como borrador.</p>
      {clientes.isError && <p role="alert">No se pudieron cargar los clientes asignados.</p>}
      {clientes.isLoading && <p>Cargando clientes asignados…</p>}
      {clientes.data && <><label>Cliente asignado<select className="input" value={cliente?.id ?? ''} onChange={(event) => { const seleccionado = clientes.data.results.find((item) => item.id === Number(event.target.value)); setCliente(seleccionado || null); setPlan(null) }}><option value="">Selecciona un cliente</option>{cliente && !clientes.data.results.some((item) => item.id === cliente.id) && <option value={cliente.id}>{cliente.nombre}</option>}{clientes.data.results.map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}</select></label>
        {(clientes.data.previous || clientes.data.next) && <div className="flex gap-2"><button className="btn-secondary" disabled={!clientes.data.previous} onClick={() => setPaginaClientes(paginaClientes - 1)}>Clientes anteriores</button><span>Página {paginaClientes}</span><button className="btn-secondary" disabled={!clientes.data.next} onClick={() => setPaginaClientes(paginaClientes + 1)}>Clientes siguientes</button></div>}</>}
      {cliente && <NuevaRutinaEntrenador key={cliente.id} cliente={cliente} creada={(nuevoPlan) => { setPlan(nuevoPlan); consultas.invalidateQueries({ queryKey: ['planes-entrenador'] }) }} />}
      {plantillas.isError && <p role="alert">No se pudo cargar la biblioteca.</p>}
      {plantillas.data?.results.filter((item) => item.esta_activa).map((item) => <div key={item.id} className="flex items-center justify-between gap-3 border-t border-neutral-200 pt-3 dark:border-neutral-800"><span>{item.nombre}</span><button className="btn-secondary" disabled={!cliente || aplicar.isPending} onClick={() => { if (window.confirm(`¿Crear un borrador de ${item.nombre} para ${cliente?.nombre || 'este cliente'}?`)) aplicar.mutate(item.id) }}>Usar plantilla</button></div>)}
    </section>
    {cliente && <HistorialEntrenador key={cliente.id} cliente={cliente} />}
  </div>
}

function EjercicioEntrenador({ ejercicio, editable, actualizar }: { ejercicio: Exercise; editable: boolean; actualizar: () => void }) {
  const [series, setSeries] = useState(String(ejercicio.sets ?? ''))
  const [repeticiones, setRepeticiones] = useState(ejercicio.reps_range)
  const [peso, setPeso] = useState(ejercicio.weight_suggestion_kg == null ? '' : String(pesoSugeridoParaMostrar(ejercicio.weight_suggestion_kg, ejercicio.weight_suggestion_unit)))
  const [pesoModificado, setPesoModificado] = useState(false)
  const [unidad, setUnidad] = useState<'kg' | 'lb'>(ejercicio.weight_suggestion_unit || 'kg')
  const [descanso, setDescanso] = useState(String(ejercicio.rest_seconds))
  const [trabajo, setTrabajo] = useState(String(ejercicio.duracion_trabajo_segundos ?? ((ejercicio.target_minutes || 0) * 60)))
  const [descansoEjercicios, setDescansoEjercicios] = useState(String(ejercicio.descanso_entre_ejercicios_segundos ?? 0))
  const [notas, setNotas] = useState(ejercicio.technique_notes || '')
  const guardar = useMutation({
    mutationFn: () => plansApi.updateExercise(ejercicio.id, {
      ...(ejercicio.exercise_type === 'strength' ? { sets: Number(series), reps_range: repeticiones.trim() } : {}),
      ...(ejercicio.exercise_type === 'timed' ? { sets: Number(series), duracion_trabajo_segundos: Number(trabajo), target_minutes: null } : {}),
      weight_suggestion_kg: pesoModificado ? (peso.trim() ? pesoSugeridoEnKg(Number(peso), unidad) : null) : ejercicio.weight_suggestion_kg, weight_suggestion_unit: unidad, rest_seconds: Number(descanso),
      descanso_entre_ejercicios_segundos: Number(descansoEjercicios), technique_notes: notas.trim(),
    }),
    onSuccess: () => { actualizar(); toast.success('Ejercicio actualizado') },
    onError: (error) => toast.error(extractApiError(error)),
  })
  if (!editable) return <p className="text-sm">{ejercicio.name} · {ejercicio.sets ?? '—'} series · {ejercicio.reps_range || `${ejercicio.duracion_trabajo_segundos || 0} s`}{ejercicio.weight_suggestion_kg != null ? ` · ${formatPesoSugerido(ejercicio.weight_suggestion_kg, ejercicio.weight_suggestion_unit)}` : ''}</p>
  return <form className="space-y-2 rounded-xl border border-neutral-200 p-4 dark:border-neutral-800" onSubmit={(event) => { event.preventDefault(); guardar.mutate() }}>
    <h4 className="font-semibold">{ejercicio.name}</h4>
    {ejercicio.exercise_type === 'strength' && <div className="grid gap-2 sm:grid-cols-2"><label>Series<input className="input" type="number" min="1" max="20" required value={series} onChange={(event) => setSeries(event.target.value)} /></label><label>Repeticiones<input className="input" required pattern="[0-9]{1,3}(-[0-9]{1,3})?" value={repeticiones} onChange={(event) => setRepeticiones(event.target.value)} /></label></div>}
    {ejercicio.exercise_type === 'timed' && <div className="grid gap-2 sm:grid-cols-2"><label>Series<input className="input" type="number" min="1" max="20" required value={series} onChange={(event) => setSeries(event.target.value)} /></label><label>Trabajo en segundos<input className="input" type="number" min="1" max="36000" required value={trabajo} onChange={(event) => setTrabajo(event.target.value)} /></label></div>}
    <div className="grid gap-2 sm:grid-cols-3"><label>Peso sugerido<input className="input" type="number" min="0" step="any" value={peso} onChange={(event) => { setPeso(event.target.value); setPesoModificado(true) }} /></label><label>Unidad<select className="input" value={unidad} onChange={(event) => { const nuevaUnidad = event.target.value as 'kg' | 'lb'; if (peso.trim()) setPeso(String(pesoSugeridoParaMostrar(pesoSugeridoEnKg(Number(peso), unidad), nuevaUnidad))); setUnidad(nuevaUnidad) }}><option value="kg">kg</option><option value="lb">lb</option></select></label><label>Descanso en segundos<input className="input" type="number" min="0" max="600" required value={descanso} onChange={(event) => setDescanso(event.target.value)} /></label></div>
    <label className="block">Descanso entre ejercicios (segundos)<input className="input" type="number" min="0" max="600" required value={descansoEjercicios} onChange={(event) => setDescansoEjercicios(event.target.value)} /></label>
    <label className="block">Indicaciones técnicas<textarea className="input" value={notas} onChange={(event) => setNotas(event.target.value)} /></label>
    <button className="btn-secondary" disabled={guardar.isPending}>Guardar ejercicio</button>
  </form>
}
