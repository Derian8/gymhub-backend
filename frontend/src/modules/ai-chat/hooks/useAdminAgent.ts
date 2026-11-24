import { useMutation, useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'

import { aiChatApi } from '../api/aiChatApi'
import { extractApiError } from '@/shared/lib/utils'
import type { AgenteAdministracionRequest } from '@/shared/types'
import { useAuthStore } from '@/shared/store/authStore'

export function useIndicadoresAdministrativos() {
  const usuario = useAuthStore((state) => state.user)
  return useQuery({
    queryKey: ['indicadores-administrativos', usuario?.id],
    queryFn: aiChatApi.adminIndicators,
    staleTime: 15000,
    retry: 1,
    refetchOnWindowFocus: false,
  })
}

export function useAdminAgentMutation() {
  return useMutation({
    mutationFn: (payload: AgenteAdministracionRequest) => aiChatApi.adminAgent(payload),
    onError: (error) => toast.error(extractApiError(error)),
  })
}
