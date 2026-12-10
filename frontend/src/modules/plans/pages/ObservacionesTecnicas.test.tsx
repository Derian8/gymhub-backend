import { fireEvent, waitFor } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import { ObservacionesTecnicas } from './ObservacionesTecnicas'

const listar = vi.fn()
const crear = vi.fn()
vi.mock('@/modules/progress/api/progressApi', () => ({ progressApi: {
  observacionesTecnicas: (...args: unknown[]) => listar(...args),
  crearObservacionTecnica: (...args: unknown[]) => crear(...args),
} }))

it('agrega una observación con su unidad sin alterar la sesión', async () => {
  listar.mockResolvedValue({ results: [], previous: null, next: null })
  crear.mockResolvedValue({ id: 1 })
  const vista = renderWithProviders(<ObservacionesTecnicas ejercicioId={4} nombre="Remo" />)
  fireEvent.click(vista.getByRole('button', { name: 'Observaciones de Remo' }))
  fireEvent.change(vista.getByLabelText('Series realizadas'), { target: { value: '4' } })
  fireEvent.change(vista.getByLabelText('Carga utilizada'), { target: { value: '20' } })
  fireEvent.change(vista.getByLabelText('Unidad de carga'), { target: { value: 'lb' } })
  fireEvent.change(vista.getByLabelText('Observaciones'), { target: { value: 'Por mancuerna' } })
  fireEvent.click(vista.getByRole('button', { name: 'Guardar observación' }))
  await waitFor(() => expect(crear).toHaveBeenCalledWith(4, { series: 4, repeticiones: null, carga: 20, unidad_carga: 'lb', esfuerzo: null, notas: 'Por mancuerna' }))
  expect(await vista.findByRole('status')).toHaveTextContent('Observación guardada')
})
