<template>
  <main class="login-page">
    <div class="login-shell">
      <!-- 左侧品牌与产品预览 -->
      <section class="login-showcase" aria-hidden="true">
        <div class="showcase-brand">
          <span class="showcase-mark">
            <AppIcon name="leaf" :size="21" :stroke-width="1.8" />
          </span>
          <div>
            <div class="showcase-name">folio</div>
            <div class="showcase-sub">专利管理工作台</div>
          </div>
        </div>

        <div class="showcase-copy">
          <span class="showcase-eyebrow">Patent Workspace</span>
          <h1>让每一件专利<br />都按节奏推进。</h1>
          <p>
            从案件撰写、提交跟进到期限提醒与复核待办，在一个安静而有序的工作台里完成。
          </p>
        </div>

        <div class="showcase-stage">
          <div class="stage-card stage-main">
            <div class="stage-head">
              <span class="stage-dot"></span>
              <span>案件全周期管理</span>
              <span class="stage-pill">清晰可控</span>
            </div>
            <div class="stage-title">从撰写到授权，每个阶段清晰可见</div>
            <ol class="stage-steps" aria-hidden="true">
              <li class="step is-done">
                <span class="step-mark">
                  <AppIcon name="check" :size="9" :stroke-width="2.6" />
                </span>
                <span class="step-label">撰写</span>
              </li>
              <li class="step is-done">
                <span class="step-mark">
                  <AppIcon name="check" :size="9" :stroke-width="2.6" />
                </span>
                <span class="step-label">审核</span>
              </li>
              <li class="step is-done">
                <span class="step-mark">
                  <AppIcon name="check" :size="9" :stroke-width="2.6" />
                </span>
                <span class="step-label">提交</span>
              </li>
              <li class="step is-current">
                <span class="step-mark"></span>
                <span class="step-label">受理</span>
              </li>
              <li class="step">
                <span class="step-mark"></span>
                <span class="step-label">授权</span>
              </li>
            </ol>
          </div>

          <div class="stage-floats">
            <div class="stage-card stage-float">
              <span class="float-icon green">
                <AppIcon name="review" :size="14" />
              </span>
              <div class="float-text">
                <div class="float-label">复核待办</div>
                <div class="float-value">复核要点逐项确认</div>
              </div>
            </div>

            <div class="stage-card stage-float">
              <span class="float-icon amber">
                <AppIcon name="clock" :size="14" />
              </span>
              <div class="float-text">
                <div class="float-label">期限提醒</div>
                <div class="float-value">到期前自动预警</div>
              </div>
            </div>
          </div>
        </div>

        <div class="showcase-foot">
          <span>案件管理</span>
          <i></i>
          <span>期限预警</span>
          <i></i>
          <span>复核协作</span>
        </div>
      </section>

      <!-- 右侧登录表单 -->
      <section class="login-panel">
        <form class="login-card" @submit.prevent="enter">
          <div class="mobile-brand">
            <span class="showcase-mark">
              <AppIcon name="leaf" :size="19" :stroke-width="1.8" />
            </span>
            <div>
              <div class="mobile-brand-name">folio</div>
              <div class="mobile-brand-sub">专利管理工作台</div>
            </div>
          </div>

          <div class="panel-head">
            <span class="eyebrow">账号登录</span>
            <h2>欢迎回来</h2>
            <p>登录后继续管理专利案件、期限与复核事项。</p>
          </div>

          <label class="field">
            <span class="field-label">账号</span>
            <span class="field-box">
              <AppIcon name="user" :size="16" class="field-icon" />
              <input
                v-model="username"
                type="text"
                name="username"
                placeholder="请输入账号"
                autocomplete="username"
              />
            </span>
          </label>

          <label class="field">
            <span class="field-label">
              <span>密码</span>
              <span v-if="capsLock" class="caps-hint">大写锁定已开启</span>
            </span>
            <span class="field-box">
              <AppIcon name="lock" :size="16" class="field-icon" />
              <input
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                name="password"
                placeholder="请输入密码"
                autocomplete="current-password"
                @keydown="checkCaps"
                @keyup="checkCaps"
                @blur="capsLock = false"
              />
              <button
                class="toggle-pwd"
                type="button"
                :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                :aria-pressed="showPassword"
                @click="showPassword = !showPassword"
              >
                <AppIcon name="eye" :size="16" />
              </button>
            </span>
          </label>

          <p v-if="error" class="error" role="alert">
            <AppIcon name="info" :size="14" />
            <span>{{ error }}</span>
          </p>

          <button
            class="btn btn-primary login-btn"
            type="submit"
            :disabled="submitting"
          >
            <span v-if="submitting" class="spinner" aria-hidden="true"></span>
            <span>{{ submitting ? "登录中…" : "进入工作台" }}</span>
            <AppIcon v-if="!submitting" name="arrow-right" :size="15" />
          </button>

          <template v-if="dingtalkEnabled">
            <div class="login-divider"><span>或</span></div>
            <button
              class="dingtalk-btn"
              type="button"
              :disabled="dingtalkLoading"
              @click="enterDingtalk"
            >
              <AppIcon name="link" :size="15" />
              <span>{{ dingtalkLoading ? "正在跳转钉钉…" : "使用钉钉扫码登录" }}</span>
            </button>
          </template>

          <p class="login-foot">
            <AppIcon name="info" :size="13" class="foot-icon" />
            <span>
              账号由管理员在「人员管理」中创建，忘记密码请联系管理员重置。
            </span>
          </p>
        </form>

        <p class="copyright">folio · 内部工作台</p>
      </section>
    </div>
  </main>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import AppIcon from "@/components/AppIcon.vue";
import { authApi } from "@/api/client";
import { useSessionStore } from "@/stores/session";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const username = ref("");
const password = ref("");
const showPassword = ref(false);
const capsLock = ref(false);
const error = ref("");
const submitting = ref(false);
const dingtalkEnabled = ref(false);
const dingtalkLoading = ref(false);

const DINGTALK_ERRORS: Record<string, string> = {
  unbound: "该钉钉账号尚未绑定系统成员。请先使用账号密码登录，在右上角用户菜单中绑定钉钉。",
  disabled: "该钉钉账号对应的成员已停用，请联系管理员。",
  denied: "已取消钉钉授权，未完成登录。",
  error: "钉钉扫码登录失败，请稍后重试。",
};

onMounted(async () => {
  const code = String(route.query.dingtalk || "");
  if (code && DINGTALK_ERRORS[code]) error.value = DINGTALK_ERRORS[code];
  try {
    const res = await authApi.providers();
    dingtalkEnabled.value = Boolean(res.dingtalk);
  } catch {
    dingtalkEnabled.value = false;
  }
});

async function enterDingtalk() {
  if (dingtalkLoading.value) return;
  dingtalkLoading.value = true;
  error.value = "";
  const redirect = String(route.query.redirect || "/dashboard");
  try {
    const res = await authApi.dingtalkLoginUrl(redirect);
    window.location.href = res.url;
  } catch (exc) {
    dingtalkLoading.value = false;
    error.value = exc instanceof Error ? exc.message : "钉钉登录暂不可用";
  }
}

watch([username, password], () => {
  if (error.value) error.value = "";
});

function checkCaps(event: KeyboardEvent) {
  capsLock.value = event.getModifierState?.("CapsLock") ?? false;
}

async function enter() {
  if (submitting.value) return;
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
  position: relative;
  display: grid;
  min-height: 100vh;
  padding: 32px 24px;
  background:
    radial-gradient(900px 520px at 6% 0%, rgba(46, 91, 69, 0.11), transparent 62%),
    radial-gradient(760px 480px at 100% 100%, rgba(168, 123, 63, 0.10), transparent 56%),
    var(--bg);
  place-items: center;
  overflow: hidden;
}

/* 柔和环境光晕，替代装饰网格，保持安静的纸张质感 */
.login-page::before {
  position: absolute;
  inset: 0;
  background: radial-gradient(
    560px 360px at 18% 12%,
    rgba(46, 91, 69, 0.055),
    transparent 70%
  );
  content: "";
  pointer-events: none;
}

.login-shell {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 0.96fr) minmax(0, 1fr);
  width: min(1080px, 100%);
  min-height: 620px;
  border: 1px solid rgba(234, 235, 229, 0.9);
  border-radius: 28px;
  background: var(--surface);
  box-shadow:
    0 32px 80px rgba(29, 33, 30, 0.11),
    0 2px 8px rgba(29, 33, 30, 0.04);
  overflow: hidden;
}

/* ---- 左侧深绿品牌区 ---- */
.login-showcase {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 18px;
  padding: 32px 36px 26px;
  background:
    radial-gradient(420px 300px at 100% 0%, rgba(255, 255, 255, 0.13), transparent 62%),
    linear-gradient(155deg, #29523e 0%, #204132 54%, #183327 100%);
  color: #f3f6f1;
  overflow: hidden;
}

/* 点阵与装饰圆环 */
.login-showcase::before {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, 0.17) 1px, transparent 1px);
  background-size: 22px 22px;
  content: "";
  mask-image: linear-gradient(160deg, rgba(0, 0, 0, 0.9), transparent 72%);
  opacity: 0.55;
  pointer-events: none;
}

.login-showcase::after {
  position: absolute;
  top: -110px;
  right: -120px;
  width: 340px;
  height: 340px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 50%;
  box-shadow:
    0 0 0 28px rgba(255, 255, 255, 0.035),
    0 0 0 60px rgba(255, 255, 255, 0.025);
  content: "";
  pointer-events: none;
}

.showcase-brand {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 11px;
}

.showcase-mark {
  display: grid;
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: #f3efe4;
  color: var(--primary);
  place-items: center;
}

.showcase-name {
  font-size: var(--fs-xl);
  font-weight: 700;
  letter-spacing: -0.4px;
  line-height: 1.15;
}

.showcase-sub {
  margin-top: 3px;
  color: rgba(243, 246, 241, 0.66);
  font-size: var(--fs-xs);
  letter-spacing: 0.6px;
}

.showcase-copy {
  position: relative;
  z-index: 1;
}

.showcase-eyebrow {
  display: inline-block;
  color: rgba(243, 246, 241, 0.62);
  font-size: var(--fs-2xs);
  font-weight: 600;
  letter-spacing: 1.8px;
  text-transform: uppercase;
}

.showcase-copy h1 {
  margin: 10px 0 0;
  color: #ffffff;
  font-size: var(--fs-4xl);
  font-weight: 680;
  letter-spacing: -0.6px;
  line-height: 1.32;
}

.showcase-copy p {
  max-width: 350px;
  margin: 12px 0 0;
  color: rgba(243, 246, 241, 0.7);
  font-size: var(--fs-xs);
  line-height: 1.75;
}

/* 产品界面预览卡片 */
.showcase-stage {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 6px -2px 4px;
}

.stage-card {
  border: 1px solid rgba(255, 255, 255, 0.92);
  border-radius: 15px;
  background: #ffffff;
  color: var(--ink);
  box-shadow: 0 16px 36px rgba(8, 22, 15, 0.24);
}

.stage-main {
  padding: 13px 16px 15px;
}

.stage-head {
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.stage-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--green-ink);
  box-shadow: 0 0 0 3px rgba(60, 122, 74, 0.14);
}

.stage-pill {
  margin-left: auto;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--violet);
  color: var(--violet-ink);
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 1.3;
}

.stage-title {
  margin-top: 8px;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 650;
  line-height: 1.4;
}

/* 阶段进度条 */
.stage-steps {
  display: flex;
  align-items: flex-start;
  margin: 15px 0 0;
  padding: 0;
  list-style: none;
}

.step {
  position: relative;
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.step::before {
  position: absolute;
  top: 7px;
  left: calc(-50% + 11px);
  width: calc(100% - 22px);
  height: 2px;
  border-radius: 2px;
  background: #e4e8e2;
  content: "";
}

.step:first-child::before {
  display: none;
}

.step.is-done::before,
.step.is-current::before {
  background: linear-gradient(90deg, #b7d4c0, #8db89e);
}

.step-mark {
  position: relative;
  z-index: 1;
  display: grid;
  width: 16px;
  height: 16px;
  border: 1.5px solid #cfd6ce;
  border-radius: 50%;
  background: #ffffff;
  color: #ffffff;
  place-items: center;
}

.step.is-done .step-mark {
  border-color: var(--green-ink);
  background: var(--green-ink);
}

.step.is-current .step-mark {
  border: 2px solid var(--green-ink);
  box-shadow: 0 0 0 3px rgba(60, 122, 74, 0.14);
}

.step.is-current .step-mark::after {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--green-ink);
  content: "";
}

.step-label {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 500;
  line-height: 1.25;
  white-space: nowrap;
}

.step.is-done .step-label {
  color: var(--ink-2);
  font-weight: 550;
}

.step.is-current .step-label {
  color: var(--primary);
  font-weight: 700;
}

.stage-floats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.stage-float {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 12px 10px 10px;
  border-radius: 13px;
  box-shadow: 0 12px 26px rgba(8, 22, 15, 0.2);
}

.float-icon {
  display: grid;
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  place-items: center;
}

.float-icon.amber {
  background: var(--amber);
  color: var(--beige-ink-strong);
}

.float-icon.green {
  background: var(--green);
  color: var(--primary);
}

.float-text {
  min-width: 0;
}

.float-label {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.3;
}

.float-value {
  margin-top: 1px;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 650;
  line-height: 1.35;
  white-space: nowrap;
}

.showcase-foot {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  color: rgba(243, 246, 241, 0.52);
  font-size: var(--fs-2xs);
  letter-spacing: 0.8px;
}

.showcase-foot i {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: rgba(243, 246, 241, 0.4);
}

/* ---- 右侧登录表单 ---- */
.login-panel {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 44px 48px 26px;
  background: var(--surface);
}

.login-card {
  display: flex;
  flex-direction: column;
  width: min(360px, 100%);
}

.mobile-brand {
  display: none;
  align-items: center;
  gap: 10px;
  margin-bottom: 26px;
}

.mobile-brand .showcase-mark {
  background: var(--primary);
  color: #fff;
}

.mobile-brand-name {
  color: var(--ink);
  font-size: var(--fs-lg);
  font-weight: 700;
  letter-spacing: -0.3px;
  line-height: 1.2;
}

.mobile-brand-sub {
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.panel-head {
  margin-bottom: 4px;
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 700;
  letter-spacing: 1.3px;
}

.eyebrow::before {
  width: 18px;
  height: 1.5px;
  border-radius: 2px;
  background: var(--primary);
  content: "";
}

.panel-head h2 {
  margin: 11px 0 0;
  color: var(--ink);
  font-size: var(--fs-3xl);
  font-weight: 700;
  letter-spacing: -0.6px;
  line-height: 1.25;
}

.panel-head p {
  margin: 9px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.65;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 18px;
}

.field-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.caps-hint {
  color: var(--beige-ink-strong);
  font-size: var(--fs-2xs);
  font-weight: 500;
}

.field-box {
  position: relative;
  display: flex;
  align-items: center;
}

.field-icon {
  position: absolute;
  left: 13px;
  color: var(--muted-strong);
  pointer-events: none;
  transition: color 0.18s ease;
}

.field input {
  width: 100%;
  height: 46px;
  padding: 0 42px 0 38px;
  border: 1px solid var(--line);
  border-radius: 12px;
  outline: 0;
  background: var(--surface-soft);
  color: var(--ink);
  font-size: var(--fs-sm);
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    background 0.18s ease;
}

.field input::placeholder {
  color: var(--muted-strong);
  opacity: 0.78;
}

.field input:focus {
  border-color: var(--primary);
  background: var(--surface);
  box-shadow: var(--focus-ring);
}

.field-box:focus-within .field-icon {
  color: var(--primary);
}

.toggle-pwd {
  position: absolute;
  right: 8px;
  display: grid;
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.toggle-pwd:hover {
  background: var(--surface-soft);
  color: var(--ink);
}

.error {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 14px 0 0;
  padding: 10px 12px;
  border: 1px solid #f0d5cf;
  border-radius: 10px;
  background: var(--red);
  color: var(--red-ink);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.error :deep(svg) {
  flex: none;
}

.login-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  height: 46px;
  margin-top: 20px;
  border-radius: 12px;
  font-weight: 600;
  box-shadow: 0 8px 20px rgba(46, 91, 69, 0.18);
  transition:
    transform 0.15s ease,
    box-shadow 0.15s ease;
}

.login-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(46, 91, 69, 0.24);
}

.login-btn:active:not(:disabled) {
  transform: translateY(0);
}

.login-btn :deep(svg) {
  transition: transform 0.15s ease;
}

.login-btn:hover:not(:disabled) :deep(svg) {
  transform: translateX(3px);
}

.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255, 255, 255, 0.4);
  border-top-color: #ffffff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

.login-divider {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 16px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.login-divider::before,
.login-divider::after {
  flex: 1;
  height: 1px;
  background: var(--line);
  content: "";
}

.dingtalk-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  height: 46px;
  margin-top: 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  color: var(--ink);
  cursor: pointer;
  font-family: inherit;
  font-size: var(--fs-sm);
  font-weight: 600;
  transition:
    border-color 0.15s ease,
    background 0.15s ease,
    color 0.15s ease;
}

.dingtalk-btn:hover:not(:disabled) {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}

.dingtalk-btn:disabled {
  cursor: default;
  opacity: 0.65;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.login-foot {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 22px 0 0;
  padding-top: 15px;
  border-top: 1px solid var(--line-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.65;
}

.foot-icon {
  flex: none;
  margin-top: 2px;
}

.copyright {
  margin: 24px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  letter-spacing: 0.3px;
}

@media (max-width: 1024px) {
  .login-shell {
    min-height: 600px;
  }

  .login-showcase {
    padding: 30px 26px 24px;
  }

  .login-panel {
    padding: 36px 32px 24px;
  }

  .showcase-copy h1 {
    font-size: var(--fs-3xl);
  }
}

@media (max-width: 860px) {
  .login-page {
    padding: 20px 16px;
  }

  .login-shell {
    grid-template-columns: minmax(0, 1fr);
    width: min(440px, 100%);
    min-height: auto;
    border-radius: 22px;
  }

  .login-showcase {
    display: none;
  }

  .login-panel {
    padding: 32px 28px 24px;
  }

  .mobile-brand {
    display: flex;
  }
}

@media (max-width: 420px) {
  .login-page {
    padding: 12px;
  }

  .login-panel {
    padding: 26px 20px 20px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .login-btn,
  .login-btn :deep(svg),
  .field input,
  .field-icon,
  .toggle-pwd {
    transition: none;
  }

  .spinner {
    animation: none;
    opacity: 0.85;
  }
}
</style>
