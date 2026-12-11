import { mountSuspended } from '@nuxt/test-utils/runtime'
import { describe, expect, it } from 'vitest'
import DateRangeField from '../components/DateRangeField.vue'

function isoIn(days: number): string {
  const d = new Date()
  d.setDate(d.getDate() + days)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

describe('DateRangeField component', () => {
  it('keeps the arrival date once picked and fills the departure with the second tap', async () => {
    const component = await mountSuspended(DateRangeField)
    const arrival = isoIn(10)
    const departure = isoIn(14)

    component.setupState.onDayClick(arrival)
    expect(component.setupState.checkIn.value).toBe(arrival)
    expect(component.setupState.checkOut.value).toBe('')

    component.setupState.onDayClick(departure)
    expect(component.setupState.checkIn.value).toBe(arrival)
    expect(component.setupState.checkOut.value).toBe(departure)
  })

  it('restarts from the new day when the second tap is not after the arrival; ignores past days', async () => {
    const component = await mountSuspended(DateRangeField)

    component.setupState.onDayClick(isoIn(-3)) // past
    expect(component.setupState.checkIn.value).toBe('')

    component.setupState.onDayClick(isoIn(10))
    component.setupState.onDayClick(isoIn(5)) // earlier than the arrival
    expect(component.setupState.checkIn.value).toBe(isoIn(5))
    expect(component.setupState.checkOut.value).toBe('')
  })
})
