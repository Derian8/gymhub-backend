import { cleanup } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { useAuthStore } from '@/shared/store/authStore'
import type { User } from '@/shared/types'
import { AjustesPage } from './AjustesPage'

vi.mock('@/shared/components/InstalarAplicacion', () => ({
  InstalarAplicacion: () => <button>Instalar Pulso</button>,
}))
vi.mock('@/modules/admin/components/DemoPanel', () => ({
  DemoPanel: () => <button>Reiniciar simulacro</button>,
}))

afterEach(() => { cleanup(); useAuthStore.setState({ user: null }) })

describe('AjustesPage', () => {
  it('permite instalar a clientes sin mostrar controles de reinicio', () => {
    useAuthStore.setState({ user: { is_staff: false, role: 'member' } as User })
    const vista = renderWithProviders(<AjustesPage />)
    expect(vista.getByRole('heading', { name: 'Ajustes' })).toBeInTheDocument()
    expect(vista.getByRole('button', { name: 'Instalar Pulso' })).toBeInTheDocument()
    expect(vista.queryByRole('button', { name: 'Reiniciar simulacro' })).not.toBeInTheDocument()
  })

  it('muestra instalación y reinicio a administradores', () => {
    useAuthStore.setState({ user: { is_staff: true, role: 'admin' } as User })
    const vista = renderWithProviders(<AjustesPage />)
    expect(vista.getByRole('button', { name: 'Instalar Pulso' })).toBeInTheDocument()
    expect(vista.getByRole('button', { name: 'Reiniciar simulacro' })).toBeInTheDocument()
  })
})
