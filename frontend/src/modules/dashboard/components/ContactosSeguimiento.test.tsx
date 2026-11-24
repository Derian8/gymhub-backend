import { fireEvent, screen } from '@testing-library/react'
import { renderWithProviders } from '@/test/utils'
import apiClient from '@/shared/api/client'
import { ContactosSeguimiento } from './ContactosSeguimiento'

vi.mock('@/shared/api/client', () => ({ default: { get: vi.fn() } }))

afterEach(() => vi.clearAllMocks())

it('consulta contactos al abrir y ofrece llamada, WhatsApp y correo', async () => {
  vi.mocked(apiClient.get).mockResolvedValue({ data: { clientes: [{ cliente_id: 8, nombre: 'Ana', correo: 'ana@correo.cr', telefono: '88887777', ultima_asistencia: '2026-09-01', dias_sin_asistir: 60 }] } })
  renderWithProviders(<ContactosSeguimiento />)
  expect(apiClient.get).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Contactar clientes para regresar' }))
  expect(await screen.findByText('ana@correo.cr')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Llamar a Ana' })).toHaveAttribute('href', 'tel:+50688887777')
  expect(screen.getByRole('link', { name: 'WhatsApp de Ana' }).getAttribute('href')).toContain('https://wa.me/50688887777?text=')
  expect(screen.getByRole('link', { name: 'Escribir correo a Ana' }).getAttribute('href')).toContain('mailto:ana%40correo.cr')
  fireEvent.change(screen.getByRole('textbox', { name: 'Buscar contacto de seguimiento' }), { target: { value: 'no existe' } })
  expect(screen.queryByText('ana@correo.cr')).not.toBeInTheDocument()
})

it('identifica contactos ficticios y no crea enlaces para llamar o escribirles', async () => {
  vi.mocked(apiClient.get).mockResolvedValue({ data: { clientes: [{ cliente_id: 9, nombre: 'Demo', correo: 'demo@demo.invalid', telefono: '88887777', ultima_asistencia: null, dias_sin_asistir: 45, es_demostracion: true }] } })
  renderWithProviders(<ContactosSeguimiento />)
  fireEvent.click(screen.getByRole('button', { name: 'Contactar clientes para regresar' }))
  expect(await screen.findByText('Cuenta de demostración: datos de contacto ficticios.')).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Llamar a Demo' })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Escribir correo a Demo' })).not.toBeInTheDocument()
})
