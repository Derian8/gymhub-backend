import { renderWithProviders } from '@/test/utils'
import { HistorialEntrenador } from './HistorialEntrenador'

const sesiones = vi.fn()
vi.mock('@/modules/progress/api/progressApi', () => ({ progressApi: { sesionesAsignadas: (...args: unknown[]) => sesiones(...args) } }))

it('muestra únicamente los datos registrados para el cliente seleccionado', async () => {
  sesiones.mockResolvedValueOnce({ results: [{
    id: 1, workout_day_name: 'Torso', started_at: '2026-12-04T12:00:00Z', is_completed: true,
    exercise_logs: [{ id: 3, exercise_name: 'Remo', estado: 'realizado', sets_completed: 4, reps_completed: 8, weight_used_kg: null, rpe: null }],
  }], previous: null, next: null })
  const vista = renderWithProviders(<HistorialEntrenador cliente={{ id: 7, nombre: 'Cliente' }} />)
  expect(await vista.findByText(/Remo: realizado/)).toHaveTextContent('4 series registradas')
  expect(vista.queryByText(/carga registrada/)).not.toBeInTheDocument()
  expect(sesiones).toHaveBeenCalledWith(7, 1)
})
