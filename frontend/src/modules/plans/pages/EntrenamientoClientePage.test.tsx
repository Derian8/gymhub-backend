import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'
import { EntrenamientoClientePage } from './EntrenamientoClientePage'
import { entrenamientoApi, type EntradaEntrenamiento } from '../api/entrenamientoApi'
import type { Exercise, WorkoutSession } from '@/shared/types'

vi.mock('../api/entrenamientoApi', () => ({ entrenamientoApi: { entrada: vi.fn(), iniciar: vi.fn(), accion: vi.fn() } }))
vi.mock('../components/ExerciseVideo', () => ({ ExerciseVideo: () => <div title="Video agregado" /> }))
vi.mock('@/shared/store/authStore', () => ({ useAuthStore: (selector: (estado: unknown) => unknown) => selector({ user: { id: 7 } }) }))

const ejercicio = {
  id: 11, name: 'Press de pecho', exercise_type: 'strength', sets: 3, reps_range: '10',
  rest_seconds: 60, imagen_visual_url: 'https://example.com/press.gif',
  video_url: 'https://youtu.be/abcdefghijk', technique_notes: 'Controla el movimiento.',
} as Exercise
const opcion = { id: 4, nombre: 'Fuerza', bloque: 'Pecho', ejercicios: [ejercicio] }
const entrada = (): EntradaEntrenamiento => ({ acceso_habilitado: true, asistencia_activa: true, plan: opcion, rutinas: [opcion], sesion: null })
const sesion = (): WorkoutSession => ({
  id: 10, member: 7, workout_day: 4, attendance: 1, started_at: new Date().toISOString(),
  completed_at: null, is_completed: false, overall_feeling: null, trainer_notes: '', origen: 'plan',
  detalle_iniciado: { prescripcion: [ejercicio] },
  progreso_guiado: { revision: 0, indice: 0, fase: 'previa', registros: {}, restante: 0,
    fin_fase: null, pausado: false, ultima_accion: null },
})

function montar() {
  const cache = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  return render(<QueryClientProvider client={cache}><MemoryRouter><EntrenamientoClientePage /></MemoryRouter></QueryClientProvider>)
}

async function abrirPlan() {
  montar()
  fireEvent.click(await screen.findByRole('button', { name: /Seguir mi plan/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar rutina' }))
  await screen.findByRole('button', { name: 'Comenzar ejercicio' })
}

beforeEach(() => {
  vi.resetAllMocks()
  window.localStorage.removeItem('pulso-guia-voz')
  vi.mocked(entrenamientoApi.entrada).mockResolvedValue(entrada())
  vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(sesion())
})
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

describe('Ejecución del cliente', () => {
  it('actualiza el acceso bloqueado al autorizarlo sin volver a escanear', async () => {
    vi.mocked(entrenamientoApi.entrada)
      .mockResolvedValueOnce({ ...entrada(), acceso_habilitado: false, mensaje: 'Pago pendiente.', plan: null, rutinas: [] })
      .mockResolvedValue(entrada())
    montar()
    expect(await screen.findByText('Ejercicios bloqueados')).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: /Seguir mi plan/ }, { timeout: 8000 })).toBeInTheDocument()
    expect(entrenamientoApi.entrada).toHaveBeenCalledTimes(2)
    expect(entrenamientoApi.iniciar).not.toHaveBeenCalled()
  }, 10000)

  it('muestra la atribución de la ilustración de RepDB', async () => {
    const inicial = sesion()
    inicial.detalle_iniciado = { prescripcion: [{ ...ejercicio, imagen_visual_url: 'https://exercise-dataset.com/images/flat/chest-press-machine-peak.webp' }] }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(inicial)
    await abrirPlan()
    expect(screen.getByText('Exercise data by RepDB (repdb.co)')).toBeInTheDocument()
  })

  it('anuncia el detalle de carga por lado conservado en la prescripción', async () => {
    const hablar = vi.fn()
    vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: hablar })
    vi.stubGlobal('SpeechSynthesisUtterance', class { lang = ''; rate = 1; constructor(public text: string) {} })
    const inicial = sesion()
    inicial.detalle_iniciado = { prescripcion: [{ ...ejercicio, weight_suggestion_kg: 9.0718474, weight_suggestion_unit: 'lb', technique_notes: 'Carga indicada: 20 lb por mancuerna' }] }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(inicial)
    await abrirPlan()
    await waitFor(() => expect(hablar).toHaveBeenCalledWith(expect.objectContaining({ text: expect.stringContaining('Carga indicada: 20 libras por mancuerna.') })))
    expect(screen.getAllByText('Carga indicada: 20 lb por mancuerna').length).toBeGreaterThan(0)
  })

  it.each([
    { peso: 20, unidad: 'kg' as const, anunciado: '20 kilogramos' },
    { peso: 4.5359237, unidad: 'lb' as const, anunciado: '10 libras' },
  ])('anuncia el peso prescrito en la preparación y al iniciar ($unidad)', async ({ peso, unidad, anunciado }) => {
    const hablar = vi.fn()
    vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: hablar })
    vi.stubGlobal('SpeechSynthesisUtterance', class { lang = ''; rate = 1; constructor(public text: string) {} })
    const inicial = sesion()
    inicial.detalle_iniciado = { prescripcion: [{ ...ejercicio, weight_suggestion_kg: peso, weight_suggestion_unit: unidad }] }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(inicial)
    vi.mocked(entrenamientoApi.accion).mockResolvedValue({ ...inicial, progreso_guiado: { ...inicial.progreso_guiado!, fase: 'trabajo', revision: 1 } })
    await abrirPlan()
    await waitFor(() => expect(hablar).toHaveBeenCalledWith(expect.objectContaining({ text: expect.stringContaining(`Peso sugerido por tu entrenador: ${anunciado}.`) })))
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    await screen.findByRole('button', { name: 'Serie completada' })
    await waitFor(() => expect(hablar).toHaveBeenLastCalledWith(expect.objectContaining({ text: expect.stringContaining(`Peso sugerido por tu entrenador: ${anunciado}.`) })))
  })

  it('respeta la guía de voz desactivada aunque haya peso prescrito', async () => {
    const hablar = vi.fn()
    vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: hablar })
    vi.stubGlobal('SpeechSynthesisUtterance', class { lang = ''; rate = 1; constructor(public text: string) {} })
    window.localStorage.setItem('pulso-guia-voz', 'false')
    const inicial = sesion()
    inicial.detalle_iniciado = { prescripcion: [{ ...ejercicio, weight_suggestion_kg: 20 }] }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(inicial)
    await abrirPlan()
    expect(screen.getByText('Peso sugerido: 20 kg')).toBeInTheDocument()
    expect(hablar).not.toHaveBeenCalled()
  })

  it('conserva visible el peso indicado durante el ejercicio y en la secuencia', async () => {
    const activa = sesion()
    activa.detalle_iniciado = { prescripcion: [{ ...ejercicio, weight_suggestion_kg: 20, weight_suggestion_unit: 'kg' }, { ...ejercicio, id: 12, name: 'Remo', weight_suggestion_kg: null }] }
    const trabajo = { ...activa, progreso_guiado: { ...activa.progreso_guiado!, fase: 'trabajo' as const, revision: 1 } }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    vi.mocked(entrenamientoApi.accion).mockResolvedValue(trabajo)
    await abrirPlan()
    expect(screen.getByText('Peso sugerido: 20 kg')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Ver secuencia · 2 ejercicios'))
    const elementos = within(screen.getByRole('list', { name: 'Secuencia de ejercicios' })).getAllByRole('listitem')
    expect(elementos[0]).toHaveTextContent('Peso sugerido: 20 kg')
    expect(elementos[1]).toHaveTextContent('Peso no especificado')
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    await screen.findByRole('button', { name: 'Serie completada' })
    expect(screen.getByText('Peso sugerido: 20 kg')).toBeInTheDocument()
  })

  it('muestra peso no especificado cuando el entrenador no indicó uno', async () => {
    await abrirPlan()
    expect(screen.getByText('Peso no especificado')).toBeInTheDocument()
  })

  it('muestra la secuencia guardada y las cantidades durante la rutina', async () => {
    const activa = sesion()
    activa.detalle_iniciado = { prescripcion: [ejercicio, { ...ejercicio, id: 12, name: 'Remo', sets: 2, reps_range: '8-10' }, { ...ejercicio, id: 13, name: 'Plancha', exercise_type: 'timed', sets: 2, duracion_trabajo_segundos: 30 }] }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    await abrirPlan()
    expect(screen.getByText('Ejercicio 1 de 3')).toBeInTheDocument()
    expect(screen.getByText('Siguiente: Remo')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Ver secuencia · 3 ejercicios'))
    const elementos = within(screen.getByRole('list', { name: 'Secuencia de ejercicios' })).getAllByRole('listitem')
    expect(elementos).toHaveLength(3)
    expect(elementos[0]).toHaveTextContent('1. Press de pecho')
    expect(elementos[0]).toHaveTextContent('3 series · 10 repeticiones')
    expect(elementos[0]).toHaveTextContent('Actual')
    expect(elementos[0]).toHaveAttribute('aria-current', 'step')
    expect(elementos[1]).toHaveTextContent('2. Remo')
    expect(elementos[1]).toHaveTextContent('2 series · 8-10 repeticiones')
    expect(elementos[2]).toHaveTextContent('3. Plancha')
    expect(elementos[2]).toHaveTextContent('2 series · 30 s de trabajo')
  })

  it('anuncia el ejercicio correcto durante la transición recuperada', async () => {
    const hablar = vi.fn()
    vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: hablar })
    vi.stubGlobal('SpeechSynthesisUtterance', class {
      lang = ''
      rate = 1
      constructor(public text: string) {}
    })
    const activa = sesion()
    activa.detalle_iniciado = { prescripcion: [ejercicio, { ...ejercicio, id: 12, name: 'Remo', weight_suggestion_kg: 15 }, { ...ejercicio, id: 13, name: 'Plancha' }] }
    activa.progreso_guiado = { ...activa.progreso_guiado!, indice: 1, fase: 'descanso_ejercicio', restante: 30 }
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), sesion: activa })
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Continuar entrenamiento' }))
    expect(await screen.findByText('Recupera el aire. Después sigue Remo.')).toBeInTheDocument()
    expect(screen.getByText('Siguiente ejercicio: Remo')).toBeInTheDocument()
    await waitFor(() => expect(hablar).toHaveBeenCalledWith(expect.objectContaining({ text: 'Buen trabajo. Descansa. Después sigue Remo. Peso sugerido por tu entrenador: 15 kilogramos.' })))
  })

  it('no muestra ni inicia la rutina si falta autorización del día', async () => {
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), acceso_habilitado: false, mensaje: 'Registrá tu asistencia en recepción.', plan: null, rutinas: [] })
    montar()
    expect(await screen.findByText('Ejercicios bloqueados')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Seguir mi plan/ })).not.toBeInTheDocument()
    expect(entrenamientoApi.iniciar).not.toHaveBeenCalled()
  })
  it.each(['10-12', '10–12', '10—12', '12'])('pronuncia el nombre del ejercicio y las repeticiones sin leer fechas (%s)', async (rango) => {
    const hablar = vi.fn()
    vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: hablar })
    vi.stubGlobal('SpeechSynthesisUtterance', class {
      lang = ''
      rate = 1
      constructor(public text: string) {}
    })
    const inicial = sesion()
    inicial.detalle_iniciado = { prescripcion: [{ ...ejercicio, reps_range: rango }] }
    const trabajo = { ...inicial, progreso_guiado: { ...inicial.progreso_guiado!, fase: 'trabajo' as const, revision: 1 } }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(inicial)
    vi.mocked(entrenamientoApi.accion).mockResolvedValue(trabajo)
    await abrirPlan()
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    await screen.findByRole('button', { name: 'Serie completada' })
    await waitFor(() => expect(hablar).toHaveBeenLastCalledWith(expect.objectContaining({
      text: `Inicia Press de pecho. Serie 1. Realiza ${rango === '12' ? '12' : '10 a 12'} repeticiones.`,
    })))
    expect(hablar.mock.calls[0][0].text).toContain(`${rango === '12' ? '12' : '10 a 12'} repeticiones`)
  })

  it.each([false, true])('abre una modal y conserva el estado de pausa al elegir no (pausado: %s)', async (pausado) => {
    const activa = sesion()
    activa.progreso_guiado = { ...activa.progreso_guiado!, fase: 'trabajo', pausado }
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), sesion: activa })
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    vi.mocked(entrenamientoApi.accion).mockImplementation(async (_id, datos) => ({
      ...activa, progreso_guiado: { ...activa.progreso_guiado!, pausado: datos.accion === 'pausar', revision: datos.revision + 1 },
    }))
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Continuar entrenamiento' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Finalizar entrenamiento' }))
    const modal = await screen.findByRole('dialog', { name: '¿Seguro que quieres cancelar el entrenamiento?' })
    expect(modal).toHaveAttribute('aria-modal', 'true')
    await waitFor(() => expect(screen.getByRole('button', { name: 'No, continuar' })).toBeEnabled())
    expect(screen.getByRole('button', { name: 'No, continuar' })).toHaveFocus()
    expect(entrenamientoApi.accion).not.toHaveBeenCalledWith(10, expect.objectContaining({ accion: 'finalizar' }))
    fireEvent.click(screen.getByRole('button', { name: 'No, continuar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    if (pausado) expect(entrenamientoApi.accion).not.toHaveBeenCalled()
    else await waitFor(() => expect(entrenamientoApi.accion).toHaveBeenLastCalledWith(10, expect.objectContaining({ accion: 'reanudar' })))
  })

  it('solo finaliza al confirmar sí dentro de la modal', async () => {
    const activa = sesion()
    activa.progreso_guiado = { ...activa.progreso_guiado!, pausado: true }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    await abrirPlan()
    fireEvent.click(screen.getByRole('button', { name: 'Finalizar entrenamiento' }))
    await screen.findByRole('dialog')
    expect(entrenamientoApi.accion).not.toHaveBeenCalled()
    vi.mocked(entrenamientoApi.accion).mockResolvedValue({ ...activa, is_completed: true, completed_at: new Date().toISOString() })
    fireEvent.click(screen.getByRole('button', { name: 'Sí, finalizar' }))
    expect(await screen.findByText('Entrenamiento finalizado')).toBeInTheDocument()
    expect(entrenamientoApi.accion).toHaveBeenCalledTimes(1)
    expect(entrenamientoApi.accion).toHaveBeenCalledWith(10, expect.objectContaining({ accion: 'finalizar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('mantiene la imagen visible durante el trabajo y usa otra referencia si falla', async () => {
    const activa = sesion()
    activa.detalle_iniciado = { prescripcion: [{ ...ejercicio, imagen_referencia_url: 'https://example.com/respaldo.png' }] }
    activa.progreso_guiado = { ...activa.progreso_guiado!, fase: 'trabajo' }
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), sesion: activa })
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Continuar entrenamiento' }))
    const imagen = await screen.findByAltText('Demostración de Press de pecho')
    expect(screen.getByRole('button', { name: 'Serie completada' })).toBeInTheDocument()
    expect(imagen).toHaveAttribute('src', 'https://example.com/press.gif')
    fireEvent.error(imagen)
    expect(imagen).toHaveAttribute('src', 'https://example.com/respaldo.png')
    fireEvent.error(imagen)
    expect(imagen).toHaveAttribute('src', 'https://i.ytimg.com/vi/abcdefghijk/hqdefault.jpg')
    expect(screen.getByText('Vista previa del video de demostración')).toBeInTheDocument()
    fireEvent.error(imagen)
    expect(screen.getByText('Imagen no disponible para este ejercicio.')).toBeInTheDocument()
  })

  it('pide confirmar antes de omitir y conserva el estado si se cancela', async () => {
    await abrirPlan()
    fireEvent.click(screen.getByRole('button', { name: 'Siguiente' }))
    expect(screen.getByRole('region', { name: 'Confirmar salto de ejercicio' })).toBeInTheDocument()
    expect(entrenamientoApi.accion).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Quedarme aquí' }))
    expect(screen.queryByRole('region', { name: 'Confirmar salto de ejercicio' })).not.toBeInTheDocument()
    expect(entrenamientoApi.accion).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Siguiente' }))
    const finalizada = { ...sesion(), is_completed: true, completed_at: new Date().toISOString() }
    finalizada.progreso_guiado = { ...finalizada.progreso_guiado!, fase: 'terminado', indice: 1, registros: { '11': ['omitido', 'omitido', 'omitido'] } }
    vi.mocked(entrenamientoApi.accion).mockResolvedValue(finalizada)
    fireEvent.click(screen.getByRole('button', { name: 'Omitir pendientes y finalizar' }))
    expect(await screen.findByText('Entrenamiento finalizado')).toBeInTheDocument()
    expect(entrenamientoApi.accion).toHaveBeenCalledWith(10, expect.objectContaining({ accion: 'omitir_ejercicio' }))
    expect(screen.getByText('0 series realizadas · 3 omitidas')).toBeInTheDocument()
  })

  it('revisa el ejercicio anterior sin alterar series y permite regresar al actual', async () => {
    const activa = sesion()
    activa.detalle_iniciado = { prescripcion: [ejercicio, { ...ejercicio, id: 12, name: 'Remo' }] }
    activa.progreso_guiado = { ...activa.progreso_guiado!, indice: 1, registros: { '11': ['realizado', 'omitido', 'omitido'] } }
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), sesion: activa })
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Continuar entrenamiento' }))
    await screen.findByRole('heading', { name: 'Remo' })
    fireEvent.click(screen.getByRole('button', { name: 'Anterior' }))
    expect(screen.getByRole('heading', { name: 'Press de pecho' })).toBeInTheDocument()
    expect(screen.getByText('Parcial · 1 series realizadas · 2 omitidas')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Serie completada' })).not.toBeInTheDocument()
    expect(entrenamientoApi.accion).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Volver al ejercicio actual' }))
    expect(screen.getByRole('heading', { name: 'Remo' })).toBeInTheDocument()
  })

  it('recupera la duración desde el inicio y fija el tiempo al finalizar', async () => {
    const finalizada = sesion()
    finalizada.started_at = '2026-11-21T18:00:00Z'
    finalizada.completed_at = '2026-11-21T19:02:03Z'
    finalizada.is_completed = true
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(finalizada)
    montar()
    fireEvent.click(await screen.findByRole('button', { name: /Seguir mi plan/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Iniciar rutina' }))
    expect(await screen.findByLabelText('Tiempo total transcurrido')).toHaveTextContent('01:02:03')
    expect(screen.getByText('Incluye descansos y pausas')).toBeInTheDocument()
  })

  it('habilita el inicio cuando no hay asistencia abierta pero el pago está vigente', async () => {
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), asistencia_activa: false })
    montar()
    expect(await screen.findByText('Tu acceso está habilitado. La asistencia se registra por separado en recepción.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Seguir mi plan/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Iniciar rutina' }))
    await screen.findByRole('button', { name: 'Comenzar ejercicio' })
    expect(entrenamientoApi.iniciar).toHaveBeenCalledWith({ workout_day_id: 4 })
  })

  it('permite elegir rutina libre sin plan y muestra la demostración antes de comenzar', async () => {
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), plan: null })
    montar()
    fireEvent.click(await screen.findByRole('button', { name: /Realizar rutina libre/ }))
    fireEvent.click(screen.getByRole('button', { name: /Fuerza/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Iniciar rutina' }))
    await screen.findByRole('button', { name: 'Comenzar ejercicio' })
    expect(entrenamientoApi.iniciar).toHaveBeenCalledWith({ plantilla_dia_id: 4 })
    expect(screen.getByAltText('Demostración de Press de pecho')).toBeInTheDocument()
    expect(screen.getByTitle('Video agregado')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Serie completada' })).not.toBeInTheDocument()
  })

  it('confirma una serie de fuerza y muestra el descanso prescrito', async () => {
    const trabajo = sesion()
    trabajo.progreso_guiado = { ...trabajo.progreso_guiado!, revision: 1, fase: 'trabajo' }
    const descanso = sesion()
    descanso.progreso_guiado = { ...descanso.progreso_guiado!, revision: 2, fase: 'descanso',
      registros: { '11': ['realizado'] }, restante: 60, fin_fase: new Date(Date.now() + 60_000).toISOString() }
    vi.mocked(entrenamientoApi.accion).mockResolvedValueOnce(trabajo).mockResolvedValue(descanso)
    await abrirPlan()
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Serie completada' }))
    expect(await screen.findByText('Descansa')).toBeInTheDocument()
    expect(screen.getByRole('timer')).toHaveTextContent('01:00')
    expect(entrenamientoApi.accion).toHaveBeenLastCalledWith(10, expect.objectContaining({ accion: 'confirmar_serie', revision: 1 }))
    expect(screen.queryByRole('spinbutton')).not.toBeInTheDocument()
  })

  it('guía la serie de fuerza con una cuenta regresiva y permite silenciar la voz', async () => {
    const preparacion = sesion()
    preparacion.progreso_guiado = {
      ...preparacion.progreso_guiado!, revision: 1, fase: 'preparacion', restante: 3,
      fin_fase: new Date(Date.now() + 3_000).toISOString(),
    }
    vi.mocked(entrenamientoApi.accion).mockResolvedValue(preparacion)
    await abrirPlan()
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    expect(await screen.findByText('Cuenta regresiva')).toBeInTheDocument()
    expect(screen.getByRole('timer')).toHaveTextContent('3')
    expect(screen.getByText('3 · 2 · 1 · Iniciar')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Serie completada' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Desactivar guía por voz' }))
    expect(screen.getByRole('button', { name: 'Activar guía por voz' })).toBeInTheDocument()
  })

  it('reintenta una respuesta perdida con el mismo identificador', async () => {
    vi.mocked(entrenamientoApi.accion).mockRejectedValueOnce(new Error('Conexión interrumpida'))
      .mockResolvedValue({ ...sesion(), progreso_guiado: { ...sesion().progreso_guiado!, revision: 1, fase: 'trabajo' } })
    await abrirPlan()
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Reintentar guardar' }))
    await screen.findByRole('button', { name: 'Serie completada' })
    const llamadas = vi.mocked(entrenamientoApi.accion).mock.calls
    expect(llamadas[1][1]).toEqual(llamadas[0][1])
  })

  it('al recuperar una sesión con reloj la pausa antes de mostrarla', async () => {
    const activa = sesion()
    activa.progreso_guiado = { ...activa.progreso_guiado!, fase: 'descanso', restante: 40,
      fin_fase: new Date(Date.now() + 40_000).toISOString() }
    vi.mocked(entrenamientoApi.entrada).mockResolvedValue({ ...entrada(), sesion: activa })
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(activa)
    vi.mocked(entrenamientoApi.accion).mockResolvedValue({ ...activa, progreso_guiado: {
      ...activa.progreso_guiado!, pausado: true, fin_fase: null, revision: 1,
    } })
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Continuar entrenamiento' }))
    expect(await screen.findByRole('button', { name: 'Reanudar' })).toBeInTheDocument()
    expect(entrenamientoApi.accion).toHaveBeenCalledWith(10, expect.objectContaining({ accion: 'pausar' }))
  })

  it('el reloj termina una sola fase y espera la respuesta antes de avanzar', async () => {
    const tiempo = sesion()
    tiempo.detalle_iniciado = { prescripcion: [{ ...ejercicio, exercise_type: 'timed', duracion_trabajo_segundos: 20 }] }
    vi.mocked(entrenamientoApi.iniciar).mockResolvedValue(tiempo)
    await abrirPlan()
    const trabajo = { ...tiempo, progreso_guiado: { ...tiempo.progreso_guiado!, fase: 'trabajo' as const,
      revision: 1, fin_fase: new Date(Date.now() - 1000).toISOString(), restante: 0 } }
    vi.mocked(entrenamientoApi.accion).mockResolvedValueOnce(trabajo)
      .mockImplementation(() => new Promise(() => {}))
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    await waitFor(() => expect(screen.getByRole('timer')).toBeInTheDocument())
    await waitFor(() => expect(entrenamientoApi.accion).toHaveBeenCalledTimes(2))
    expect(entrenamientoApi.accion).toHaveBeenLastCalledWith(10, expect.objectContaining({ accion: 'intervalo_terminado' }))
  })

  it('pausa el entrenamiento al ocultar la página', async () => {
    const trabajo = sesion()
    trabajo.progreso_guiado = { ...trabajo.progreso_guiado!, fase: 'trabajo', revision: 1 }
    vi.mocked(entrenamientoApi.accion).mockResolvedValueOnce(trabajo).mockResolvedValue({
      ...trabajo, progreso_guiado: { ...trabajo.progreso_guiado!, pausado: true, revision: 2 },
    })
    await abrirPlan()
    fireEvent.click(screen.getByRole('button', { name: 'Comenzar ejercicio' }))
    await screen.findByRole('button', { name: 'Serie completada' })
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden')
    fireEvent(document, new Event('visibilitychange'))
    await screen.findByRole('button', { name: 'Reanudar' })
    expect(entrenamientoApi.accion).toHaveBeenLastCalledWith(10, expect.objectContaining({ accion: 'pausar' }))
  })
})
