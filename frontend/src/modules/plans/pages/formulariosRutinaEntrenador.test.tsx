import { fireEvent, waitFor } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import { NuevaRutinaEntrenador, NuevoEjercicioEntrenador } from './formulariosRutinaEntrenador'
import type { WorkoutDay } from '@/shared/types'

const crearPlan = vi.fn()
const catalogo = vi.fn()
const crearEjercicio = vi.fn()
vi.mock('../api/plansApi', () => ({ plansApi: {
  createPlan: (...args: unknown[]) => crearPlan(...args),
  catalogExercises: (...args: unknown[]) => catalogo(...args),
  createExercise: (...args: unknown[]) => crearEjercicio(...args),
} }))

describe('formularios del entrenador', () => {
  it('crea un borrador para el cliente seleccionado', async () => {
    const creada = vi.fn()
    crearPlan.mockResolvedValueOnce({ id: 10 })
    const vista = renderWithProviders(<NuevaRutinaEntrenador cliente={{ id: 7, nombre: 'Cliente' }} creada={creada} />)
    fireEvent.click(vista.getByRole('button', { name: 'Crear rutina desde cero' }))
    fireEvent.change(vista.getByLabelText('Nombre de la rutina'), { target: { value: 'Rutina' } })
    fireEvent.change(vista.getByLabelText('Fecha inicial'), { target: { value: '2026-12-10' } })
    fireEvent.change(vista.getByLabelText('Duración en semanas'), { target: { value: '8' } })
    fireEvent.change(vista.getByLabelText('Días por semana'), { target: { value: '3' } })
    fireEvent.click(vista.getByRole('button', { name: 'Crear borrador' }))
    await waitFor(() => expect(crearPlan).toHaveBeenCalledWith(expect.objectContaining({ member: 7, status: 'draft', is_active: false })))
    expect(creada).toHaveBeenCalled()
  })

  it('guarda la prescripción indicada y exige referencia visual del catálogo', async () => {
    catalogo.mockResolvedValue({ results: [{ id: 5, nombre: 'Remo', imagen_url: 'https://ejemplo.invalid/remo.jpg' }, { id: 6, nombre: 'Sin imagen', imagen_url: '', animacion_url: '' }], next: null })
    crearEjercicio.mockResolvedValueOnce({})
    const vista = renderWithProviders(<NuevoEjercicioEntrenador dia={{ id: 4, name: 'Lunes', exercises: [] } as unknown as WorkoutDay} actualizar={vi.fn()} />)
    fireEvent.click(vista.getByRole('button', { name: 'Agregar ejercicio' }))
    fireEvent.change(vista.getByLabelText('Buscar en el catálogo'), { target: { value: 'remo' } })
    await vista.findByRole('option', { name: 'Remo' })
    expect(vista.queryByRole('option', { name: 'Sin imagen' })).not.toBeInTheDocument()
    fireEvent.change(vista.getByLabelText('Ejercicio con demostración'), { target: { value: '5' } })
    fireEvent.change(vista.getByLabelText('Grupo muscular'), { target: { value: 'back' } })
    fireEvent.change(vista.getByLabelText('Series'), { target: { value: '4' } })
    fireEvent.change(vista.getByLabelText('Repeticiones'), { target: { value: '8-10' } })
    fireEvent.change(vista.getByLabelText('Descanso entre series (segundos)'), { target: { value: '120' } })
    fireEvent.click(vista.getByRole('button', { name: 'Guardar ejercicio nuevo' }))
    await waitFor(() => expect(crearEjercicio).toHaveBeenCalledWith(expect.objectContaining({ workout_day: 4, catalogo_ejercicio: 5, sets: 4, reps_range: '8-10', rest_seconds: 120, weight_suggestion_kg: null })))
  })
})
