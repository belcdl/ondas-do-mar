<script setup lang="ts">
const api = useApi()
const route = useRoute()
const { t } = useI18n()
const localePath = useLocalePath()

useSeoMeta({ title: () => t('resetPassword.title'), robots: 'noindex' })

const token = typeof route.query.token === 'string' ? route.query.token : ''

const password = ref('')
const confirm = ref('')
const isSubmitting = ref(false)
const errorMessage = ref('')
const done = ref(false)

async function onSubmit() {
  errorMessage.value = ''
  if (password.value !== confirm.value) {
    errorMessage.value = t('resetPassword.mismatch')
    return
  }
  isSubmitting.value = true
  try {
    await api('/auth/reset-password', {
      method: 'POST',
      body: { token, new_password: password.value },
    })
    done.value = true
  } catch (error) {
    const status = (error as { status?: number }).status
    errorMessage.value = status === 422 ? t('resetPassword.weak') : t('resetPassword.invalidLink')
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
        {{ t('resetPassword.title') }}
      </h1>

      <template v-if="done">
        <UAlert color="success" variant="soft" :title="t('resetPassword.done')" role="status" />
        <UButton :to="localePath('/login')" block size="lg" :label="t('resetPassword.toLogin')" />
      </template>

      <template v-else-if="!token">
        <UAlert color="error" variant="soft" :title="t('resetPassword.invalidLink')" role="alert" />
        <UButton :to="localePath('/forgot-password')" block variant="outline" :label="t('resetPassword.requestNew')" />
      </template>

      <form v-else class="flex flex-col gap-4" @submit.prevent="onSubmit">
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

        <UFormField :label="t('resetPassword.confirm')" required>
          <UInput
            v-model="confirm"
            type="password"
            autocomplete="new-password"
            required
            icon="i-lucide-lock"
            class="w-full"
          />
        </UFormField>

        <UAlert v-if="errorMessage" color="error" variant="soft" :title="errorMessage" role="alert" />
        <UButton
          v-if="errorMessage === t('resetPassword.invalidLink')"
          :to="localePath('/forgot-password')"
          block
          variant="outline"
          :label="t('resetPassword.requestNew')"
        />

        <UButton type="submit" block size="lg" :loading="isSubmitting" :label="t('resetPassword.submit')" />
      </form>
    </UCard>
  </div>
</template>
