// Pure helpers behind the owner's price calendar (components/PriceCalendar.vue).
// Kept free of Vue/Nuxt so the rules can be unit-tested directly.

export interface RateRule {
  id: string
  apartment_id: string
  start_date: string
  end_date: string
  price_per_night: string
  min_stay: number
}

export interface DateRange {
  start: string
  end: string
}

/** Rate rule covering `iso` (both ends of a rule are priced nights). */
export function ruleForDay(rules: RateRule[], iso: string): RateRule | undefined {
  return rules.find((rule) => iso >= rule.start_date && iso <= rule.end_date)
}

/** Orders two picked days into a range, whichever was clicked first. */
export function orderRange(a: string, b: string): DateRange {
  return a <= b ? { start: a, end: b } : { start: b, end: a }
}

/** Nights in an inclusive range of days. */
export function nightsInRange(range: DateRange): number {
  const start = new Date(`${range.start}T00:00:00`)
  const end = new Date(`${range.end}T00:00:00`)
  return Math.round((end.getTime() - start.getTime()) / 86_400_000) + 1
}

export const PRICE_TIER_COUNT = 4

/**
 * Maps each distinct price to a shade 0..3 (cheapest → dearest), so seasons
 * read at a glance: the same price always gets the same colour, and the
 * dearest weeks look darkest. The exact amount is still printed in every
 * day cell — colour only groups, it never carries the value alone.
 */
export function priceTiers(rules: RateRule[]): Map<number, number> {
  const prices = [...new Set(rules.map((rule) => Number(rule.price_per_night)))].sort((a, b) => a - b)
  const tiers = new Map<number, number>()
  prices.forEach((price, index) => {
    tiers.set(
      price,
      prices.length === 1 ? 1 : Math.round((index * (PRICE_TIER_COUNT - 1)) / (prices.length - 1)),
    )
  })
  return tiers
}

/** Rules that still matter (not entirely in the past), earliest first. */
export function upcomingRules(rules: RateRule[], todayIso: string): RateRule[] {
  return rules
    .filter((rule) => rule.end_date >= todayIso)
    .sort((a, b) => a.start_date.localeCompare(b.start_date))
}

/** Distinct prices already in use, most used (by nights) first — offered as
 *  one-tap suggestions so repeating a price never means retyping it. */
export function commonPrices(rules: RateRule[], limit = 4): number[] {
  const nightsByPrice = new Map<number, number>()
  for (const rule of rules) {
    const price = Number(rule.price_per_night)
    nightsByPrice.set(price, (nightsByPrice.get(price) ?? 0) + nightsInRange({ start: rule.start_date, end: rule.end_date }))
  }
  return [...nightsByPrice.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([price]) => price)
}
