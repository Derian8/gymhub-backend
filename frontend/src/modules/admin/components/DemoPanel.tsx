import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { adminApi } from '../api/adminApi'
import { isAxiosError } from 'axios'

function mensajeReinicio(error: Error | null) {
  if (isAxiosError(error) && error.response?.status === 409) {
    return 'Ya hay un reinicio del simulacro en curso. Esperá a que termine antes de volver a intentarlo.'
  }
  return 'No se pudo confirmar el reinicio del demo. Actualizá la página y comprobá el estado antes de intentarlo de nuevo.'
}

export function DemoPanel() {
  const consultas = useQueryClient()
  const [confirmando, setConfirmando] = useState(false)
  const dialogo = useRef<HTMLDialogElement>(null)
  const [correo, setCorreo] = useState('')
  const { data } = useQuery({ queryKey: ['admin', 'demo'], queryFn: adminApi.estadoDemo, retry: false })
  const reinicio = useMutation({
    mutationFn: () => adminApi.reiniciarDemo(),
    onSuccess: () => {
      setConfirmando(false)
      consultas.invalidateQueries()
      toast.success('Simulacro listo: escaneá el QR del cliente principal para mostrar el atraso y registrar el pago.')
    },
  })
  const envio = useMutation({
    mutationFn: () => adminApi.enviarCorreoDemo(correo),
    onSuccess: () => {
      setCorreo('')
      toast.success('Correo de prueba encolado. Revisá la bandeja de entrada y spam.')
    },
  })

  useEffect(() => {
    if (confirmando) dialogo.current?.showModal()
    else dialogo.current?.close()
  }, [confirmando])

  if (!data?.habilitado) return null

  return (
    <section className="card space-y-4 p-4 sm:p-6" aria-labelledby="demo-titulo">
      <h2 id="demo-titulo" className="text-lg font-semibold">Demostración</h2>
      <p className="text-sm text-neutral-500">
        Volvé al estado base con 100 clientes: 10 atrasados (10%), 5 inactivos (5%) y 85 al día.
        El cliente principal comienza atrasado, con 27 mediciones, tres etapas de gimnasio y 84 sesiones a lo largo de seis meses.
        Las cuentas y contraseñas se conservan.
      </p>
      <p className="break-words text-sm">Cliente principal: {data.cliente_principal || data.clientes[0] || 'No hay cliente demo cargado.'}</p>
      <p className="text-sm text-neutral-500">Si tiene el acceso bloqueado por pago, registrá el cobro para habilitar sus ejercicios de hoy sin otro escaneo. Si ya está al día, registrá su asistencia para habilitarlos.</p>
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
      <button type="button" className="btn-secondary" disabled={!data.clientes.length || reinicio.isPending} onClick={() => { reinicio.reset(); setConfirmando(true) }}>
        Reiniciar simulacro
      </button>
      <dialog ref={dialogo} aria-labelledby="demo-reinicio-titulo" aria-describedby="demo-reinicio-descripcion"
        className="m-auto w-[calc(100%_-_2rem)] max-w-lg rounded-2xl border border-neutral-200 bg-white p-6 text-neutral-950 shadow-xl backdrop:bg-neutral-950/70 dark:border-neutral-800 dark:bg-neutral-950 dark:text-white"
        onCancel={(evento) => { evento.preventDefault(); if (!reinicio.isPending) setConfirmando(false) }}>
        <h3 id="demo-reinicio-titulo" className="text-lg font-semibold">¿Reiniciar el simulacro?</h3>
        <p id="demo-reinicio-descripcion" className="my-4 text-sm">
          El demo se reiniciará y se reemplazará la actividad de los 100 clientes de prueba.
          Se restaurarán las mediciones, rutinas e historial del cliente recurrente.
          El cliente principal volverá a estar atrasado y sin entrada de hoy.
          Las cuentas, contraseñas y demás clientes se conservan.
        </p>
        <div className="flex flex-wrap justify-end gap-3">
          <button type="button" autoFocus className="btn-secondary" disabled={reinicio.isPending} onClick={() => setConfirmando(false)}>No, cancelar</button>
          <button type="button" className="btn-primary" disabled={reinicio.isPending} onClick={() => { if (!reinicio.isPending) reinicio.mutate() }}>
            {reinicio.isPending ? 'Reiniciando…' : 'Sí, reiniciar'}
          </button>
        </div>
        {reinicio.isError && <p role="alert" className="mt-3 text-sm text-red-600">{mensajeReinicio(reinicio.error)}</p>}
      </dialog>
    </section>
  )
}
