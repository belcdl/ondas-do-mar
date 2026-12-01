<script setup lang="ts">
const api = useApi()
const { t } = useI18n()

useSeoMeta({ title: () => t('forgotPassword.title'), robots: 'noindex' })

const email = ref('')
const isSubmitting = ref(false)
const sent = ref(false)
const hasError = ref(false)

async function onSubmit() {
  hasError.value = false
  isSubmitting.value = true
  try {
    await api('/auth/forgot-password', { method: 'POST', body: { email: email.value } })
    sent.value = true
  } catch {
    hasError.value = true
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div class="min-h-screen flex flex-col items-center justify-center gap-8 bg-neutral-50 px-4">
    <div class="absolute top-4 right-4">
      <LocaleSwitcher />
    </div>

    <AppLogo :height="72" />

    <UCard class="w-full max-w-sm" :ui="{ body: 'flex flex-col gap-5' }">
      <h1 class="text-center text-xl font-semibold text-neutral-800">
        {{ t('forgotPassword.title') }}
      </h1>

      <UAlert v-if="sent" color="success" variant="soft" :title="t('forgotPassword.sent')" role="status" />

      <form v-else class="flex flex-col gap-4" @submit.prevent="onSubmit">
        <p class="text-sm text-neutral-600">{{ t('forgotPassword.intro') }}</p>

        <UFormField :label="t('forgotPassword.email')" required>
          <UInput
            v-model="email"
            type="email"
            autocomplete="email"
            required
            icon="i-lucide-mail"
            class="w-full"
          />
        </UFormField>

        <UAlert v-if="hasError" color="error" variant="soft" :title="t('forgotPassword.error')" role="alert" />

        <UButton type="submit" block size="lg" :loading="isSubmitting" :label="t('forgotPassword.submit')" />
      </form>

      <NuxtLinkLocale
        to="/login"
        class="rounded text-center text-sm text-brand-700 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-500"
      >
        {{ t('forgotPassword.back') }}
      </NuxtLinkLocale>
    </UCard>
  </div>
</template>
