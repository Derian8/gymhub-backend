/* Solo se almacena la página pública sin conexión, nunca datos de clientes. */
/* eslint-env serviceworker */
const CACHE_SIN_CONEXION = 'pulso-sin-conexion-v1'
const PAGINA_SIN_CONEXION = '/sin-conexion.html'

self.addEventListener('install', (evento) => {
  evento.waitUntil(
    caches.open(CACHE_SIN_CONEXION).then((cache) => cache.add(PAGINA_SIN_CONEXION)),
  )
  // Las actualizaciones esperan al cierre de las pestañas; no interrumpen entrenamientos.
})

self.addEventListener('activate', (evento) => {
  evento.waitUntil(
    caches.keys().then((claves) => Promise.all(
      claves.filter((clave) => clave.startsWith('pulso-sin-conexion-') && clave !== CACHE_SIN_CONEXION)
        .map((clave) => caches.delete(clave)),
    )),
  )
})

self.addEventListener('fetch', (evento) => {
  const solicitud = evento.request
  const url = new URL(solicitud.url)
  if (solicitud.method !== 'GET' || solicitud.mode !== 'navigate' || url.origin !== self.location.origin) return
  // Autenticación, API y archivos privados siempre dependen de la red.
  if (/^\/(api|auth|media|health)(\/|$)/.test(url.pathname)) return

  evento.respondWith(
    fetch(solicitud).catch(async () => (
      await caches.match(PAGINA_SIN_CONEXION, { cacheName: CACHE_SIN_CONEXION })
    ) || Response.error()),
  )
})
