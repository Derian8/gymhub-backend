import { useState } from 'react'
import { ArrowLeft, ArrowRight, Loader2, RefreshCw, Sparkles } from 'lucide-react'
import Markdown from 'react-markdown'
import { ContactosSeguimiento } from './ContactosSeguimiento'
import { Link } from 'react-router-dom'
import { useAdminAgentMutation, useIndicadoresAdministrativos } from '@/modules/ai-chat/hooks/useAdminAgent'

const ACCIONES: Record<string, { orden: number; resumen: string; boton: string; ayuda: string }> = {
  cobros_vencidos: { orden: 0, resumen: 'Revisa las cuotas pendientes y registra los pagos recibidos.', boton: 'Revisar cobro', ayuda: 'Abre la cuota pendiente del cliente. El pago se confirma en la pantalla de pagos.' },
  sin_asistencia: { orden: 1, resumen: 'Revisa la última entrada y los datos de contacto para dar seguimiento.', boton: 'Abrir ficha', ayuda: 'Abre la ficha con asistencia, señales de riesgo y datos de contacto.' },
  sin_plan: { orden: 2, resumen: 'Selecciona y asigna una rutina a cada cliente pendiente.', boton: 'Asignar rutina', ayuda: 'Abre la asignación con el cliente seleccionado. Elige la rutina y confirma allí.' },
  prescripcion_incompleta: { orden: 3, resumen: 'Revisa los planes que todavía no están listos para el cliente.', boton: 'Revisar plan', ayuda: 'Abre el plan actual para comprobar qué falta antes de editarlo.' },
  sin_progreso: { orden: 4, resumen: 'Revisa las mediciones y registra las evaluaciones pendientes.', boton: 'Revisar mediciones', ayuda: 'Abre la ficha del cliente. Allí puedes revisar el historial y usar Registrar medición.' },
  vencen_pronto: { orden: 5, resumen: 'Revisa las cuotas que vencen en los próximos tres días.', boton: 'Revisar cobro', ayuda: 'Abre la cuota correspondiente para revisar su fecha y monto.' },
}

function esDestinoPermitido(url: string) {
  return /^\/(?:billing|routines\/assign|plans\/[1-9]\d*|members\/[1-9]\d*)(?:\?[^#\\]*)?$/.test(url)
}

export function AdminAgentsPanel({ alNavegar }: { alNavegar?: () => void }) {
  const [pregunta, setPregunta] = useState('')
  const [consultaEnviada, setConsultaEnviada] = useState('')
  const [seleccion, setSeleccion] = useState<string | null>(null)
  const [verTodos, setVerTodos] = useState(false)
  const [busqueda, setBusqueda] = useState('')
  const [pagina, setPagina] = useState(1)
  const { mutate, data, isPending } = useAdminAgentMutation()
  const indicadores = useIndicadoresAdministrativos()
  const lista = [...(indicadores.data?.indicadores ?? [])].sort((a, b) => (ACCIONES[a.id]?.orden ?? 99) - (ACCIONES[b.id]?.orden ?? 99))
  const prioridades = lista.filter((item) => item.valor > 0).slice(0, 3)
  const otros = lista.filter((item) => !prioridades.includes(item))
  const elegido = lista.find((item) => item.id === seleccion)
  const accion = elegido ? ACCIONES[elegido.id] : undefined
  const casos = (elegido?.casos ?? []).filter((caso) => esDestinoPermitido(caso.url) && `${caso.nombre} ${caso.detalle}`.toLocaleLowerCase('es').includes(busqueda.trim().toLocaleLowerCase('es')))
  const totalPaginas = Math.max(1, Math.ceil(casos.length / 10))
  const paginaActual = Math.min(pagina, totalPaginas)
  const inicio = (paginaActual - 1) * 10

  const consultar = () => {
    const texto = pregunta.trim() || '¿Qué requiere atención hoy?'
    setPregunta(texto)
    setConsultaEnviada(texto)
    mutate({ pregunta: texto })
  }

  function abrirLista(id: string) {
    setSeleccion(id)
    setBusqueda('')
    setPagina(1)
  }

  function tarjeta(item: typeof lista[number]) {
    return (
      <article key={item.id} className="rounded-xl border border-neutral-200 p-4 dark:border-neutral-800">
        <div className="flex items-start gap-3">
          <span className={`min-w-10 text-3xl font-bold ${item.valor ? 'text-primary' : 'text-neutral-400'}`}>{item.valor}</span>
          <div className="min-w-0 flex-1">
            <h3 className="font-semibold">{item.titulo}</h3>
            <p className="mt-1 text-sm leading-5 text-neutral-500 dark:text-neutral-400">{ACCIONES[item.id]?.resumen ?? item.criterio}</p>
          </div>
        </div>
        <button type="button" onClick={() => abrirLista(item.id)} aria-label={`Revisar ${item.valor} ${item.valor === 1 ? 'cliente' : 'clientes'}: ${item.titulo}`} className="mt-3 inline-flex min-h-10 items-center gap-2 rounded-lg px-2 text-sm font-semibold text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
          {item.valor ? `Revisar ${item.valor} ${item.valor === 1 ? 'cliente' : 'clientes'}` : 'Ver criterio'}<ArrowRight size={16} aria-hidden="true" />
        </button>
      </article>
    )
  }

  return (
    <div className="space-y-6" data-testid="admin-agents-panel">
      <section aria-label="Pendientes del gimnasio">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">{elegido ? elegido.titulo : 'Prioridades de hoy'}</h2>
          <button type="button" onClick={() => indicadores.refetch()} disabled={indicadores.isFetching} className="inline-flex min-h-10 items-center gap-2 rounded-lg px-2 text-sm font-semibold text-primary disabled:opacity-50">
            <RefreshCw size={15} className={indicadores.isFetching ? 'animate-spin' : ''} aria-hidden="true" />Actualizar
          </button>
        </div>
        {indicadores.data ? <p className="mt-1 text-xs text-neutral-500">Datos del {new Date(indicadores.data.generado_en).toLocaleString('es-CR')}{indicadores.isFetching ? ' · Actualizando…' : ''}</p> : null}
        {indicadores.isPending ? <p role="status" className="mt-4 text-sm text-neutral-500">Consultando los pendientes del gimnasio…</p> : null}
        {indicadores.isError ? <p role="alert" className="mt-4 text-sm text-rose-600">No se pudieron consultar los pendientes. Pulsa Actualizar para reintentar.</p> : null}
        {elegido ? (
          <div className="mt-4" aria-label={`Casos: ${elegido.titulo}`}>
            <button type="button" onClick={() => setSeleccion(null)} className="inline-flex min-h-10 items-center gap-2 rounded-lg text-sm font-semibold text-primary"><ArrowLeft size={16} aria-hidden="true" />Volver a prioridades</button>
            <p className="mt-2 text-sm leading-6 text-neutral-600 dark:text-neutral-300">{elegido.criterio}</p>
            <p className="mt-2 rounded-lg bg-neutral-50 p-3 text-sm leading-5 dark:bg-neutral-900"><strong>{accion?.boton ?? 'Abrir registro'}:</strong> {accion?.ayuda ?? 'Abre el registro correspondiente para revisar el caso.'}</p>
            {elegido.valor > 0 ? <input aria-label={`Buscar cliente en ${elegido.titulo}`} placeholder="Buscar cliente o situación…" value={busqueda} onChange={(event) => { setBusqueda(event.target.value); setPagina(1) }} className="input mt-4 w-full" /> : null}
            <p className="mt-4 text-sm font-medium">{elegido.valor} {elegido.valor === 1 ? 'cliente en este grupo' : 'clientes en este grupo'}</p>
            <div className="mt-3 hidden grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto] gap-4 border-b pb-2 text-xs font-semibold uppercase tracking-wide text-neutral-500 sm:grid dark:border-neutral-800" aria-hidden="true"><span>Cliente</span><span>Situación</span><span>Acción</span></div>
            <ul className="divide-y divide-neutral-200 dark:divide-neutral-800">
              {casos.slice(inicio, inicio + 10).map((caso) => (
                <li key={caso.cliente_id} className="grid gap-2 py-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto] sm:items-center sm:gap-4">
                  <p className="break-words text-sm font-semibold">{caso.nombre}</p>
                  <p className="break-words text-sm leading-5 text-neutral-500 dark:text-neutral-400">{caso.detalle}</p>
                  <Link to={caso.url} onClick={alNavegar} aria-label={`${accion?.boton ?? 'Abrir registro'} de ${caso.nombre}`} className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-primary/30 px-3 text-sm font-semibold text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
                    {accion?.boton ?? 'Abrir registro'}<ArrowRight size={15} aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
            {casos.length === 0 ? <p className="py-5 text-sm text-neutral-500">{elegido.valor ? 'No hay clientes que coincidan con la búsqueda.' : 'No hay casos pendientes en este indicador.'}</p> : null}
            {casos.length > 10 ? <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-sm"><span>{inicio + 1}–{Math.min(inicio + 10, casos.length)} de {casos.length} clientes</span><div className="flex gap-3"><button type="button" disabled={paginaActual === 1} onClick={() => setPagina(paginaActual - 1)} className="min-h-10 text-primary disabled:text-neutral-400">Anterior</button><button type="button" disabled={paginaActual === totalPaginas} onClick={() => setPagina(paginaActual + 1)} className="min-h-10 text-primary disabled:text-neutral-400">Siguiente</button></div></div> : null}
          </div>
        ) : indicadores.data ? (
          <div className="mt-4 space-y-3">
            <p className="text-sm text-neutral-500">Elige un pendiente para ver sus clientes y la acción disponible.</p>
            {prioridades.length ? prioridades.map(tarjeta) : <p className="rounded-xl bg-emerald-50 p-4 text-sm text-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-200">No hay pendientes en los indicadores revisados.</p>}
            {otros.length ? <><button type="button" onClick={() => setVerTodos(!verTodos)} aria-expanded={verTodos} aria-controls="otros-indicadores-agente" className="min-h-10 text-sm font-semibold text-neutral-600 underline underline-offset-4 dark:text-neutral-300">{verTodos ? 'Ocultar otros indicadores' : `Ver otros indicadores (${otros.length})`}</button>{verTodos ? <div id="otros-indicadores-agente" className="space-y-3">{otros.map(tarjeta)}</div> : null}</> : null}
          </div>
        ) : null}
      </section>
      <ContactosSeguimiento alNavegar={alNavegar} />
      <section className="border-t pt-5 dark:border-neutral-800" aria-label="Consulta de IA">
        <h2 className="font-semibold">Consultar a la IA</h2>
        <p className="mt-1 text-sm text-neutral-500">Pide una recomendación sobre los pendientes o escribe tu pregunta.</p>
        <form className="mt-3 flex flex-col gap-2 sm:flex-row" onSubmit={(event) => { event.preventDefault(); consultar() }}>
          <input value={pregunta} onChange={(event) => setPregunta(event.target.value)} maxLength={600} placeholder="¿Qué necesitas revisar?" aria-label="¿Qué necesitas revisar?" className="input min-w-0 flex-1" />
          <button type="submit" disabled={isPending} className="btn-primary inline-flex min-h-11 items-center justify-center gap-2 disabled:opacity-60">{isPending ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}Consultar</button>
        </form>
        {isPending ? <p role="status" className="mt-3 text-sm text-neutral-500">Preparando la recomendación. Puedes revisar los clientes mientras responde.</p> : null}
        {data && !isPending ? (
          <div className="mt-4 rounded-xl bg-neutral-50 p-4 dark:bg-neutral-900" aria-live="polite">
            <h3 className="font-semibold">{data.respaldo_activo ? 'Resumen de los pendientes' : 'Recomendación de la IA'}</h3>
            <p className="mt-1 text-xs text-neutral-500">Tu consulta: {consultaEnviada}</p>
            <div className="mt-3 space-y-3 break-words text-sm leading-6 text-neutral-700 dark:text-neutral-200" data-testid="respuesta-administracion">
              <Markdown skipHtml components={{
                p: ({ children }) => <p>{children}</p>,
                strong: ({ children }) => <strong className="font-semibold text-neutral-900 dark:text-white">{children}</strong>,
                ol: ({ children }) => <ol className="list-decimal space-y-2 pl-5">{children}</ol>,
                ul: ({ children }) => <ul className="list-disc space-y-2 pl-5">{children}</ul>,
                h1: ({ children }) => <h4 className="font-semibold">{children}</h4>,
                h2: ({ children }) => <h4 className="font-semibold">{children}</h4>,
                h3: ({ children }) => <h4 className="font-semibold">{children}</h4>,
                a: ({ children }) => <span>{children}</span>,
                img: () => null,
              }}>{data.respuesta}</Markdown>
            </div>
            <details className="mt-4 border-t pt-3 text-xs text-neutral-500 dark:border-neutral-800">
              <summary className="cursor-pointer">Detalles de la consulta</summary>
              <div className="mt-2 space-y-1">
                <p>{data.respaldo_activo ? 'La IA no estuvo disponible. Este resumen usa reglas del gimnasio.' : `Proveedor: ${data.fuente === 'copilot' ? 'GitHub Copilot' : data.fuente === 'openrouter' ? 'OpenRouter' : 'Gemini'}.`}</p>
                {data.generado_en ? <p>Consultado: {new Date(data.generado_en).toLocaleString('es-CR')}</p> : null}
                {data.desde_cache ? <p>Respuesta reutilizada; datos sin cambios (máximo 60 s).</p> : null}
                {data.duracion_ms !== undefined ? <p>Tiempo del servidor: {(data.duracion_ms / 1000).toFixed(1)} s.</p> : null}
                <p>La IA recibe métricas agregadas, sin nombres ni correos. Comprueba los casos antes de actuar.</p>
              </div>
            </details>
          </div>
        ) : null}
      </section>
    </div>
  )
}
