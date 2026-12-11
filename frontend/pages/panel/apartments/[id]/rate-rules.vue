<script setup lang="ts">
import ApartmentTabs from '~/components/ApartmentTabs.vue'
import PriceCalendar from '~/components/PriceCalendar.vue'

definePageMeta({ middleware: 'auth' })

interface Apartment {
  id: string
  name: string
}

const route = useRoute()
const apartmentId = route.params.id as string

const api = useApi()
const { t } = useI18n()

// GET /apartments/{id} is owner/admin-authorized server-side (403 if it's
// not the caller's apartment, 404 if it doesn't exist at all) — let that
// error propagate instead of catching it here, same as the rest of the panel.
const apartment = await api<Apartment>(`/apartments/${apartmentId}`)
</script>

<template>
  <div>
    <NuxtLink to="/panel/apartments" class="text-sm text-brand-600 hover:underline">
      {{ t('panelRateRules.backLink') }}
    </NuxtLink>
    <h2 class="mt-2 font-display text-2xl font-bold text-brand-900">
      {{ t('panelPrices.title', { name: apartment.name }) }}
    </h2>
    <p class="mt-1 max-w-2xl text-neutral-600">{{ t('panelPrices.subtitle') }}</p>

    <ApartmentTabs class="mt-4" :apartment-id="apartmentId" current="rate-rules" />

    <PriceCalendar class="mt-6" :apartment-id="apartmentId" />
  </div>
</template>
