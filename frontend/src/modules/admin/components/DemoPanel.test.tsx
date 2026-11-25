import { cleanup, fireEvent, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { DemoPanel } from './DemoPanel'
import { adminApi } from '../api/adminApi'
import { AxiosError, type AxiosResponse } from 'axios'

vi.mock('../api/adminApi', () => ({ adminApi: {
  estadoDemo: vi.fn(), reiniciarDemo: vi.fn(), enviarCorreoDemo: vi.fn(),
} }))

beforeEach(() => {
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', '') }
  HTMLDialogElement.prototype.close = function () { this.removeAttribute('open') }
})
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
    expect(vista.queryByRole('button', { name: 'Reiniciar simulacro' })).not.toBeInTheDocument()
  })

  it('exige confirmación y permite cancelar sin borrar', async () => {
    vi.mocked(adminApi.estadoDemo).mockResolvedValue(estado)
    vi.mocked(adminApi.reiniciarDemo).mockResolvedValue({})
    const vista = renderWithProviders(<DemoPanel />)
    fireEvent.click(await vista.findByRole('button', { name: 'Reiniciar simulacro' }))
    expect(vista.getByRole('dialog', { name: '¿Reiniciar el simulacro?' })).toBeVisible()
    expect(vista.queryByRole('textbox')).not.toBeInTheDocument()
    expect(vista.getByRole('button', { name: 'Sí, reiniciar' })).toBeEnabled()
    fireEvent.click(vista.getByRole('button', { name: 'No, cancelar' }))
    expect(adminApi.reiniciarDemo).not.toHaveBeenCalled()
    fireEvent.click(vista.getByRole('button', { name: 'Reiniciar simulacro' }))
    fireEvent.click(vista.getByRole('button', { name: 'Sí, reiniciar' }))
    await waitFor(() => expect(adminApi.reiniciarDemo).toHaveBeenCalledWith())
  })

  it('conserva el modal al fallar y evita repetir la solicitud mientras espera', async () => {
    vi.mocked(adminApi.estadoDemo).mockResolvedValue(estado)
    let rechazar!: (motivo: Error) => void
    vi.mocked(adminApi.reiniciarDemo).mockImplementation(() => new Promise((_, reject) => { rechazar = reject }))
    const vista = renderWithProviders(<DemoPanel />)
    fireEvent.click(await vista.findByRole('button', { name: 'Reiniciar simulacro' }))
    fireEvent.click(vista.getByRole('button', { name: 'Sí, reiniciar' }))
    const esperando = await vista.findByRole('button', { name: 'Reiniciando…' })
    expect(esperando).toBeDisabled()
    expect(vista.getByRole('button', { name: 'No, cancelar' })).toBeDisabled()
    fireEvent.click(esperando)
    expect(adminApi.reiniciarDemo).toHaveBeenCalledTimes(1)
    rechazar(new Error('fallo'))
    expect(await vista.findByRole('alert')).toHaveTextContent('No se pudo confirmar el reinicio')
    expect(vista.getByRole('dialog')).toBeVisible()
  })

  it('informa cuando otro reinicio está en curso sin repetirlo', async () => {
    vi.mocked(adminApi.estadoDemo).mockResolvedValue(estado)
    vi.mocked(adminApi.reiniciarDemo).mockRejectedValue(new AxiosError(
      'Conflict', 'ERR_BAD_REQUEST', undefined, undefined, { status: 409 } as AxiosResponse,
    ))
    const vista = renderWithProviders(<DemoPanel />)
    fireEvent.click(await vista.findByRole('button', { name: 'Reiniciar simulacro' }))
    fireEvent.click(vista.getByRole('button', { name: 'Sí, reiniciar' }))
    expect(await vista.findByRole('alert')).toHaveTextContent('Ya hay un reinicio del simulacro en curso')
    expect(adminApi.reiniciarDemo).toHaveBeenCalledTimes(1)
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
