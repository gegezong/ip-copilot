import { defineStore } from "pinia";

import { api } from "@/api/client";
import { usefulLinkGroups as fallbackUsefulLinks } from "@/data/usefulLinks";
import { useSessionStore } from "@/stores/session";
import type {
  AnnualFeeRule,
  SystemSettings,
  UsefulLinkGroup,
  WorkflowPolicy,
} from "@/types/system";

const OPERATOR_KEY = "ip-copilot.operator";

const FALLBACK_TYPES = ["发明专利", "实用新型", "外观设计", "软件著作权"];
const FALLBACK_COMPANIES = ["达利", "达峪", "誉依"];
const FALLBACK_CENTERS: Record<string, string[]> = { 达利: ["AT", "GB", "KN"] };
const FALLBACK_AGENCIES = ["知见", "九洲", "杭诚", "华进知识产权", "中科专利商标"];
const FALLBACK_COLORS: Record<string, string> = {
  发明专利: "#4a7796",
  实用新型: "#3f8a63",
  外观设计: "#bf7f5c",
  软件著作权: "#8574a8",
  其他类型: "#94a298",
};

export const useSettingsStore = defineStore("settings", {
  state: () => ({
    settings: null as SystemSettings | null,
    loaded: false,
    loading: false,
    operator: (typeof localStorage !== "undefined" ? localStorage.getItem(OPERATOR_KEY) : "") || "",
  }),
  getters: {
    /** 新建案件 / 筛选可用的知识产权类别（仅启用项，含兜底）。 */
    ipTypes(state): string[] {
      const names = (state.settings?.dicts.ip_type ?? [])
        .filter((item) => item.enabled)
        .map((item) => item.name);
      return names.length ? names : FALLBACK_TYPES;
    },
    /** 类别 -> 颜色（含兜底色），用于图表与分段进度条。 */
    typeColors(state): Record<string, string> {
      const colors: Record<string, string> = { ...FALLBACK_COLORS };
      for (const item of state.settings?.dicts.ip_type ?? []) {
        if (item.color) colors[item.name] = item.color;
      }
      return colors;
    },
    /** 一级公司（仅启用项），供案件录入 / 筛选下拉使用。 */
    companies(state): string[] {
      const names = (state.settings?.dicts.company ?? [])
        .filter((item) => item.enabled)
        .map((item) => item.name);
      return names.length ? names : FALLBACK_COMPANIES;
    },
    /** 一级公司 -> 二级公司（申请中心），驱动二级下拉与级联筛选。 */
    companyChildren(state): Record<string, string[]> {
      const map: Record<string, string[]> = {};
      for (const item of state.settings?.dicts.center ?? []) {
        if (!item.enabled || !item.parent_name) continue;
        (map[item.parent_name] ??= []).push(item.name);
      }
      return Object.keys(map).length ? map : FALLBACK_CENTERS;
    },
    /** 代理公司（仅启用项）。 */
    agencies(state): string[] {
      const names = (state.settings?.dicts.agency ?? [])
        .filter((item) => item.enabled)
        .map((item) => item.name);
      return names.length ? names : FALLBACK_AGENCIES;
    },
    /** 概览页「常用工具与网站」分组；未加载或后端无配置时回退内置站点。 */
    usefulLinkGroups(state): UsefulLinkGroup[] {
      return state.settings?.useful_links ?? fallbackUsefulLinks;
    },
    annualFee(state): AnnualFeeRule | null {
      return state.settings?.annual_fee ?? null;
    },
    /** 工作流与权限规则；未加载时返回宽松默认，避免阻塞页面。 */
    workflowPolicy(state): WorkflowPolicy {
      return (
        state.settings?.workflow_policy ?? {
          admins: [],
          current_operator: "",
          allow_back: true,
          require_note: false,
          stage_status_map: {
            草稿: "待核实",
            撰写中: "待核实",
            审核中: "待核实",
            待提交: "待核实",
            提交跟进: "申请中",
            已受理: "已受理",
            待答复: "已受理",
            已授权: "有效",
            已驳回: "被驳回",
            已失效: "失效",
          },
        }
      );
    },
    /** 当前操作员 = 登录用户的显示名，不再独立设置。 */
    currentOperator(): string {
      const session = useSessionStore();
      return session.displayName;
    },
    /** 是否有权执行状态 / 工作流变更。 */
    isAdmin(): boolean {
      const policy = this.workflowPolicy;
      const operator = this.currentOperator;
      return !policy.admins.length || policy.admins.includes(operator);
    },
  },
  actions: {
    async load(force = false) {
      if ((this.loaded && !force) || this.loading) return;
      this.loading = true;
      try {
        this.settings = await api.settings();
        this.loaded = true;
      } catch {
        this.settings = null;
        this.loaded = false;
      } finally {
        this.loading = false;
      }
    },
    /** 仅更新本地操作员（不写后端），供设置页保存规则后同步。 */
    setOperatorLocal(name: string) {
      const trimmed = name.trim();
      this.operator = trimmed;
      if (typeof localStorage !== "undefined") {
        if (trimmed) localStorage.setItem(OPERATOR_KEY, trimmed);
        else localStorage.removeItem(OPERATOR_KEY);
      }
    },
    /** 切换当前操作员：不再生效，操作员自动跟随登录用户。保留空实现避免旧调用报错。 */
    async setOperator(_name: string) {},
  },
});
