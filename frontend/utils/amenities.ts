// Mirrors app/models/apartment.py's AmenityType enum values. Shared between
// the owner panel's apartment form and the public apartment listing so the
// list of amenities only lives in one place.
export const AMENITY_TYPES = [
  'wifi',
  'electric_heating',
  'fan',
  'tv',
  'equipped_kitchen',
  'microwave',
  'toaster',
  'dishwasher',
  'coffee_maker',
  'hair_dryer',
  'terrace',
  'elevator',
  'pets_allowed',
  'no_smoking',
  'shared_laundry',
] as const

export type AmenityType = (typeof AMENITY_TYPES)[number]

// Lucide icon per amenity, for the public apartment page. Typed as a full
// Record so adding a value to AMENITY_TYPES without an icon fails the
// typecheck instead of silently rendering a gap.
export const AMENITY_ICONS: Record<AmenityType, string> = {
  wifi: 'i-lucide-wifi',
  electric_heating: 'i-lucide-heater',
  fan: 'i-lucide-fan',
  tv: 'i-lucide-tv',
  equipped_kitchen: 'i-lucide-chef-hat',
  microwave: 'i-lucide-microwave',
  toaster: 'i-lucide-sandwich',
  dishwasher: 'i-lucide-utensils',
  coffee_maker: 'i-lucide-coffee',
  hair_dryer: 'i-lucide-wind',
  terrace: 'i-lucide-sun',
  elevator: 'i-lucide-arrow-up-down',
  pets_allowed: 'i-lucide-paw-print',
  no_smoking: 'i-lucide-cigarette-off',
  shared_laundry: 'i-lucide-washing-machine',
}
