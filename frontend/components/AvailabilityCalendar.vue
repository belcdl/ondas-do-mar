<script setup lang="ts">
import { formatPrice, toIsoDate } from '~/utils/format'

interface DayPricing {
  date: string
  price: string | null
  available: boolean
}

const props = defineProps<{ apartmentId: string }>()

const api = useApi()
const { t } = useI18n()

// The backend allows up to 400 days (see backend/app/services/availability.py's
// _MAX_PRICING_CALENDAR_DAYS) — 180 comfortably covers the 2-month view plus
// forward navigation without needing to refetch on every month change.
const PRICING_CALENDAR_RANGE_DAYS = 180

const today = new Date()
const rangeEnd = new Date(today)
rangeEnd.setDate(rangeEnd.getDate() + PRICING_CALENDAR_RANGE_DAYS)

// Two months side by side need ~40rem; on a phone that squeezes every day
// cell, so drop to one month there. Resolved on mount (the calendar only
// renders client-side anyway), defaulting to two for SSR/first paint.
const calendarColumns = ref(2)
const isMounted = ref(false)
onMounted(() => {
  isMounted.value = true
  if (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 640px)').matches) {
    calendarColumns.value = 1
  }
})

// Loaded on mount, not with a top-level `await`: an async setup turns this
// component into a Suspense boundary, and the apartment page re-renders
// around it whenever the photo lightbox opens — which broke Vue's DOM
// patching (same cause as BookingCalendar.vue). The calendar is client-only
// anyway, so nothing is lost.
const days = ref<DayPricing[]>([])

onMounted(async () => {
  try {
    const response = await api<DayPricing[]>(`/apartments/${props.apartmentId}/pricing-calendar`, {
      query: { from_date: toIsoDate(today), to_date: toIsoDate(rangeEnd) },
    })
    days.value = Array.isArray(response) ? response : []
  } catch {
    // Purely informational widget on a public page — if it can't load, just
    // render an empty calendar instead of breaking the apartment page.
  }
})

const daysByDate = computed(() => {
  const map = new Map<string, DayPricing>()
  for (const day of days.value) map.set(day.date, day)
  return map
})

function dayInfo(iso: string): { classes: Record<string, boolean>; priceLabel: string | null } {
  const entry = daysByDate.value.get(iso)

  if (entry && !entry.available) {
    return { classes: { 'bg-red-100 text-red-800': true }, priceLabel: null }
  }
  if (entry && entry.price !== null) {
    return { classes: { 'bg-green-100 text-green-800': true }, priceLabel: formatPrice(entry.price) }
  }
  return { classes: { 'bg-neutral-100 text-neutral-500': true }, priceLabel: null }
}
</script>

<template>
  <div>
    <h2 class="text-xl font-semibold text-brand-900">{{ t('availabilityCalendar.title') }}</h2>

    <div class="mt-3 flex flex-wrap gap-4 text-sm text-neutral-600">
      <span class="flex items-center gap-2">
        <span class="h-3 w-3 rounded bg-green-100"></span>{{ t('availabilityCalendar.legend.available') }}
      </span>
      <span class="flex items-center gap-2">
        <span class="h-3 w-3 rounded bg-red-100"></span>{{ t('availabilityCalendar.legend.booked') }}
      </span>
    </div>

    <div class="mt-4 min-h-72">
      <VCalendar v-if="isMounted" :columns="calendarColumns" :rows="1" expanded class="rounded-2xl">
        <template #day-content="{ day }">
          <div
            class="flex h-full w-full flex-col items-center justify-center rounded"
            :class="dayInfo(day.id).classes"
          >
            <span class="text-sm">{{ day.day }}</span>
            <span v-if="dayInfo(day.id).priceLabel" class="text-[10px] leading-none">
              {{ dayInfo(day.id).priceLabel }}
            </span>
          </div>
        </template>
      </VCalendar>
    </div>
  </div>
</template>
