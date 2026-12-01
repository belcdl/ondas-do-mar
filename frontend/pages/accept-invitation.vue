<script setup lang="ts">
interface TokenResponse {
  access_token: string
}

const api = useApi()
const route = useRoute()
const authToken = useAuthToken()
const { t } = useI18n()
const localePath = useLocalePath()

useSeoMeta({ title: () => t('acceptInvitation.title'), robots: 'noindex' })

const token = typeof route.query.token === 'string' ? route.query.token : ''

const fullName = ref('')
const password = ref('')
const isSubmitting = ref(false)
const errorMessage = ref('')

async function onSubmit() {
  errorMessage.value = ''
  isSubmitting.value = true
  try {
    const response = await api<TokenResponse>('/auth/accept-invitation', {
      method: 'POST',
      body: { token, password: password.value, full_name: fullName.value },
    })
    // The backend logs the new owner in straight away.
    authToken.value = response.access_token
    await navigateTo(localePath('/panel'))
  } catch (error) {
    const status = (error as { status?: number }).status
    errorMessage.value = status === 422 ? t('acceptInvitation.weak') : t('acceptInvitation.invalid')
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
        {{ t('acceptInvitation.title') }}
      </h1>

      <UAlert v-if="!token" color="error" variant="soft" :title="t('acceptInvitation.missingToken')" role="alert" />

      <form v-else class="flex flex-col gap-4" @submit.prevent="onSubmit">
        <p class="text-sm text-neutral-600">{{ t('acceptInvitation.intro') }}</p>

        <UFormField :label="t('acceptInvitation.fullName')" required>
          <UInput v-model="fullName" required autocomplete="name" icon="i-lucide-user" class="w-full" />
        </UFormField>

        <UFormField :label="t('resetPassword.password')" :help="t('resetPassword.hint')" required>
          <UInput
            v-model="password"
            type="password"
            autocomplete="new-password"
            required
            icon="i-lucide-lock"
            class="w-full"
          />
        </UFormField>

        <UAlert v-if="errorMessage" color="error" variant="soft" :title="errorMessage" role="alert" />

        <UButton type="submit" block size="lg" :loading="isSubmitting" :label="t('acceptInvitation.submit')" />
      </form>
    </UCard>
  </div>
</template>
