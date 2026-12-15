import { fireEvent } from '@testing-library/react'
import { useLocation } from 'react-router-dom'
import { renderWithProviders } from '@/test/utils'
import { BillingPage } from './BillingPage'

const createSubscriptionMock = vi.fn()
const updateSubscriptionMock = vi.fn()
const createMembershipMock = vi.fn()
const renewMembershipMock = vi.fn()
const suspendMembershipMock = vi.fn()
const cancelMembershipMock = vi.fn()
const markPaymentAsPaidMock = vi.fn()
const anularCobroMock = vi.fn()
const resolverAnulacionMock = vi.fn()
let solicitudesMock: Array<Record<string, unknown>> = []
let revisarCobro = false
let subscriptionsMock: Array<Record<string, unknown>> = []
let membershipsMock: Array<Record<string, unknown>> = []
let membersMock: Array<Record<string, unknown>> = []
let membersQueryParams: Array<Record<string, unknown> | undefined> = []
let tieneCobroPendiente = false
let pagoConfirmado: Record<string, unknown> | undefined

function RutaActual() {
  const ubicacion = useLocation()
  return <output aria-label="Ruta actual">{ubicacion.pathname}{ubicacion.search} {ubicacion.state?.mensaje}</output>
}

vi.mock('../hooks/useBilling', () => ({
  usePaymentRecordsQuery: (params?: Record<string, string>) => ({
    data: {
      results: params?.outstanding && !tieneCobroPendiente ? [] : [
        { id: 1, schedule: 1, due_date: '2026-03-05', amount: '50.00', paid_at: '2026-03-05T12:00:00Z', status: 'paid', method_used: 1, payment_reference: 'TRX-001', receipt_issued_at: '2026-03-05T12:01:00Z', receipt_number: 'REC-20260305-1', notes: '', days_overdue: 0, plan_name: 'Premium' },
        { id: 2, schedule: 2, due_date: '2026-03-10', amount: '60.00', paid_at: null, status: 'pending', method_used: null, payment_reference: '', receipt_issued_at: null, receipt_number: null, notes: 'Pendiente', days_overdue: 0, plan_name: 'Premium' },
        { id: 3, schedule: 3, due_date: '2026-03-01', paid_at: null, amount: '70.00', status: 'late', method_used: null, payment_reference: '', receipt_issued_at: null, receipt_number: null, notes: '', days_overdue: 5, plan_name: 'Premium' },
      ].filter((pago) => !params?.outstanding || pago.status !== 'paid').map((pago) => ({ ...pago, revision_sin_asistencias: revisarCobro, vigencia_pago: { inicio: '2026-11-19', fin: '2026-12-18', reinicia: true } })),
    },
    isLoading: false,
  }),
  usePaymentSchedulesQuery: () => ({
    data: { results: [] },
    isLoading: false,
  }),
  useMemberSubscriptionsQuery: () => ({
    data: { results: subscriptionsMock },
    isLoading: false,
  }),
  useMemberMembershipsQuery: () => ({
    data: { results: membershipsMock },
    isLoading: false,
  }),
  useMembershipPlansQuery: () => ({
    data: {
      results: [
        {
          id: 8,
          trainer: 3,
          name: 'Premium',
          description: 'Plan premium',
          price: '79000.00',
          recurrence_type: 'biweekly',
          grace_period_days: 2,
          features: '',
          is_active: true,
        },
      ],
    },
    isLoading: false,
  }),
  useCreateMemberSubscriptionMutation: () => ({ mutate: createSubscriptionMock, isPending: false }),
  useUpdateMemberSubscriptionMutation: () => ({ mutate: updateSubscriptionMock, isPending: false }),
  useCreateMemberMembershipMutation: () => ({ mutate: createMembershipMock, isPending: false }),
  useRenewMemberMembershipMutation: () => ({ mutate: renewMembershipMock, isPending: false }),
  useSuspendMemberMembershipMutation: () => ({ mutate: suspendMembershipMock, isPending: false }),
  useCancelMemberMembershipMutation: () => ({ mutate: cancelMembershipMock, isPending: false }),
  useResumeMemberMembershipMutation: () => ({ mutate: vi.fn(), isPending: false }),
  useCreateMembershipPlanMutation: () => ({ mutate: vi.fn(), isPending: false }),
  useArchiveMembershipPlanMutation: () => ({ mutate: vi.fn(), isPending: false }),
  useUpdateMembershipPlanMutation: () => ({ mutate: vi.fn(), isPending: false }),
  useMarkPaymentAsPaidMutation: () => ({ mutate: markPaymentAsPaidMock, isPending: false, data: pagoConfirmado }),
  useAnularCobroSinAsistencias: () => ({ mutate: anularCobroMock, isPending: false }),
  useSolicitudesAnulacion: () => ({ data: { results: solicitudesMock }, isError: false }),
  useResolverAnulacion: () => ({ mutate: resolverAnulacionMock, isPending: false }),
}))

vi.mock('@/modules/members/hooks/useMembers', () => ({
  useMembersQuery: (params?: Record<string, unknown>) => {
    membersQueryParams.push(params)
    return {
    data: {
      count: membersMock.length,
      next: null,
      previous: null,
      results: membersMock,
    },
    isLoading: false,
  }},
}))

describe('BillingPage', () => {
  beforeEach(() => {
    createSubscriptionMock.mockReset()
    updateSubscriptionMock.mockReset()
    createMembershipMock.mockReset()
    renewMembershipMock.mockReset()
    suspendMembershipMock.mockReset()
    cancelMembershipMock.mockReset()
    markPaymentAsPaidMock.mockReset()
    anularCobroMock.mockReset()
    resolverAnulacionMock.mockReset()
    solicitudesMock = []
    revisarCobro = false
    tieneCobroPendiente = false
    pagoConfirmado = undefined
    subscriptionsMock = []
    membershipsMock = []
    membersQueryParams = []
    membersMock = [
      {
        id: 15,
        user: null,
        email: 'maria@test.com',
        full_name: 'Maria Perez',
        estado_cliente: 'membresia_activa',
        membership_plan: 8,
        phone: '8888-9999',
        birth_date: null,
        emergency_contact: '',
        join_date: '2026-03-01',
        is_active: true,
        photo: null,
        membresia_actual: {
          subscription_id: 55,
          plan_id: 8,
          plan_name: 'Premium',
          agreed_price: '79000.00',
          recurrence_type: 'biweekly',
          status: 'active',
          is_active: true,
          start_date: '2026-03-01',
          next_billing_date: '2026-03-15',
          renewal_date: '2026-03-14',
          current_period_start: '2026-03-01',
          current_period_end: '2026-03-14',
          grace_period_days: 2,
          payment_status: 'paid',
          days_until_due: 4,
          days_overdue: null,
          access_allowed: true,
          access_reason: null,
        },
      },
      {
        id: 16,
        user: null,
        email: 'plan-sin-cobro@test.com',
        full_name: 'Cliente Plan Sin Cobro',
        membership_plan: 8,
        membership_plan_nombre: 'Premium',
        phone: '8888-0000',
        birth_date: null,
        emergency_contact: '',
        join_date: '2026-03-02',
        is_active: true,
        photo: null,
        membresia_actual: null,
      },
    ]
  })

  it('renders billing summary, payment rows and membership portfolio without plan catalog', () => {
    const { getAllByText, getByTestId, getByText, queryByText } = renderWithProviders(<BillingPage />)

    expect(getByTestId('billing-page')).toBeInTheDocument()
    expect(getByText('Cobros vencidos')).toBeInTheDocument()
    expect(getByText('Próximos 7 días')).toBeInTheDocument()
    fireEvent.click(getByText('Historial'))
    expect(getByTestId('payment-row-1')).toBeInTheDocument()
    expect(getByTestId('payment-row-2')).toBeInTheDocument()
    expect(getByTestId('payment-row-3')).toBeInTheDocument()
    expect(getAllByText(/Premium/).length).toBeGreaterThan(0)
    expect(queryByText('Planes de membresía configurables')).not.toBeInTheDocument()
    fireEvent.click(getByText('Cartera'))
    expect(getByTestId('membership-portfolio')).toHaveTextContent('Cartera de clientes')
    expect(getByTestId('membership-portfolio')).toHaveTextContent('Clientes y cobros')
    expect(getByTestId('billing-member-search')).toBeInTheDocument()
    expect(getByTestId('membership-portfolio')).toHaveTextContent('2 en página')
    expect(getByTestId('portfolio-member-15')).toHaveTextContent('Maria Perez')
    expect(getByTestId('portfolio-member-15')).toHaveTextContent('₡79 000')
    expect(getByTestId('portfolio-member-15')).toHaveTextContent('Activa')
    expect(getByTestId('portfolio-member-16')).toHaveTextContent('Cliente Plan Sin Cobro')
    expect(getByTestId('portfolio-member-16')).toHaveTextContent('Sin membresía')
  })

  it('filters billing membership portfolio by search and unpaid status', () => {
    const { getByTestId } = renderWithProviders(<BillingPage />)

    fireEvent.change(getByTestId('billing-member-search'), { target: { value: 'Derian' } })
    expect(membersQueryParams.at(-1)).toEqual(expect.objectContaining({
      ordering: 'cobro',
      search: 'Derian',
      estado_cliente: undefined,
    }))

    fireEvent.change(getByTestId('billing-payment-filter'), { target: { value: 'membresia_inactiva' } })
    expect(membersQueryParams.at(-1)).toEqual(expect.objectContaining({
      ordering: 'cobro',
      search: 'Derian',
      estado_cliente: 'membresia_inactiva',
    }))

    fireEvent.change(getByTestId('billing-payment-filter'), { target: { value: 'cliente_inactivo' } })
    expect(membersQueryParams.at(-1)).toEqual(expect.objectContaining({
      ordering: 'cobro',
      search: 'Derian',
      estado_cliente: 'cliente_inactivo',
    }))
  })

  it('shows an empty state when billing portfolio filters have no matches', () => {
    membersMock = []
    const { getByTestId, getByText } = renderWithProviders(<BillingPage />)

    fireEvent.change(getByTestId('billing-payment-filter'), { target: { value: 'membresia_inactiva' } })

    expect(getByText('Sin resultados')).toBeInTheDocument()
  })

  it('shows member-specific header when member filter is present', () => {
    const { getByTestId, getByText, queryByText } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })

    expect(getByText('Pagos de cliente')).toBeInTheDocument()
    expect(getByText('Confirma la entrada del pago y consulta su membresía.')).toBeInTheDocument()
    expect(getByText('Membresía y vigencia')).toBeInTheDocument()
    expect(queryByText(/Plan asignado:/)).not.toBeInTheDocument()
    expect(getByTestId('membership-mode-catalog')).toHaveTextContent('Membresía del catálogo')
    expect(getByTestId('membership-mode-custom')).toHaveTextContent('Membresía personalizada')
    expect(getByTestId('membership-plan-select')).toHaveValue('8')
  })

  it('assigns a member membership from an existing plan', () => {
    const { getAllByRole, getAllByTestId } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })

    fireEvent.change(getAllByTestId('membership-plan-select')[0], { target: { value: '8' } })
    fireEvent.click(getAllByRole('button', { name: 'Asignar membresía y crear primer cobro' })[0])

    expect(createMembershipMock).toHaveBeenCalledWith(
      expect.objectContaining({
        member: 15,
        membership_plan: 8,
      }),
    )
  })

  it('creates a custom commercial membership without a training plan', () => {
    const { getByRole, getByTestId } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })

    fireEvent.click(getByTestId('membership-mode-custom'))
    fireEvent.change(getByTestId('custom-membership-name'), { target: { value: 'Convenio corporativo' } })
    fireEvent.change(getByTestId('custom-membership-price'), { target: { value: '25000' } })
    fireEvent.click(getByRole('button', { name: 'Asignar membresía y crear primer cobro' }))

    expect(createMembershipMock).toHaveBeenCalledWith(expect.objectContaining({
      member: 15,
      membership_plan: null,
      membership_name: 'Convenio corporativo',
      description: 'Membresía comercial personalizada.',
      agreed_price: '25000',
      recurrence_type: 'monthly',
      notes: '',
    }))
  })

  it('requires day 10 for a fixed monthly membership', () => {
    const { getByRole, getByTestId, getByLabelText } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })
    fireEvent.click(getByTestId('membership-mode-custom'))
    fireEvent.change(getByTestId('custom-membership-name'), { target: { value: 'Mensual' } })
    fireEvent.change(getByTestId('custom-membership-price'), { target: { value: '12500' } })
    fireEvent.click(getByLabelText('Vencimiento fijo el día 10 de cada mes'))
    fireEvent.change(getByLabelText('Inicio y primer cobro'), { target: { value: '2026-12-11' } })
    expect(getByRole('button', { name: 'Asignar membresía y crear primer cobro' })).toBeDisabled()
    fireEvent.change(getByLabelText('Inicio y primer cobro'), { target: { value: '2026-12-10' } })
    fireEvent.click(getByRole('button', { name: 'Asignar membresía y crear primer cobro' }))
    expect(createMembershipMock).toHaveBeenCalledWith(expect.objectContaining({
      agreed_price: '12500', cobro_mensual_dia_10: true, start_date: '2026-12-10',
    }))
  })

  it('creates a fresh membership when the member only has cancelled history', () => {
    membershipsMock = [
      {
        id: 9,
        member: 15,
        membership_plan: 8,
        plan_name: 'pérdida de peso',
        agreed_price: '12000.00',
        start_date: '2026-07-13',
        end_date: null,
        recurrence_type: 'weekly',
        grace_period_days: 7,
        auto_renew: false,
        status: 'cancelled',
        created_at: '2026-07-13T00:00:00Z',
        updated_at: '2026-07-13T00:00:00Z',
        cancelled_at: '2026-07-27',
        notes: '',
        days_remaining: null,
        can_check_in: false,
        next_payment: null,
        last_payment: null,
      },
    ]
    const { getAllByRole, getByTestId, getByText } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })

    expect(getByText('Último historial')).toBeInTheDocument()
    expect(getByTestId('membership-plan-select')).toHaveValue('8')

    fireEvent.click(getAllByRole('button', { name: 'Asignar membresía y crear primer cobro' })[0])

    expect(createMembershipMock).toHaveBeenCalledWith(expect.objectContaining({
      member: 15,
      membership_plan: 8,
    }))
    expect(updateSubscriptionMock).not.toHaveBeenCalled()
  })

  it('shows the configured plan recurrence when assigning memberships', () => {
    const { getByTestId } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })
    const planSelect = getByTestId('membership-plan-select') as HTMLSelectElement
    const labels = Array.from(planSelect.options).map((option) => option.text.replace(/\s+/g, ' '))

    expect(labels).toEqual(expect.arrayContaining(['Premium · ₡79 000 / quincena']))
  })

  it('registers a payment from the billing table', () => {
    tieneCobroPendiente = true
    const { getByTestId } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })

    fireEvent.change(getByTestId('mark-paid-2').parentElement?.querySelector('input') as HTMLInputElement, {
      target: { value: 'REF-200' },
    })
    fireEvent.change(getByTestId('mark-paid-2').parentElement?.querySelector('textarea') as HTMLTextAreaElement, {
      target: { value: 'Transferencia verificada' },
    })
    fireEvent.click(getByTestId('mark-paid-2'))

    expect(markPaymentAsPaidMock).toHaveBeenCalledWith({
      id: 2,
      payload: {
        method: 'cash',
        payment_reference: 'REF-200',
        notes: 'Transferencia verificada',
      },
    }, expect.any(Object))
  })

  it('redirige al escáner después de confirmar un pago que habilita la membresía', () => {
    tieneCobroPendiente = true
    markPaymentAsPaidMock.mockImplementation((_datos, opciones) => opciones.onSuccess({ membresia_confirmada: { can_check_in: true } }))
    const { getByTestId, getByLabelText } = renderWithProviders(<><BillingPage /><RutaActual /></>, { route: '/billing?member=15' })
    fireEvent.click(getByTestId('mark-paid-2'))
    expect(getByLabelText('Ruta actual')).toHaveTextContent('/attendance')
    expect(getByLabelText('Ruta actual')).toHaveTextContent('Escaneá el QR para registrar la asistencia')
  })

  it('confirma asistencia automática y no vuelve al escáner', () => {
    tieneCobroPendiente = true
    markPaymentAsPaidMock.mockImplementation((_datos, opciones) => opciones.onSuccess({
      membresia_confirmada: { can_check_in: true }, asistencia_automatica: { estado: 'registrada', asistencia_id: 42 },
    }))
    const { getByTestId, getByLabelText, getByText } = renderWithProviders(<><BillingPage /><RutaActual /></>, { route: '/billing?member=15' })
    fireEvent.click(getByTestId('mark-paid-2'))
    expect(getByLabelText('Ruta actual')).toHaveTextContent('/billing?member=15')
    expect(getByText('Pago confirmado. La asistencia está registrada y los ejercicios están habilitados.')).toBeInTheDocument()
  })

  it('no solicita un nuevo escaneo si ya se registró una salida', () => {
    tieneCobroPendiente = true
    markPaymentAsPaidMock.mockImplementation((_datos, opciones) => opciones.onSuccess({
      membresia_confirmada: { can_check_in: true }, asistencia_automatica: { estado: 'salida_registrada', asistencia_id: 42 },
    }))
    const { getByTestId, getByLabelText, getByText } = renderWithProviders(<><BillingPage /><RutaActual /></>, { route: '/billing?member=15' })
    fireEvent.click(getByTestId('mark-paid-2'))
    expect(getByLabelText('Ruta actual')).toHaveTextContent('/billing?member=15')
    expect(getByText(/ya registró su salida de hoy/)).toBeInTheDocument()
  })

  it('no redirige al escáner cuando solo se salda deuda anterior', () => {
    tieneCobroPendiente = true
    markPaymentAsPaidMock.mockImplementation((_datos, opciones) => opciones.onSuccess({ membresia_confirmada: { can_check_in: true } }))
    const { getByLabelText, getByRole } = renderWithProviders(<><BillingPage /><RutaActual /></>, { route: '/billing?member=15&payment=3' })
    fireEvent.change(getByLabelText('Aplicar pago'), { target: { value: 'deuda' } })
    fireEvent.click(getByRole('button', { name: 'Confirmar pago de deuda' }))
    expect(getByLabelText('Ruta actual')).toHaveTextContent('/billing?member=15')
  })

  it('permite saldar deuda sin prometer activación y envía la decisión', () => {
    tieneCobroPendiente = true
    const { getByLabelText, getByRole, getByText } = renderWithProviders(<BillingPage />, { route: '/billing?member=15&payment=3' })
    expect(getByText(/Vigencia:/)).toHaveTextContent('19/11/2026 al 18/12/2026')
    fireEvent.change(getByLabelText('Aplicar pago'), { target: { value: 'deuda' } })
    expect(getByText(/no modifica la vigencia/)).toBeInTheDocument()
    fireEvent.click(getByRole('button', { name: 'Confirmar pago de deuda' }))
    expect(markPaymentAsPaidMock).toHaveBeenCalledWith(expect.objectContaining({ id: 3, payload: expect.objectContaining({ aplicacion: 'deuda' }) }), expect.any(Object))
  })

  it('solicita motivo y confirmación para anular tras revisar', () => {
    tieneCobroPendiente = true
    revisarCobro = true
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { getByLabelText, getByRole, getByText } = renderWithProviders(<BillingPage />, { route: '/billing?member=15&payment=3' })
    expect(getByText(/sin asistencias registradas/)).toBeInTheDocument()
    const boton = getByRole('button', { name: 'Anular cobro revisado' })
    expect(boton).toBeDisabled()
    fireEvent.change(getByLabelText('Motivo de anulación'), { target: { value: 'Revisado con cliente' } })
    fireEvent.click(boton)
    expect(anularCobroMock).toHaveBeenCalledWith({ id: 3, motivo: 'Revisado con cliente' })
    confirmar.mockRestore()
  })

  it('permite al dueño resolver una solicitud con motivo', () => {
    solicitudesMock = [{ id: 7, cobro_id: 3, cliente_id: 15, cliente_nombre: 'Cliente prueba', solicitante: 'Entrenador', motivo: 'No asistió' }]
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { getByLabelText, getByRole } = renderWithProviders(<BillingPage />, { route: '/billing' })
    const boton = getByRole('button', { name: 'Aprobar anulación' })
    expect(boton).toBeDisabled()
    fireEvent.change(getByLabelText('Motivo de la decisión'), { target: { value: 'Revisado' } })
    fireEvent.click(boton)
    expect(resolverAnulacionMock).toHaveBeenCalledWith({ id: 7, decision: 'aprobar', motivo: 'Revisado' })
    confirmar.mockRestore()
  })

  it('confirma acceso y vencimiento con la respuesta del cobro', () => {
    pagoConfirmado = { member_id: 15, membresia_confirmada: { can_check_in: true, end_date: '2026-12-18' } }
    const { getByRole } = renderWithProviders(<BillingPage />, { route: '/billing?member=15' })
    expect(getByRole('status')).toHaveTextContent('Pago confirmado · Membresía activa')
    expect(getByRole('status')).toHaveTextContent('18/12/2026')
  })
})
