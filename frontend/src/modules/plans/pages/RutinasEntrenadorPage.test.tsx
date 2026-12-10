import { fireEvent, waitFor } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import { RutinasEntrenadorPage } from './RutinasEntrenadorPage'
import { NuevoEjercicioEntrenador } from './formulariosRutinaEntrenador'
import type { WorkoutDay } from '@/shared/types'

const listar = vi.fn()
const dias = vi.fn()
const publicar = vi.fn()
const editar = vi.fn()
const compartir = vi.fn()
const plantillas = vi.fn()
const aplicar = vi.fn()
const clientes = vi.fn()
const catalogo = vi.fn()
const crearEjercicio = vi.fn()
vi.mock('@/modules/progress/api/progressApi', () => ({ progressApi: { sesionesAsignadas: vi.fn().mockResolvedValue({ results: [], next: null, previous: null }) } }))
vi.mock('@/shared/api/client', () => ({ apiClient: { get: (...args: unknown[]) => clientes(...args) } }))
vi.mock('../api/plansApi', () => ({ plansApi: {
  list: (...args: unknown[]) => listar(...args),
  workoutDaysByPlan: (...args: unknown[]) => dias(...args),
  publishPlan: (...args: unknown[]) => publicar(...args),
  createRevision: vi.fn(),
  savePlanAsTemplate: (...args: unknown[]) => compartir(...args),
  updateExercise: (...args: unknown[]) => editar(...args),
  catalogExercises: (...args: unknown[]) => catalogo(...args),
  createExercise: (...args: unknown[]) => crearEjercicio(...args),
  trainingTemplates: (...args: unknown[]) => plantillas(...args),
  applyTrainingTemplate: (...args: unknown[]) => aplicar(...args),
} }))

describe('RutinasEntrenadorPage', () => {
  beforeEach(() => {
    listar.mockReset().mockResolvedValue({ results: [{ id: 3, member: 9, name: 'Rutina', member_name: 'Cliente', status: 'draft' }], next: null, previous: null })
    dias.mockReset().mockResolvedValue({ results: [{ id: 4, name: 'Día 1', exercises: [{ id: 5, name: 'Ejercicio', exercise_type: 'strength', sets: 3, reps_range: '8-10', weight_suggestion_kg: 20, weight_suggestion_unit: 'kg', rest_seconds: 120 }] }], next: null })
    publicar.mockReset().mockResolvedValue({ id: 3, name: 'Rutina', member_name: 'Cliente', status: 'active' })
    editar.mockReset().mockResolvedValue({})
    compartir.mockReset().mockResolvedValue({})
    plantillas.mockReset().mockResolvedValue({ results: [] })
    aplicar.mockReset().mockResolvedValue({ id: 8, member: 9, name: 'Copia', status: 'draft' })
    clientes.mockReset().mockResolvedValue({ data: { results: [{ id: 9, nombre: 'Cliente' }, { id: 10, nombre: 'Cliente nuevo' }], previous: null, next: null } })
  })

  it('edita únicamente el ejercicio seleccionado del borrador', async () => {
    const { findByRole, findByLabelText } = renderWithProviders(<RutinasEntrenadorPage />)
    fireEvent.click(await findByRole('button', { name: 'Cliente · Rutina' }))
    fireEvent.change(await findByLabelText('Descanso en segundos'), { target: { value: '150' } })
    fireEvent.click(await findByRole('button', { name: 'Guardar ejercicio' }))
    await waitFor(() => expect(editar).toHaveBeenCalledWith(5, expect.objectContaining({ rest_seconds: 150 })))
  })

  it('muestra libras correctamente y conserva la carga al editar otra propiedad', async () => {
    dias.mockResolvedValue({ results: [{ id: 4, name: 'Día 1', exercises: [{ id: 5, name: 'Press', exercise_type: 'strength', sets: 4, reps_range: '8-10', weight_suggestion_kg: 49.8951607, weight_suggestion_unit: 'lb', rest_seconds: 120 }] }], next: null })
    const { findByRole, findByLabelText } = renderWithProviders(<RutinasEntrenadorPage />)
    fireEvent.click(await findByRole('button', { name: 'Cliente · Rutina' }))
    expect(await findByLabelText('Peso sugerido')).toHaveValue(110)
    fireEvent.change(await findByLabelText('Descanso en segundos'), { target: { value: '150' } })
    fireEvent.click(await findByRole('button', { name: 'Guardar ejercicio' }))
    await waitFor(() => expect(editar).toHaveBeenCalledWith(5, expect.objectContaining({ weight_suggestion_kg: expect.closeTo(49.8951607, 5), weight_suggestion_unit: 'lb' })))
  })

  it('cambia la unidad sin alterar la carga almacenada', async () => {
    dias.mockResolvedValue({ results: [{ id: 4, name: 'Día 1', exercises: [{ id: 5, name: 'Press', exercise_type: 'strength', sets: 4, reps_range: '8-10', weight_suggestion_kg: 49.8951607, weight_suggestion_unit: 'lb', rest_seconds: 120 }] }], next: null })
    const { findByRole, findByLabelText } = renderWithProviders(<RutinasEntrenadorPage />)
    fireEvent.click(await findByRole('button', { name: 'Cliente · Rutina' }))
    fireEvent.change(await findByLabelText('Unidad'), { target: { value: 'kg' } })
    expect(await findByLabelText('Peso sugerido')).toHaveValue(49.9)
    fireEvent.click(await findByRole('button', { name: 'Guardar ejercicio' }))
    await waitFor(() => expect(editar).toHaveBeenCalledWith(5, expect.objectContaining({ weight_suggestion_kg: 49.8951607, weight_suggestion_unit: 'kg' })))
  })

  it('guarda en kilogramos una carga nueva introducida en libras', async () => {
    catalogo.mockReset().mockResolvedValue({ results: [{ id: 7, nombre: 'Press', imagen_url: '/press.png' }], next: null })
    crearEjercicio.mockReset().mockResolvedValue({})
    const { findByRole, findByLabelText } = renderWithProviders(<NuevoEjercicioEntrenador dia={{ id: 4, name: 'Día 1', exercises: [] } as unknown as WorkoutDay} actualizar={() => {}} />)
    fireEvent.click(await findByRole('button', { name: 'Agregar ejercicio' }))
    fireEvent.change(await findByLabelText('Buscar en el catálogo'), { target: { value: 'Press' } })
    await findByRole('option', { name: 'Press' })
    fireEvent.change(await findByLabelText('Ejercicio con demostración'), { target: { value: '7' } })
    fireEvent.change(await findByLabelText('Grupo muscular'), { target: { value: 'chest' } })
    fireEvent.change(await findByLabelText('Series'), { target: { value: '4' } })
    fireEvent.change(await findByLabelText('Repeticiones'), { target: { value: '8-10' } })
    fireEvent.change(await findByLabelText('Descanso entre series (segundos)'), { target: { value: '120' } })
    fireEvent.change(await findByLabelText('Unidad'), { target: { value: 'lb' } })
    fireEvent.change(await findByLabelText('Carga indicada (opcional)'), { target: { value: '110' } })
    fireEvent.click(await findByRole('button', { name: 'Guardar ejercicio nuevo' }))
    await waitFor(() => expect(crearEjercicio).toHaveBeenCalledWith(expect.objectContaining({ weight_suggestion_kg: expect.closeTo(49.8951607, 5), weight_suggestion_unit: 'lb' })))
  })

  it('pide confirmación antes de publicar o compartir', async () => {
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(false)
    const { findByRole } = renderWithProviders(<RutinasEntrenadorPage />)
    fireEvent.click(await findByRole('button', { name: 'Cliente · Rutina' }))
    fireEvent.click(await findByRole('button', { name: 'Publicar rutina' }))
    fireEvent.click(await findByRole('button', { name: 'Compartir como plantilla' }))
    expect(publicar).not.toHaveBeenCalled()
    expect(compartir).not.toHaveBeenCalled()
    confirmar.mockRestore()
  })

  it('copia una plantilla compartida al cliente seleccionado', async () => {
    plantillas.mockResolvedValue({ results: [{ id: 7, nombre: 'Base compartida', esta_activa: true }] })
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { findByRole } = renderWithProviders(<RutinasEntrenadorPage />)
    fireEvent.click(await findByRole('button', { name: 'Cliente · Rutina' }))
    fireEvent.click(await findByRole('button', { name: 'Usar plantilla' }))
    await waitFor(() => expect(aplicar).toHaveBeenCalledWith(7, { member_id: 9 }))
    confirmar.mockRestore()
  })

  it('aplica una plantilla a un cliente asignado sin rutina anterior', async () => {
    plantillas.mockResolvedValue({ results: [{ id: 7, nombre: 'Base compartida', esta_activa: true }] })
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { findByLabelText, findByRole } = renderWithProviders(<RutinasEntrenadorPage />)
    fireEvent.change(await findByLabelText('Cliente asignado'), { target: { value: '10' } })
    fireEvent.click(await findByRole('button', { name: 'Usar plantilla' }))
    await waitFor(() => expect(aplicar).toHaveBeenCalledWith(7, { member_id: 10 }))
    confirmar.mockRestore()
  })
})
