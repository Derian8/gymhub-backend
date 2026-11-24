import apiClient, { BASE_URL } from '@/shared/api/client'
import type { AdminDashboardOverview, AdminReportOverview, User } from '@/shared/types'

export interface ReportFilters {
  fecha_inicio: string
  fecha_fin: string
}

export const adminApi = {
  estadoDemo: async (): Promise<{ habilitado: boolean; clientes: string[]; cliente_principal?: string; escenario?: { total: number; atrasados: number; inactivos: number; al_dia: number }; correos_prueba: Array<{ correo: string; disponible: boolean }> }> => {
    const { data } = await apiClient.get('/api/admin/demo/')
    return data
  },
  reiniciarDemo: async () => {
    // Compatible con el servidor publicado que valida la confirmación anterior;
    // el usuario confirma únicamente con el botón del modal.
    const { data } = await apiClient.post('/api/admin/demo/', { confirmado: true, confirmacion: 'REINICIAR DEMO' })
    return data
  },
  enviarCorreoDemo: async (correo: string) => {
    const { data } = await apiClient.post('/api/admin/demo/correo-prueba/', { correo, confirmacion: 'ENVIAR CORREO' })
    return data
  },
  dashboard: async (): Promise<AdminDashboardOverview> => {
    const { data } = await apiClient.get('/api/admin/dashboard/')
    return data
  },
  users: async (): Promise<User[]> => {
    const { data } = await apiClient.get('/api/admin/users/')
    return data
  },
  report: async (filters: ReportFilters): Promise<AdminReportOverview> => {
    const { data } = await apiClient.get('/api/admin/reports/overview/', { params: filters })
    return data
  },
  saveCollectionFollowUp: async (payload: {
    id: number | null
    cliente: number
    estado: 'nuevo' | 'en_seguimiento' | 'resuelto' | 'baja'
    nota?: string
  }) => {
    const body = { cliente: payload.cliente, estado: payload.estado, nota: payload.nota || '' }
    const { data } = payload.id
      ? await apiClient.patch(`/api/collection-follow-ups/${payload.id}/`, body)
      : await apiClient.post('/api/collection-follow-ups/', body)
    return data
  },
  exportUrl: (filters: ReportFilters, formato: 'pdf' | 'csv', seccion?: 'pagos' | 'accesos') => {
    const params = new URLSearchParams({ ...filters, formato })
    if (seccion) params.set('seccion', seccion)
    return `${BASE_URL}/api/admin/reports/export/?${params.toString()}`
  },
}
