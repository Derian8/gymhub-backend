import { useMemberDashboardQuery } from '@/modules/members/hooks/useMembers'
import { getResolvedContext, useAuthStore } from '@/shared/store/authStore'

export function useAccesoEntrenamiento() {
  const { user, activeContext } = useAuthStore()
  const esCliente = getResolvedContext(user, activeContext) === 'cliente'
  const consulta = useMemberDashboardQuery(esCliente ? user?.memberprofile_id ?? 0 : 0)
  return {
    habilitado: consulta.data?.entrenamiento_habilitado === true && !consulta.isError,
    mensaje: consulta.data?.mensaje_acceso_entrenamiento || 'Verificá tu acceso en Inicio.',
  }
}
