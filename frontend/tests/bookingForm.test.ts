import { mockNuxtImport, mountSuspended } from '@nuxt/test-utils/runtime'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import BookingPage from '../pages/apartamentos/[id]/reservar.vue'

const { mockApi, mockToastAdd, mockNavigateTo } = vi.hoisted(() => ({
  mockApi: vi.fn(),
  mockToastAdd: vi.fn(),
  mockNavigateTo: vi.fn(),
}))

// Same mocking boundary as panelCalendar.test.ts/publicApartment.test.ts:
// useApi/useRoute/useToast are mocked, everything else runs for real.
// navigateTo is mocked too — the page uses it (not a bare <a> or
// window.location) specifically so the redirect to Stripe is testable here.
mockNuxtImport('useApi', () => () => mockApi)
mockNuxtImport('useRoute', () => () => ({ params: { id: 'apt-1' } }))
mockNuxtImport('useToast', () => () => ({
  add: mockToastAdd,
  toasts: { value: [] },
  update: vi.fn(),
  remove: vi.fn(),
  clear: vi.fn(),
}))
mockNuxtImport('navigateTo', () => mockNavigateTo)

const PUBLIC_APARTMENT = {
  id: 'apt-1',
  name: 'Casa Azul',
  city: 'Porto',
  country: 'Portugal',
  max_guests: 4,
  photos: [],
}

const AVAILABILITY_RESULT = {
  apartment_id: 'apt-1',
  nights: 3,
  currency: 'EUR',
  price_total: '300.00',
}

// Answers by URL, not by call order: the page and its calendar both fetch on
// mount (and the page re-checks the price when dates carried over from the
// search are present), so the order of those calls is not something these
// tests should depend on. Responses queued with mockResolvedValueOnce after
// mounting still take priority over this default.
async function mountWithApartment() {
  mockApi.mockImplementation(async (url: string) => {
    if (url.endsWith('/public')) return PUBLIC_APARTMENT
    if (url.includes('pricing-calendar')) return []
    return undefined
  })
  return mountSuspended(BookingPage)
}

describe('apartamentos/[id]/reservar page', () => {
  beforeEach(() => {
    mockApi.mockReset()
    mockToastAdd.mockReset()
    mockNavigateTo.mockReset()
    // Dates carried over from the search live in shared state: start empty.
    const stay = useStaySearch()
    stay.checkIn.value = ''
    stay.checkOut.value = ''
    stay.guests.value = 1
    // useAsyncData results are kept per key in the shared Nuxt app.
    clearNuxtData()
    // Dates carried over from the search live in shared state; start each test clean.
    clearNuxtState()
  })

  it('checks availability, sends the booking request and goes to the request-sent page (no payment yet)', async () => {
    const component = await mountWithApartment()

    mockApi.mockResolvedValueOnce([AVAILABILITY_RESULT]) // GET /availability/search

    component.setupState.checkIn.value = '2026-09-01'
    component.setupState.checkOut.value = '2026-09-04'
    component.setupState.guests.value = 2
    await component.setupState.onCheckAvailability()

    expect(mockApi).toHaveBeenCalledWith('/availability/search', {
      query: { check_in: '2026-09-01', check_out: '2026-09-04', guests: 2 },
    })
    expect(component.text()).toContain('300 €')
    expect(component.text()).toContain('3 noches')

    mockApi.mockResolvedValueOnce({ id: 'booking-1', confirmation_code: 'ABCD1234' }) // POST /bookings

    component.setupState.guestFullName.value = 'Jane Doe'
    component.setupState.guestEmail.value = 'jane@example.com'
    component.setupState.guestEmailConfirm.value = 'jane@example.com'
    component.setupState.guestPhone.value = '+34600000000'
    await component.setupState.onSubmitBooking()

    expect(mockApi).toHaveBeenCalledWith('/bookings', {
      method: 'POST',
      body: {
        apartment_id: 'apt-1',
        guest_full_name: 'Jane Doe',
        guest_email: 'jane@example.com',
        guest_phone: '+34600000000',
        guest_count: 2,
        check_in_date: '2026-09-01',
        check_out_date: '2026-09-04',
      },
    })
    // Request-to-book: no Stripe session is created here — the owner has to approve first.
    expect(mockApi).not.toHaveBeenCalledWith(
      expect.stringContaining('checkout-session'),
      expect.anything(),
    )
    expect(mockNavigateTo).toHaveBeenCalledWith({
      path: '/solicitud-enviada',
      query: { code: 'ABCD1234' },
    })
  })

  it('shows a not-available message and keeps the guest form hidden when no result matches', async () => {
    const component = await mountWithApartment()

    mockApi.mockResolvedValueOnce([]) // GET /availability/search — no results at all

    component.setupState.checkIn.value = '2026-09-01'
    component.setupState.checkOut.value = '2026-09-04'
    component.setupState.guests.value = 2
    await component.setupState.onCheckAvailability()

    expect(component.text()).toContain('No hay disponibilidad para esas fechas.')
    expect(component.setupState.availabilityResult.value).toBeNull()
    expect(component.find('input[type="email"]').exists()).toBe(false)
  })

  it('does not call the API and shows an error toast when guest phone is empty', async () => {
    const component = await mountWithApartment()

    mockApi.mockResolvedValueOnce([AVAILABILITY_RESULT]) // GET /availability/search
    component.setupState.checkIn.value = '2026-09-01'
    component.setupState.checkOut.value = '2026-09-04'
    component.setupState.guests.value = 2
    await component.setupState.onCheckAvailability()

    component.setupState.guestFullName.value = 'Jane Doe'
    component.setupState.guestEmail.value = 'jane@example.com'
    component.setupState.guestEmailConfirm.value = 'jane@example.com'
    component.setupState.guestPhone.value = ''
    await component.setupState.onSubmitBooking()

    expect(mockApi).not.toHaveBeenCalledWith('/bookings', expect.anything())
    expect(mockToastAdd).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'El teléfono es obligatorio' }),
    )
    expect(mockNavigateTo).not.toHaveBeenCalled()
  })

  it('shows a conflict message and hides the guest form again on a 409 from POST /bookings', async () => {
    const component = await mountWithApartment()

    mockApi.mockResolvedValueOnce([AVAILABILITY_RESULT]) // GET /availability/search
    component.setupState.checkIn.value = '2026-09-01'
    component.setupState.checkOut.value = '2026-09-04'
    component.setupState.guests.value = 2
    await component.setupState.onCheckAvailability()

    mockApi.mockRejectedValueOnce({
      status: 409,
      data: { detail: 'These dates are no longer available' },
    })

    component.setupState.guestFullName.value = 'Jane Doe'
    component.setupState.guestEmail.value = 'jane@example.com'
    component.setupState.guestEmailConfirm.value = 'jane@example.com'
    component.setupState.guestPhone.value = '+34600000000'
    await component.setupState.onSubmitBooking()

    expect(component.text()).toContain('Esas fechas ya no están disponibles. Elige otras fechas en el calendario.')
    expect(component.setupState.availabilityResult.value).toBeNull()
    expect(component.find('input[type="email"]').exists()).toBe(false)
    expect(mockNavigateTo).not.toHaveBeenCalled()
  })

  it('does not send the request while the two email fields differ', async () => {
    const component = await mountWithApartment()

    mockApi.mockResolvedValueOnce([AVAILABILITY_RESULT]) // GET /availability/search
    component.setupState.checkIn.value = '2026-09-01'
    component.setupState.checkOut.value = '2026-09-04'
    await component.setupState.onCheckAvailability()

    component.setupState.guestFullName.value = 'Jane Doe'
    component.setupState.guestEmail.value = 'jane@example.com'
    component.setupState.guestEmailConfirm.value = 'jane@exmaple.com' // typo
    component.setupState.guestPhone.value = '+34600000000'
    await component.setupState.onSubmitBooking()

    expect(component.text()).toContain('Los correos no coinciden.')
    expect(mockApi).not.toHaveBeenCalledWith('/bookings', expect.anything())

    component.setupState.guestEmailConfirm.value = ' Jane@Example.com ' // case/space differences are fine
    expect(component.setupState.emailsMatch.value).toBe(true)
  })
})
