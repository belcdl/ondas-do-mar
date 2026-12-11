<script setup lang="ts">
// The apartments list is the panel's home (the old placeholder promised
// features that now live behind each apartment card).
const localePath = useLocalePath()
await navigateTo(localePath('/panel/apartments'), { replace: true })
</script>

<template>
  <div />
</template>
