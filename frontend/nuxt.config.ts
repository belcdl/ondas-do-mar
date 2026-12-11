// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: true },

  modules: ['@nuxtjs/i18n', '@nuxt/ui'],

  css: ['~/assets/css/main.css'],

  // The whole design (white surfaces, brand blues) is light-only. Without
  // this, Nuxt UI follows the visitor's OS — and remembers it in their
  // browser — and renders inputs/labels in dark-mode colours on top of our
  // hard-coded light backgrounds. Disabling the colour-mode module outright
  // means no `.dark` class is ever applied.
  ui: { colorMode: false },

  app: {
    head: {
      title: 'Ondas do Mar',
      link: [{ rel: 'icon', type: 'image/jpeg', href: '/logo.jpg' }],
    },
  },

  // Backend's BACKEND_CORS_ORIGINS is locked to http://localhost:5173 — the
  // dev server must stay on this port, not Nuxt's default 3000.
  devServer: {
    port: 5173,
  },

  // Docker Desktop on Windows doesn't reliably forward native filesystem
  // change events (inotify) from the host into the Linux container across
  // the bind mount — Vite's dev server can end up never noticing a file
  // changed on disk, silently serving stale JS until the container is
  // fully restarted. Polling checks file mtimes directly instead of
  // waiting for those events, trading a little CPU for actually picking up
  // every edit.
  vite: {
    server: {
      watch: {
        usePolling: true,
      },
    },
  },

  runtimeConfig: {
    // Server-only (not under `public`, so never shipped to the browser) —
    // overridable via NUXT_API_URL_INTERNAL. Every page that fetches data in
    // a top-level `await` (the home teaser, /apartamentos, the apartment
    // ficha, AvailabilityCalendar) runs that fetch during SSR, i.e. from
    // *inside* the frontend container — "localhost" there is the frontend
    // container itself, not the backend one, so it can never reach it. The
    // backend's Docker Compose service name ("backend", on the internal
    // Docker network) is what actually resolves in that context. See
    // composables/useApi.ts, which picks this or the public URL below
    // depending on where the code is running.
    apiUrlInternal: 'http://backend:8000/api/v1',
    public: {
      // Overridable via the NUXT_PUBLIC_API_URL env var (Nuxt's runtime-config
      // env convention). Not VITE_API_URL — that's a plain-Vite convention
      // Nuxt's runtimeConfig doesn't read automatically. Includes /api/v1 to
      // match the backend's versioned routes (Decision 043) — this fallback
      // only matters if NUXT_PUBLIC_API_URL isn't set at all. Used for every
      // client-side (browser) request, where "localhost" correctly reaches
      // the backend's port published on the host by Docker Compose.
      apiUrl: 'http://localhost:8000/api/v1',
    },
  },

  i18n: {
    // Opt out of @nuxtjs/i18n v9's default `i18n/locales/` layout so
    // locale files can live in the top-level `locales/` dir CLAUDE.md's
    // directory layout calls for.
    restructureDir: false,
    langDir: 'locales/',
    locales: [
      { code: 'es', language: 'es', name: 'Español', file: 'es.json' },
      { code: 'en', language: 'en', name: 'English', file: 'en.json' },
    ],
    defaultLocale: 'es',
    // prefix_except_default (not no_prefix): each locale must resolve to a
    // distinct URL (/ vs /en/...) so Google can index them separately —
    // no_prefix serves every locale at the same URL, which is unindexable
    // per-language and would have meant reworking every internal link later.
    strategy: 'prefix_except_default',
    bundle: {
      optimizeTranslationDirective: false,
    },
  },
})
