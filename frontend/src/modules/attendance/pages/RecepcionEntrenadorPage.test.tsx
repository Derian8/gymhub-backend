import { fireEvent, waitFor } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import { RecepcionEntrenadorPage } from './RecepcionEntrenadorPage'

const buscar = vi.fn()
const cobros = vi.fn()
const registrar = vi.fn()
const solicitar = vi.fn()
const registrarEntrada = vi.fn()

vi.mock('@/shared/api/client', () => ({ default: { get: (...args: unknown[]) => buscar(...args) } }))
vi.mock('@/modules/billing/api/billingApi', () => ({ billingApi: {
  paymentRecords: (...args: unknown[]) => cobros(...args),
  markPaymentAsPaid: (...args: unknown[]) => registrar(...args),
  solicitarAnulacion: (...args: unknown[]) => solicitar(...args),
} }))
vi.mock('../hooks/useAttendance', () => ({ useCheckInMutation: () => ({ mutateAsync: registrarEntrada, isPending: false }) }))
vi.mock('../components/AdminQrScanner', () => ({ AdminQrScanner: ({ onSubmit }: { onSubmit: (token: string) => void }) => <button onClick={() => onSubmit('qr-prueba')}>Leer QR de prueba</button> }))

describe('RecepcionEntrenadorPage', () => {
  beforeEach(() => {
    buscar.mockReset().mockResolvedValue({ data: { results: [{ id: 9, nombre: 'Cliente Prueba', correo: 'cliente@example.invalid', esta_activo: true, acceso_permitido: false }] } })
    cobros.mockReset().mockResolvedValue({ results: [{ id: 15, amount: '1000', due_date: '2026-10-01', status: 'late', days_overdue: 3, revision_sin_asistencias: true }] })
    registrar.mockReset().mockResolvedValue({})
    solicitar.mockReset().mockResolvedValue(undefined)
    registrarEntrada.mockReset().mockResolvedValue({ entrada_ya_registrada: false })
  })

  it('busca el cliente y envía la solicitud al dueño con motivo', async () => {
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { getByLabelText, findByRole } = renderWithProviders(<RecepcionEntrenadorPage />)
    fireEvent.change(getByLabelText('Buscar cliente'), { target: { value: 'Cliente' } })
    fireEvent.click(await findByRole('button', { name: 'Cliente Prueba' }))
    fireEvent.click(await findByRole('button', { name: /#15/ }))
    fireEvent.change(getByLabelText('Motivo de solicitud'), { target: { value: 'Verificado con el cliente' } })
    fireEvent.click(await findByRole('button', { name: 'Solicitar anulación' }))
    await waitFor(() => expect(solicitar).toHaveBeenCalledWith({ id: 15, motivo: 'Verificado con el cliente' }))
    expect(registrar).not.toHaveBeenCalled()
    confirmar.mockRestore()
  })

  it('registra un pago solo después de confirmarlo', async () => {
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { getByLabelText, findByRole } = renderWithProviders(<RecepcionEntrenadorPage />)
    fireEvent.change(getByLabelText('Buscar cliente'), { target: { value: 'Cliente' } })
    fireEvent.click(await findByRole('button', { name: 'Cliente Prueba' }))
    fireEvent.click(await findByRole('button', { name: /#15/ }))
    fireEvent.click(await findByRole('button', { name: 'Confirmar pago' }))
    await waitFor(() => expect(registrar).toHaveBeenCalledWith(15, { method: 'cash', payment_reference: '', notes: '', aplicacion: 'activar' }))
    confirmar.mockRestore()
  })

  it('abre el escáner después de activar la membresía con el pago', async () => {
    registrar.mockResolvedValue({ membresia_confirmada: { can_check_in: true } })
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { getByLabelText, findByRole, findByText } = renderWithProviders(<RecepcionEntrenadorPage />)
    fireEvent.change(getByLabelText('Buscar cliente'), { target: { value: 'Cliente' } })
    fireEvent.click(await findByRole('button', { name: 'Cliente Prueba' }))
    fireEvent.click(await findByRole('button', { name: /#15/ }))
    fireEvent.click(await findByRole('button', { name: 'Confirmar pago' }))
    expect(await findByText('Pago confirmado. Escaneá el QR para registrar la asistencia.')).toBeInTheDocument()
    expect(await findByRole('button', { name: 'Leer QR de prueba' })).toBeInTheDocument()
    confirmar.mockRestore()
  })

  it('confirma la asistencia automática sin pedir otro escaneo', async () => {
    registrar.mockResolvedValue({ membresia_confirmada: { can_check_in: true }, asistencia_automatica: { estado: 'registrada', asistencia_id: 42 } })
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { getByLabelText, findByRole, findByText, queryByRole } = renderWithProviders(<RecepcionEntrenadorPage />)
    fireEvent.change(getByLabelText('Buscar cliente'), { target: { value: 'Cliente' } })
    fireEvent.click(await findByRole('button', { name: 'Cliente Prueba' }))
    fireEvent.click(await findByRole('button', { name: /#15/ }))
    fireEvent.click(await findByRole('button', { name: 'Confirmar pago' }))
    expect(await findByText('Pago confirmado. La asistencia está registrada y los ejercicios están habilitados.')).toBeInTheDocument()
    expect(queryByRole('button', { name: 'Leer QR de prueba' })).not.toBeInTheDocument()
    confirmar.mockRestore()
  })

  it('no abre el escáner cuando el pago no habilita la membresía', async () => {
    registrar.mockResolvedValue({ membresia_confirmada: { can_check_in: false } })
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { getByLabelText, findByRole, queryByRole } = renderWithProviders(<RecepcionEntrenadorPage />)
    fireEvent.change(getByLabelText('Buscar cliente'), { target: { value: 'Cliente' } })
    fireEvent.click(await findByRole('button', { name: 'Cliente Prueba' }))
    fireEvent.click(await findByRole('button', { name: /#15/ }))
    fireEvent.click(await findByRole('button', { name: 'Confirmar pago' }))
    await waitFor(() => expect(registrar).toHaveBeenCalled())
    expect(queryByRole('button', { name: 'Leer QR de prueba' })).not.toBeInTheDocument()
    confirmar.mockRestore()
  })

  it('registra la entrada al escanear el QR', async () => {
    const { getByRole } = renderWithProviders(<RecepcionEntrenadorPage />)
    fireEvent.click(getByRole('button', { name: 'Escanear QR de entrada' }))
    fireEvent.click(getByRole('button', { name: 'Leer QR de prueba' }))
    await waitFor(() => expect(registrarEntrada).toHaveBeenCalledWith({ qr_token: 'qr-prueba' }))
  })
})
