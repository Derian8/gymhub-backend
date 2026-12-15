import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import apiClient from '@/shared/api/client'
import { billingApi } from '@/modules/billing/api/billingApi'
import { extractApiError, formatCurrency, formatDate } from '@/shared/lib/utils'
import type { PaymentRecord } from '@/shared/types'
import { AdminQrScanner } from '../components/AdminQrScanner'
import { useCheckInMutation } from '../hooks/useAttendance'

type ClienteRecepcion = { id: number; nombre: string; correo: string; esta_activo: boolean; acceso_permitido: boolean }

export function RecepcionEntrenadorPage() {
  const [busqueda, setBusqueda] = useState('')
  const [mostrarEscaner, setMostrarEscaner] = useState(false)
  const [avisoEscaneo, setAvisoEscaneo] = useState('')
  const escanerRef = useRef<HTMLDivElement>(null)
  const [cliente, setCliente] = useState<ClienteRecepcion | null>(null)
  const [pagina, setPagina] = useState(1)
  const [pago, setPago] = useState<PaymentRecord | null>(null)
  const [motivo, setMotivo] = useState('')
  const [metodo, setMetodo] = useState<'cash' | 'sinpe' | 'transfer' | 'other'>('cash')
  const [referencia, setReferencia] = useState('')
  const [aplicacion, setAplicacion] = useState<'activar' | 'deuda'>('activar')
  const queryClient = useQueryClient()
  const entrada = useCheckInMutation()
  const buscar = useQuery({
    queryKey: ['recepcion-clientes', busqueda.trim()], enabled: busqueda.trim().length >= 2,
    queryFn: async () => (await apiClient.get<{ results: ClienteRecepcion[] }>('/api/recepcion/clientes/', { params: { q: busqueda.trim() } })).data,
  })
  const cobros = useQuery({
    queryKey: ['recepcion-cobros', cliente?.id, pagina], enabled: Boolean(cliente),
    queryFn: () => billingApi.paymentRecords({ member: String(cliente!.id), outstanding: 'true', page: String(pagina) }),
  })
  const actualizar = () => { queryClient.invalidateQueries({ queryKey: ['recepcion-cobros', cliente?.id] }); queryClient.invalidateQueries({ queryKey: ['recepcion-clientes'] }); setPago(null); setMotivo(''); setReferencia('') }
  const registrar = useMutation({
    mutationFn: () => billingApi.markPaymentAsPaid(pago!.id, { method: metodo, payment_reference: referencia.trim(), notes: '', aplicacion }),
    onSuccess: (resultado) => {
      actualizar()
      const estadoAsistencia = resultado.asistencia_automatica?.estado
      if (estadoAsistencia === 'registrada' || estadoAsistencia === 'existente') {
        setAvisoEscaneo('Pago confirmado. La asistencia está registrada y los ejercicios están habilitados.')
        setMostrarEscaner(false)
      } else if (estadoAsistencia === 'salida_registrada') {
        setAvisoEscaneo('Pago confirmado. El cliente ya registró su salida de hoy; revisá su asistencia.')
        setMostrarEscaner(false)
      } else if (aplicacion === 'activar' && resultado.membresia_confirmada?.can_check_in) {
        setAvisoEscaneo('Pago confirmado. Escaneá el QR para registrar la asistencia.')
        setMostrarEscaner(true)
        window.requestAnimationFrame(() => escanerRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }))
      } else setAvisoEscaneo('')
      toast.success('Pago registrado')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
  const solicitar = useMutation({
    mutationFn: () => billingApi.solicitarAnulacion({ id: pago!.id, motivo: motivo.trim() }),
    onSuccess: () => { actualizar(); toast.success('Solicitud enviada al dueño') },
    onError: (error) => toast.error(extractApiError(error)),
  })
  return <div className="space-y-6" data-testid="recepcion-entrenador">
    <header><p className="label-base">Recepción</p><h1 className="font-heading text-2xl font-bold">Clientes y cobros</h1><p className="text-sm text-neutral-500">Busca un cliente para revisar sus cobros.</p></header>
    <button type="button" className="btn-secondary" onClick={() => setMostrarEscaner(!mostrarEscaner)}>{mostrarEscaner ? 'Cerrar escáner' : 'Escanear QR de entrada'}</button>
    <div ref={escanerRef}>
    {avisoEscaneo && <p role="status" className="mb-3 rounded-xl bg-primary/10 p-4 text-sm font-semibold">{avisoEscaneo}</p>}
    {mostrarEscaner && <AdminQrScanner isSubmitting={entrada.isPending} onSubmit={async (token) => {
      try {
        const resultado = await entrada.mutateAsync({ qr_token: token })
        setAvisoEscaneo('')
        return resultado.entrada_ya_registrada ? 'Entrada ya registrada hoy.' : undefined
      } catch (error) {
        const data = (error as { response?: { data?: { blocked?: boolean; member_name?: string } } }).response?.data
        if (data?.blocked && data.member_name) { setAvisoEscaneo(''); setBusqueda(data.member_name); setCliente(null); setPago(null) }
        throw error
      }
    }} />}
    </div>
    <section className="card space-y-3 p-5">
      <label className="block">Buscar cliente<input className="input mt-1" value={busqueda} onChange={(event) => { setBusqueda(event.target.value); setCliente(null); setPago(null); setAvisoEscaneo('') }} placeholder="Nombre o correo" /></label>
      {buscar.isError && <p role="alert">No se pudo buscar. Inténtalo de nuevo.</p>}
      {busqueda.trim().length >= 2 && buscar.data?.results.map((item) => <button type="button" className="btn-secondary mr-2" key={item.id} onClick={() => { setCliente(item); setPago(null); setPagina(1); setAvisoEscaneo('') }}>{item.nombre}</button>)}
      {busqueda.trim().length >= 2 && !buscar.isLoading && buscar.data?.results.length === 0 && <p>No se encontraron clientes.</p>}
    </section>
    {cliente && <section className="card space-y-3 p-5">
      <h2 className="font-heading text-lg font-bold">{cliente.nombre}</h2>
      <p className="text-sm">{cliente.acceso_permitido ? 'Membresía habilitada' : 'Acceso no habilitado'} · {cliente.esta_activo ? 'Cliente activo' : 'Cliente inactivo'}</p>
      {cobros.isError && <p role="alert">No se pudieron cargar los cobros.</p>}
      {cobros.isLoading && <p>Cargando cobros…</p>}
      {cobros.data?.results.length === 0 && <p>Sin cobros pendientes.</p>}
      {cobros.data?.results.map((item) => <button type="button" key={item.id} className="btn-secondary mr-2" onClick={() => { setPago(item); setMotivo(''); setReferencia(''); setAplicacion('activar') }}>#{item.id} · {formatCurrency(item.amount)} · {formatDate(item.due_date)}</button>)}
      {cobros.data && (cobros.data.previous || cobros.data.next) && <div className="flex items-center gap-2"><button type="button" className="btn-secondary" disabled={!cobros.data.previous} onClick={() => { setPago(null); setPagina(pagina - 1) }}>Anterior</button><span>Página {pagina}</span><button type="button" className="btn-secondary" disabled={!cobros.data.next} onClick={() => { setPago(null); setPagina(pagina + 1) }}>Siguiente</button></div>}
    </section>}
    {pago && <section className="card space-y-4 p-5">
      <h2 className="font-heading text-lg font-bold">Cobro #{pago.id} · {formatCurrency(pago.amount)}</h2>
      {pago.vigencia_pago && <p className="text-sm">Vigencia al activar: {formatDate(pago.vigencia_pago.inicio)} al {formatDate(pago.vigencia_pago.fin)}</p>}
      {pago.days_overdue > 0 && pago.vigencia_pago && <label className="block">Aplicación<select className="input mt-1" value={aplicacion} onChange={(event) => setAplicacion(event.target.value as 'activar' | 'deuda')}><option value="activar">Cobrar y activar membresía</option><option value="deuda">Solo pagar deuda anterior</option></select></label>}
      <label className="block">Medio de pago<select className="input mt-1" value={metodo} onChange={(event) => setMetodo(event.target.value as typeof metodo)}><option value="cash">Efectivo</option><option value="sinpe">SINPE Móvil</option><option value="transfer">Transferencia</option><option value="other">Otro</option></select></label>
      <label className="block">Referencia {metodo === 'cash' ? '(opcional)' : '(obligatoria)'}<input className="input mt-1" value={referencia} onChange={(event) => setReferencia(event.target.value)} /></label>
      <button type="button" className="btn-primary" disabled={registrar.isPending || (metodo !== 'cash' && !referencia.trim())} onClick={() => { if (window.confirm('¿Confirmas que recibiste este pago?')) registrar.mutate() }}>Confirmar pago</button>
      {pago.revision_sin_asistencias && <div className="rounded-xl border border-amber-500/40 p-4"><p>Sin asistencias registradas en el período. Revisa el caso antes de solicitar la anulación.</p><label className="mt-2 block">Motivo de solicitud<input className="input mt-1" maxLength={500} value={motivo} onChange={(event) => setMotivo(event.target.value)} /></label><button type="button" className="btn-secondary mt-2" disabled={!motivo.trim() || solicitar.isPending} onClick={() => { if (window.confirm('¿Enviar la solicitud al dueño?')) solicitar.mutate() }}>Solicitar anulación</button></div>}
    </section>}
  </div>
}
