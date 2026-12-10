import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { billingApi } from '../api/billingApi'
import { QUERY_KEYS } from '@/shared/constants/queryKeys'
import { extractApiError } from '@/shared/lib/utils'

function invalidateMembershipViews(queryClient: ReturnType<typeof useQueryClient>, memberId?: number) {
  const actualizaciones = [
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBER_SUBSCRIPTIONS_ALL }),
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBER_MEMBERSHIPS_ALL }),
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.PAYMENT_SCHEDULES_ALL }),
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.PAYMENT_RECORDS_ALL }),
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBERS }),
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.ADMIN_DASHBOARD }),
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.TRAINER_OVERVIEW }),
    queryClient.invalidateQueries({ queryKey: ['entrenamiento-cliente'] }),
  ]
  if (memberId) {
    actualizaciones.push(
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBER_DETAIL(memberId) }),
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBER_DASHBOARD(memberId) }),
    )
  }
  return Promise.all(actualizaciones)
}

export function useSolicitudesAnulacion(enabled = true) {
  return useQuery({ queryKey: ['solicitudes-anulacion'], queryFn: billingApi.solicitudesAnulacion, enabled })
}

export function useResolverAnulacion() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: billingApi.resolverAnulacion,
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['solicitudes-anulacion'] }); invalidateMembershipViews(queryClient); toast.success('Solicitud resuelta') },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function useAnularCobroSinAsistencias(memberId?: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: billingApi.anularSinAsistencias,
    onSuccess: () => { invalidateMembershipViews(queryClient, memberId); toast.success('Cobro anulado tras revisión') },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function usePaymentRecordsQuery(params?: Record<string, string>, enabled = true) {
  return useQuery({
    queryKey: QUERY_KEYS.PAYMENT_RECORDS(params),
    queryFn: () => billingApi.paymentRecords(params),
    enabled,
  })
}

export function useMembershipPlansQuery(enabled = true) {
  return useQuery({
    queryKey: QUERY_KEYS.MEMBERSHIP_PLANS,
    queryFn: billingApi.membershipPlans,
    enabled,
  })
}

export function useCreateMembershipPlanMutation() {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: billingApi.createMembershipPlan, onSuccess: () => { queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBERSHIP_PLANS }); toast.success('Plan comercial creado') }, onError: (error) => toast.error(extractApiError(error)) })
}

export function useUpdateMembershipPlanMutation() {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: ({ id, payload }: { id: number; payload: Record<string, unknown> }) => billingApi.updateMembershipPlan(id, payload), onSuccess: () => { queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBERSHIP_PLANS }); toast.success('Plan comercial actualizado') }, onError: (error) => toast.error(extractApiError(error)) })
}

export function useArchiveMembershipPlanMutation() {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: billingApi.archiveMembershipPlan, onSuccess: () => { queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBERSHIP_PLANS }); toast.success('Plan comercial archivado') }, onError: (error) => toast.error(extractApiError(error)) })
}

export function usePaymentSchedulesQuery(params?: Record<string, string>) {
  return useQuery({
    queryKey: QUERY_KEYS.PAYMENT_SCHEDULES(params),
    queryFn: () => billingApi.paymentSchedules(params),
  })
}

export function useMemberSubscriptionsQuery(params?: Record<string, string>, enabled = true) {
  return useQuery({
    queryKey: QUERY_KEYS.MEMBER_SUBSCRIPTIONS(params),
    queryFn: () => billingApi.memberSubscriptions(params),
    enabled,
  })
}

export function useMemberMembershipsQuery(params?: Record<string, string>, enabled = true) {
  return useQuery({
    queryKey: QUERY_KEYS.MEMBER_MEMBERSHIPS(params),
    queryFn: () => billingApi.memberMemberships(params),
    enabled,
  })
}

export function useCreateMemberSubscriptionMutation(memberId?: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: billingApi.createMemberSubscription,
    onSuccess: () => {
      invalidateMembershipViews(queryClient, memberId)
      toast.success('Suscripción y primer cobro creados')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function useCreateMemberMembershipMutation(memberId?: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: billingApi.createMemberMembership,
    onSuccess: () => {
      invalidateMembershipViews(queryClient, memberId)
      toast.success('Membresía asignada')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function useRenewMemberMembershipMutation(memberId?: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: billingApi.renewMemberMembership,
    onSuccess: () => {
      invalidateMembershipViews(queryClient, memberId)
      toast.success('Membresía renovada')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function useSuspendMemberMembershipMutation(memberId?: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, reason }: { id: number; reason?: string }) => billingApi.suspendMemberMembership(id, reason),
    onSuccess: () => {
      invalidateMembershipViews(queryClient, memberId)
      toast.success('Membresía suspendida')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function useCancelMemberMembershipMutation(memberId?: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, reason }: { id: number; reason?: string }) => billingApi.cancelMemberMembership(id, reason),
    onSuccess: () => {
      invalidateMembershipViews(queryClient, memberId)
      toast.success('Membresía cancelada')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function useResumeMemberMembershipMutation(memberId?: number) {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: billingApi.resumeMemberMembership, onSuccess: () => { invalidateMembershipViews(queryClient, memberId); toast.success('Membresía reanudada') }, onError: (error) => toast.error(extractApiError(error)) })
}

export function useUpdateMemberSubscriptionMutation(memberId?: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Record<string, unknown> }) => billingApi.updateMemberSubscription(id, payload),
    onSuccess: () => {
      invalidateMembershipViews(queryClient, memberId)
      toast.success('Suscripción actualizada')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}

export function useMarkPaymentAsPaidMutation(memberId?: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: { payment_reference: string; notes: string; method?: 'cash' | 'sinpe' | 'transfer' | 'other'; aplicacion?: 'activar' | 'deuda' } }) =>
      billingApi.markPaymentAsPaid(id, { ...payload, method: payload.method ?? 'cash' }),
    onSuccess: async (pago, variables) => {
      const actualizacion = invalidateMembershipViews(queryClient, memberId)
      toast.success(variables.payload.aplicacion === 'deuda' ? 'Deuda pagada y recibo emitido' : pago.membresia_confirmada?.can_check_in
        ? 'Pago registrado · membresía activa'
        : 'Pago registrado y recibo emitido')
      if (pago.comprobante_correo) {
        const correo = pago.comprobante_correo
        if (correo.estado === 'aceptado') toast.info(`Comprobante enviado a ${correo.destinatario}`, { duration: 12000 })
        else if (['pendiente', 'fallido'].includes(correo.estado)) toast.info(`Comprobante en cola para ${correo.destinatario}`, { duration: 12000 })
        else toast.warning(`Pago confirmado. El correo del comprobante requiere revisión para ${correo.destinatario}`, { duration: 12000 })
      }
      await actualizacion
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}
