import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import apiClient from '@/shared/api/client'

interface ClienteSeguimiento {
  cliente_id: number
  nombre: string
  correo: string
  telefono: string
  ultima_asistencia: string | null
  dias_sin_asistir: number
  es_demostracion?: boolean
}

export function ContactosSeguimiento({ alNavegar }: { alNavegar?: () => void }) {
  const [abierto, establecerAbierto] = useState(false)
  const [busqueda, establecerBusqueda] = useState('')
  const contactos = useQuery({
    queryKey: ['contactos-seguimiento'],
    queryFn: async () => (await apiClient.get<{ clientes: ClienteSeguimiento[] }>('/api/ai-chat/contactos-seguimiento/')).data,
    enabled: abierto,
    staleTime: 15_000,
  })
  const clientes = (contactos.data?.clientes ?? []).filter((cliente) =>
    `${cliente.nombre} ${cliente.correo} ${cliente.telefono}`.toLocaleLowerCase('es').includes(busqueda.trim().toLocaleLowerCase('es')))

  return <section className="border-t pt-5 dark:border-neutral-800" aria-label="Seguimiento para regresar">
    <button type="button" className="btn-secondary min-h-11" aria-expanded={abierto} aria-controls="contactos-regreso" onClick={() => establecerAbierto(!abierto)}>{abierto ? 'Ocultar contactos de seguimiento' : 'Contactar clientes para regresar'}</button>
    {abierto && <div id="contactos-regreso" className="mt-4 space-y-3">
      <h2 className="font-semibold">Teléfonos y correos para seguimiento</h2>
      <p className="text-sm text-neutral-500">Clientes con más de 30 días sin asistir. Revisa su situación e invítalos a regresar. Los contactos se muestran solo a administración y no se envían a la IA.</p>
      <input className="input w-full" aria-label="Buscar contacto de seguimiento" placeholder="Buscar por nombre, teléfono o correo" value={busqueda} onChange={(evento) => establecerBusqueda(evento.target.value)} />
      {contactos.isPending && <p role="status">Consultando contactos…</p>}
      {contactos.isError && <p role="alert">No se pudieron consultar los contactos. <button type="button" className="underline" onClick={() => contactos.refetch()}>Reintentar</button></p>}
      {contactos.data && <p className="text-sm">{clientes.length} clientes por contactar</p>}
      <ul className="divide-y divide-neutral-200 dark:divide-neutral-800">
        {clientes.map((cliente) => {
          const digitos = cliente.telefono.replace(/\D/g, '')
          const telefono = digitos.length === 8 ? `506${digitos}` : digitos
          const mensaje = `Hola ${cliente.nombre}, te saludamos de PULSO. Queremos saber cómo estás y ayudarte a retomar tus entrenamientos. ¿Cuándo te gustaría regresar?`
          return <li key={cliente.cliente_id} className="space-y-2 py-4">
            <p className="font-semibold">{cliente.nombre}</p>
            <p className="text-sm text-neutral-500">{cliente.ultima_asistencia ? `${cliente.dias_sin_asistir} días sin asistir` : `${cliente.dias_sin_asistir} días desde el ingreso, sin asistencias`}</p>
            <p className="break-all text-sm">{cliente.correo || 'Sin correo registrado'}</p>
            <p className="text-sm">{cliente.telefono || 'Sin teléfono registrado'}</p>
            {cliente.es_demostracion && <p className="text-xs text-neutral-500">Cuenta de demostración: datos de contacto ficticios.</p>}
            <div className="flex flex-wrap gap-3 text-sm font-semibold text-primary">
              {!cliente.es_demostracion && telefono.length >= 8 && telefono.length <= 15 && <><a className="min-h-10 py-2" href={`tel:+${telefono}`} aria-label={`Llamar a ${cliente.nombre}`}>Llamar</a><a className="min-h-10 py-2" href={`https://wa.me/${telefono}?text=${encodeURIComponent(mensaje)}`} target="_blank" rel="noreferrer" aria-label={`WhatsApp de ${cliente.nombre}`}>WhatsApp</a></>}
              {!cliente.es_demostracion && cliente.correo && <a className="min-h-10 py-2" href={`mailto:${encodeURIComponent(cliente.correo)}?subject=${encodeURIComponent('Te esperamos en PULSO')}&body=${encodeURIComponent(mensaje)}`} aria-label={`Escribir correo a ${cliente.nombre}`}>Escribir correo</a>}
              <Link className="min-h-10 py-2" to={`/members/${cliente.cliente_id}`} onClick={alNavegar}>Abrir ficha</Link>
            </div>
          </li>
        })}
      </ul>
      {contactos.data && !clientes.length && <p className="text-sm text-neutral-500">No hay contactos que coincidan con este criterio.</p>}
    </div>}
  </section>
}
