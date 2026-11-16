import { mockNuxtImport, mountSuspended } from '@nuxt/test-utils/runtime'
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import BookingCalendar from '../components/BookingCalendar.vue'

const { mockApi } = vi.hoisted(() => ({
  mockApi: vi.fn(),
}))

mockNuxtImport('useApi', () => () => mockApi)

// 2026-08-10..12 free and priced, the 13th taken, the 14th free again.
const DAYS = [
  { date: '2026-08-10', price: '100.00', available: true },
  { date: '2026-08-11', price: '100.00', available: true },
  { date: '2026-08-12', price: '100.00', available: true },
  { date: '2026-08-13', price: '100.00', available: false },
  { date: '2026-08-14', price: '100.00', available: true },
]

async function mountCalendar() {
  mockApi.mockResolvedValueOnce(DAYS)
  const component = await mountSuspended(BookingCalendar, { props: { apartmentId: 'apt-1' } })
  await flushPromises() // the prices load in onMounted
  return component
}

describe('BookingCalendar component', () => {
  beforeEach(() => {
    mockApi.mockReset()
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 7, 1, 12, 0, 0)) // 2026-08-01
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('first click picks the arrival day, second click the departure day', async () => {
    const component = await mountCalendar()

    component.setupState.onDayClick({ id: '2026-08-10' })
    expect(component.setupState.checkIn.value).toBe('2026-08-10')
    expect(component.setupState.checkOut.value).toBe('')

    component.setupState.onDayClick({ id: '2026-08-12' })
    expect(component.setupState.checkOut.value).toBe('2026-08-12')
    expect(component.emitted('complete')).toHaveLength(1)
  })

  it('lets the departure day be one that is already taken (checkout day, not a night)', async () => {
    const component = await mountCalendar()

    component.setupState.onDayClick({ id: '2026-08-12' })
    component.setupState.onDayClick({ id: '2026-08-13' })

    expect(component.setupState.checkOut.value).toBe('2026-08-13')
  })

  it('does not allow a stay that spans a taken night; restarts from the clicked day instead', async () => {
    const component = await mountCalendar()

    component.setupState.onDayClick({ id: '2026-08-12' })
    component.setupState.onDayClick({ id: '2026-08-14' }) // 12 -> 14 crosses the taken 13th

    expect(component.setupState.checkOut.value).toBe('')
    expect(component.setupState.checkIn.value).toBe('2026-08-14')
  })

  it('ignores days that cannot be booked at all', async () => {
    const component = await mountCalendar()

    component.setupState.onDayClick({ id: '2026-08-13' }) // taken
    component.setupState.onDayClick({ id: '2026-07-20' }) // in the past
    component.setupState.onDayClick({ id: '2026-08-20' }) // no rate rule / not returned

    expect(component.setupState.checkIn.value).toBe('')
  })
})
