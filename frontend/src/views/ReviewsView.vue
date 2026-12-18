<template>
  <div class="page redirect-hint">
    <p>正在跳转到待办中心…</p>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from "vue";
import { useRouter } from "vue-router";

const router = useRouter();
onMounted(() => {
  router.replace({ path: "/todos" });
});
</script>

<style scoped>
.redirect-hint {
  padding: 40px 0;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  text-align: center;
}
</style>
