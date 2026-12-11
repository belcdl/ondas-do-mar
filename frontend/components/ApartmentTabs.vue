<script setup lang="ts">
export type ApartmentSection = 'calendar' | 'rate-rules' | 'photos' | 'ical'

const props = defineProps<{ apartmentId: string; current: ApartmentSection }>()

const { t } = useI18n()
const localePath = useLocalePath()

// Order follows the owner's routine: look at the calendar, set prices, then
// the rarely-touched setup (photos, external calendars).
const tabs: { section: ApartmentSection; icon: string }[] = [
  { section: 'calendar', icon: 'i-lucide-calendar-days' },
  { section: 'rate-rules', icon: 'i-lucide-euro' },
  { section: 'photos', icon: 'i-lucide-image' },
  { section: 'ical', icon: 'i-lucide-refresh-cw' },
]
</script>

<template>
  <nav :aria-label="t('apartmentTabs.label')" class="-mx-1 overflow-x-auto px-1 py-1">
    <ul class="flex min-w-max gap-2">
      <li v-for="tab in tabs" :key="tab.section">
        <NuxtLink
          :to="localePath(`/panel/apartments/${props.apartmentId}/${tab.section}`)"
          class="inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 motion-safe:transition-colors"
          :class="
            tab.section === props.current
              ? 'bg-brand-600 text-white'
              : 'bg-white text-neutral-700 ring-1 ring-inset ring-neutral-200 hover:bg-brand-50 hover:text-brand-800'
          "
          :aria-current="tab.section === props.current ? 'page' : undefined"
        >
          <UIcon :name="tab.icon" class="size-4" />
          {{ t(`apartmentTabs.${tab.section}`) }}
        </NuxtLink>
      </li>
    </ul>
  </nav>
</template>
