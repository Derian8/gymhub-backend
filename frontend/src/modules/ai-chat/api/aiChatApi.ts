import apiClient from '@/shared/api/client'
import type {
  AIChatContext,
  AIChatMessage,
  AIChatRequest,
  AIChatResponse,
  AIChatSendMessageRequest,
  AIChatSendMessageResponse,
  AgenteAdministracionRequest,
  AgenteAdministracionResponse,
  IndicadoresAdministrativos,
} from '@/shared/types'

export const aiChatApi = {
  adminIndicators: async (): Promise<IndicadoresAdministrativos> => {
    const { data } = await apiClient.get('/api/ai-chat/agente-administracion/', { timeout: 20000 })
    return data
  },
  send: async (payload: AIChatRequest): Promise<AIChatResponse> => {
    const { data } = await apiClient.post('/api/ai-chat/', payload, { timeout: 110000 })
    return data
  },

  history: async (memberId?: number): Promise<AIChatMessage[]> => {
    const { data } = await apiClient.get('/api/ai-chat/history/', {
      params: memberId ? { member_id: memberId } : undefined,
    })
    return data
  },

  context: async (memberId?: number): Promise<AIChatContext> => {
    const { data } = await apiClient.get('/api/ai-chat/context/', {
      params: memberId ? { member_id: memberId } : undefined,
    })
    return data
  },

  sendTrainerMessage: async (payload: AIChatSendMessageRequest): Promise<AIChatSendMessageResponse> => {
    const { data } = await apiClient.post('/api/ai-chat/send-message/', payload)
    return data
  },

  adminAgent: async (payload: AgenteAdministracionRequest): Promise<AgenteAdministracionResponse> => {
    const { data } = await apiClient.post('/api/ai-chat/agente-administracion/', payload, { timeout: 35000 })
    return data
  },
}
