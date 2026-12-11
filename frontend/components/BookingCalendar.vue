<script setup lang="ts">
import { formatPrice, toIsoDate } from '~/utils/format'

interface DayPricing {
  date: string
  price: string | null
  available: boolean
}

const props = defineProps<{ apartmentId: string }>()

// Two-way: the page owns the selected dates (it needs them for the price
// check and the booking request); this component only edits them.
const checkIn = defineModel<string>('checkIn', { default: '' })
const checkOut = defineModel<string>('checkOut', { default: '' })

// `start` fires when a new arrival day is picked (any price shown for the
// previous range is now stale); `complete` when the departure day is picked.
const emit = defineEmits<{ start: []; complete: [] }>()

const api = useApi()
const { t, locale } = useI18n()

const CALENDAR_RANGE_DAYS = 365 // backend allows up to 400

const today = new Date()
const todayIso = toIsoDate(today)
const rangeEnd = new Date(today)
rangeEnd.setDate(rangeEnd.getDate() + CALENDAR_RANGE_DAYS)

// Same breakpoint idea as AvailabilityCalendar: one month on a phone.
const calendarColumns = ref(2)
const isMounted = ref(false)
onMounted(() => {
  isMounted.value = true
  if (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 640px)').matches) {
    calendarColumns.value = 1
  }
})

// Loaded on mount rather than with a top-level `await`: an async setup makes
// this component a Suspense boundary, and when the page around it re-renders
// (a price appearing, the details form opening) Vue could no longer patch the
// DOM around it ("insertBefore" errors, calendar clicks that did nothing).
// The calendar only renders client-side anyway, so nothing is lost.
// Open on the month of an arrival date already chosen elsewhere (the home
// search), not on today.
const initialPage = computed(() => {
  const base = checkIn.value ? new Date(`${checkIn.value}T00:00:00`) : today
  return { month: base.getMonth() + 1, year: base.getFullYear() }
})

const days = ref<DayPricing[]>([])
onMounted(async () => {
  try {
    const response = await api<DayPricing[]>(`/apartments/${props.apartmentId}/pricing-calendar`, {
      query: { from_date: todayIso, to_date: toIsoDate(rangeEnd) },
    })
    days.value = Array.isArray(response) ? response : []
  } catch {
    // Without prices the calendar just offers nothing to pick; the page
    // still renders instead of breaking the booking flow.
  }
})

const daysByDate = computed(() => {
  const map = new Map<string, DayPricing>()
  for (const day of days.value) map.set(day.date, day)
  return map
})

// A night can be booked only if it's free *and* priced: a day with no rate
// rule yet would be rejected by the backend anyway (NoApplicableRateError).
function isBookableNight(iso: string): boolean {
  if (iso < todayIso) return false
  const entry = daysByDate.value.get(iso)
  return !!entry && entry.available && entry.price !== null
}

// Every night from arrival up to (not including) departure must be bookable.
// The departure day itself may be taken — it's a checkout day, not a night.
function nightsAvailable(startIso: string, endIso: string): boolean {
  const cursor = new Date(`${startIso}T00:00:00`)
  while (toIsoDate(cursor) < endIso) {
    if (!isBookableNight(toIsoDate(cursor))) return false
    cursor.setDate(cursor.getDate() + 1)
  }
  return true
}

function isValidCheckout(iso: string): boolean {
  return !!checkIn.value && !checkOut.value && iso > checkIn.value && nightsAvailable(checkIn.value, iso)
}

function onDayClick(day: { id: string }) {
  const iso = day.id

  if (isValidCheckout(iso)) {
    checkOut.value = iso
    emit('complete')
    return
  }
  if (isBookableNight(iso)) {
    checkIn.value = iso
    checkOut.value = ''
    emit('start')
  }
}

function clearDates() {
  checkIn.value = ''
  checkOut.value = ''
  emit('start')
}

function dayView(iso: string) {
  const entry = daysByDate.value.get(iso)
  const isStart = iso === checkIn.value
  const isEnd = iso === checkOut.value
  const inRange = !!checkIn.value && !!checkOut.value && iso > checkIn.value && iso < checkOut.value
  const pickable = isValidCheckout(iso) || isBookableNight(iso)

  return {
    classes: {
      'bg-brand-600 text-white font-semibold shadow-sm': isStart || isEnd,
      'bg-brand-100 text-brand-900': inRange,
      'bg-white text-neutral-800 hover:bg-brand-50 cursor-pointer': pickable && !isStart && !isEnd && !inRange,
      'text-neutral-300 line-through cursor-not-allowed': !pickable && !isStart && !isEnd && !inRange,
    },
    // The price stays visible on the selected arrival/in-between days too,
    // but not on days that can't be booked.
    priceLabel: entry && entry.price !== null && isBookableNight(iso) ? formatPrice(entry.price) : null,
    pickable,
    unavailable: !pickable && iso >= todayIso,
  }
}

function formatDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(locale.value, {
    day: 'numeric',
    month: 'short',
  })
}

const hint = computed(() => {
  if (!checkIn.value) return t('bookingCalendar.hintStart')
  if (!checkOut.value) return t('bookingCalendar.hintEnd')
  return t('bookingCalendar.hintDone', {
    start: formatDate(checkIn.value),
    end: formatDate(checkOut.value),
  })
})
</script>

<template>
  <div>
    <div class="flex flex-wrap items-center justify-between gap-2">
      <!-- Polite live region: screen-reader users hear which step they're on
           without having to re-find the calendar after each pick. -->
      <p class="text-base font-medium text-brand-900" aria-live="polite">{{ hint }}</p>
      <UButton
        v-if="checkIn"
        variant="link"
        color="neutral"
        size="sm"
        icon="i-lucide-rotate-ccw"
        :label="t('bookingCalendar.clear')"
        @click="clearDates"
      />
    </div>

    <!-- Stable wrapper + mounted flag instead of <ClientOnly>: the calendar
         is client-only, but ClientOnly's placeholder swap inside a hydrated
         tree was what broke DOM patching after each selection. -->
    <div class="mt-4 min-h-72">
      <VCalendar
        v-if="isMounted"
        :columns="calendarColumns"
        :rows="1"
        :min-date="today"
        :initial-page="initialPage"
        expanded
        class="rounded-2xl"
      >
        <!-- The click is handled here, not through VCalendar's @dayclick:
             a custom #day-content slot replaces the element that emits it,
             so dayclick never fired. A real button also makes each day
             keyboard- and screen-reader-operable. -->
        <template #day-content="{ day }">
          <button
            type="button"
            class="flex h-full w-full flex-col items-center justify-center rounded-lg focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand-500 motion-safe:transition-colors"
            :class="dayView(day.id).classes"
            :aria-disabled="!dayView(day.id).pickable"
            :aria-pressed="day.id === checkIn || day.id === checkOut"
            @click="onDayClick(day)"
          >
            <span class="text-sm">{{ day.day }}</span>
            <span v-if="dayView(day.id).priceLabel" class="text-[10px] leading-none opacity-80">
              {{ dayView(day.id).priceLabel }}
            </span>
            <span v-if="dayView(day.id).unavailable" class="sr-only">
              {{ t('bookingCalendar.unavailableDay') }}
            </span>
          </button>
        </template>
      </VCalendar>
    </div>

    <ul class="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm text-neutral-600">
      <li class="flex items-center gap-2">
        <span class="size-4 rounded border border-neutral-300 bg-white"></span>
        {{ t('bookingCalendar.legend.available') }}
      </li>
      <li class="flex items-center gap-2">
        <span class="size-4 rounded bg-brand-600"></span>
        {{ t('bookingCalendar.legend.selected') }}
      </li>
      <li class="flex items-center gap-2">
        <span class="size-4 rounded bg-neutral-100"></span>
        <span class="line-through">{{ t('bookingCalendar.legend.unavailable') }}</span>
      </li>
    </ul>
  </div>
</template>
