import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { adminApi } from '../api/adminApi'

export function DemoPanel() {
  const consultas = useQueryClient()
  const [confirmando, setConfirmando] = useState(false)
  const [confirmacion, setConfirmacion] = useState('')
  const [correo, setCorreo] = useState('')
  const { data } = useQuery({ queryKey: ['admin', 'demo'], queryFn: adminApi.estadoDemo, retry: false })
  const reinicio = useMutation({
    mutationFn: () => adminApi.reiniciarDemo(confirmacion),
    onSuccess: () => {
      setConfirmando(false)
      setConfirmacion('')
      consultas.invalidateQueries()
      toast.success('Demo listo: registrá la entrada del cliente para comenzar la demostración.')
    },
  })
  const envio = useMutation({
    mutationFn: () => adminApi.enviarCorreoDemo(correo),
    onSuccess: () => {
      setCorreo('')
      toast.success('Correo de prueba encolado. Revisá la bandeja de entrada y spam.')
    },
  })

  if (!data?.habilitado) return null

  return (
    <section className="card space-y-4 p-4 sm:p-6" aria-labelledby="demo-titulo">
      <h2 id="demo-titulo" className="text-lg font-semibold">Demostración</h2>
      <p className="text-sm text-neutral-500">
        Volvé al estado base con planes, historial de ejemplo, membresías pagadas y rutinas libres de fuerza, intervalos y movilidad.
        Las cuentas y contraseñas se conservan.
      </p>
      <p className="break-words text-sm">Clientes demo: {data.clientes.join(', ') || 'No hay clientes demo cargados.'}</p>
      <div className="space-y-3 border-b border-neutral-200 pb-4 dark:border-neutral-800">
        <h3 className="font-medium">Correo de prueba</h3>
        <label htmlFor="demo-correo" className="block text-sm">Destinatario del grupo</label>
        <select id="demo-correo" className="input w-full" value={correo} disabled={envio.isPending || reinicio.isPending} onChange={(evento) => { envio.reset(); setCorreo(evento.target.value) }}>
          <option value="">Elegí un destinatario de prueba</option>
          {data.correos_prueba?.map((destino) => <option key={destino.correo} value={destino.correo} disabled={!destino.disponible}>{destino.correo}{!destino.disponible ? ' — requiere configurar el proveedor' : ''}</option>)}
        </select>
        <button type="button" className="btn-secondary" disabled={!correo || envio.isPending || reinicio.isPending} onClick={() => envio.mutate()}>{envio.isPending ? 'Enviando…' : 'Enviar correo de prueba'}</button>
        {!data.correos_prueba?.length && <p className="text-sm text-neutral-500">Falta configurar los correos personales del grupo para las pruebas.</p>}
        {envio.isError && <p role="alert" className="text-sm text-red-600">No se pudo solicitar el correo de prueba. Revisá la configuración del proveedor.</p>}
      </div>
      {!confirmando ? (
        <button type="button" className="btn-secondary" disabled={!data.clientes.length} onClick={() => { reinicio.reset(); setConfirmando(true) }}>
          Reiniciar demo
        </button>
      ) : (
        <form className="space-y-3" onSubmit={(evento) => { evento.preventDefault(); if (!reinicio.isPending && confirmacion === 'REINICIAR DEMO') reinicio.mutate() }}>
          <p className="text-sm text-amber-700 dark:text-amber-300">
            Se reemplazarán los planes, sesiones, asistencias, mediciones, pagos, alertas y chats de los clientes indicados.
            Se eliminará la actividad realizada durante la demostración. Los demás clientes se conservan.
          </p>
          <label htmlFor="demo-confirmacion" className="block text-sm font-medium">Escribí REINICIAR DEMO para confirmar</label>
          <input id="demo-confirmacion" className="input w-full" value={confirmacion} autoComplete="off" disabled={reinicio.isPending} onChange={(evento) => setConfirmacion(evento.target.value)} />
          <div className="flex flex-wrap gap-3">
            <button type="submit" className="btn-primary" disabled={confirmacion !== 'REINICIAR DEMO' || reinicio.isPending}>
              {reinicio.isPending ? 'Reiniciando…' : 'Confirmar reinicio'}
            </button>
            <button type="button" className="btn-secondary" disabled={reinicio.isPending} onClick={() => { setConfirmando(false); setConfirmacion('') }}>Cancelar</button>
          </div>
          {reinicio.isError && <p role="alert" className="text-sm text-red-600">No se pudo reiniciar el demo. Actualizá la página y comprobá el estado antes de intentarlo de nuevo.</p>}
        </form>
      )}
    </section>
  )
}
