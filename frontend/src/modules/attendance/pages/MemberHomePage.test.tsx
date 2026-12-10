import { act, cleanup, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { membersApi } from '@/modules/members/api/membersApi'
import { MemberHomePage } from './MemberHomePage'

vi.mock('@/modules/members/api/membersApi', () => ({ membersApi: { dashboardSummary: vi.fn(), detail: vi.fn() } }))
vi.mock('@/shared/store/authStore', () => ({
  useAuthStore: (seleccionar: (estado: unknown) => unknown) => seleccionar({
    user: { id: 7, memberprofile_id: 65, first_name: 'Ignacio', last_name: 'Masis' },
  }),
}))
const asistencia = vi.hoisted(() => ({ confirmada: false, error: false }))
vi.mock('../hooks/useAttendance', () => ({
  getTodayAttendanceDate: () => '2026-11-24',
  useMemberAttendanceToday: () => ({ hasCheckedInToday: asistencia.confirmada, isError: asistencia.error }),
}))
vi.mock('../components/MemberQrCode', () => ({ MemberQrCode: () => <div>QR de asistencia</div> }))

const resumen = (habilitado: boolean) => ({
  entrenamiento_habilitado: habilitado,
  membership_access_allowed: habilitado, membership_plan_name: 'Mensual',
  today_has_workout: true, resumen_hoy: 'Empuje',
}) as Awaited<ReturnType<typeof membersApi.dashboardSummary>>

function montar() {
  const cache = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const vista = render(<QueryClientProvider client={cache}><MemoryRouter><MemberHomePage /></MemoryRouter></QueryClientProvider>)
  return { ...vista, cache }
}

beforeEach(() => {
  vi.resetAllMocks()
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' })
  asistencia.confirmada = false
  asistencia.error = false
  vi.mocked(membersApi.detail).mockResolvedValue({ full_name: 'Ignacio Masis', photo: null } as Awaited<ReturnType<typeof membersApi.detail>>)
})
afterEach(() => { cleanup(); vi.useRealTimers(); Reflect.deleteProperty(document, 'visibilityState') })

describe('Acceso desde el Inicio del cliente', () => {
  it('estar al día no habilita ejercicios antes de la asistencia', async () => {
    vi.mocked(membersApi.dashboardSummary).mockResolvedValue({ ...resumen(false), membership_access_allowed: true })
    const { cache } = montar()
    await screen.findByRole('button', { name: 'Revisar acceso' })
    expect(screen.queryByRole('link', { name: 'Ir a mis ejercicios' })).not.toBeInTheDocument()
    cache.clear()
  })
  it('muestra el botón de ejercicios con pago vigente aunque no haya QR y falle consultar asistencia', async () => {
    asistencia.error = true
    vi.mocked(membersApi.dashboardSummary).mockResolvedValue(resumen(true))
    const { cache } = montar()
    expect(await screen.findByRole('link', { name: 'Ir a mis ejercicios' })).toHaveAttribute('href', '/plans/my')
    expect(screen.queryByText(/QR.*desbloquear/)).not.toBeInTheDocument()
    cache.clear()
  })

  it('una asistencia no habilita ejercicios mientras la membresía esté bloqueada', async () => {
    asistencia.confirmada = true
    vi.mocked(membersApi.dashboardSummary).mockResolvedValue(resumen(false))
    const { cache } = montar()
    await screen.findByRole('button', { name: 'Revisar acceso' })
    expect(screen.queryByRole('link', { name: 'Ir a mis ejercicios' })).not.toBeInTheDocument()
    cache.clear()
  })

  it('no habilita ejercicios si no se pudo comprobar la membresía', async () => {
    vi.mocked(membersApi.dashboardSummary).mockRejectedValue(new Error('Sin conexión'))
    const { cache } = montar()
    await screen.findByRole('button', { name: 'Reintentar cargar membresía' })
    expect(screen.queryByRole('link', { name: 'Ir a mis ejercicios' })).not.toBeInTheDocument()
    cache.clear()
  })

  it('detecta el pago desde otro dispositivo sin escaneo y deja de consultar al habilitarse', async () => {
    vi.useFakeTimers()
    vi.mocked(membersApi.dashboardSummary).mockResolvedValueOnce(resumen(false)).mockResolvedValue(resumen(true))
    const { cache } = montar()
    await act(async () => { await vi.advanceTimersByTimeAsync(50) })
    expect(screen.queryByRole('link', { name: 'Ir a mis ejercicios' })).not.toBeInTheDocument()
    await act(async () => { await vi.advanceTimersByTimeAsync(10_000) })
    expect(screen.getByRole('link', { name: 'Ir a mis ejercicios' })).toBeInTheDocument()
    expect(membersApi.dashboardSummary).toHaveBeenCalledTimes(2)
    await act(async () => { await vi.advanceTimersByTimeAsync(30_000) })
    expect(membersApi.dashboardSummary).toHaveBeenCalledTimes(2)
    cache.clear()
  })
})
