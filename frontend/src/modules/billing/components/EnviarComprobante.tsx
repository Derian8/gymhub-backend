import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import apiClient from '@/shared/api/client'
import { extractApiError } from '@/shared/lib/utils'

export function EnviarComprobante({ pagoId }: { pagoId: number }) {
  const consultas = useQueryClient()
  const envio = useMutation({
    mutationFn: async () => (await apiClient.post<{ estado: string; destinatario: string }>(`/api/payment-records/${pagoId}/enviar-comprobante/`)).data,
    onSuccess: ({ estado, destinatario }) => {
      consultas.invalidateQueries({ queryKey: ['estado-correos'] })
      if (estado === 'aceptado') toast.success(`Comprobante enviado a ${destinatario}`, { duration: 12000 })
      else if (['pendiente', 'fallido'].includes(estado)) toast.info(`Comprobante en cola para ${destinatario}`, { duration: 12000 })
      else toast.warning(`El envío a ${destinatario} requiere revisar la configuración de correo`, { duration: 12000 })
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
  return <button type="button" className="min-h-10 rounded-lg px-2 text-xs font-semibold text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50" aria-label={`Enviar comprobante del pago ${pagoId} por correo`} disabled={envio.isPending} onClick={() => envio.mutate()}>{envio.isPending ? 'Enviando…' : 'Enviar correo'}</button>
}
