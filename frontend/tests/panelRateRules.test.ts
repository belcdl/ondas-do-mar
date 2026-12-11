import { mockNuxtImport, mountSuspended } from '@nuxt/test-utils/runtime'
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import PriceCalendar from '../components/PriceCalendar.vue'

const { mockApi, mockToastAdd } = vi.hoisted(() => ({
  mockApi: vi.fn(),
  mockToastAdd: vi.fn(),
}))

mockNuxtImport('useApi', () => () => mockApi)
mockNuxtImport('useToast', () => () => ({
  add: mockToastAdd,
  toasts: { value: [] },
  update: vi.fn(),
  remove: vi.fn(),
  clear: vi.fn(),
}))

const RULE = {
  id: 'rr-1',
  apartment_id: 'apt-1',
  start_date: '2026-08-01',
  end_date: '2026-08-31',
  price_per_night: '120.00',
  min_stay: 2,
}

async function mountCalendar(rules = [RULE]) {
  mockApi.mockResolvedValueOnce(rules) // GET rate-rules
  mockApi.mockResolvedValueOnce([]) // GET blocked-dates
  mockApi.mockResolvedValueOnce([]) // GET bookings
  const component = await mountSuspended(PriceCalendar, { props: { apartmentId: 'apt-1' } })
  await flushPromises()
  return component
}

describe('PriceCalendar component', () => {
  beforeEach(() => {
    mockApi.mockReset()
    mockToastAdd.mockReset()
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 6, 20, 12, 0, 0)) // 2026-07-20
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('loads rates, blocked dates and bookings of the apartment', async () => {
    await mountCalendar()

    expect(mockApi).toHaveBeenCalledWith('/apartments/apt-1/rate-rules')
    expect(mockApi).toHaveBeenCalledWith('/apartments/apt-1/blocked-dates')
    expect(mockApi).toHaveBeenCalledWith('/bookings', { query: { apartment_id: 'apt-1' } })
  })

  it('first tap selects one night, second tap stretches it into a period, past days are ignored', async () => {
    const component = await mountCalendar()

    component.setupState.onDayClick('2026-07-01') // past
    expect(component.setupState.range.value).toBeNull()

    component.setupState.onDayClick('2026-08-10')
    expect(component.setupState.range.value).toEqual({ start: '2026-08-10', end: '2026-08-10' })
    expect(component.setupState.picking.value).toBe(true)
    // Starting a selection on a priced night pre-fills the editor with its terms.
    expect(component.setupState.price.value).toBe(120)
    expect(component.setupState.minStay.value).toBe(2)

    component.setupState.onDayClick('2026-08-05') // earlier day: still a valid, ordered range
    expect(component.setupState.range.value).toEqual({ start: '2026-08-05', end: '2026-08-10' })
    expect(component.setupState.picking.value).toBe(false)
  })

  it('saves the price for the selected nights and redraws from the response', async () => {
    const component = await mountCalendar([])
    const saved = { ...RULE, start_date: '2026-08-10', end_date: '2026-08-12', price_per_night: '150.00' }
    mockApi.mockResolvedValueOnce([saved]) // PUT .../rate-rules/range

    component.setupState.onDayClick('2026-08-10')
    component.setupState.onDayClick('2026-08-12')
    component.setupState.price.value = 150
    component.setupState.minStay.value = 1
    await component.setupState.applyPrice()

    expect(mockApi).toHaveBeenLastCalledWith('/apartments/apt-1/rate-rules/range', {
      method: 'PUT',
      body: { start_date: '2026-08-10', end_date: '2026-08-12', price_per_night: 150, min_stay: 1 },
    })
    expect(component.setupState.rules.value).toEqual([saved])
    expect(component.setupState.range.value).toBeNull()
    expect(mockToastAdd).toHaveBeenCalledWith(expect.objectContaining({ color: 'success' }))
  })

  it('shows the backend message when removing a price is refused', async () => {
    const component = await mountCalendar()
    mockApi.mockRejectedValueOnce({ data: { detail: 'Cannot remove prices from booked nights' } })

    component.setupState.onDayClick('2026-08-10')
    await component.setupState.clearPrice()

    expect(mockToastAdd).toHaveBeenCalledWith(
      expect.objectContaining({ color: 'error', description: 'Cannot remove prices from booked nights' }),
    )
  })
})
