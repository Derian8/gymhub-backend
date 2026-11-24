import { fireEvent, screen, waitFor } from '@testing-library/react'
import { toast } from 'sonner'
import { renderWithProviders } from '@/test/utils'
import apiClient from '@/shared/api/client'
import { EnviarComprobante } from './EnviarComprobante'

vi.mock('@/shared/api/client', () => ({ default: { post: vi.fn() } }))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), warning: vi.fn(), info: vi.fn(), error: vi.fn() } }))
afterEach(() => vi.clearAllMocks())

it('envía el PDF de un pago existente y muestra el correo del pagador', async () => {
  vi.mocked(apiClient.post).mockResolvedValue({ data: { estado: 'aceptado', destinatario: 'cliente@correo.cr' } })
  renderWithProviders(<EnviarComprobante pagoId={42} />)
  fireEvent.click(screen.getByRole('button', { name: 'Enviar comprobante del pago 42 por correo' }))
  await waitFor(() => expect(apiClient.post).toHaveBeenCalledWith('/api/payment-records/42/enviar-comprobante/'))
  await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Comprobante enviado a cliente@correo.cr', { duration: 12000 }))
})

it('un envío rechazado no se presenta como exitoso', async () => {
  vi.mocked(apiClient.post).mockResolvedValue({ data: { estado: 'revisar', destinatario: 'cliente@correo.cr' } })
  renderWithProviders(<EnviarComprobante pagoId={42} />)
  fireEvent.click(screen.getByRole('button', { name: 'Enviar comprobante del pago 42 por correo' }))
  await waitFor(() => expect(toast.warning).toHaveBeenCalled())
  expect(toast.success).not.toHaveBeenCalled()
})
