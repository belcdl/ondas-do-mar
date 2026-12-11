<script setup lang="ts">
import BookingCalendar from '~/components/BookingCalendar.vue'
import { formatPrice, toIsoDate } from '~/utils/format'

interface PublicApartment {
  id: string
  name: string
  city: string
  country: string
  max_guests: number
  photos: string[]
}

interface AvailabilityResult {
  apartment_id: string
  nights: number
  currency: string
  price_total: string
}

const route = useRoute()
const apartmentId = route.params.id as string

const api = useApi()
const { t, locale } = useI18n()
const localePath = useLocalePath()
const toast = useToast()

// Same reasoning as apartamentos/[id]/index.vue: a missing or deactivated
// apartment is an expected outcome for a guest following a stale link, not
// an error to surface as one — and useAsyncData lets hydration reuse the
// server's result instead of fetching a second time.
const { data: apartment, error: apartmentError } = await useAsyncData(
  `booking-apartment-${apartmentId}`,
  () => api<PublicApartment>(`/apartments/${apartmentId}/public`),
)
const notFound = computed(() => Boolean(apartmentError.value) || !apartment.value)

useSeoMeta({
  title: () => (apartment.value ? t('bookingForm.seoTitle', { name: apartment.value.name }) : ''),
  // Booking steps have nothing to offer a search engine.
  robots: 'noindex',
})

function errorDetail(error: unknown): string | undefined {
  const data = (error as { data?: { detail?: unknown } } | undefined)?.data
  return typeof data?.detail === 'string' ? data.detail : undefined
}

function isConflict(error: unknown): boolean {
  return (error as { status?: number } | undefined)?.status === 409
}

// Start from whatever the visitor already picked in the search (home or
// availability page) so the dates don't have to be entered again; edits made
// here are written back so they survive a trip to the listing and back.
const stay = useStaySearch()
// Dates already in the past (a search left over from an earlier visit) are
// worthless here: start empty instead of showing "not available".
const carriedOver = !!stay.checkIn.value && stay.checkIn.value >= toIsoDate(new Date())
const checkIn = ref(carriedOver ? stay.checkIn.value : '')
const checkOut = ref(carriedOver ? stay.checkOut.value : '')
const guests = ref(Math.min(stay.guests.value || 1, apartment.value?.max_guests ?? 1))
watch([checkIn, checkOut, guests], () => {
  stay.checkIn.value = checkIn.value
  stay.checkOut.value = checkOut.value
  stay.guests.value = guests.value
})
const isCheckingAvailability = ref(false)
const hasCheckedAvailability = ref(false)
const availabilityResult = ref<AvailabilityResult | null>(null)

async function onCheckAvailability() {
  // Hide the guest-details step immediately — re-checking with different
  // dates must not leave a stale Phase 2 form around that no longer
  // matches what's about to be shown.
  hasCheckedAvailability.value = false
  availabilityResult.value = null
  showConflictError.value = false

  isCheckingAvailability.value = true
  try {
    const results = await api<AvailabilityResult[]>('/availability/search', {
      query: {
        check_in: checkIn.value,
        check_out: checkOut.value,
        guests: guests.value,
      },
    })
    availabilityResult.value = results.find((result) => result.apartment_id === apartmentId) ?? null
  } catch {
    availabilityResult.value = null
  } finally {
    isCheckingAvailability.value = false
    hasCheckedAvailability.value = true
  }
}

// The calendar tells us when the dates change: a new arrival day makes any
// price already shown stale; a picked departure day triggers the check
// straight away, so there's no separate "check availability" button.
function onRangeStart() {
  hasCheckedAvailability.value = false
  availabilityResult.value = null
  showConflictError.value = false
}

// Changing the party size changes availability (max guests) and possibly
// nothing else, but the price check is cheap — redo it if dates are set.
function onGuestsChange() {
  if (checkIn.value && checkOut.value) onCheckAvailability()
}

// Dates carried over from the search: show the price straight away.
onMounted(() => {
  if (checkIn.value && checkOut.value) onCheckAvailability()
})

function formatDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(locale.value, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  })
}

const guestFullName = ref('')
const guestEmail = ref('')
const guestEmailConfirm = ref('')
// Typed twice because a mistyped address means the host's answer and the
// payment link never arrive. Compared case-insensitively, ignoring stray spaces.
const emailsMatch = computed(
  () => guestEmail.value.trim().toLowerCase() === guestEmailConfirm.value.trim().toLowerCase(),
)
const showEmailMismatch = computed(() => guestEmailConfirm.value !== '' && !emailsMatch.value)
const guestPhone = ref('')
const isSubmittingBooking = ref(false)
const showConflictError = ref(false)

async function onSubmitBooking() {
  if (!availabilityResult.value) return
  if (!emailsMatch.value) return

  if (!guestPhone.value) {
    toast.add({
      title: t('bookingForm.phoneRequired'),
      color: 'error',
    })
    return
  }

  showConflictError.value = false
  isSubmittingBooking.value = true
  try {
    const booking = await api<{ id: string; confirmation_code: string }>('/bookings', {
      method: 'POST',
      body: {
        apartment_id: apartmentId,
        guest_full_name: guestFullName.value,
        guest_email: guestEmail.value,
        guest_phone: guestPhone.value || null,
        guest_count: guests.value,
        check_in_date: checkIn.value,
        check_out_date: checkOut.value,
      },
    })

    // Request-to-book: nothing is charged here. The owner approves in the
    // panel and the guest is then emailed a link to pay.
    await navigateTo({
      path: localePath('/solicitud-enviada'),
      query: { code: booking.confirmation_code },
    })
  } catch (error) {
    if (isConflict(error)) {
      // The dates were approved for someone else while the guest was filling
      // in the form — the availability just shown is stale, so hide the
      // details step again rather than let them resubmit.
      showConflictError.value = true
      hasCheckedAvailability.value = false
      availabilityResult.value = null
    } else {
      toast.add({
        title: t('bookingForm.submitError'),
        description: errorDetail(error),
        color: 'error',
      })
    }
  } finally {
    isSubmittingBooking.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-white">
    <SiteHeader />

    <div class="mx-auto max-w-6xl px-4 pb-20 pt-6 sm:px-6">
      <p v-if="notFound" class="py-24 text-center text-neutral-500">
        {{ t('bookingForm.apartmentNotFound') }}
      </p>

      <template v-else-if="apartment">
        <NuxtLink
          :to="localePath(`/apartamentos/${apartment.id}`)"
          class="inline-flex items-center gap-1.5 rounded-full text-sm text-neutral-500 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-500"
        >
          <UIcon name="i-lucide-arrow-left" class="size-4" />
          {{ t('bookingForm.backToListing') }}
        </NuxtLink>

        <h1 class="mt-3 font-display text-3xl font-bold text-brand-900 sm:text-4xl">
          {{ t('bookingForm.title') }}
        </h1>

        <div class="mt-8 lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start lg:gap-14">
          <div class="flex flex-col gap-10">
            <section>
              <h2 class="text-xl font-semibold text-brand-900">{{ t('bookingForm.datesTitle') }}</h2>

              <div class="mt-5 flex items-center gap-4">
                <label for="guests-input" class="font-medium text-neutral-800">
                  {{ t('bookingForm.guests') }}
                </label>
                <UInputNumber
                  id="guests-input"
                  v-model="guests"
                  :min="1"
                  :max="apartment.max_guests"
                  class="w-36"
                  @update:model-value="onGuestsChange"
                />
                <span class="text-sm text-neutral-500">
                  {{ t('bookingForm.guestsMax', { max: apartment.max_guests }) }}
                </span>
              </div>

              <BookingCalendar
                v-model:check-in="checkIn"
                v-model:check-out="checkOut"
                :apartment-id="apartment.id"
                class="mt-6"
                @start="onRangeStart"
                @complete="onCheckAvailability"
              />
            </section>

            <section v-if="availabilityResult" class="border-t border-neutral-200 pt-10">
              <h2 class="text-xl font-semibold text-brand-900">{{ t('bookingForm.detailsTitle') }}</h2>

              <form
                id="booking-form"
                class="mt-5 grid max-w-xl grid-cols-1 gap-5 sm:grid-cols-2"
                @submit.prevent="onSubmitBooking"
              >
                <UFormField :label="t('bookingForm.fullName')" required class="sm:col-span-2">
                  <UInput v-model="guestFullName" required autocomplete="name" size="lg" class="w-full" />
                </UFormField>
                <UFormField :label="t('bookingForm.email')" required>
                  <UInput
                    v-model="guestEmail"
                    type="email"
                    required
                    autocomplete="email"
                    size="lg"
                    class="w-full"
                  />
                </UFormField>
                <UFormField
                  :label="t('bookingForm.emailConfirm')"
                  required
                  :error="showEmailMismatch ? t('bookingForm.emailMismatch') : undefined"
                >
                  <UInput
                    v-model="guestEmailConfirm"
                    type="email"
                    required
                    autocomplete="off"
                    size="lg"
                    class="w-full"
                  />
                </UFormField>
                <UFormField :label="t('bookingForm.phone')" required :help="t('bookingForm.phoneHelp')">
                  <UInput
                    v-model="guestPhone"
                    required
                    type="tel"
                    autocomplete="tel"
                    size="lg"
                    class="w-full"
                  />
                </UFormField>
              </form>
            </section>
          </div>

          <aside class="mt-10 lg:mt-0">
            <div
              class="rounded-3xl border border-neutral-200 bg-white p-6 shadow-xl shadow-brand-900/5 lg:sticky lg:top-24"
            >
              <div class="flex items-center gap-4">
                <img
                  v-if="apartment.photos[0]"
                  :src="apartment.photos[0]"
                  alt=""
                  class="size-16 shrink-0 rounded-2xl object-cover"
                />
                <div>
                  <p class="font-display text-lg font-semibold leading-tight text-brand-900">
                    {{ apartment.name }}
                  </p>
                  <p class="text-sm text-neutral-500">{{ apartment.city }}, {{ apartment.country }}</p>
                </div>
              </div>

              <h2 class="sr-only">{{ t('bookingForm.summaryTitle') }}</h2>

              <dl class="mt-6 grid grid-cols-2 gap-3 text-sm">
                <div class="rounded-2xl bg-neutral-50 p-3">
                  <dt class="text-neutral-500">{{ t('bookingForm.checkInLabel') }}</dt>
                  <dd class="mt-0.5 font-medium text-neutral-900">
                    {{ checkIn ? formatDate(checkIn) : '—' }}
                  </dd>
                </div>
                <div class="rounded-2xl bg-neutral-50 p-3">
                  <dt class="text-neutral-500">{{ t('bookingForm.checkOutLabel') }}</dt>
                  <dd class="mt-0.5 font-medium text-neutral-900">
                    {{ checkOut ? formatDate(checkOut) : '—' }}
                  </dd>
                </div>
                <div class="col-span-2 flex items-center justify-between px-1">
                  <dt class="text-neutral-500">{{ t('bookingForm.guestsLabel') }}</dt>
                  <dd class="font-medium text-neutral-900">{{ guests }}</dd>
                </div>
              </dl>

              <div class="mt-5 border-t border-neutral-200 pt-5" aria-live="polite">
                <p v-if="isCheckingAvailability" class="text-sm text-neutral-500">
                  {{ t('bookingForm.checkingPrice') }}
                </p>

                <template v-else-if="availabilityResult">
                  <div class="flex items-baseline justify-between text-sm text-neutral-600">
                    <span>{{ t('bookingForm.nightsCount', availabilityResult.nights) }}</span>
                  </div>
                  <div class="mt-2 flex items-baseline justify-between">
                    <span class="font-medium text-neutral-900">{{ t('bookingForm.totalPrice') }}</span>
                    <span class="font-display text-3xl font-bold text-brand-900">
                      {{ formatPrice(availabilityResult.price_total) }}
                    </span>
                  </div>
                </template>

                <p v-else-if="hasCheckedAvailability" class="text-sm text-red-700" role="status">
                  {{ t('bookingForm.notAvailable') }}
                </p>

                <p v-else class="text-sm text-neutral-500">{{ t('bookingForm.summaryEmpty') }}</p>
              </div>

              <UAlert
                v-if="showConflictError"
                class="mt-4"
                color="error"
                variant="soft"
                :title="t('bookingForm.conflictError')"
                role="alert"
              />

              <UButton
                type="submit"
                form="booking-form"
                block
                size="xl"
                class="mt-6"
                :disabled="!availabilityResult || !emailsMatch"
                :loading="isSubmittingBooking"
                :label="t('bookingForm.submit')"
              />
              <p v-if="availabilityResult" class="mt-3 text-center text-xs text-neutral-500">
                {{ t('bookingForm.submitNote') }}
              </p>
            </div>
          </aside>
        </div>
      </template>
    </div>
  </div>
</template>
