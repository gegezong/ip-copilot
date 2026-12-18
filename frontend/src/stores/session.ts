import { defineStore } from "pinia";

import { authApi, type AuthUser } from "@/api/client";

const GUEST: AuthUser = {
  id: 0,
  username: "",
  display_name: "",
  role: "viewer",
  is_admin: false,
  permissions: [],
  permission_mode: "viewer",
  must_change_password: false,
  last_login_at: null,
  last_login_ip: "",
  dingtalk_bound: false,
  dingtalk_nick: "",
};

const LOGIN_NOTICE_KEY = "folio.login.notice";

interface LoginNotice {
  at: string;
  ip: string;
}

function readLoginNotice(): LoginNotice | null {
  try {
    const raw = sessionStorage.getItem(LOGIN_NOTICE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as LoginNotice;
    return parsed?.at ? parsed : null;
  } catch {
    return null;
  }
}

export const useSessionStore = defineStore("session", {
  state: () => ({
    user: { ...GUEST } as AuthUser,
    ready: false,
    loading: false,
    /** 本次登录的上次登录信息提示（关闭或退出后清除） */
    loginNotice: readLoginNotice() as LoginNotice | null,
  }),
  getters: {
    isAuthenticated: (state) => state.user.id > 0,
    isAdmin: (state) => state.user.is_admin,
    /** 是否具备某项功能权限：管理员始终具备，操作员按生效功能列表，只读用户固定仅导出。 */
    can: (state) => (feature: string) =>
      state.user.is_admin || (state.user.permissions ?? []).includes(feature),
    username: (state) => state.user.username,
    displayName: (state) => state.user.display_name || state.user.username,
    roleLabel(): string {
      if (this.isAdmin) return "工作台管理员";
      if (this.user.role === "auditor") return "只读审计员";
      if (this.user.role === "operator") return "操作员";
      return "只读用户";
    },
    initials(): string {
      const name = this.displayName;
      if (!name) return "?";
      // 中文名取首字，英文名取首字母缩写
      if (/[\u4e00-\u9fa5]/.test(name)) return name.slice(0, 1);
      return name
        .split(/\s+/)
        .map((part) => part[0])
        .join("")
        .slice(0, 2)
        .toUpperCase();
    },
  },
  actions: {
    /** 启动时探测服务端会话，恢复登录态。 */
    async restore() {
      if (this.ready) return;
      this.loading = true;
      try {
        this.user = await authApi.me();
      } catch {
        this.user = { ...GUEST };
      } finally {
        this.ready = true;
        this.loading = false;
      }
    },
    async login(username: string, password: string) {
      const user = await authApi.login(username, password);
      this.user = user;
      this.ready = true;
      if (user.previous_login_at) {
        this.loginNotice = {
          at: user.previous_login_at,
          ip: user.previous_login_ip ?? "",
        };
        try {
          sessionStorage.setItem(LOGIN_NOTICE_KEY, JSON.stringify(this.loginNotice));
        } catch {
          /* 忽略存储不可用 */
        }
      } else {
        this.loginNotice = null;
      }
      return user;
    },
    async logout() {
      try {
        await authApi.logout();
      } finally {
        this.user = { ...GUEST };
        this.loginNotice = null;
        try {
          sessionStorage.removeItem(LOGIN_NOTICE_KEY);
        } catch {
          /* 忽略存储不可用 */
        }
      }
    },
    /** 重新拉取当前用户信息（绑定/解绑钉钉等场景） */
    async refresh() {
      this.user = await authApi.me();
    },
    dismissLoginNotice() {
      this.loginNotice = null;
      try {
        sessionStorage.removeItem(LOGIN_NOTICE_KEY);
      } catch {
        /* 忽略存储不可用 */
      }
    },
    /** 修改密码成功后清除强制改密标记 */
    markPasswordChanged() {
      this.user.must_change_password = false;
    },
  },
});
