<script setup lang="ts">
import { formatPrice, toIsoDate } from '~/utils/format'
import {
  commonPrices,
  nightsInRange,
  orderRange,
  priceTiers,
  ruleForDay,
  upcomingRules,
  type DateRange,
  type RateRule,
} from '~/utils/priceCalendar'

interface BlockedDate {
  id: string
  start_date: string
  end_date: string
  reason: string | null
}

interface Booking {
  id: string
  guest_full_name: string
  check_in_date: string
  check_out_date: string
  status: string
}

type DayKind = 'booked' | 'held' | 'blocked' | 'priced' | 'empty'

const props = defineProps<{ apartmentId: string }>()

const api = useApi()
const { t, locale } = useI18n()
const toast = useToast()

const todayIso = toIsoDate(new Date())

const rules = ref<RateRule[]>([])
const blocked = ref<BlockedDate[]>([])
const bookings = ref<Booking[]>([])
const isLoading = ref(true)

// The calendar only renders client-side, so everything loads on mount (see
// BookingCalendar.vue for why this is not a top-level await).
const isMounted = ref(false)
const calendarColumns = ref(2)

function errorDetail(error: unknown): string | undefined {
  const data = (error as { data?: { detail?: unknown } } | undefined)?.data
  return typeof data?.detail === 'string' ? data.detail : undefined
}

async function load() {
  isLoading.value = true
  try {
    const [rateRules, blockedDates, allBookings] = await Promise.all([
      api<RateRule[]>(`/apartments/${props.apartmentId}/rate-rules`),
      api<BlockedDate[]>(`/apartments/${props.apartmentId}/blocked-dates`),
      api<Booking[]>('/bookings', { query: { apartment_id: props.apartmentId } }),
    ])
    rules.value = rateRules
    blocked.value = blockedDates
    bookings.value = allBookings
  } catch (error) {
    toast.add({ title: t('priceCalendar.toast.loadError'), description: errorDetail(error), color: 'error' })
  } finally {
    isLoading.value = false
  }
}

onMounted(async () => {
  isMounted.value = true
  if (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 640px)').matches) {
    calendarColumns.value = 1
  }
  await load()
})

// --- What each day is ------------------------------------------------------

const tiers = computed(() => priceTiers(rules.value))

const HOLDING = new Set(['confirmed', 'completed'])

function bookingOn(iso: string, statuses: (b: Booking) => boolean): Booking | undefined {
  return bookings.value.find((b) => statuses(b) && iso >= b.check_in_date && iso < b.check_out_date)
}

function dayKind(iso: string): { kind: DayKind; rule?: RateRule; booking?: Booking; hasRequest: boolean } {
  const hasRequest = !!bookingOn(iso, (b) => b.status === 'requested')

  const confirmed = bookingOn(iso, (b) => HOLDING.has(b.status))
  if (confirmed) return { kind: 'booked', booking: confirmed, hasRequest }

  const held = bookingOn(iso, (b) => b.status === 'approved')
  if (held) return { kind: 'held', booking: held, hasRequest }

  if (blocked.value.some((bd) => iso >= bd.start_date && iso <= bd.end_date)) {
    return { kind: 'blocked', hasRequest }
  }

  const rule = ruleForDay(rules.value, iso)
  return rule ? { kind: 'priced', rule, hasRequest } : { kind: 'empty', hasRequest }
}

const TIER_CLASSES = [
  'bg-brand-50 text-brand-900',
  'bg-brand-100 text-brand-900',
  'bg-brand-200 text-brand-950',
  'bg-brand-300 text-brand-950',
]

// --- Selection: tap a night, tap another to stretch it into a period ----------

const range = ref<DateRange | null>(null)
const picking = ref(false) // first day chosen, waiting for the optional last day
const hoverIso = ref<string | null>(null)

const shownRange = computed<DateRange | null>(() => {
  if (!range.value) return null
  if (picking.value && hoverIso.value) return orderRange(range.value.start, hoverIso.value)
  return range.value
})

const price = ref<number | null>(null)
const minStay = ref(1)

function prefillFrom(iso: string) {
  const rule = ruleForDay(rules.value, iso)
  if (rule) {
    price.value = Number(rule.price_per_night)
    minStay.value = rule.min_stay
  }
}

function onDayClick(iso: string) {
  if (iso < todayIso) return

  if (!range.value || !picking.value) {
    range.value = { start: iso, end: iso }
    picking.value = true
    hoverIso.value = null
    prefillFrom(iso)
    return
  }
  range.value = orderRange(range.value.start, iso)
  picking.value = false
  hoverIso.value = null
}

function selectRule(rule: RateRule) {
  const start = rule.start_date < todayIso ? todayIso : rule.start_date
  range.value = { start, end: rule.end_date }
  picking.value = false
  prefillFrom(start)
}

function clearSelection() {
  range.value = null
  picking.value = false
  hoverIso.value = null
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') clearSelection()
}
onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))

const selectedNights = computed(() => (range.value ? nightsInRange(range.value) : 0))

const bookedNightsInSelection = computed(() => {
  if (!range.value) return 0
  let count = 0
  const cursor = new Date(`${range.value.start}T00:00:00`)
  while (toIsoDate(cursor) <= range.value.end) {
    const kind = dayKind(toIsoDate(cursor)).kind
    if (kind === 'booked' || kind === 'held') count += 1
    cursor.setDate(cursor.getDate() + 1)
  }
  return count
})

const suggestions = computed(() => commonPrices(rules.value))
const upcoming = computed(() => upcomingRules(rules.value, todayIso))

// --- Saving ----------------------------------------------------------------

const isSaving = ref(false)

async function applyPrice() {
  if (!range.value || !price.value || price.value <= 0) return
  isSaving.value = true
  try {
    rules.value = await api<RateRule[]>(`/apartments/${props.apartmentId}/rate-rules/range`, {
      method: 'PUT',
      body: {
        start_date: range.value.start,
        end_date: range.value.end,
        price_per_night: price.value,
        min_stay: minStay.value || 1,
      },
    })
    toast.add({ title: t('priceCalendar.toast.saved'), color: 'success' })
    clearSelection()
  } catch (error) {
    toast.add({ title: t('priceCalendar.toast.saveError'), description: errorDetail(error), color: 'error' })
  } finally {
    isSaving.value = false
  }
}

async function clearPrice() {
  if (!range.value) return
  isSaving.value = true
  try {
    rules.value = await api<RateRule[]>(`/apartments/${props.apartmentId}/rate-rules/range`, {
      method: 'DELETE',
      query: { start_date: range.value.start, end_date: range.value.end },
    })
    toast.add({ title: t('priceCalendar.toast.cleared'), color: 'success' })
    clearSelection()
  } catch (error) {
    toast.add({ title: t('priceCalendar.toast.clearError'), description: errorDetail(error), color: 'error' })
  } finally {
    isSaving.value = false
  }
}

// --- Rendering helpers -----------------------------------------------------

function formatDay(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(locale.value, { day: 'numeric', month: 'short' })
}

function formatRangeLabel(r: DateRange): string {
  return r.start === r.end ? formatDay(r.start) : `${formatDay(r.start)} – ${formatDay(r.end)}`
}

function cellView(iso: string) {
  const info = dayKind(iso)
  const isPast = iso < todayIso
  const shown = shownRange.value
  const inSelection = !!shown && iso >= shown.start && iso <= shown.end
  const isEdge = inSelection && (iso === shown!.start || iso === shown!.end)

  let base: string
  let sub: string | null = null
  let label: string

  switch (info.kind) {
    case 'booked':
      base = 'bg-sun-500 text-white'
      sub = iso === info.booking!.check_in_date ? info.booking!.guest_full_name.split(' ')[0] : null
      label = t('priceCalendar.day.booked', { date: formatDay(iso), name: info.booking!.guest_full_name })
      break
    case 'held':
      base =
        'text-sun-900 border-sun-400 border-dashed bg-[repeating-linear-gradient(135deg,var(--color-sun-100)_0,var(--color-sun-100)_6px,var(--color-sun-200)_6px,var(--color-sun-200)_12px)]'
      sub = iso === info.booking!.check_in_date ? info.booking!.guest_full_name.split(' ')[0] : null
      label = t('priceCalendar.day.held', { date: formatDay(iso), name: info.booking!.guest_full_name })
      break
    case 'blocked':
      base = 'bg-neutral-200 text-neutral-500'
      label = t('priceCalendar.day.blocked', { date: formatDay(iso) })
      break
    case 'priced': {
      const tier = tiers.value.get(Number(info.rule!.price_per_night)) ?? 1
      base = TIER_CLASSES[tier]
      sub = formatPrice(info.rule!.price_per_night)
      label = t('priceCalendar.day.priced', { date: formatDay(iso), price: formatPrice(info.rule!.price_per_night) })
      break
    }
    default:
      base = 'bg-white text-neutral-400 border-dashed border-neutral-300'
      sub = '—'
      label = t('priceCalendar.day.empty', { date: formatDay(iso) })
  }

  if (inSelection) base = 'bg-brand-600 text-white'

  return {
    classes: [
      base,
      isEdge ? 'ring-2 ring-brand-900 ring-offset-1' : '',
      isPast ? 'opacity-40 cursor-not-allowed' : 'cursor-pointer hover:brightness-95',
    ],
    sub,
    label,
    hasRequest: info.hasRequest,
    disabled: isPast,
  }
}
</script>

<template>
  <div class="lg:grid lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start lg:gap-10">
    <section class="pb-40 lg:pb-0">
      <p class="text-base font-medium text-brand-900" aria-live="polite">
        {{ picking ? t('priceCalendar.hintPicking') : t('priceCalendar.hintIdle') }}
      </p>

      <ul class="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-neutral-600">
        <li class="flex items-center gap-2" :title="t('priceCalendar.legend.priceHint')">
          <span class="flex overflow-hidden rounded">
            <span class="h-4 w-4 bg-brand-50"></span>
            <span class="h-4 w-4 bg-brand-100"></span>
            <span class="h-4 w-4 bg-brand-200"></span>
            <span class="h-4 w-4 bg-brand-300"></span>
          </span>
          {{ t('priceCalendar.legend.price') }}
        </li>
        <li class="flex items-center gap-2">
          <span class="size-4 rounded bg-sun-500"></span>{{ t('priceCalendar.legend.booked') }}
        </li>
        <li class="flex items-center gap-2">
          <span class="size-4 rounded border border-dashed border-sun-400 bg-sun-100"></span>
          {{ t('priceCalendar.legend.held') }}
        </li>
        <li class="flex items-center gap-2">
          <span class="size-4 rounded bg-neutral-200"></span>{{ t('priceCalendar.legend.blocked') }}
        </li>
        <li class="flex items-center gap-2">
          <span class="size-4 rounded border border-dashed border-neutral-300"></span>
          {{ t('priceCalendar.legend.empty') }}
        </li>
        <li class="flex items-center gap-2">
          <span class="size-2 rounded-full bg-sun-500"></span>{{ t('priceCalendar.legend.request') }}
        </li>
      </ul>

      <div class="mt-4 min-h-96">
        <VCalendar
          v-if="isMounted"
          :columns="calendarColumns"
          :rows="1"
          expanded
          class="price-calendar rounded-2xl"
        >
          <template #day-content="{ day }">
            <button
              type="button"
              class="relative flex h-full w-full flex-col items-center justify-center gap-0.5 rounded-lg border border-transparent focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand-600 motion-safe:transition-colors"
              :class="cellView(day.id).classes"
              :aria-label="cellView(day.id).label"
              :aria-disabled="cellView(day.id).disabled"
              @click="onDayClick(day.id)"
              @mouseenter="picking ? (hoverIso = day.id) : undefined"
            >
              <span class="text-sm font-medium leading-none">{{ day.day }}</span>
              <span
                v-if="cellView(day.id).sub"
                class="max-w-full truncate px-0.5 text-[10px] leading-none opacity-90"
              >
                {{ cellView(day.id).sub }}
              </span>
              <span
                v-if="cellView(day.id).hasRequest"
                class="absolute right-1 top-1 size-1.5 rounded-full bg-sun-500 ring-1 ring-white"
                aria-hidden="true"
              ></span>
            </button>
          </template>
        </VCalendar>
      </div>

      <div class="mt-10">
        <h3 class="font-display text-xl font-semibold text-brand-900">{{ t('priceCalendar.rates.title') }}</h3>
        <p v-if="!upcoming.length && !isLoading" class="mt-3 text-neutral-500">
          {{ t('priceCalendar.rates.empty') }}
        </p>
        <ul v-else class="mt-4 grid gap-2 sm:grid-cols-2">
          <li v-for="rule in upcoming" :key="rule.id">
            <button
              type="button"
              class="flex w-full items-center justify-between gap-3 rounded-2xl border border-neutral-200 bg-white px-4 py-3 text-left hover:border-brand-300 hover:bg-brand-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
              @click="selectRule(rule)"
            >
              <span>
                <span class="block text-sm font-medium text-neutral-900">
                  {{ formatRangeLabel({ start: rule.start_date, end: rule.end_date }) }}
                </span>
                <span class="block text-xs text-neutral-500">
                  {{ t('priceCalendar.rates.minStay', rule.min_stay) }}
                </span>
              </span>
              <span class="font-display text-lg font-semibold text-brand-900">
                {{ formatPrice(rule.price_per_night) }}
              </span>
            </button>
          </li>
        </ul>
      </div>
    </section>

    <!-- Desktop: sticky card beside the calendar. Mobile: a sheet pinned to the
         bottom that only appears once something is selected. -->
    <aside
      :class="range ? 'block' : 'hidden lg:block'"
      class="fixed inset-x-0 bottom-0 z-30 lg:sticky lg:top-24 lg:bottom-auto lg:z-auto"
    >
      <div
        class="rounded-t-2xl border border-neutral-200 bg-white p-5 shadow-2xl shadow-brand-900/15 lg:rounded-2xl lg:p-6 lg:shadow-xl lg:shadow-brand-900/5"
      >
        <template v-if="range">
          <div class="flex items-start justify-between gap-3">
            <div>
              <h3 class="font-display text-xl font-semibold leading-tight text-brand-900">
                {{ formatRangeLabel(shownRange ?? range) }}
              </h3>
              <p class="text-sm text-neutral-500">
                {{ t('priceCalendar.editor.nights', nightsInRange(shownRange ?? range)) }}
              </p>
            </div>
            <UButton
              variant="ghost"
              color="neutral"
              size="sm"
              icon="i-lucide-x"
              :aria-label="t('priceCalendar.editor.cancel')"
              @click="clearSelection"
            />
          </div>

          <form class="mt-5 flex flex-col gap-4" @submit.prevent="applyPrice">
            <UFormField :label="t('priceCalendar.editor.price')" required>
              <UInputNumber v-model="price" :min="1" :step="1" size="xl" class="w-full" />
            </UFormField>

            <div v-if="suggestions.length" class="flex flex-wrap items-center gap-2">
              <span class="text-xs text-neutral-500">{{ t('priceCalendar.editor.suggestions') }}</span>
              <UButton
                v-for="suggestion in suggestions"
                :key="suggestion"
                type="button"
                size="xs"
                variant="soft"
                class="rounded-full"
                :label="formatPrice(suggestion)"
                @click="price = suggestion"
              />
            </div>

            <UFormField :label="t('priceCalendar.editor.minStay')">
              <UInputNumber v-model="minStay" :min="1" :max="365" class="w-full" />
            </UFormField>

            <p v-if="bookedNightsInSelection" class="rounded-2xl bg-sun-50 p-3 text-sm text-sun-900">
              {{ t('priceCalendar.editor.bookedNote', bookedNightsInSelection) }}
            </p>

            <UButton
              type="submit"
              block
              size="lg"
              class="rounded-full"
              :loading="isSaving"
              :disabled="!price || price <= 0"
              :label="t('priceCalendar.editor.apply')"
            />
            <UButton
              type="button"
              block
              variant="ghost"
              color="neutral"
              class="rounded-full"
              :disabled="isSaving || selectedNights === 0"
              :label="t('priceCalendar.editor.clear')"
              @click="clearPrice"
            />
          </form>
        </template>

        <template v-else>
          <h3 class="font-display text-xl font-semibold text-brand-900">{{ t('priceCalendar.editor.title') }}</h3>
          <p class="mt-2 text-sm text-neutral-600">{{ t('priceCalendar.editor.empty') }}</p>
        </template>
      </div>
    </aside>
  </div>
</template>
