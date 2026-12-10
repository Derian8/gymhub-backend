import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { progressApi } from '@/modules/progress/api/progressApi'
import { extractApiError, formatDateTime } from '@/shared/lib/utils'

export function ObservacionesTecnicas({ ejercicioId, nombre }: { ejercicioId: number; nombre: string }) {
  const [abierto, setAbierto] = useState(false)
  const [pagina, setPagina] = useState(1)
  const [series, setSeries] = useState('')
  const [repeticiones, setRepeticiones] = useState('')
  const [carga, setCarga] = useState('')
  const [unidad, setUnidad] = useState<'kg' | 'lb'>('kg')
  const [esfuerzo, setEsfuerzo] = useState('')
  const [notas, setNotas] = useState('')
  const consultas = useQueryClient()
  const historial = useQuery({ queryKey: ['observaciones-tecnicas', ejercicioId, pagina], queryFn: () => progressApi.observacionesTecnicas(ejercicioId, pagina), enabled: abierto })
  const guardar = useMutation({
    mutationFn: () => progressApi.crearObservacionTecnica(ejercicioId, {
      series: series === '' ? null : Number(series), repeticiones: repeticiones === '' ? null : Number(repeticiones),
      carga: carga === '' ? null : Number(carga), unidad_carga: carga === '' ? '' : unidad,
      esfuerzo: esfuerzo === '' ? null : Number(esfuerzo), notas: notas.trim(),
    }),
    onSuccess: () => {
      setSeries(''); setRepeticiones(''); setCarga(''); setEsfuerzo(''); setNotas(''); setPagina(1)
      consultas.invalidateQueries({ queryKey: ['observaciones-tecnicas', ejercicioId] })
    },
  })
  if (!abierto) return <button className="btn-secondary ml-2" type="button" onClick={() => setAbierto(true)}>Observaciones de {nombre}</button>
  return <div className="my-2 space-y-3 rounded border p-3">
    <h4 className="font-semibold">Observaciones de {nombre}</h4>
    <p>Los registros se agregan con autor y fecha; el resultado original de la sesión se conserva.</p>
    {historial.isLoading && <p>Cargando observaciones…</p>}
    {historial.isError && <p role="alert">No se pudieron cargar las observaciones.</p>}
    {historial.data?.results.length === 0 && <p>Sin observaciones técnicas.</p>}
    {historial.data?.results.map((item) => <div key={item.id} className="border-t pt-2">
      <p>{item.entrenador_nombre} · {formatDateTime(item.fecha_registro)}</p>
      {item.series != null && <span>{item.series} series · </span>}{item.repeticiones != null && <span>{item.repeticiones} repeticiones · </span>}
      {item.carga != null && <span>{item.carga} {item.unidad_carga} · </span>}{item.esfuerzo != null && <span>Esfuerzo {item.esfuerzo}/10 · </span>}{item.notas && <span>{item.notas}</span>}
    </div>)}
    {historial.data && (historial.data.previous || historial.data.next) && <div className="flex gap-2"><button type="button" className="btn-secondary" disabled={!historial.data.previous} onClick={() => setPagina(pagina - 1)}>Observaciones anteriores</button><span>Página {pagina}</span><button type="button" className="btn-secondary" disabled={!historial.data.next} onClick={() => setPagina(pagina + 1)}>Observaciones siguientes</button></div>}
    <form className="space-y-2" onSubmit={(event) => { event.preventDefault(); guardar.mutate() }}>
      <label className="block">Series realizadas<input className="input" type="number" min="1" max="100" value={series} onChange={(event) => setSeries(event.target.value)} /></label>
      <label className="block">Repeticiones realizadas<input className="input" type="number" min="1" max="1000" value={repeticiones} onChange={(event) => setRepeticiones(event.target.value)} /></label>
      <label className="block">Carga utilizada<input className="input" type="number" min="0" step="any" value={carga} onChange={(event) => setCarga(event.target.value)} /></label>
      {carga !== '' && <label className="block">Unidad de carga<select className="input" value={unidad} onChange={(event) => setUnidad(event.target.value as 'kg' | 'lb')}><option value="kg">kg</option><option value="lb">lb</option></select></label>}
      <label className="block">Esfuerzo registrado (1–10)<input className="input" type="number" min="1" max="10" value={esfuerzo} onChange={(event) => setEsfuerzo(event.target.value)} /></label>
      <label className="block">Observaciones<textarea className="input" maxLength={2000} value={notas} onChange={(event) => setNotas(event.target.value)} /></label>
      {guardar.isError && <p role="alert">{extractApiError(guardar.error)}</p>}
      {guardar.isSuccess && <p role="status">Observación guardada.</p>}
      <button className="btn-primary" disabled={guardar.isPending || (!series && !repeticiones && carga === '' && !esfuerzo && !notas.trim())}>Guardar observación</button>{' '}<button type="button" className="btn-secondary" onClick={() => setAbierto(false)}>Cerrar</button>
    </form>
  </div>
}
