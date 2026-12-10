import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import { attendanceApi } from '../api/attendanceApi'
import { QUERY_KEYS } from '@/shared/constants/queryKeys'
import { extractApiError } from '@/shared/lib/utils'
import { useAuthStore } from '@/shared/store/authStore'

export function useAttendanceQuery(params?: Record<string, string>) {
  return useQuery({
    queryKey: QUERY_KEYS.ATTENDANCE_LIST(params),
    queryFn: () => attendanceApi.list(params),
  })
}

export function getTodayAttendanceDate() {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Costa_Rica', year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(new Date())
}

export function useMemberAttendanceToday(enabled = true) {
  const usuarioId = useAuthStore((state) => state.user?.id)
  const [date, establecerFecha] = useState(getTodayAttendanceDate)

  useEffect(() => {
    const actualizarFecha = () => establecerFecha(getTodayAttendanceDate())
    const proximaMedianoche = Date.parse(`${date}T00:00:00-06:00`) + 86_400_000
    const temporizador = window.setTimeout(actualizarFecha, Math.max(0, proximaMedianoche - Date.now()) + 25)
    window.addEventListener('focus', actualizarFecha)
    document.addEventListener('visibilitychange', actualizarFecha)
    return () => {
      window.clearTimeout(temporizador)
      window.removeEventListener('focus', actualizarFecha)
      document.removeEventListener('visibilitychange', actualizarFecha)
    }
  }, [date])

  const consulta = useQuery({
    queryKey: [...QUERY_KEYS.ATTENDANCE, 'entrada-del-dia', usuarioId, date],
    queryFn: () => attendanceApi.list({ date }),
    enabled: enabled && Boolean(usuarioId),
    staleTime: (query) => query.state.data?.results.some((marca) => marca.attendance_date === date) ? Infinity : 15_000,
    refetchInterval: (query) => enabled && !query.state.data?.results.some((marca) => marca.attendance_date === date) ? 30_000 : false,
    refetchOnWindowFocus: (query) => !query.state.data?.results.some((marca) => marca.attendance_date === date),
  })

  return {
    ...consulta,
    hasCheckedInToday: consulta.data?.results.some((marca) => marca.attendance_date === date) ?? false,
  }
}

export function useCheckInMutation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload?: { notes?: string; member_id?: number; qr_token?: string; override_reason?: string; trainer_override?: boolean }) => attendanceApi.checkIn(payload),
    onSuccess: (entrada) => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.ATTENDANCE })
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBERS })
      queryClient.invalidateQueries({ queryKey: ['entrenamiento-cliente'] })
      toast.success(entrada.entrada_ya_registrada ? 'Entrada ya registrada hoy.' : 'Asistencia registrada. El cliente ya puede abrir su rutina de hoy.')
    },
    onError: (error) => {
      toast.error(extractApiError(error), { duration: 7000 })
    },
  })
}

export function useOpenRoutineMutation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: attendanceApi.openRoutine,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.ATTENDANCE })
      toast.success('Tu acceso a la rutina está habilitado.')
    },
  })
}

export function useCheckOutMutation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (attendanceId: number) => attendanceApi.checkOut(attendanceId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.ATTENDANCE })
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.MEMBERS })
      queryClient.invalidateQueries({ queryKey: ['entrenamiento-cliente'] })
      toast.success('Salida registrada exitosamente')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })
}
