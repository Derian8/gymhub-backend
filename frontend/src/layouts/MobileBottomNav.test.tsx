import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import { useAuthStore } from '@/shared/store/authStore'
import { MobileBottomNav } from './MobileBottomNav'
import { useLocation } from 'react-router-dom'

const logoutMock = vi.fn()
const acceso = vi.hoisted(() => ({ habilitado: true, mensaje: 'Registrá tu asistencia.' }))
vi.mock('@/modules/attendance/hooks/useAccesoEntrenamiento', () => ({ useAccesoEntrenamiento: () => acceso }))

function RutaActual() {
  return <output aria-label="Ruta actual">{useLocation().pathname}</output>
}

vi.mock('@/modules/attendance/hooks/useAttendance', () => ({
  useMemberAttendanceToday: () => ({ hasCheckedInToday: false }),
}))

vi.mock('@/modules/auth/hooks/useAuthMutations', () => ({
  useLogoutMutation: () => ({
    mutate: logoutMock,
    isPending: false,
  }),
}))

afterEach(() => {
  cleanup()
})

describe('MobileBottomNav', () => {
  it('bloquea ejercicios hasta que se autorice el pago o la asistencia', () => {
    acceso.habilitado = false
    const vista = renderWithProviders(<><MobileBottomNav /><RutaActual /></>, { route: '/today' })
    fireEvent.click(vista.getByRole('link', { name: 'Ejercicios' }))
    expect(vista.getByRole('link', { name: 'Ejercicios' })).toHaveAttribute('aria-disabled', 'true')
    expect(vista.getByLabelText('Ruta actual')).toHaveTextContent('/today')
  })
  it('permite abrir ejercicios desde la barra móvil sin escanear QR', () => {
    const vista = renderWithProviders(<><MobileBottomNav /><RutaActual /></>, { route: '/today' })
    const ejercicios = vista.getByRole('link', { name: 'Ejercicios' })
    expect(ejercicios).not.toHaveAttribute('aria-disabled', 'true')
    fireEvent.click(ejercicios)
    expect(vista.getByLabelText('Ruta actual')).toHaveTextContent('/plans/my')
  })
  beforeEach(() => {
    acceso.habilitado = true
    logoutMock.mockReset()
    useAuthStore.setState({
      user: {
        id: 1,
        email: 'member@test.com',
        username: 'member',
        first_name: 'Ana',
        last_name: 'Member',
        role: 'member',
        is_staff: false,
        memberprofile_id: 10,

      },
      isAuthenticated: true,
      authResolved: true,
      activeContext: 'cliente',
      theme: 'dark',
    })
  })

  it('shows the member primary destinations without administrator tools', () => {
    const view = renderWithProviders(<MobileBottomNav />, { route: '/today' })

    expect(view.getByTestId('mobile-bottom-nav')).toBeInTheDocument()
    expect(view.getByRole('link', { name: 'Inicio' })).toHaveAttribute('href', '/today')
    expect(view.getByRole('link', { name: 'Perfil' })).toHaveAttribute('href', '/profile')
    expect(view.queryByRole('link', { name: 'Ajustes' })).not.toBeInTheDocument()
    fireEvent.click(view.getByRole('button', { name: 'Más opciones' }))
    expect(view.getByRole('link', { name: 'Ajustes' })).toHaveAttribute('href', '/ajustes')
  })

  it('uses administrator destinations for the administrator account', () => {
    useAuthStore.setState((state) => ({
      ...state,
      activeContext: 'administrador',
      user: state.user ? { ...state.user, role: 'admin', is_staff: true,  memberprofile_id: null } : null,
    }))

    const view = renderWithProviders(<MobileBottomNav />)

    expect(view.getByRole('link', { name: 'Inicio' })).toHaveAttribute('href', '/dashboard/admin')
    expect(view.getByRole('link', { name: 'Clientes' })).toHaveAttribute('href', '/members')
    expect(view.getByRole('link', { name: 'Rutinas' })).toHaveAttribute('href', '/routines')
    expect(view.queryByRole('link', { name: 'Ajustes' })).not.toBeInTheDocument()
    fireEvent.click(view.getByRole('button', { name: 'Más opciones' }))
    expect(view.getByRole('link', { name: 'Ajustes' })).toHaveAttribute('href', '/ajustes')
  })
})
