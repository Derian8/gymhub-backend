import { cleanup, fireEvent, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { DemoPanel } from './DemoPanel'
import { adminApi } from '../api/adminApi'

vi.mock('../api/adminApi', () => ({ adminApi: {
  estadoDemo: vi.fn(), reiniciarDemo: vi.fn(), enviarCorreoDemo: vi.fn(),
} }))

afterEach(() => { cleanup(); vi.resetAllMocks() })

const estado = {
  habilitado: true, clientes: ['imasisc@ctpplatanares.ed.cr'],
  correos_prueba: [
    { correo: 'persona.uno@example.com', disponible: true },
    { correo: 'persona.dos@example.com', disponible: true },
  ],
}

describe('DemoPanel', () => {
  it('oculta controles cuando el demo está deshabilitado', async () => {
    vi.mocked(adminApi.estadoDemo).mockResolvedValue({ ...estado, habilitado: false })
    const vista = renderWithProviders(<DemoPanel />)
    await waitFor(() => expect(adminApi.estadoDemo).toHaveBeenCalled())
    expect(vista.queryByRole('button', { name: 'Reiniciar demo' })).not.toBeInTheDocument()
  })

  it('exige confirmación y permite cancelar sin borrar', async () => {
    vi.mocked(adminApi.estadoDemo).mockResolvedValue(estado)
    vi.mocked(adminApi.reiniciarDemo).mockResolvedValue({})
    const vista = renderWithProviders(<DemoPanel />)
    fireEvent.click(await vista.findByRole('button', { name: 'Reiniciar demo' }))
    expect(vista.getByRole('button', { name: 'Confirmar reinicio' })).toBeDisabled()
    fireEvent.click(vista.getByRole('button', { name: 'Cancelar' }))
    expect(adminApi.reiniciarDemo).not.toHaveBeenCalled()
    fireEvent.click(vista.getByRole('button', { name: 'Reiniciar demo' }))
    fireEvent.change(vista.getByLabelText('Escribí REINICIAR DEMO para confirmar'), { target: { value: 'REINICIAR DEMO' } })
    fireEvent.click(vista.getByRole('button', { name: 'Confirmar reinicio' }))
    await waitFor(() => expect(adminApi.reiniciarDemo).toHaveBeenCalledWith('REINICIAR DEMO'))
  })

  it('envía solo al pulsar la acción con un destinatario habilitado', async () => {
    vi.mocked(adminApi.estadoDemo).mockResolvedValue(estado)
    vi.mocked(adminApi.enviarCorreoDemo).mockResolvedValue({})
    const vista = renderWithProviders(<DemoPanel />)
    const boton = await vista.findByRole('button', { name: 'Enviar correo de prueba' })
    expect(boton).toBeDisabled()
    expect(adminApi.enviarCorreoDemo).not.toHaveBeenCalled()
    fireEvent.change(vista.getByLabelText('Destinatario del grupo'), { target: { value: 'persona.uno@example.com' } })
    fireEvent.click(boton)
    await waitFor(() => expect(adminApi.enviarCorreoDemo).toHaveBeenCalledWith('persona.uno@example.com'))
    expect(adminApi.reiniciarDemo).not.toHaveBeenCalled()
  })
})
