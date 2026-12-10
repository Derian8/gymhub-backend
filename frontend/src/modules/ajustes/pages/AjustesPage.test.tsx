import { cleanup, fireEvent, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { useAuthStore } from '@/shared/store/authStore'
import type { User } from '@/shared/types'
import { AjustesPage } from './AjustesPage'

const crearEntrenador = vi.fn()
vi.mock('@/shared/api/client', () => ({ apiClient: { post: (...args: unknown[]) => crearEntrenador(...args) } }))
vi.mock('@/shared/components/InstalarAplicacion', () => ({
  InstalarAplicacion: () => <button>Instalar Pulso</button>,
}))
afterEach(() => { cleanup(); useAuthStore.setState({ user: null }) })

describe('AjustesPage', () => {
  it('permite instalar a clientes sin mostrar controles de reinicio', () => {
    useAuthStore.setState({ user: { is_staff: false, role: 'member' } as User })
    const vista = renderWithProviders(<AjustesPage />)
    expect(vista.getByRole('heading', { name: 'Ajustes' })).toBeInTheDocument()
    expect(vista.getByRole('button', { name: 'Instalar Pulso' })).toBeInTheDocument()
    expect(vista.queryByRole('button', { name: 'Reiniciar simulacro' })).not.toBeInTheDocument()
    expect(vista.queryByRole('button', { name: 'Crear entrenador' })).not.toBeInTheDocument()
  })

  it('permite instalar sin controles de simulacro a administradores', () => {
    useAuthStore.setState({ user: { is_staff: true, role: 'admin' } as User })
    const vista = renderWithProviders(<AjustesPage />)
    expect(vista.getByRole('button', { name: 'Instalar Pulso' })).toBeInTheDocument()
    expect(vista.queryByRole('button', { name: 'Reiniciar simulacro' })).not.toBeInTheDocument()
  })

  it('muestra la contraseña temporal al crear un entrenador', async () => {
    useAuthStore.setState({ user: { is_staff: true, role: 'admin' } as User })
    crearEntrenador.mockResolvedValueOnce({ data: { contrasena_temporal: 'temporal-segura' } })
    const vista = renderWithProviders(<AjustesPage />)
    fireEvent.change(vista.getByLabelText('Nombre'), { target: { value: 'Ana' } })
    fireEvent.change(vista.getByLabelText('Apellido'), { target: { value: 'Rojas' } })
    fireEvent.change(vista.getByLabelText('Correo electrónico'), { target: { value: 'ana@example.invalid' } })
    fireEvent.click(vista.getByRole('button', { name: 'Crear entrenador' }))
    await waitFor(() => expect(crearEntrenador).toHaveBeenCalledWith('/api/admin/entrenadores-asignacion/', { first_name: 'Ana', last_name: 'Rojas', email: 'ana@example.invalid' }))
    expect(await vista.findByText('temporal-segura')).toBeInTheDocument()
  })
})
