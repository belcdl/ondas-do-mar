<script setup lang="ts">
import { toIsoDate } from '~/utils/format'

definePageMeta({ middleware: 'auth' })

interface Apartment {
  id: string
  owner_id: string
  name: string
  address_line: string
  city: string
  postal_code: string | null
  country: string
  description: string | null
  bedrooms: number | null
  max_guests: number
  amenities: string[]
  amenities_other: string | null
  check_in_instructions: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

interface ApartmentFormState {
  name: string
  address_line: string
  city: string
  postal_code: string | null
  country: string
  description: string | null
  bedrooms: number | null
  max_guests: number | null
  amenities: string[]
  amenities_other: string | null
  check_in_instructions: string | null
}

const api = useApi()
const { t } = useI18n()
const localePath = useLocalePath()
const toast = useToast()
const { fetchOwner } = useOwner()

// No linked Owner (an admin, or a not-yet-linked owner-role user) — both
// real possibilities per app/api/deps.py's get_current_owner_or_none.
const owner = await fetchOwner()

function errorDetail(error: unknown): string | undefined {
  const data = (error as { data?: { detail?: unknown } } | undefined)?.data
  return typeof data?.detail === 'string' ? data.detail : undefined
}

const apartments = ref<Apartment[]>([])
const showInactive = ref(false)
const isLoadingApartments = ref(false)

async function loadApartments() {
  isLoadingApartments.value = true
  try {
    // GET /apartments is already scoped server-side to the caller's own
    // apartments for an owner-role user (see api/apartments.py's
    // list_apartments) — no client-side filtering needed here.
    apartments.value = await api<Apartment[]>('/apartments', {
      query: { include_inactive: showInactive.value },
    })
  } catch (error) {
    toast.add({
      title: t('panelApartments.toast.loadError'),
      description: errorDetail(error),
      color: 'error',
    })
  } finally {
    isLoadingApartments.value = false
  }
}

// What a card shows beyond the apartment itself: its first photo, and whether
// it has any price still ahead (without one, guests can't book it). One small
// request each; a failure just leaves that card without the extra.
interface CardExtras {
  photo: string | null
  hasUpcomingPrices: boolean
}
const extras = ref<Record<string, CardExtras>>({})

async function loadExtras() {
  const todayIso = toIsoDate(new Date())
  const entries = await Promise.all(
    apartments.value.map(async (apartment): Promise<[string, CardExtras]> => {
      const [photos, rules] = await Promise.all([
        api<{ url: string }[]>(`/apartments/${apartment.id}/photos`).catch(() => []),
        api<{ end_date: string }[]>(`/apartments/${apartment.id}/rate-rules`).catch(() => null),
      ])
      return [
        apartment.id,
        {
          photo: photos?.[0]?.url ?? null,
          // Unknown (request failed) counts as fine: don't warn on a guess.
          hasUpcomingPrices: rules === null || (rules ?? []).some((rule) => rule.end_date >= todayIso),
        },
      ]
    }),
  )
  extras.value = Object.fromEntries(entries)
}

if (owner) {
  await loadApartments()
  await loadExtras()
}

watch(showInactive, async () => {
  if (owner) {
    await loadApartments()
    await loadExtras()
  }
})

function emptyForm(): ApartmentFormState {
  return {
    name: '',
    address_line: '',
    city: '',
    postal_code: null,
    country: '',
    description: null,
    bedrooms: null,
    max_guests: 4,
    amenities: [],
    amenities_other: null,
    check_in_instructions: null,
  }
}

const isFormOpen = ref(false)
const formMode = ref<'create' | 'edit'>('create')
const editingApartmentId = ref<string | null>(null)
const isSubmittingForm = ref(false)
const form = reactive<ApartmentFormState>(emptyForm())

function openCreateForm() {
  formMode.value = 'create'
  editingApartmentId.value = null
  Object.assign(form, emptyForm())
  isFormOpen.value = true
}

function openEditForm(apartment: Apartment) {
  formMode.value = 'edit'
  editingApartmentId.value = apartment.id
  Object.assign(form, {
    name: apartment.name,
    address_line: apartment.address_line,
    city: apartment.city,
    postal_code: apartment.postal_code,
    country: apartment.country,
    description: apartment.description,
    bedrooms: apartment.bedrooms,
    max_guests: apartment.max_guests,
    amenities: [...apartment.amenities],
    amenities_other: apartment.amenities_other,
    check_in_instructions: apartment.check_in_instructions,
  })
  isFormOpen.value = true
}

function toggleAmenity(amenity: string, checked: boolean | 'indeterminate') {
  if (checked === true) {
    if (!form.amenities.includes(amenity)) form.amenities.push(amenity)
  } else {
    form.amenities = form.amenities.filter((value) => value !== amenity)
  }
}

async function onSubmitForm() {
  // The API rejects an owner creating/editing an apartment for anyone but
  // themselves (authorize_owner_match in deps.py) — owner_id always comes
  // from the logged-in owner's own profile, never from the form.
  if (!owner) return

  isSubmittingForm.value = true
  try {
    if (formMode.value === 'create') {
      await api('/apartments', {
        method: 'POST',
        body: { ...form, owner_id: owner.id },
      })
      toast.add({ title: t('panelApartments.toast.createSuccess'), color: 'success' })
    } else if (editingApartmentId.value) {
      await api(`/apartments/${editingApartmentId.value}`, {
        method: 'PATCH',
        body: { ...form },
      })
      toast.add({ title: t('panelApartments.toast.updateSuccess'), color: 'success' })
    }
    isFormOpen.value = false
    await loadApartments()
  } catch (error) {
    toast.add({
      title:
        formMode.value === 'create'
          ? t('panelApartments.toast.createError')
          : t('panelApartments.toast.updateError'),
      description: errorDetail(error),
      color: 'error',
    })
  } finally {
    isSubmittingForm.value = false
  }
}

const isConfirmOpen = ref(false)
const apartmentPendingDeactivation = ref<Apartment | null>(null)
const isDeactivating = ref(false)

function askDeactivate(apartment: Apartment) {
  apartmentPendingDeactivation.value = apartment
  isConfirmOpen.value = true
}

async function confirmDeactivate() {
  if (!apartmentPendingDeactivation.value) return

  isDeactivating.value = true
  try {
    await api(`/apartments/${apartmentPendingDeactivation.value.id}/deactivate`, {
      method: 'POST',
    })
    toast.add({ title: t('panelApartments.toast.deactivateSuccess'), color: 'success' })
    isConfirmOpen.value = false
    await loadApartments()
  } catch (error) {
    toast.add({
      title: t('panelApartments.toast.deactivateError'),
      description: errorDetail(error),
      color: 'error',
    })
  } finally {
    isDeactivating.value = false
  }
}
</script>

<template>
  <div>
    <h2 class="font-display text-2xl font-bold text-brand-900">{{ t('panelApartments.title') }}</h2>

    <p v-if="!owner" class="mt-4 text-neutral-500">{{ t('panelApartments.noLinkedOwner') }}</p>

    <template v-else>
      <div class="flex items-center justify-between gap-4 py-4">
        <UCheckbox v-model="showInactive" :label="t('panelApartments.showInactive')" />
        <UButton :label="t('panelApartments.newApartment')" @click="openCreateForm" />
      </div>

      <p v-if="!apartments.length && !isLoadingApartments" class="py-12 text-center text-neutral-500">
        {{ t('panelApartments.empty') }}
      </p>

      <ul v-else class="grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
        <li
          v-for="apartment in apartments"
          :key="apartment.id"
          class="flex flex-col overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-sm"
          :class="{ 'opacity-70': !apartment.is_active }"
        >
          <div class="relative aspect-[16/10] bg-brand-50">
            <img
              v-if="extras[apartment.id]?.photo"
              :src="extras[apartment.id]!.photo!"
              alt=""
              class="size-full object-cover"
            />
            <div v-else class="flex size-full items-center justify-center text-brand-300">
              <UIcon name="i-lucide-image" class="size-10" />
            </div>
            <UBadge
              class="absolute left-3 top-3 rounded-full"
              :color="apartment.is_active ? 'success' : 'neutral'"
              variant="solid"
              :label="
                apartment.is_active
                  ? t('panelApartments.status.active')
                  : t('panelApartments.status.inactive')
              "
            />
          </div>

          <div class="flex flex-1 flex-col gap-3 p-5">
            <div>
              <h3 class="font-display text-xl font-semibold leading-tight text-brand-900">
                {{ apartment.name }}
              </h3>
              <p class="text-sm text-neutral-500">
                {{ apartment.city }} ·
                {{ t('panelApartments.card.guests', apartment.max_guests) }}
                <template v-if="apartment.bedrooms !== null">
                  · {{ t('panelApartments.card.bedrooms', apartment.bedrooms) }}
                </template>
              </p>
            </div>

            <NuxtLink
              v-if="apartment.is_active && extras[apartment.id] && !extras[apartment.id]!.hasUpcomingPrices"
              :to="localePath(`/panel/apartments/${apartment.id}/rate-rules`)"
              class="flex items-center gap-2 rounded-2xl bg-sun-50 px-3 py-2 text-sm text-sun-900 hover:bg-sun-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sun-500"
            >
              <UIcon name="i-lucide-triangle-alert" class="size-4 shrink-0" />
              {{ t('panelApartments.card.noPrices') }}
            </NuxtLink>

            <div class="mt-auto flex flex-wrap items-center gap-2 pt-2">
              <UButton
                size="sm"
                class="rounded-full"
                icon="i-lucide-euro"
                :label="t('apartmentTabs.rate-rules')"
                :to="localePath(`/panel/apartments/${apartment.id}/rate-rules`)"
              />
              <UButton
                size="sm"
                class="rounded-full"
                variant="soft"
                icon="i-lucide-calendar-days"
                :label="t('apartmentTabs.calendar')"
                :to="localePath(`/panel/apartments/${apartment.id}/calendar`)"
              />
              <UDropdownMenu
                :items="[
                  [
                    { label: t('panelApartments.actions.photos'), icon: 'i-lucide-image', to: localePath(`/panel/apartments/${apartment.id}/photos`) },
                    { label: t('panelApartments.actions.ical'), icon: 'i-lucide-refresh-cw', to: localePath(`/panel/apartments/${apartment.id}/ical`) },
                    { label: t('panelApartments.actions.edit'), icon: 'i-lucide-pencil', onSelect: () => openEditForm(apartment) },
                  ],
                  apartment.is_active
                    ? [{ label: t('panelApartments.actions.deactivate'), icon: 'i-lucide-power', color: 'error', onSelect: () => askDeactivate(apartment) }]
                    : [],
                ]"
              >
                <UButton
                  size="sm"
                  class="ml-auto rounded-full"
                  variant="ghost"
                  color="neutral"
                  icon="i-lucide-ellipsis"
                  :aria-label="t('panelApartments.card.more')"
                />
              </UDropdownMenu>
            </div>
          </div>
        </li>
      </ul>

      <UModal
        v-model:open="isFormOpen"
        :title="formMode === 'create' ? t('panelApartments.form.createTitle') : t('panelApartments.form.editTitle')"
      >
        <template #body>
          <form id="apartment-form" class="flex flex-col gap-4" @submit.prevent="onSubmitForm">
            <UFormField :label="t('panelApartments.form.name')" required>
              <UInput v-model="form.name" required class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.addressLine')" required>
              <UInput v-model="form.address_line" required class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.city')" required>
              <UInput v-model="form.city" required class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.postalCode')">
              <UInput v-model="form.postal_code" class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.country')" required>
              <UInput v-model="form.country" required class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.description')">
              <UTextarea v-model="form.description" :rows="3" class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.bedrooms')">
              <UInputNumber v-model="form.bedrooms" :min="0" class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.maxGuests')">
              <UInputNumber v-model="form.max_guests" :min="1" class="w-full" />
            </UFormField>
            <UFormField :label="t('panelApartments.form.amenities')">
              <div class="grid grid-cols-2 gap-2">
                <UCheckbox
                  v-for="amenity in AMENITY_TYPES"
                  :key="amenity"
                  :model-value="form.amenities.includes(amenity)"
                  :label="t(`amenities.${amenity}`)"
                  @update:model-value="toggleAmenity(amenity, $event)"
                />
              </div>
            </UFormField>
            <UFormField :label="t('panelApartments.amenitiesOther.label')">
              <UTextarea
                v-model="form.amenities_other"
                :rows="2"
                :placeholder="t('panelApartments.amenitiesOther.placeholder')"
                class="w-full"
              />
            </UFormField>
            <UFormField :label="t('panelApartments.checkInInstructions.label')">
              <UTextarea
                v-model="form.check_in_instructions"
                :rows="3"
                :placeholder="t('panelApartments.checkInInstructions.placeholder')"
                class="w-full"
              />
            </UFormField>
          </form>
        </template>
        <template #footer="{ close }">
          <UButton variant="ghost" :label="t('panelApartments.form.cancel')" @click="close" />
          <UButton
            type="submit"
            form="apartment-form"
            :label="t('panelApartments.form.submit')"
            :loading="isSubmittingForm"
          />
        </template>
      </UModal>

      <UModal v-model:open="isConfirmOpen" :title="t('panelApartments.deactivateConfirm.title')">
        <template #body>
          <p>
            {{
              t('panelApartments.deactivateConfirm.message', {
                name: apartmentPendingDeactivation?.name ?? '',
              })
            }}
          </p>
        </template>
        <template #footer="{ close }">
          <UButton
            variant="ghost"
            :label="t('panelApartments.deactivateConfirm.cancel')"
            @click="close"
          />
          <UButton
            color="error"
            :label="t('panelApartments.deactivateConfirm.confirm')"
            :loading="isDeactivating"
            @click="confirmDeactivate"
          />
        </template>
      </UModal>
    </template>
  </div>
</template>
