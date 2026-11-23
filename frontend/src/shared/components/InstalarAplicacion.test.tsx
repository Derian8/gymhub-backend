import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { InstalarAplicacion } from './InstalarAplicacion'

function ofrecerInstalacion(resultado: 'accepted' | 'dismissed' = 'dismissed') {
  const evento = new Event('beforeinstallprompt', { cancelable: true })
  const prompt = vi.fn().mockResolvedValue(undefined)
  Object.assign(evento, { prompt, userChoice: Promise.resolve({ outcome: resultado }) })
  act(() => { window.dispatchEvent(evento) })
  return { evento, prompt }
}

beforeEach(() => {
  vi.stubGlobal('isSecureContext', true)
  window.dispatchEvent(new Event('appinstalled'))
})

afterEach(() => { vi.unstubAllGlobals() })

it('conserva la oferta al cambiar de página y solo abre el diálogo al pulsar', async () => {
  const { evento, prompt } = ofrecerInstalacion()
  const vista = render(<InstalarAplicacion />)
  expect(evento.defaultPrevented).toBe(true)
  expect(prompt).not.toHaveBeenCalled()
  vista.unmount()
  render(<InstalarAplicacion />)
  fireEvent.click(screen.getByRole('button', { name: 'Instalar aplicación' }))
  await waitFor(() => expect(prompt).toHaveBeenCalledOnce())
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
  expect(screen.getByText(/En iPhone/)).toBeInTheDocument()
})

it('oculta la sección cuando el navegador confirma la instalación', () => {
  render(<InstalarAplicacion />)
  ofrecerInstalacion('accepted')
  act(() => { window.dispatchEvent(new Event('appinstalled')) })
  expect(screen.queryByRole('region')).not.toBeInTheDocument()
})

it('muestra una alternativa cuando falla el diálogo', async () => {
  render(<InstalarAplicacion />)
  const { prompt } = ofrecerInstalacion()
  prompt.mockRejectedValueOnce(new Error('No disponible'))
  fireEvent.click(screen.getByRole('button', { name: 'Instalar aplicación' }))
  expect(await screen.findByRole('status')).toHaveTextContent('Intenta desde el menú del navegador')
})

it('no ofrece instalar desde HTTP inseguro', () => {
  vi.stubGlobal('isSecureContext', false)
  render(<InstalarAplicacion />)
  expect(screen.queryByRole('region')).not.toBeInTheDocument()
})
