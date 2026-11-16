/**
 * Every backend call in this app goes through this composable — no ad-hoc
 * $fetch/fetch calls in page/component code (see CLAUDE.md conventions).
 */
export function useApi() {
  const config = useRuntimeConfig()
  const token = useAuthToken()

  // Server-side (SSR, e.g. a page's top-level `await`) runs inside the
  // frontend container and must reach the backend over the internal Docker
  // network (config.apiUrlInternal, "http://backend:8000/..."); client-side
  // (the browser, on the host machine) uses the publicly published port
  // instead (config.public.apiUrl, "http://localhost:8000/..."). See
  // nuxt.config.ts's runtimeConfig for why these have to differ.
  const baseURL = import.meta.server ? config.apiUrlInternal : config.public.apiUrl

  return $fetch.create({
    baseURL,
    onRequest({ options }) {
      if (token.value) {
        const headers = new Headers(options.headers as HeadersInit | undefined)
        headers.set('Authorization', `Bearer ${token.value}`)
        options.headers = headers
      }
    },
  })
}
