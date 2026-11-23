import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { toast } from 'sonner'
import { PantallaCompleta } from './PantallaCompleta'

vi.mock('sonner', () => ({ toast: { error: vi.fn() } }))

let elementoActivo: Element | null
let estaHabilitada: boolean
const propiedades = [
  [document, 'fullscreenEnabled'],
  [document, 'fullscreenElement'],
  [document, 'exitFullscreen'],
  [document.documentElement, 'requestFullscreen'],
] as const
const originales = propiedades.map(([objeto, clave]) => Object.getOwnPropertyDescriptor(objeto, clave))

beforeEach(() => {
  elementoActivo = null
  estaHabilitada = true
  Object.defineProperty(document, 'fullscreenEnabled', { configurable: true, get: () => estaHabilitada })
  Object.defineProperty(document, 'fullscreenElement', { configurable: true, get: () => elementoActivo })
  Object.defineProperty(document.documentElement, 'requestFullscreen', { configurable: true, value: vi.fn(async () => {
    elementoActivo = document.documentElement
    document.dispatchEvent(new Event('fullscreenchange'))
  }) })
  Object.defineProperty(document, 'exitFullscreen', { configurable: true, value: vi.fn(async () => {
    elementoActivo = null
    document.dispatchEvent(new Event('fullscreenchange'))
  }) })
})

afterEach(() => {
  propiedades.forEach(([objeto, clave], indice) => {
    const descriptor = originales[indice]
    if (descriptor) Object.defineProperty(objeto, clave, descriptor)
    else Reflect.deleteProperty(objeto, clave)
  })
  vi.clearAllMocks()
})

it('entra solo al pulsar y permite salir desde el mismo botón', async () => {
  render(<PantallaCompleta />)
  expect(document.documentElement.requestFullscreen).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Pantalla completa' }))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Salir de pantalla completa' })).toBeEnabled())
  expect(document.documentElement.requestFullscreen).toHaveBeenCalledWith({ navigationUI: 'hide' })
  expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'true')
  fireEvent.click(screen.getByRole('button'))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Pantalla completa' })).toBeEnabled())
  expect(document.exitFullscreen).toHaveBeenCalledOnce()
})

it('sincroniza el botón si el navegador sale por Escape u otra acción', () => {
  elementoActivo = document.documentElement
  render(<PantallaCompleta />)
  expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'true')
  act(() => {
    elementoActivo = null
    document.dispatchEvent(new Event('fullscreenchange'))
  })
  expect(screen.getByRole('button', { name: 'Pantalla completa' })).toHaveAttribute('aria-pressed', 'false')
})

it('avisa si el navegador rechaza la petición y permite volver a intentar', async () => {
  vi.mocked(document.documentElement.requestFullscreen).mockRejectedValueOnce(new Error('Denegado'))
  render(<PantallaCompleta />)
  fireEvent.click(screen.getByRole('button'))
  await waitFor(() => expect(toast.error).toHaveBeenCalledOnce())
  expect(screen.getByRole('button', { name: 'Pantalla completa' })).toBeEnabled()
})

it('oculta el botón si la pantalla completa está bloqueada o no es compatible', () => {
  estaHabilitada = false
  render(<PantallaCompleta />)
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})
