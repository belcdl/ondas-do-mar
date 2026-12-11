/**
 * The stay the visitor is looking at (dates + party size), shared across
 * pages: picked once in the home/availability search, it is still there when
 * they open an apartment and start booking, so nobody has to enter the same
 * dates three times. Lives in useState so it survives client-side navigation.
 */
export function useStaySearch() {
  return {
    checkIn: useState<string>('stay-check-in', () => ''),
    checkOut: useState<string>('stay-check-out', () => ''),
    guests: useState<number>('stay-guests', () => 1),
  }
}
