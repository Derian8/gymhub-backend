import { useSyncExternalStore } from 'react'

interface EventoInstalacion extends Event {
  prompt(): Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

let eventoPendiente: EventoInstalacion | null = null
const suscriptores = new Set<() => void>()
const avisar = () => suscriptores.forEach((suscriptor) => suscriptor())

// Se escucha antes de montar React para conservar el evento al cambiar de página.
window.addEventListener('beforeinstallprompt', (evento) => {
  evento.preventDefault()
  eventoPendiente = evento as EventoInstalacion
  avisar()
})
window.addEventListener('appinstalled', () => {
  eventoPendiente = null
  avisar()
})

export function useInstalacionDisponible() {
  return useSyncExternalStore(
    (suscriptor) => {
      suscriptores.add(suscriptor)
      return () => { suscriptores.delete(suscriptor) }
    },
    () => eventoPendiente !== null,
  )
}

export async function instalarPwa() {
  const evento = eventoPendiente
  if (!evento) return
  eventoPendiente = null
  avisar()
  await evento.prompt()
  await evento.userChoice
}

export function registrarPwa() {
  if (!import.meta.env.PROD || !window.isSecureContext || !('serviceWorker' in navigator)) return
  void navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' }).catch((error) => {
    console.warn('No se pudo preparar la pantalla sin conexión de PULSO.', error)
  })
}
