<template>
  <main class="login-page">
    <section class="login-card">
      <div class="brand">
        <span class="brand-mark">
          <AppIcon name="leaf" :size="20" :stroke-width="1.8" />
        </span>
        <div>
          <div class="brand-name">folio</div>
          <div class="brand-sub">专利管理工作台</div>
        </div>
      </div>

      <h1>欢迎回来</h1>
      <p class="welcome">登录后继续管理专利案件、期限与复核事项。</p>

      <label class="field">
        <span>账号</span>
        <input v-model="username" type="text" placeholder="请输入账号" autocomplete="username" />
      </label>
      <label class="field">
        <span>密码</span>
        <input
          v-model="password"
          type="password"
          placeholder="请输入密码"
          autocomplete="current-password"
        />
      </label>

      <p v-if="error" class="error">{{ error }}</p>

      <button class="btn btn-primary login-btn" type="button" :disabled="submitting" @click="enter">
        {{ submitting ? "登录中…" : "进入工作台" }}
      </button>

      <p class="login-foot">
        账号由管理员在「人员管理」中创建，忘记密码请联系管理员重置。
      </p>
    </section>
  </main>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import AppIcon from "@/components/AppIcon.vue";
import { useSessionStore } from "@/stores/session";

const router = useRouter();
const session = useSessionStore();
const username = ref("");
const password = ref("");
const error = ref("");
const submitting = ref(false);

async function enter() {
  if (!username.value.trim() || !password.value) {
    error.value = "请输入账号和密码";
    return;
  }
  submitting.value = true;
  error.value = "";
  try {
    await session.login(username.value.trim(), password.value);
    router.replace("/dashboard");
  } catch (e) {
    error.value = e instanceof Error ? e.message : "登录失败，请重试";
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.login-page {
  display: grid;
  min-height: 100vh;
  padding: 24px;
  background: var(--bg);
  place-items: center;
}

.login-card {
  width: min(420px, 100%);
  padding: 34px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: var(--surface);
  box-shadow: 0 20px 60px rgba(29, 33, 30, 0.06);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 28px;
}

.brand-mark {
  display: grid;
  width: 38px;
  height: 38px;
  border-radius: 11px;
  background: var(--primary);
  color: #fff;
  place-items: center;
}

.brand-name {
  font-size: var(--fs-xl);
  font-weight: 700;
  letter-spacing: -0.4px;
}

.brand-sub {
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  letter-spacing: 0.5px;
}

h1 {
  font-size: var(--fs-2xl);
  font-weight: 700;
}

.welcome {
  margin-top: 8px;
  margin-bottom: 24px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-bottom: 16px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.field input {
  height: 42px;
  padding: 0 13px;
  border: 1px solid var(--line);
  border-radius: 10px;
  outline: 0;
  background: var(--surface-soft);
  font-size: var(--fs-sm);
}

.field input:focus {
  border-color: #b7cdbb;
  background: var(--surface);
}

.login-btn {
  width: 100%;
  height: 44px;
  margin-top: 8px;
}

.error {
  margin: -6px 0 12px;
  padding: 9px 11px;
  border-radius: 8px;
  background: #fdf0ed;
  color: #b4503c;
  font-size: var(--fs-xs);
}

.login-foot {
  margin: 18px 0 0;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.6;
  text-align: center;
}
</style>
