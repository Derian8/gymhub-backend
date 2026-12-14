import { Routes, Route } from 'react-router-dom'
import { renderWithProviders } from '@/test/utils'
import { ProtectedRoute, PublicRoute } from './RouteGuards'
import { homePathForUser } from '@/shared/lib/homePathForUser'
import { useAuthStore } from '@/shared/store/authStore'

describe('RouteGuards', () => {
  beforeEach(() => {
    localStorage.clear()
    useAuthStore.setState({
      user: null,
      isAuthenticated: false,
      authResolved: true,
      theme: 'dark',
    })
  })

  it('redirects unauthenticated users to login', () => {
    const { getByText } = renderWithProviders(
      <Routes>
        <Route
          path="/privado"
          element={(
            <ProtectedRoute>
              <div>Privado</div>
            </ProtectedRoute>
          )}
        />
        <Route path="/login" element={<div>Login</div>} />
      </Routes>,
      { route: '/privado' },
    )

    expect(getByText('Login')).toBeInTheDocument()
  })

  it('redirects member away from trainer-only route', () => {
    useAuthStore.setState({
      user: {
        id: 1,
        email: 'member@test.com',
        username: 'member',
        first_name: 'Member',
        last_name: 'User',
        role: 'member',
        is_staff: false,
        memberprofile_id: 10,

      },
      isAuthenticated: true,
      authResolved: true,
      theme: 'dark',
    })

    const { getByText } = renderWithProviders(
      <Routes>
        <Route
          path="/trainer"
          element={(
            <ProtectedRoute requiredRole="admin">
              <div>Trainer Area</div>
            </ProtectedRoute>
          )}
        />
        <Route path="/today" element={<div>Entrenamiento de hoy</div>} />
      </Routes>,
      { route: '/trainer' },
    )

    expect(getByText('Entrenamiento de hoy')).toBeInTheDocument()
  })

  it('uses today as the home route for members', () => {
    expect(homePathForUser({
      id: 1,
      email: 'member@test.com',
      username: 'member',
      first_name: 'Member',
      last_name: 'User',
      role: 'member',
      is_staff: false,
      memberprofile_id: 10,

    })).toBe('/today')
  })

  it('routes trainers to reception instead of the owner dashboard', () => {
    expect(homePathForUser({
      id: 4, email: 'entrenador@example.invalid', username: 'entrenador',
      first_name: 'Entrenador', last_name: 'Prueba', role: 'trainer',
      is_staff: false, memberprofile_id: null, contexto_predeterminado: 'entrenador',
    })).toBe('/dashboard/trainer')
  })

  it('redirects authenticated administrator away from public route', () => {
    useAuthStore.setState({
      user: {
        id: 2,
        email: 'trainer@test.com',
        username: 'trainer',
        first_name: 'Trainer',
        last_name: 'User',
        role: 'admin',
        is_staff: true,
        memberprofile_id: null,

      },
      isAuthenticated: true,
      authResolved: true,
      theme: 'dark',
    })

    const { getByText } = renderWithProviders(
      <Routes>
        <Route
          path="/login"
          element={(
            <PublicRoute>
              <div>Login</div>
            </PublicRoute>
          )}
        />
        <Route path="/dashboard/admin" element={<div>Dashboard Administrador</div>} />
      </Routes>,
      { route: '/login' },
    )

    expect(getByText('Dashboard Administrador')).toBeInTheDocument()
  })

  it('shows loading screen while auth is resolving', () => {
    useAuthStore.setState({
      user: null,
      isAuthenticated: false,
      authResolved: false,
      theme: 'dark',
    })

    const { getByTestId } = renderWithProviders(
      <Routes>
        <Route
          path="/privado"
          element={(
            <ProtectedRoute>
              <div>Privado</div>
            </ProtectedRoute>
          )}
        />
      </Routes>,
      { route: '/privado' },
    )

    expect(getByTestId('auth-loading')).toBeInTheDocument()
  })
})
