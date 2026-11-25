import { fireEvent, waitFor } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import { FotoPerfilCliente } from './FotoPerfilCliente'
import { membersApi } from '@/modules/members/api/membersApi'
import type { MemberProfile } from '@/shared/types'

vi.mock('@/modules/members/hooks/useMembers', () => ({
  useMemberDetailQuery: () => ({ data: { photo: 'https://example.com/anterior.png' } }),
}))
vi.mock('@/modules/members/api/membersApi', () => ({ membersApi: {
  guardarFoto: vi.fn(), quitarFoto: vi.fn(),
} }))

beforeEach(() => {
  vi.resetAllMocks()
  vi.stubGlobal('URL', Object.assign(URL, {
    createObjectURL: vi.fn(() => 'blob:foto-prueba'), revokeObjectURL: vi.fn(),
  }))
})
afterEach(() => vi.unstubAllGlobals())

it('muestra vista previa y guarda solamente al confirmar', async () => {
  vi.mocked(membersApi.guardarFoto).mockResolvedValue({ id: 65, photo: 'https://example.com/nueva.png' } as MemberProfile)
  const vista = renderWithProviders(<FotoPerfilCliente clienteId={65} nombre="Ignacio Masis" />)
  const foto = new File(['foto'], 'perfil.png', { type: 'image/png' })
  fireEvent.change(vista.getByLabelText('Seleccionar foto de perfil'), { target: { files: [foto] } })
  expect(vista.getByRole('img')).toHaveAttribute('src', 'blob:foto-prueba')
  expect(membersApi.guardarFoto).not.toHaveBeenCalled()
  fireEvent.click(vista.getByRole('button', { name: 'Guardar foto' }))
  await waitFor(() => expect(membersApi.guardarFoto).toHaveBeenCalledWith(65, foto))
  await waitFor(() => expect(vista.queryByRole('button', { name: 'Guardar foto' })).not.toBeInTheDocument())
})

it('cancela la selección sin cambiar la foto guardada', () => {
  const vista = renderWithProviders(<FotoPerfilCliente clienteId={65} nombre="Ignacio Masis" />)
  fireEvent.change(vista.getByLabelText('Seleccionar foto de perfil'), {
    target: { files: [new File(['foto'], 'perfil.png', { type: 'image/png' })] },
  })
  fireEvent.click(vista.getByRole('button', { name: 'Cancelar' }))
  expect(vista.getByRole('img')).toHaveAttribute('src', 'https://example.com/anterior.png')
  expect(membersApi.guardarFoto).not.toHaveBeenCalled()
})

it('rechaza formatos no admitidos y archivos mayores de 2 MB', () => {
  const vista = renderWithProviders(<FotoPerfilCliente clienteId={65} nombre="Ignacio Masis" />)
  const entrada = vista.getByLabelText('Seleccionar foto de perfil')
  fireEvent.change(entrada, { target: { files: [new File(['svg'], 'foto.svg', { type: 'image/svg+xml' })] } })
  expect(vista.getByRole('alert')).toHaveTextContent('JPG, PNG o WebP')
  fireEvent.change(entrada, { target: { files: [new File([new Uint8Array(2 * 1024 * 1024 + 1)], 'grande.png', { type: 'image/png' })] } })
  expect(vista.getByRole('alert')).toHaveTextContent('2 MB')
  expect(membersApi.guardarFoto).not.toHaveBeenCalled()
})

it('permite quitar la foto y muestra errores si no se pudo guardar', async () => {
  vi.mocked(membersApi.quitarFoto).mockRejectedValue(new Error('Sin conexión'))
  const vista = renderWithProviders(<FotoPerfilCliente clienteId={65} nombre="Ignacio Masis" />)
  fireEvent.click(vista.getByRole('button', { name: 'Quitar foto' }))
  await waitFor(() => expect(membersApi.quitarFoto).toHaveBeenCalledWith(65))
  expect(await vista.findByRole('alert')).toBeVisible()
  expect(vista.getByRole('img')).toHaveAttribute('src', 'https://example.com/anterior.png')
})
