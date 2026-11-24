import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Mail } from 'lucide-react'
import { toast } from 'sonner'
import apiClient from '@/shared/api/client'
import { extractApiError } from '@/shared/lib/utils'

export function ContactarAtraso({ clienteId, nombre, correo }: { clienteId: number; nombre: string; correo: string }) {
  const [confirmando, establecerConfirmando] = useState(false)
  const dialogo = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (confirmando) dialogo.current?.showModal()
    else dialogo.current?.close()
  }, [confirmando])
  const consultas = useQueryClient()
  const envio = useMutation({
    mutationFn: async () => (await apiClient.post<{ estado: string; detalle: string }>(`/api/admin/clientes/${clienteId}/contactar-atraso/`)).data,
    onSuccess: (resultado) => {
      establecerConfirmando(false)
      consultas.invalidateQueries({ queryKey: ['estado-correos'] })
      if (resultado.estado === 'revisar') toast.error(resultado.detalle)
      else toast.info(resultado.detalle)
    },
    onError: (error) => toast.error(extractApiError(error)),
  })

  return <>
    <button type="button" className="inline-flex h-10 w-10 items-center justify-center rounded-xl text-primary hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary" aria-label={`Contactar por atraso a ${nombre}`} title="Enviar recordatorio por correo" onClick={() => establecerConfirmando(true)}><Mail size={18} aria-hidden="true" /></button>
    <dialog ref={dialogo} aria-labelledby={`contacto-${clienteId}`} className="fixed inset-0 z-50 m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl border border-neutral-200 bg-white p-6 text-left text-neutral-950 shadow-2xl backdrop:bg-neutral-950/70 dark:border-neutral-800 dark:bg-neutral-950 dark:text-white" onCancel={(evento) => { evento.preventDefault(); if (!envio.isPending) establecerConfirmando(false) }}>
      <h3 id={`contacto-${clienteId}`} className="text-lg font-semibold">Contactar a {nombre}</h3>
      <p className="my-4 break-words text-sm">Se enviará un recordatorio del saldo vencido a {correo}. Se permite un aviso por cliente al día y se registra en el seguimiento de cobro.</p>
      <div className="flex flex-wrap justify-end gap-3">
        <button type="button" className="btn-secondary" disabled={envio.isPending} onClick={() => establecerConfirmando(false)}>Cancelar</button>
        <button type="button" className="btn-primary" disabled={envio.isPending} onClick={() => envio.mutate()}>{envio.isPending ? 'Solicitando…' : 'Enviar recordatorio'}</button>
      </div>
    </dialog>
  </>
}
