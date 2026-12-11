import { describe, expect, it } from 'vitest'
import {
  commonPrices,
  nightsInRange,
  orderRange,
  priceTiers,
  ruleForDay,
  upcomingRules,
  type RateRule,
} from '../utils/priceCalendar'

function rule(start: string, end: string, price: string, minStay = 1): RateRule {
  return { id: `${start}-${end}`, apartment_id: 'apt-1', start_date: start, end_date: end, price_per_night: price, min_stay: minStay }
}

describe('priceCalendar helpers', () => {
  it('finds the rule covering a day, including both end days', () => {
    const rules = [rule('2026-08-01', '2026-08-10', '100.00')]
    expect(ruleForDay(rules, '2026-08-01')?.price_per_night).toBe('100.00')
    expect(ruleForDay(rules, '2026-08-10')?.price_per_night).toBe('100.00')
    expect(ruleForDay(rules, '2026-08-11')).toBeUndefined()
  })

  it('orders a range whichever end was clicked first and counts its nights', () => {
    expect(orderRange('2026-08-12', '2026-08-10')).toEqual({ start: '2026-08-10', end: '2026-08-12' })
    expect(nightsInRange({ start: '2026-08-10', end: '2026-08-10' })).toBe(1)
    expect(nightsInRange({ start: '2026-08-10', end: '2026-08-12' })).toBe(3)
  })

  it('shades cheapest to dearest, and uses a mid shade when there is a single price', () => {
    const tiers = priceTiers([
      rule('2026-01-01', '2026-01-31', '80.00'),
      rule('2026-02-01', '2026-02-28', '120.00'),
      rule('2026-07-01', '2026-08-31', '200.00'),
    ])
    expect(tiers.get(80)).toBe(0)
    expect(tiers.get(120)).toBe(2)
    expect(tiers.get(200)).toBe(3)
    expect(priceTiers([rule('2026-01-01', '2026-01-31', '90.00')]).get(90)).toBe(1)
  })

  it('drops past rules from the upcoming list', () => {
    const rules = [rule('2026-06-01', '2026-06-30', '90.00'), rule('2026-08-01', '2026-08-31', '150.00')]
    expect(upcomingRules(rules, '2026-07-15').map((r) => r.price_per_night)).toEqual(['150.00'])
  })

  it('suggests the prices covering the most nights first', () => {
    const rules = [
      rule('2026-06-01', '2026-06-10', '90.00'),
      rule('2026-07-01', '2026-08-31', '150.00'),
      rule('2026-09-01', '2026-09-05', '90.00'),
    ]
    expect(commonPrices(rules)).toEqual([150, 90])
  })
})
