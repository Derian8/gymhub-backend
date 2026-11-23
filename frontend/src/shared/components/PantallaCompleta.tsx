import { useEffect, useState } from 'react'
import { Maximize2, Minimize2 } from 'lucide-react'
import { toast } from 'sonner'

export function PantallaCompleta() {
  const [estaActiva, establecerActiva] = useState(() => Boolean(document.fullscreenElement))
  const [estaCambiando, establecerCambiando] = useState(false)
  const estaDisponible = document.fullscreenEnabled
    && typeof document.documentElement.requestFullscreen === 'function'
    && typeof document.exitFullscreen === 'function'

  useEffect(() => {
    const actualizarEstado = () => establecerActiva(Boolean(document.fullscreenElement))
    document.addEventListener('fullscreenchange', actualizarEstado)
    return () => document.removeEventListener('fullscreenchange', actualizarEstado)
  }, [])

  if (!estaDisponible) return null

  const alternarPantalla = async () => {
    if (estaCambiando) return
    establecerCambiando(true)
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen()
      } else {
        await document.documentElement.requestFullscreen({ navigationUI: 'hide' })
      }
      establecerActiva(Boolean(document.fullscreenElement))
    } catch {
      toast.error('No se pudo cambiar la pantalla completa. Intenta de nuevo desde este botón.')
    } finally {
      establecerCambiando(false)
    }
  }

  const etiqueta = estaActiva ? 'Salir de pantalla completa' : 'Pantalla completa'

  return (
    <button
      type="button"
      onClick={() => { void alternarPantalla() }}
      disabled={estaCambiando}
      aria-label={etiqueta}
      aria-pressed={estaActiva}
      title={etiqueta}
      className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-neutral-600 transition-colors hover:bg-neutral-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 dark:text-neutral-300 dark:hover:bg-white/10"
    >
      {estaActiva ? <Minimize2 size={19} aria-hidden="true" /> : <Maximize2 size={19} aria-hidden="true" />}
    </button>
  )
}
