import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { InstalarAplicacion } from './InstalarAplicacion'
import { instalarPwa } from '@/shared/lib/instalacionPwa'

function ofrecerInstalacion(resultado: 'accepted' | 'dismissed' = 'dismissed') {
  const evento = new Event('beforeinstallprompt', { cancelable: true })
  const prompt = vi.fn().mockResolvedValue(undefined)
  Object.assign(evento, { prompt, userChoice: Promise.resolve({ outcome: resultado }) })
  act(() => { window.dispatchEvent(evento) })
  return { evento, prompt }
}

beforeEach(async () => {
  vi.stubGlobal('isSecureContext', true)
  ofrecerInstalacion()
  await act(async () => { await instalarPwa() })
})

afterEach(() => { vi.unstubAllGlobals() })

it('conserva la oferta al cambiar de página y solo abre el diálogo al pulsar', async () => {
  const { evento, prompt } = ofrecerInstalacion()
  const vista = render(<InstalarAplicacion />)
  expect(evento.defaultPrevented).toBe(true)
  expect(prompt).not.toHaveBeenCalled()
  vista.unmount()
  render(<InstalarAplicacion />)
  fireEvent.click(screen.getByRole('button', { name: 'Instalar Pulso' }))
  await waitFor(() => expect(prompt).toHaveBeenCalledOnce())
  expect(screen.getByRole('button', { name: 'Instalar Pulso' })).toBeInTheDocument()
  expect(screen.getByText(/En el teléfono/)).toBeInTheDocument()
})

it('oculta la sección cuando el navegador confirma la instalación', () => {
  const vista = render(<InstalarAplicacion />)
  ofrecerInstalacion('accepted')
  act(() => { window.dispatchEvent(new Event('appinstalled')) })
  expect(screen.queryByRole('region')).not.toBeInTheDocument()
  vista.unmount()
  render(<InstalarAplicacion />)
  expect(screen.queryByRole('region')).not.toBeInTheDocument()
})

it('muestra una alternativa cuando falla el diálogo', async () => {
  render(<InstalarAplicacion />)
  const { prompt } = ofrecerInstalacion()
  prompt.mockRejectedValueOnce(new Error('No disponible'))
  fireEvent.click(screen.getByRole('button', { name: 'Instalar Pulso' }))
  expect(await screen.findByRole('status')).toHaveTextContent('Intenta desde el menú del navegador')
})

it('no ofrece instalar desde HTTP inseguro', () => {
  vi.stubGlobal('isSecureContext', false)
  render(<InstalarAplicacion />)
  expect(screen.queryByRole('region')).not.toBeInTheDocument()
})

it('ofrece instalar desde el navegador y muestra instrucciones para iPhone al pulsar', () => {
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('iPhone')
  render(<InstalarAplicacion />)
  const boton = screen.getByRole('button', { name: 'Instalar Pulso' })
  expect(boton).toHaveAttribute('aria-expanded', 'false')
  fireEvent.click(boton)
  expect(boton).toHaveAttribute('aria-expanded', 'true')
  expect(screen.getByText(/En Safari, toca Compartir/)).toBeInTheDocument()
  vi.restoreAllMocks()
})

it('oculta la invitación al abrir como app en iOS', () => {
  vi.stubGlobal('navigator', { standalone: true, userAgent: 'iPhone' })
  render(<InstalarAplicacion />)
  expect(screen.queryByRole('region')).not.toBeInTheDocument()
})
