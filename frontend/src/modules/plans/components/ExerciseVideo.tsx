import { ExternalLink, PlayCircle } from 'lucide-react'

function identificarVideo(valor?: string | null) {
  if (!valor) return null
  try {
    const direccion = new URL(valor, window.location.origin)
    const esPulso = direccion.origin === window.location.origin || ['www.pulsocr.me', 'pulsocr.me'].includes(direccion.hostname)
    if (direccion.protocol === 'https:' && esPulso && /^\/ejercicios-gimnasio\/[a-z0-9-]+\.mp4$/.test(direccion.pathname)) {
      return { clave: direccion.pathname, archivo: direccion.href, youtube: null }
    }
    if (direccion.protocol !== 'https:') return null
    let identificador: string | null = null
    if (['www.youtube.com', 'youtube.com'].includes(direccion.hostname)) {
      identificador = direccion.pathname === '/watch' ? direccion.searchParams.get('v') : direccion.pathname.match(/^\/(?:embed|shorts)\/([A-Za-z0-9_-]{11})\/?$/)?.[1] ?? null
    } else if (direccion.hostname === 'youtu.be') {
      identificador = direccion.pathname.slice(1)
    }
    return identificador && /^[A-Za-z0-9_-]{11}$/.test(identificador)
      ? { clave: identificador, youtube: identificador, archivo: null }
      : null
  } catch {
    return null
  }
}

export function ExerciseVideo({ url, extraUrl, pending = false }: { url?: string | null; extraUrl?: string | null; pending?: boolean }) {
  const candidatos = [
    { valor: url, label: 'Video del catálogo' },
    { valor: extraUrl, label: 'Video agregado' },
  ].flatMap(({ valor, label }) => {
    const video = identificarVideo(valor)
    return video ? [{ ...video, label }] : []
  })
  const videos = candidatos.filter((video, indice) => candidatos.findIndex((otro) => otro.clave === video.clave) === indice)

  if (!videos.length) return <p className="mt-3 flex items-center gap-2 text-sm text-neutral-500"><PlayCircle size={17} />{pending ? 'Video pendiente: el administrador puede agregar uno sin quitar los del catálogo.' : 'Video no disponible.'}</p>
  return <div className="mt-3 space-y-2">
    <div className="grid gap-3 sm:grid-cols-2">{videos.map((video) => <div key={video.clave}>
      <p className="mb-1 text-xs font-semibold text-neutral-500">{video.label}</p>
      <div className="aspect-video overflow-hidden rounded-xl bg-neutral-950">
        {video.archivo ? <video className="h-full w-full object-contain" src={video.archivo} poster={video.archivo.replace(/\.mp4$/, '.webp')} aria-label={video.label} controls playsInline muted preload="none" />
          : <iframe className="h-full w-full" src={`https://www.youtube-nocookie.com/embed/${video.youtube}`} title={video.label} loading="lazy" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" allowFullScreen />}
      </div>
      <a className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-primary underline" href={video.archivo || `https://www.youtube.com/watch?v=${video.youtube}`} target="_blank" rel="noreferrer">{video.archivo ? 'Abrir video' : 'Abrir en YouTube'} <ExternalLink size={15} /></a>
    </div>)}</div>
    {videos.some((video) => video.archivo) && <p className="text-xs text-neutral-500">
      Video y animación: Goulart / wger · <a className="underline" href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a>.
      {' '}Conversión y recorte: Pulso. <a className="underline" href="/ejercicios-gimnasio/creditos.html" target="_blank" rel="noreferrer">Fuentes y créditos</a>.
    </p>}
  </div>
}
