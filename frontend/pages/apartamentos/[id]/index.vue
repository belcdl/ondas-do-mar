<script setup lang="ts">
import { AMENITY_ICONS } from '~/utils/amenities'

interface PublicApartment {
  id: string
  name: string
  description: string | null
  address_line: string
  city: string
  postal_code: string | null
  country: string
  bedrooms: number | null
  max_guests: number
  amenities: string[]
  amenities_other: string | null
  photos: string[]
}

const route = useRoute()
const apartmentId = route.params.id as string

const api = useApi()
const { t } = useI18n()
const localePath = useLocalePath()

const i18nHead = useLocaleHead()
useHead(() => ({
  htmlAttrs: { lang: i18nHead.value.htmlAttrs?.lang },
  link: [...(i18nHead.value.link || [])],
  meta: [...(i18nHead.value.meta || [])],
}))

// GET .../public is unauthenticated and 404s for a missing or deactivated
// apartment (see api/apartments.py's get_apartment_public) — that's an
// expected outcome for a guest following a stale or mistyped link, not an
// error to surface as one.
//
// useAsyncData (not a bare `await api(...)`): the server's result travels to
// the browser in the page payload, so hydration reuses it instead of
// fetching a second time — and can't disagree with what the server rendered
// if that second request were to fail.
const { data: apartment, error: apartmentError } = await useAsyncData(
  `public-apartment-${apartmentId}`,
  () => api<PublicApartment>(`/apartments/${apartmentId}/public`),
)
const notFound = computed(() => Boolean(apartmentError.value) || !apartment.value)

useSeoMeta({
  title: () =>
    apartment.value
      ? `${apartment.value.name} · ${apartment.value.city}`
      : t('publicApartment.notFound'),
  description: () =>
    apartment.value
      ? apartment.value.description ||
        t('publicApartment.seo.fallbackDescription', {
          city: apartment.value.city,
          country: apartment.value.country,
          guests: apartment.value.max_guests,
        })
      : '',
  ogTitle: () => apartment.value?.name ?? '',
  ogImage: () => apartment.value?.photos[0] ?? '',
})

const isLightboxOpen = ref(false)
const lightboxIndex = ref(0)

function openLightbox(index: number) {
  lightboxIndex.value = index
  isLightboxOpen.value = true
}

function showPrevLightboxPhoto() {
  if (!apartment.value) return
  const total = apartment.value.photos.length
  lightboxIndex.value = (lightboxIndex.value - 1 + total) % total
}

function showNextLightboxPhoto() {
  if (!apartment.value) return
  const total = apartment.value.photos.length
  lightboxIndex.value = (lightboxIndex.value + 1) % total
}

// Desktop gallery: one large photo on the left, up to four on the right, in
// a 4x2 grid. The spans depend on how many photos there are so the grid
// never ends up with holes (1 photo fills it, 2 split it, and so on).
const MOSAIC_MAX_PHOTOS = 5

const mosaicPhotos = computed(() => apartment.value?.photos.slice(0, MOSAIC_MAX_PHOTOS) ?? [])

function mosaicClass(index: number, count: number): string {
  if (count === 1) return 'col-span-4 row-span-2'
  if (count === 2) return 'col-span-2 row-span-2'
  if (index === 0) return 'col-span-2 row-span-2'
  if (count === 3) return 'col-span-2'
  if (count === 4) return index === 1 ? 'col-span-2' : 'col-span-1'
  return 'col-span-1'
}

// Arrow keys flip through the photos while the lightbox is open (Escape is
// already handled by the dialog itself).
function onLightboxKeydown(event: KeyboardEvent) {
  if (!isLightboxOpen.value) return
  if (event.key === 'ArrowLeft') showPrevLightboxPhoto()
  if (event.key === 'ArrowRight') showNextLightboxPhoto()
}
onMounted(() => window.addEventListener('keydown', onLightboxKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onLightboxKeydown))

const amenityList = computed(() =>
  AMENITY_TYPES.filter((value) => apartment.value?.amenities.includes(value)),
)

</script>

<template>
  <div class="min-h-screen bg-white">
    <SiteHeader />

    <div class="mx-auto max-w-6xl px-4 pb-28 pt-6 sm:px-6 lg:pb-20">
      <p v-if="notFound" class="py-24 text-center text-neutral-500">
        {{ t('publicApartment.notFound') }}
      </p>

      <template v-else-if="apartment">
        <header>
          <h1 class="font-display text-3xl font-bold text-brand-900 sm:text-4xl">
            {{ apartment.name }}
          </h1>
          <p class="mt-2 flex items-center gap-1.5 text-neutral-500">
            <UIcon name="i-lucide-map-pin" class="size-4 text-sun-500" />
            {{ apartment.city }}, {{ apartment.country }}
          </p>
        </header>

        <!-- Gallery: the photos are the point of this page, so they go first
             and big. Mosaic on desktop, swipeable carousel on mobile. -->
        <section class="mt-6" :aria-label="t('publicApartment.galleryLabel')">
          <template v-if="apartment.photos.length">
            <div
              class="relative hidden h-[26rem] grid-cols-4 grid-rows-2 gap-2 overflow-hidden rounded-3xl md:grid lg:h-[30rem]"
            >
              <button
                v-for="(photo, index) in mosaicPhotos"
                :key="photo"
                type="button"
                class="group relative overflow-hidden focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-500"
                :class="mosaicClass(index, mosaicPhotos.length)"
                @click="openLightbox(index)"
              >
                <img
                  :src="photo"
                  :alt="apartment.name"
                  class="h-full w-full object-cover motion-safe:transition-transform motion-safe:duration-500 motion-safe:group-hover:scale-105"
                />
              </button>

              <UButton
                v-if="apartment.photos.length > 1"
                icon="i-lucide-images"
                color="neutral"
                variant="solid"
                class="absolute bottom-4 right-4 rounded-full bg-white text-neutral-800 shadow-md hover:bg-neutral-100"
                :label="t('publicApartment.viewAllPhotos', { count: apartment.photos.length })"
                @click="openLightbox(0)"
              />
            </div>

            <UCarousel :items="apartment.photos" dots arrows class="w-full md:hidden">
              <template #default="{ item, index }">
                <img
                  :src="item"
                  :alt="apartment.name"
                  class="h-72 w-full cursor-pointer rounded-3xl object-cover"
                  @click="openLightbox(index)"
                />
              </template>
            </UCarousel>
          </template>

          <div
            v-else
            class="flex h-72 w-full items-center justify-center rounded-3xl bg-brand-50 text-brand-300 md:h-[26rem]"
          >
            <UIcon name="i-lucide-image" class="size-12" />
          </div>
        </section>

        <!-- Lightbox: white canvas, the photo framed like a print. Uses the
             #content slot (not #body) so Nuxt UI's own header — the source
             of the hard line across the top — isn't rendered at all; close,
             previous/next and the counter are our own floating controls. -->
        <UModal
          v-model:open="isLightboxOpen"
          fullscreen
          :close="false"
          :title="apartment.name"
          :ui="{ content: 'bg-white' }"
        >
          <template #content="{ close }">
            <div class="flex h-full w-full flex-col bg-white">
              <div class="flex items-center justify-between px-4 py-4 sm:px-8">
                <p class="font-display text-lg font-semibold text-brand-900">
                  {{ apartment.name }}
                </p>
                <div class="flex items-center gap-3">
                  <span class="rounded-full bg-neutral-100 px-3 py-1 text-sm font-medium text-neutral-600">
                    {{ lightboxIndex + 1 }} / {{ apartment.photos.length }}
                  </span>
                  <UButton
                    icon="i-lucide-x"
                    color="neutral"
                    variant="outline"
                    size="lg"
                    class="rounded-full bg-white shadow-sm"
                    :aria-label="t('publicApartment.lightbox.close')"
                    @click="close"
                  />
                </div>
              </div>

              <div class="relative flex min-h-0 flex-1 items-center justify-center px-4 sm:px-20">
                <UButton
                  v-if="apartment.photos.length > 1"
                  icon="i-lucide-chevron-left"
                  color="neutral"
                  variant="outline"
                  size="xl"
                  class="absolute left-3 z-10 rounded-full bg-white shadow-lg sm:left-8"
                  :aria-label="t('publicApartment.lightbox.previous')"
                  @click="showPrevLightboxPhoto"
                />
                <img
                  :src="apartment.photos[lightboxIndex]"
                  :alt="apartment.name"
                  class="max-h-full max-w-full rounded-xl object-contain shadow-2xl shadow-brand-900/10"
                />
                <UButton
                  v-if="apartment.photos.length > 1"
                  icon="i-lucide-chevron-right"
                  color="neutral"
                  variant="outline"
                  size="xl"
                  class="absolute right-3 z-10 rounded-full bg-white shadow-lg sm:right-8"
                  :aria-label="t('publicApartment.lightbox.next')"
                  @click="showNextLightboxPhoto"
                />
              </div>

              <div
                v-if="apartment.photos.length > 1"
                class="flex justify-center gap-2 overflow-x-auto px-4 py-5"
              >
                <button
                  v-for="(photo, index) in apartment.photos"
                  :key="photo"
                  type="button"
                  class="size-16 shrink-0 overflow-hidden rounded-xl ring-offset-2 motion-safe:transition sm:size-20"
                  :class="
                    index === lightboxIndex
                      ? 'ring-2 ring-brand-500'
                      : 'opacity-60 hover:opacity-100'
                  "
                  :aria-label="t('publicApartment.lightbox.goTo', { n: index + 1 })"
                  @click="lightboxIndex = index"
                >
                  <img :src="photo" alt="" class="h-full w-full object-cover" />
                </button>
              </div>
            </div>
          </template>
        </UModal>

        <div class="mt-10 lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-14">
          <div>
            <ul class="flex flex-wrap gap-x-8 gap-y-3 text-neutral-700">
              <li v-if="apartment.bedrooms !== null" class="flex items-center gap-2">
                <UIcon name="i-lucide-bed-double" class="size-5 text-brand-500" />
                {{ t('publicApartment.facts.bedrooms', apartment.bedrooms) }}
              </li>
              <li class="flex items-center gap-2">
                <UIcon name="i-lucide-users" class="size-5 text-brand-500" />
                {{ t('publicApartment.facts.guests', apartment.max_guests) }}
              </li>
            </ul>

            <p
              v-if="apartment.description"
              class="mt-8 max-w-prose text-lg leading-relaxed text-neutral-700"
            >
              {{ apartment.description }}
            </p>

            <section v-if="amenityList.length || apartment.amenities_other" class="mt-10 border-t border-neutral-200 pt-10">
              <h2 class="text-xl font-semibold text-brand-900">
                {{ t('publicApartment.amenitiesTitle') }}
              </h2>
              <ul class="mt-6 grid grid-cols-1 gap-x-8 gap-y-4 sm:grid-cols-2">
                <li v-for="amenity in amenityList" :key="amenity" class="flex items-center gap-3 text-neutral-700">
                  <span class="flex size-10 shrink-0 items-center justify-center rounded-full bg-brand-50">
                    <UIcon :name="AMENITY_ICONS[amenity]" class="size-5 text-brand-600" />
                  </span>
                  {{ t(`amenities.${amenity}`) }}
                </li>
              </ul>
              <p v-if="apartment.amenities_other" class="mt-6 max-w-prose text-neutral-600">
                {{ apartment.amenities_other }}
              </p>
            </section>

            <section class="mt-10 border-t border-neutral-200 pt-10">
              <AvailabilityCalendar :apartment-id="apartment.id" />
            </section>
          </div>

          <aside class="hidden lg:block">
            <div
              class="sticky top-24 rounded-3xl border border-neutral-200 bg-white p-6 shadow-xl shadow-brand-900/5"
            >
              <h2 class="font-display text-xl font-semibold text-brand-900">
                {{ t('publicApartment.booking.title') }}
              </h2>
              <p class="mt-2 text-sm leading-relaxed text-neutral-600">
                {{ t('publicApartment.booking.subtitle') }}
              </p>
              <UButton
                block
                size="xl"
                class="mt-6 rounded-full"
                :label="t('publicApartment.reserveButton')"
                :to="localePath(`/apartamentos/${apartment.id}/reservar`)"
              />
            </div>
          </aside>
        </div>

        <!-- Phones have no room for the sticky card, so the call to action
             stays pinned to the bottom edge instead. -->
        <div
          class="fixed inset-x-0 bottom-0 z-20 border-t border-neutral-200 bg-white/95 p-3 backdrop-blur lg:hidden"
        >
          <UButton
            block
            size="xl"
            class="rounded-full"
            :label="t('publicApartment.reserveButton')"
            :to="localePath(`/apartamentos/${apartment.id}/reservar`)"
          />
        </div>
      </template>
    </div>
  </div>
</template>
