import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Camera, Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { membersApi } from '@/modules/members/api/membersApi'
import { useMemberDetailQuery } from '@/modules/members/hooks/useMembers'
import { Avatar } from '@/shared/components/UI'
import { QUERY_KEYS } from '@/shared/constants/queryKeys'
import { extractApiError } from '@/shared/lib/utils'

export function FotoPerfilCliente({ clienteId, nombre }: { clienteId: number; nombre: string }) {
  const { data: miembro } = useMemberDetailQuery(clienteId)
  const consultas = useQueryClient()
  const entrada = useRef<HTMLInputElement>(null)
  const [archivo, establecerArchivo] = useState<File | null>(null)
  const [vistaPrevia, establecerVistaPrevia] = useState<string | null>(null)
  const [error, establecerError] = useState('')

  useEffect(() => {
    if (!archivo) { establecerVistaPrevia(null); return }
    const direccion = URL.createObjectURL(archivo)
    establecerVistaPrevia(direccion)
    return () => URL.revokeObjectURL(direccion)
  }, [archivo])

  const limpiarSeleccion = () => {
    establecerArchivo(null)
    establecerError('')
    if (entrada.current) entrada.current.value = ''
  }
  const cambio = useMutation({
    mutationFn: (foto: File | null) => foto
      ? membersApi.guardarFoto(clienteId, foto)
      : membersApi.quitarFoto(clienteId),
    onSuccess: (actualizado) => {
      consultas.setQueryData(QUERY_KEYS.MEMBER_DETAIL(clienteId), actualizado)
      void consultas.invalidateQueries({ queryKey: QUERY_KEYS.MEMBERS })
      limpiarSeleccion()
      toast.success('Foto actualizada en el carnet.')
    },
    onError: (motivo) => establecerError(extractApiError(motivo)),
  })

  return (
    <div className="flex w-full flex-col items-center gap-3" aria-label="Foto de perfil">
      <Avatar name={nombre} photo={vistaPrevia || miembro?.photo} size="lg" className="h-24 w-24" />
      <label className="btn-secondary inline-flex cursor-pointer items-center gap-2">
        <Camera size={16} aria-hidden="true" /> {miembro?.photo ? 'Cambiar foto' : 'Cargar foto'}
        <input ref={entrada} type="file" className="sr-only" aria-label="Seleccionar foto de perfil"
          accept="image/jpeg,image/png,image/webp" disabled={cambio.isPending}
          onChange={(evento) => {
            const foto = evento.target.files?.[0]
            limpiarSeleccion()
            if (!foto) return
            if (!['image/jpeg', 'image/png', 'image/webp'].includes(foto.type)) {
              establecerError('Elegí una imagen JPG, PNG o WebP.'); return
            }
            if (foto.size > 2 * 1024 * 1024) {
              establecerError('La imagen no puede superar los 2 MB.'); return
            }
            establecerArchivo(foto)
          }} />
      </label>
      <p className="text-xs text-neutral-500">JPG, PNG o WebP. Máximo 2 MB. Se mostrará en el carnet.</p>
      {archivo ? <div className="flex flex-wrap justify-center gap-2">
        <button type="button" className="btn-primary inline-flex items-center gap-2" disabled={cambio.isPending}
          onClick={() => cambio.mutate(archivo)}>
          {cambio.isPending ? <Loader2 size={16} className="animate-spin" /> : null}
          {cambio.isPending ? 'Guardando foto…' : 'Guardar foto'}
        </button>
        <button type="button" className="btn-secondary" disabled={cambio.isPending} onClick={limpiarSeleccion}>Cancelar</button>
      </div> : miembro?.photo ? <button type="button" className="text-sm text-neutral-500 underline"
        disabled={cambio.isPending} onClick={() => { establecerError(''); cambio.mutate(null) }}>
        {cambio.isPending ? 'Quitando foto…' : 'Quitar foto'}
      </button> : null}
      {error ? <p role="alert" className="text-sm text-red-600">{error}</p> : null}
    </div>
  )
}
