// Shared formatting helpers for the public (guest-facing) pages.

/** Local-time YYYY-MM-DD, matching the dates the API sends and expects.
 *  (Date#toISOString would shift the day for anyone east or west of UTC.) */
export function toIsoDate(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

/** "120 €" for a whole amount, "120,50 €" when there are real cents. The API
 *  always sends a fixed 2-decimal string (Numeric(10, 2) server-side), so
 *  ".00" is the only case worth collapsing. */
export function formatPrice(price: string | number): string {
  const value = Number(price)
  const formatted = Number.isInteger(value) ? String(value) : value.toFixed(2).replace('.', ',')
  return `${formatted} €`
}
