<script setup lang="ts">
import { toIsoDate } from '~/utils/format'

// One control for "arrival → departure" instead of two separate pickers: the
// arrival date is stored the moment it is tapped and stays on screen (day,
// month and year) while the visitor chooses the departure in the same
// calendar, so switching between the two never loses it.
const checkIn = defineModel<string>('checkIn', { default: '' })
const checkOut = defineModel<string>('checkOut', { default: '' })

const { t, locale } = useI18n()

const open = ref(false)
const hoverIso = ref<string | null>(null)
const today = new Date()
const todayIso = toIsoDate(today)

const calendarColumns = ref(2)
const isMounted = ref(false)
onMounted(() => {
  isMounted.value = true
  if (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 640px)').matches) {
    calendarColumns.value = 1
  }
})

// Open on the month already chosen rather than on today.
const initialPage = computed(() => {
  const base = checkIn.value ? new Date(`${checkIn.value}T00:00:00`) : today
  return { month: base.getMonth() + 1, year: base.getFullYear() }
})

function format(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(locale.value, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

const picking = computed(() => !!checkIn.value && !checkOut.value)

function onDayClick(iso: string) {
  if (iso < todayIso) return
  if (picking.value && iso > checkIn.value) {
    checkOut.value = iso
    hoverIso.value = null
    open.value = false
    return
  }
  // First tap, or a tap on/before the arrival while choosing: (re)start.
  checkIn.value = iso
  checkOut.value = ''
}

function cellClasses(iso: string): string[] {
  const end = checkOut.value || (picking.value && hoverIso.value && hoverIso.value > checkIn.value ? hoverIso.value : '')
  const isStart = iso === checkIn.value
  const isEnd = !!end && iso === end
  const inRange = !!checkIn.value && !!end && iso > checkIn.value && iso < end
  if (iso < todayIso) return ['text-neutral-300 cursor-not-allowed']
  if (isStart || isEnd) return ['bg-brand-600 text-white font-semibold']
  if (inRange) return ['bg-brand-100 text-brand-900']
  return ['text-neutral-800 hover:bg-brand-50 cursor-pointer']
}
</script>

<template>
  <div>
  <UPopover v-model:open="open" :content="{ align: 'start' }">
    <button
      type="button"
      class="grid w-full grid-cols-2 divide-x divide-neutral-200 rounded-lg border border-neutral-300 bg-white text-left hover:border-brand-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
      :aria-label="t('dateRange.open')"
      aria-haspopup="dialog"
    >
      <span class="px-3 py-2">
        <span class="block text-xs text-neutral-500">{{ t('dateRange.checkIn') }}</span>
        <span class="block text-sm font-medium" :class="checkIn ? 'text-neutral-900' : 'text-neutral-400'">
          {{ checkIn ? format(checkIn) : t('dateRange.add') }}
        </span>
      </span>
      <span class="px-3 py-2">
        <span class="block text-xs text-neutral-500">{{ t('dateRange.checkOut') }}</span>
        <span class="block text-sm font-medium" :class="checkOut ? 'text-neutral-900' : 'text-neutral-400'">
          {{ checkOut ? format(checkOut) : t('dateRange.add') }}
        </span>
      </span>
    </button>

    <template #content>
      <div class="p-2">
        <p class="px-2 pt-1 text-sm font-medium text-brand-900" aria-live="polite">
          {{ picking ? t('dateRange.hintEnd') : t('dateRange.hintStart') }}
        </p>
        <VCalendar
          v-if="isMounted"
          :columns="calendarColumns"
          :rows="1"
          :min-date="today"
          :initial-page="initialPage"
          class="date-range-calendar"
        >
          <template #day-content="{ day }">
            <button
              type="button"
              class="flex h-full w-full items-center justify-center rounded-lg text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand-600"
              :class="cellClasses(day.id)"
              :aria-pressed="day.id === checkIn || day.id === checkOut"
              :aria-disabled="day.id < todayIso"
              @click="onDayClick(day.id)"
              @mouseenter="hoverIso = day.id"
            >
              {{ day.day }}
            </button>
          </template>
        </VCalendar>
      </div>
    </template>
  </UPopover>
  </div>
</template>
