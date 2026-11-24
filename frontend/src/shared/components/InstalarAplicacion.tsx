import { useId, useState } from 'react'
import { Download } from 'lucide-react'
import { instalarPwa, useEstadoInstalacion } from '@/shared/lib/instalacionPwa'

export function InstalarAplicacion() {
  const estado = useEstadoInstalacion()
  const disponible = estado === 'disponible'
  const [aviso, establecerAviso] = useState('')
  const [mostrarInstrucciones, establecerMostrarInstrucciones] = useState(false)
  const idInstrucciones = useId()
  const esIos = /iPhone|iPad|iPod/.test(navigator.userAgent)
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  const esAndroid = /Android/.test(navigator.userAgent)

  if (estado === 'instalada' || !window.isSecureContext) return null

  return (
    <section className="mt-5 rounded-xl border border-primary/20 bg-primary/5 p-4" aria-label="Instalar Pulso">
      <p className="text-sm font-bold text-neutral-900 dark:text-white">Instala Pulso y llévala contigo</p>
      <p className="mt-1 text-xs text-neutral-600 dark:text-neutral-300">Abre tu gimnasio desde el ícono en tu pantalla de inicio.</p>
      <button type="button" className="btn-primary mt-3 inline-flex items-center gap-2"
        aria-expanded={disponible ? undefined : mostrarInstrucciones}
        aria-controls={disponible ? undefined : idInstrucciones}
        onClick={() => {
          establecerAviso('')
          if (!disponible) {
            establecerMostrarInstrucciones((actual) => !actual)
            return
          }
          establecerMostrarInstrucciones(true)
          void instalarPwa().catch(() => establecerAviso('No se pudo abrir la instalación. Intenta desde el menú del navegador.'))
        }}>
        <Download size={16} aria-hidden="true" /> Instalar Pulso
      </button>
      {mostrarInstrucciones && !disponible && (
        <p id={idInstrucciones} className="mt-2 text-xs leading-relaxed text-neutral-600 dark:text-neutral-300">
          {esIos ? 'En Safari, toca Compartir → Agregar a inicio. Confirma el nombre Pulso y toca Agregar.'
            : esAndroid ? 'Abre esta página en Chrome, toca el menú ⋮ y elige Instalar aplicación o Agregar a pantalla principal. Confirma el nombre Pulso.'
              : 'Abre el menú de Chrome o Edge y elige Instalar Pulso o Instalar esta página como una aplicación. En el teléfono, usa Chrome en Android o Safari → Compartir → Agregar a inicio en iPhone.'}
        </p>
      )}
      {aviso && <p role="status" className="mt-2 text-xs text-neutral-500 dark:text-neutral-400">{aviso}</p>}
    </section>
  )
}
