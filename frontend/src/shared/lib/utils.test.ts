import { describe, expect, it } from 'vitest'
import { extractApiError, formatPesoSugerido, pesoSugeridoEnKg, pesoSugeridoParaMostrar } from './utils'

describe('mensajes de error', () => {
  it('prioriza el mensaje de pago sobre el booleano de bloqueo', () => {
    expect(extractApiError({ response: { data: {
      blocked: true, message: 'Ignacio Masis tiene un pago pendiente.', reason: 'payment_overdue',
    } } })).toBe('Ignacio Masis tiene un pago pendiente.')
  })
  it('no muestra booleanos, identificadores ni códigos técnicos como mensaje', () => {
    expect(extractApiError({ response: { data: {
      blocked: true, reason: 'payment_overdue', days_overdue: 7, member_id: 65,
    } } })).toBe('Ocurrió un error inesperado')
  })
  it('conserva los errores de validación por campo', () => {
    expect(extractApiError({ response: { data: { photo: ['Formato no válido.'] } } })).toBe('Formato no válido.')
  })
})

describe('peso sugerido', () => {
  it('convierte libras a kg y las vuelve a mostrar en libras', () => {
    const pesoKg = pesoSugeridoEnKg(100, 'lb')

    expect(pesoKg).toBeCloseTo(45.359237)
    expect(pesoSugeridoParaMostrar(pesoKg, 'lb')).toBe(100)
    expect(formatPesoSugerido(pesoKg, 'lb')).toBe('100 lb')
  })
})
