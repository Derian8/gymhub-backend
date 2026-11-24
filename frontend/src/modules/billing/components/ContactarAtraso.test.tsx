import { fireEvent, screen, waitFor } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import apiClient from '@/shared/api/client'
import { ContactarAtraso } from './ContactarAtraso'

vi.mock('@/shared/api/client', () => ({ default: { post: vi.fn() } }))

describe('ContactarAtraso', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', '') })
    HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) { this.removeAttribute('open') })
  })

  it('muestra el destinatario y exige confirmar antes de enviar', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { estado: 'pendiente', detalle: 'Aviso en cola de envío.' } })
    renderWithProviders(<ContactarAtraso clienteId={7} nombre="Ana" correo="ana@correo.cr" />)
    fireEvent.click(screen.getByRole('button', { name: 'Contactar por atraso a Ana' }))
    expect(screen.getByRole('dialog')).toHaveTextContent('ana@correo.cr')
    expect(apiClient.post).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Enviar recordatorio' }))
    await waitFor(() => expect(apiClient.post).toHaveBeenCalledWith('/api/admin/clientes/7/contactar-atraso/'))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('cancelar no envía correo', () => {
    renderWithProviders(<ContactarAtraso clienteId={7} nombre="Ana" correo="ana@correo.cr" />)
    fireEvent.click(screen.getByRole('button', { name: 'Contactar por atraso a Ana' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(apiClient.post).not.toHaveBeenCalled()
  })
})
