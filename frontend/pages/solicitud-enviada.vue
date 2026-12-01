<script setup lang="ts">
import { formatPrice } from '~/utils/format'

interface Booking {
  apartment_id: string
  confirmation_code: string
  check_in_date: string
  check_out_date: string
  guest_count: number
  total_price: string
  currency: string
}

const route = useRoute()
const api = useApi()
const { t } = useI18n()
const localePath = useLocalePath()

useSeoMeta({ title: () => t('requestSent.title'), robots: 'noindex' })

const code = typeof route.query.code === 'string' ? route.query.code : ''

const { data: booking } = await useAsyncData(`request-sent-${code}`, async () => {
  if (!code) return null
  try {
    return await api<Booking>(`/bookings/by-confirmation/${code}`)
  } catch {
    return null
  }
})
</script>

<template>
  <div class="min-h-screen bg-white">
    <SiteHeader />

    <div class="mx-auto max-w-xl px-4 pb-20 pt-10 sm:px-6">
      <p v-if="!booking" class="py-16 text-center text-neutral-500">
        {{ t('requestSent.notFound') }}
      </p>

      <div v-else class="rounded-3xl border border-neutral-200 p-8 text-center shadow-xl shadow-brand-900/5">
        <UIcon name="i-lucide-send" class="size-12 text-brand-600" />
        <h1 class="mt-4 font-display text-3xl font-bold text-brand-900">
          {{ t('requestSent.title') }}
        </h1>
        <p class="mt-3 text-neutral-700">{{ t('requestSent.intro') }}</p>

        <dl class="mt-6 grid grid-cols-2 gap-3 text-left text-sm">
          <div class="rounded-2xl bg-neutral-50 p-3">
            <dt class="text-neutral-500">{{ t('bookingForm.checkInLabel') }}</dt>
            <dd class="mt-0.5 font-medium text-neutral-900">{{ booking.check_in_date }}</dd>
          </div>
          <div class="rounded-2xl bg-neutral-50 p-3">
            <dt class="text-neutral-500">{{ t('bookingForm.checkOutLabel') }}</dt>
            <dd class="mt-0.5 font-medium text-neutral-900">{{ booking.check_out_date }}</dd>
          </div>
          <div class="rounded-2xl bg-neutral-50 p-3">
            <dt class="text-neutral-500">{{ t('requestSent.referenceLabel') }}</dt>
            <dd class="mt-0.5 font-mono font-medium text-neutral-900">{{ booking.confirmation_code }}</dd>
          </div>
          <div class="rounded-2xl bg-neutral-50 p-3">
            <dt class="text-neutral-500">{{ t('bookingForm.totalPrice') }}</dt>
            <dd class="mt-0.5 font-medium text-neutral-900">{{ formatPrice(booking.total_price) }}</dd>
          </div>
        </dl>

        <p class="mt-6 text-sm text-neutral-600">{{ t('requestSent.noCharge') }}</p>

        <UButton :to="localePath('/')" class="mt-8 rounded-full" size="lg" :label="t('requestSent.backHome')" />
      </div>
    </div>
  </div>
</template>
