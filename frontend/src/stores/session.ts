import { defineStore } from "pinia";

import { authApi, type AuthUser } from "@/api/client";

const GUEST: AuthUser = {
  id: 0,
  username: "",
  display_name: "",
  role: "viewer",
  is_admin: false,
};

export const useSessionStore = defineStore("session", {
  state: () => ({
    user: { ...GUEST } as AuthUser,
    ready: false,
    loading: false,
  }),
  getters: {
    isAuthenticated: (state) => state.user.id > 0,
    isAdmin: (state) => state.user.is_admin,
    username: (state) => state.user.username,
    displayName: (state) => state.user.display_name || state.user.username,
    roleLabel(): string {
      return this.isAdmin ? "工作台管理员" : "只读用户";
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
      return user;
    },
    async logout() {
      try {
        await authApi.logout();
      } finally {
        this.user = { ...GUEST };
      }
    },
  },
});
