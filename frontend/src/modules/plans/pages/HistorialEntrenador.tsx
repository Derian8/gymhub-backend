import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { progressApi } from '@/modules/progress/api/progressApi'
import { formatDateTime } from '@/shared/lib/utils'
import { ObservacionesTecnicas } from './ObservacionesTecnicas'

export function HistorialEntrenador({ cliente }: { cliente: { id: number; nombre: string } }) {
  const [pagina, setPagina] = useState(1)
  const sesiones = useQuery({
    queryKey: ['sesiones-entrenador', cliente.id, pagina],
    queryFn: () => progressApi.sesionesAsignadas(cliente.id, pagina),
  })
  return <section className="card space-y-3 p-5">
    <h2 className="font-heading text-xl font-bold">Entrenamientos de {cliente.nombre}</h2>
    <p className="text-sm text-neutral-500">Consulta las sesiones y los registros disponibles de este cliente.</p>
    {sesiones.isLoading && <p>Cargando sesiones…</p>}
    {sesiones.isError && <p role="alert">No se pudieron cargar las sesiones.</p>}
    {sesiones.data?.results.length === 0 && <p>Aún no hay sesiones registradas.</p>}
    {sesiones.data?.results.map((sesion) => <article key={sesion.id} className="space-y-2 border-t border-neutral-200 pt-3 dark:border-neutral-800">
      <h3 className="font-semibold">{sesion.workout_day_name || 'Sesión'} · {formatDateTime(sesion.started_at)}</h3>
      <p className="text-sm">{sesion.is_completed ? 'Finalizada' : 'En curso'}{sesion.motivo_cierre === 'anticipada' ? ' · finalizada antes de completar el plan' : ''}</p>
      {sesion.exercise_logs?.length ? <ul className="space-y-1 text-sm">{sesion.exercise_logs.map((registro) => <li key={registro.id}>
        {registro.exercise_name || 'Ejercicio'}: {registro.estado === 'omitido' ? 'omitido' : 'realizado'}
        {registro.estado !== 'omitido' && registro.sets_completed > 0 ? ` · ${registro.sets_completed} series registradas` : ''}
        {registro.estado !== 'omitido' && registro.reps_completed > 0 ? ` · ${registro.reps_completed} repeticiones registradas` : ''}
        {registro.weight_used_kg != null ? ` · carga registrada: ${registro.weight_used_kg} kg` : ''}
        {registro.rpe != null ? ` · esfuerzo registrado: ${registro.rpe}/10` : ''}
        {registro.estado === 'realizado' && <ObservacionesTecnicas ejercicioId={registro.id} nombre={registro.exercise_name || 'Ejercicio'} />}
      </li>)}</ul> : <p className="text-sm">No hay registros de ejercicios disponibles para esta sesión.</p>}
      {sesion.trainer_notes && <p className="text-sm">Nota: {sesion.trainer_notes}</p>}
    </article>)}
    {sesiones.data && (sesiones.data.previous || sesiones.data.next) && <div className="flex gap-2"><button className="btn-secondary" disabled={!sesiones.data.previous} onClick={() => setPagina(pagina - 1)}>Sesiones anteriores</button><span>Página {pagina}</span><button className="btn-secondary" disabled={!sesiones.data.next} onClick={() => setPagina(pagina + 1)}>Sesiones siguientes</button></div>}
  </section>
}
