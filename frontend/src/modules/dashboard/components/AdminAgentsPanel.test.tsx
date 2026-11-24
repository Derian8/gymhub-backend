import { cleanup, fireEvent, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { useAdminAgentMutation, useIndicadoresAdministrativos } from '@/modules/ai-chat/hooks/useAdminAgent'
import { AdminAgentsPanel } from './AdminAgentsPanel'
import { AdminAgentLauncher } from '@/modules/ai-chat/components/AdminAgentLauncher'

vi.mock('@/modules/ai-chat/hooks/useAdminAgent', () => ({ useAdminAgentMutation: vi.fn(), useIndicadoresAdministrativos: vi.fn() }))
vi.mock('@/shared/store/authStore', () => ({ useAuthStore: () => ({ role: 'admin' }) }))
afterEach(() => { cleanup(); vi.clearAllMocks() })

function preparar() {
  vi.mocked(useIndicadoresAdministrativos).mockReturnValue({
    refetch: vi.fn(), isPending: false, isFetching: false, isError: false,
    data: { generado_en: '2026-11-23T15:00:00Z', indicadores: [{
      id: 'sin_plan', titulo: 'Sin rutina activa', valor: 1, criterio: 'Abre la prescripción.', casos: [
        { cliente_id: 7, nombre: 'Cliente de prueba', detalle: 'Sin plan activo asignado', url: '/routines/assign?member=7' },
        { cliente_id: 8, nombre: 'Destino no permitido', detalle: 'No mostrar', url: '//example.com' },
      ],
    }] },
  } as unknown as ReturnType<typeof useIndicadoresAdministrativos>)
  vi.mocked(useAdminAgentMutation).mockReturnValue({
    mutate: vi.fn(), isPending: false,
    data: {
      respuesta: '### Atención hoy\n1. **Retención:** revisar asistencia.\n2. [Enlace inventado](https://example.com)\n\n![imagen](https://example.com/a.png)<script>alert(1)</script>',
      fuente: 'rules', respaldo_activo: true, codigo_proveedor: null, agentes_consultados: [],
      agentes: [{ id: 'retencion', nombre: 'Retención', prioridad: 'alta', hallazgo: '4 sin asistencia.', siguiente_paso: 'Revisar fichas.', acciones: [
        { etiqueta: 'Revisar cliente #7', url: '/members/7', criterio: 'Comprueba la última entrada.' },
        { etiqueta: 'Destino no permitido', url: '//example.com', criterio: 'No mostrar' },
      ] }],
    },
  } as unknown as ReturnType<typeof useAdminAgentMutation>)
}

describe('Salida del agente administrativo', () => {
  it('presenta títulos, listas y énfasis sin ejecutar HTML ni enlaces del modelo', () => {
    preparar()
    const vista = renderWithProviders(<AdminAgentsPanel />)
    const respuesta = within(vista.getByTestId('respuesta-administracion'))
    expect(respuesta.getByRole('heading', { name: 'Atención hoy' })).toBeInTheDocument()
    expect(respuesta.getByText('Retención:').tagName).toBe('STRONG')
    expect(respuesta.getAllByRole('listitem')).toHaveLength(2)
    expect(respuesta.queryByRole('link')).not.toBeInTheDocument()
    expect(respuesta.queryByRole('img')).not.toBeInTheDocument()
    expect(vista.container.querySelector('script')).toBeNull()
    expect(vista.queryByText('Destino no permitido')).not.toBeInTheDocument()
    fireEvent.click(vista.getByRole('button', { name: /Revisar 1 cliente: Sin rutina activa/ }))
    expect(vista.getByRole('link', { name: /Asignar rutina de Cliente de prueba/ })).toHaveAttribute('href', '/routines/assign?member=7')
    expect(vista.getByText('Sin plan activo asignado')).toBeInTheDocument()
  })

  it('conserva pregunta, respuesta y lista al abrir una acción y volver', () => {
    preparar()
    const vista = renderWithProviders(<AdminAgentLauncher />)
    fireEvent.click(vista.getByRole('button', { name: 'Abrir agente IA de administración' }))
    expect(vista.getByRole('dialog')).toBeInTheDocument()
    fireEvent.change(vista.getByRole('textbox', { name: '¿Qué necesitas revisar?' }), { target: { value: 'Revisa mis rutinas' } })
    fireEvent.click(vista.getByRole('button', { name: /Revisar 1 cliente: Sin rutina activa/ }))
    fireEvent.change(vista.getByRole('textbox', { name: 'Buscar cliente en Sin rutina activa' }), { target: { value: 'Cliente de prueba' } })
    fireEvent.click(vista.getByRole('link', { name: /Asignar rutina de Cliente de prueba/ }))
    expect(vista.queryByRole('dialog')).not.toBeInTheDocument()
    fireEvent.click(vista.getByRole('button', { name: 'Abrir agente IA de administración' }))
    expect(vista.getByRole('textbox', { name: '¿Qué necesitas revisar?' })).toHaveValue('Revisa mis rutinas')
    expect(vista.getByRole('textbox', { name: 'Buscar cliente en Sin rutina activa' })).toHaveValue('Cliente de prueba')
    expect(vista.getByTestId('respuesta-administracion')).toHaveTextContent('Atención hoy')
    expect(vista.getByRole('link', { name: /Asignar rutina de Cliente de prueba/ })).toHaveAttribute('href', '/routines/assign?member=7')
  })

  it('permite revisar casos mientras la IA todavía está trabajando', () => {
    preparar()
    const actual = vi.mocked(useAdminAgentMutation).getMockImplementation()!()
    vi.mocked(useAdminAgentMutation).mockReturnValue({ ...actual, isPending: true, data: undefined } as unknown as ReturnType<typeof useAdminAgentMutation>)
    const vista = renderWithProviders(<AdminAgentsPanel />)
    fireEvent.click(vista.getByRole('button', { name: /Revisar 1 cliente: Sin rutina activa/ }))
    expect(vista.getByRole('link', { name: /Asignar rutina de Cliente de prueba/ })).toBeInTheDocument()
    expect(vista.getByRole('button', { name: 'Consultar' })).toBeDisabled()
    expect(vista.getByRole('status')).toHaveTextContent('Puedes revisar los clientes mientras responde')
    fireEvent.click(vista.getByRole('button', { name: 'Actualizar' }))
    expect(vi.mocked(useIndicadoresAdministrativos).mock.results[0].value.refetch).toHaveBeenCalled()
  })

  it('muestra tres prioridades y permite revisar los demás indicadores', () => {
    preparar()
    const actual = vi.mocked(useIndicadoresAdministrativos).getMockImplementation()!()
    vi.mocked(useIndicadoresAdministrativos).mockReturnValue({ ...actual, data: {
      generado_en: '2026-11-23T15:00:00Z',
      indicadores: [
        { id: 'sin_progreso', titulo: 'Mediciones pendientes', valor: 5, criterio: '', casos: [] },
        { id: 'vencen_pronto', titulo: 'Cobro próximo', valor: 0, criterio: '', casos: [] },
        { id: 'sin_plan', titulo: 'Sin rutina activa', valor: 3, criterio: '', casos: [] },
        { id: 'cobros_vencidos', titulo: 'Cobros vencidos', valor: 9, criterio: '', casos: [] },
        { id: 'sin_asistencia', titulo: 'Sin asistencia', valor: 3, criterio: '', casos: [] },
      ],
    } } as unknown as ReturnType<typeof useIndicadoresAdministrativos>)
    const vista = renderWithProviders(<AdminAgentsPanel />)
    expect(vista.getAllByRole('article')).toHaveLength(3)
    expect(vista.queryByRole('heading', { name: 'Mediciones pendientes' })).not.toBeInTheDocument()
    expect(vista.queryByRole('heading', { name: 'Cobro próximo' })).not.toBeInTheDocument()
    fireEvent.click(vista.getByRole('button', { name: 'Ver otros indicadores (2)' }))
    expect(vista.getByRole('heading', { name: 'Mediciones pendientes' })).toBeInTheDocument()
    expect(vista.getByRole('heading', { name: 'Cobro próximo' })).toBeInTheDocument()
  })

  it('permite recorrer todos los clientes y buscar sin perder casos entre páginas', () => {
    preparar()
    const actual = vi.mocked(useIndicadoresAdministrativos).getMockImplementation()!()
    const casos = Array.from({ length: 12 }, (_, indice) => ({
      cliente_id: indice + 1, nombre: `Cliente ${indice + 1}`, detalle: 'Sin plan', url: `/routines/assign?member=${indice + 1}`,
    }))
    vi.mocked(useIndicadoresAdministrativos).mockReturnValue({ ...actual, data: {
      generado_en: '2026-11-23T15:00:00Z', indicadores: [{ id: 'sin_plan', titulo: 'Sin rutina activa', valor: 12, criterio: 'Sin plan', casos }],
    } } as unknown as ReturnType<typeof useIndicadoresAdministrativos>)
    const vista = renderWithProviders(<AdminAgentsPanel />)
    fireEvent.click(vista.getByRole('button', { name: 'Revisar 12 clientes: Sin rutina activa' }))
    expect(vista.getAllByRole('link')).toHaveLength(10)
    expect(vista.queryByRole('link', { name: 'Asignar rutina de Cliente 12' })).not.toBeInTheDocument()
    fireEvent.click(vista.getByRole('button', { name: 'Siguiente' }))
    expect(vista.getByRole('link', { name: 'Asignar rutina de Cliente 12' })).toHaveAttribute('href', '/routines/assign?member=12')
    fireEvent.change(vista.getByRole('textbox', { name: 'Buscar cliente en Sin rutina activa' }), { target: { value: 'Cliente 2' } })
    expect(vista.getAllByRole('link')).toHaveLength(1)
    expect(vista.getByRole('link', { name: 'Asignar rutina de Cliente 2' })).toHaveAttribute('href', '/routines/assign?member=2')
  })
})
