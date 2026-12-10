import { cleanup } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { renderWithProviders } from '@/test/utils'
import { LoginPage } from './LoginPage'

const loginMock = vi.fn()
let loginPending = false

vi.mock('../hooks/useAuthMutations', () => ({
  useLoginMutation: () => ({
    mutate: loginMock,
    isPending: loginPending,
  }),
}))

describe('LoginPage', () => {
  beforeEach(() => {
    cleanup()
    loginMock.mockReset()
    loginPending = false
  })

  it('shows validation errors before submit', async () => {
    const user = userEvent.setup()
    const { getByTestId, findByTestId } = renderWithProviders(<LoginPage />)

    await user.click(getByTestId('login-submit'))

    expect(await findByTestId('email-error')).toHaveTextContent('Email inválido')
    expect(await findByTestId('password-error')).toHaveTextContent('La contraseña es requerida')
    expect(loginMock).not.toHaveBeenCalled()
  })

  it('submits credentials when form is valid', async () => {
    const user = userEvent.setup()
    const { getByTestId } = renderWithProviders(<LoginPage />)

    await user.type(getByTestId('email-input'), 'member@test.com')
    await user.type(getByTestId('password-input'), 'member123!')
    await user.click(getByTestId('login-submit'))

    expect(loginMock).toHaveBeenCalledWith(
      {
        email: 'member@test.com',
        password: 'member123!',
      },
    )
  })

  it('explains that accounts are created by the trainer', () => {
    const { getByText, queryByRole } = renderWithProviders(<LoginPage />)

    expect(getByText('Las cuentas de miembros son creadas por la administración del gimnasio.')).toBeInTheDocument()
    expect(queryByRole('link', { name: 'Regístrate' })).not.toBeInTheDocument()
  })

  it('shows backend preparation while login is pending', () => {
    loginPending = true

    const { getByTestId } = renderWithProviders(<LoginPage />)

    expect(getByTestId('login-submit')).toHaveTextContent(
      'Preparando servidor e ingresando...',
    )
    expect(getByTestId('login-submit')).toBeDisabled()
  })

  it('no expone accesos de demostración en la pantalla de ingreso', () => {
    const { queryByRole, queryByText } = renderWithProviders(<LoginPage />)
    expect(queryByRole('button', { name: /Accesos demo/ })).not.toBeInTheDocument()
    expect(queryByText(/Copiar credenciales/)).not.toBeInTheDocument()
  })
})
