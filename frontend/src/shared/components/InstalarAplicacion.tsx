import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { instalarPwa, useInstalacionDisponible } from '@/shared/lib/instalacionPwa'

export function InstalarAplicacion() {
  const disponible = useInstalacionDisponible()
  const [aviso, establecerAviso] = useState('')
  const [instalada, establecerInstalada] = useState(() => Boolean(
    window.matchMedia?.('(display-mode: standalone)').matches
      || (navigator as Navigator & { standalone?: boolean }).standalone,
  ))

  useEffect(() => {
    const alInstalar = () => establecerInstalada(true)
    window.addEventListener('appinstalled', alInstalar)
    return () => window.removeEventListener('appinstalled', alInstalar)
  }, [])

  if (instalada || !window.isSecureContext) return null

  return (
    <section className="mt-5 rounded-xl border border-neutral-200 p-4 dark:border-white/10" aria-label="Instalar PULSO">
      <p className="text-sm font-bold text-neutral-900 dark:text-white">PULSO en tu teléfono</p>
      {disponible ? (
        <button type="button" className="btn-secondary mt-3 inline-flex items-center gap-2" onClick={() => {
          establecerAviso('')
          void instalarPwa().catch(() => establecerAviso('No se pudo abrir la instalación. Intenta desde el menú del navegador.'))
        }}>
          <Download size={16} aria-hidden="true" /> Instalar aplicación
        </button>
      ) : (
        <p className="mt-2 text-xs leading-relaxed text-neutral-500 dark:text-neutral-400">
          En Android, abre el menú de Chrome y elige «Instalar aplicación» o «Agregar a pantalla principal».
          En iPhone, abre esta página en Safari y elige Compartir → Agregar a inicio.
        </p>
      )}
      {aviso && <p role="status" className="mt-2 text-xs text-neutral-500 dark:text-neutral-400">{aviso}</p>}
    </section>
  )
}
