import { acceptHMRUpdate, defineStore } from "pinia";
import { ElMessage } from "element-plus";

import { todoApi, type TodoQuery } from "@/api/client";
import { requestNoticeRefresh } from "@/utils/notifications";
import type {
  TodoBatchInput,
  TodoCountSet,
  TodoCreateInput,
  TodoDecision,
  TodoDetail,
  TodoFacet,
  TodoItem,
  TodoPatch,
  TodoTag,
  TodoView,
} from "@/types/todo";

const EMPTY_COUNTS: TodoCountSet = {
  assigned: 0,
  priority: 0,
  starred: 0,
  done: 0,
  created: 0,
  participated: 0,
  later: 0,
  overdue: 0,
};

function errMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

export const useTodosStore = defineStore("todos", {
  state: () => ({
    view: "priority" as TodoView,
    keyword: "",
    filters: {
      source_type: "",
      tag: "",
      due_range: "",
      asset_id: undefined as number | undefined,
    },
    sort: "priority",
    page: 1,
    pageSize: 20,
    items: [] as TodoItem[],
    total: 0,
    selectedIds: [] as number[],
    counts: { ...EMPTY_COUNTS } as TodoCountSet,
    facets: {
      source_types: [] as TodoFacet[],
      tags: [] as TodoFacet[],
      assignees: [] as TodoFacet[],
    },
    currentId: null as number | null,
    detail: null as TodoDetail | null,
    tags: [] as TodoTag[],
    loading: false,
    submitting: false,
    error: "",
  }),
  getters: {
    current(state): TodoItem | null {
      return state.items.find((item) => item.id === state.currentId) ?? null;
    },
    selected(state): TodoItem[] {
      return state.items.filter((item) => state.selectedIds.includes(item.id));
    },
    overdueCount(state): number {
      return state.counts.overdue ?? 0;
    },
    isSelected: (state) => (id: number) => state.selectedIds.includes(id),
  },
  actions: {
    queryParams(): TodoQuery {
      return {
        view: this.view,
        keyword: this.keyword || undefined,
        source_type: this.filters.source_type || undefined,
        tag: this.filters.tag || undefined,
        due_range: this.filters.due_range || undefined,
        asset_id: this.filters.asset_id,
        sort: this.sort,
        page: this.page,
        page_size: this.pageSize,
      };
    },
    async load(options: { autoSelect?: boolean } = {}) {
      const autoSelect = options.autoSelect !== false;
      this.loading = true;
      this.error = "";
      try {
        const data = await todoApi.list(this.queryParams());
        this.items = data.items;
        this.total = data.total;
        this.counts = data.counts;
        this.facets = data.facets;
        if (!this.items.some((item) => item.id === this.currentId)) {
          // 办结/删除一条后不自动跳到别的条目，右侧保持空态引导，
          // 避免用户刚做完一件事详情面板就静默换成另一条无关待办
          this.currentId = autoSelect ? (this.items[0]?.id ?? null) : null;
          this.detail = null;
        }
        if (this.currentId) await this.loadDetail(this.currentId);
        // 待办变化后通知铃铛立即刷新未读角标与提醒列表
        requestNoticeRefresh();
      } catch (error) {
        this.error = errMessage(error, "待办加载失败");
        this.items = [];
        this.total = 0;
      } finally {
        this.loading = false;
      }
    },
    async loadSummary() {
      try {
        this.counts = (await todoApi.summary()) as unknown as TodoCountSet;
      } catch {
        /* 角标加载失败不影响主列表 */
      }
    },
    async loadTags() {
      try {
        this.tags = (await todoApi.tags()).items;
      } catch {
        this.tags = [];
      }
    },
    async loadDetail(id: number) {
      try {
        this.detail = await todoApi.detail(id);
      } catch {
        this.detail = null;
      }
    },
    async setView(view: TodoView) {
      this.view = view;
      this.page = 1;
      this.selectedIds = [];
      this.currentId = null;
      await this.load();
    },
    async setFilter(patch: Partial<typeof this.filters>) {
      Object.assign(this.filters, patch);
      this.page = 1;
      await this.load();
    },
    async setSort(sort: string) {
      this.sort = sort;
      this.page = 1;
      await this.load();
    },
    async setKeyword(keyword: string) {
      this.keyword = keyword;
      this.page = 1;
      await this.load();
    },
    async setPage(page: number) {
      this.page = page;
      await this.load();
    },
    async setPageSize(pageSize: number) {
      this.pageSize = pageSize;
      this.page = 1;
      await this.load();
    },
    async resetFilters() {
      this.keyword = "";
      this.filters = { source_type: "", tag: "", due_range: "", asset_id: undefined };
      this.page = 1;
      await this.load();
    },
    setCurrent(id: number) {
      this.currentId = id;
      this.loadDetail(id);
    },
    toggleCurrent(id: number) {
      if (this.currentId === id) {
        this.currentId = null;
        this.detail = null;
        return;
      }
      this.setCurrent(id);
    },
    toggleSelected(id: number) {
      const index = this.selectedIds.indexOf(id);
      if (index >= 0) this.selectedIds.splice(index, 1);
      else this.selectedIds.push(id);
    },
    clearSelected() {
      this.selectedIds = [];
    },
    async patch(id: number, payload: TodoPatch, message?: string) {
      this.submitting = true;
      try {
        await todoApi.patch(id, payload);
        if (message) ElMessage.success(message);
        await Promise.all([this.load({ autoSelect: false }), this.loadSummary()]);
      } catch (error) {
        ElMessage.error(errMessage(error, "操作失败"));
      } finally {
        this.submitting = false;
      }
    },
    async batch(ids: number[], op: TodoBatchInput["op"], value = "") {
      if (!ids.length) {
        ElMessage.warning("请先选择待办事项");
        return;
      }
      this.submitting = true;
      try {
        await todoApi.batch({ ids, op, value });
        ElMessage.success("批量处理完成");
        this.clearSelected();
        await Promise.all([this.load({ autoSelect: false }), this.loadSummary()]);
      } catch (error) {
        ElMessage.error(errMessage(error, "批量处理失败"));
      } finally {
        this.submitting = false;
      }
    },
    async update(id: number, payload: TodoPatch, message = "待办已更新"): Promise<boolean> {
      this.submitting = true;
      try {
        await todoApi.patch(id, payload);
        if (message) ElMessage.success(message);
        await Promise.all([this.load({ autoSelect: false }), this.loadSummary()]);
        return true;
      } catch (error) {
        ElMessage.error(errMessage(error, "保存失败"));
        return false;
      } finally {
        this.submitting = false;
      }
    },
    async remove(id: number): Promise<boolean> {
      this.submitting = true;
      try {
        await todoApi.deleteTodo(id);
        ElMessage.success("待办已删除");
        if (this.currentId === id) this.currentId = null;
        await Promise.all([this.load({ autoSelect: false }), this.loadSummary()]);
        return true;
      } catch (error) {
        ElMessage.error(errMessage(error, "删除失败"));
        return false;
      } finally {
        this.submitting = false;
      }
    },
    async decide(id: number, payload: TodoDecision) {
      this.submitting = true;
      try {
        const result = await todoApi.decide(id, payload);
        ElMessage.success(result.review_status === "通过复核" ? "已通过复核" : "已退回修改");
        this.currentId = null;
        await Promise.all([this.load({ autoSelect: false }), this.loadSummary()]);
      } catch (error) {
        ElMessage.error(errMessage(error, "复核提交失败"));
      } finally {
        this.submitting = false;
      }
    },
    async create(payload: TodoCreateInput): Promise<number | null> {
      this.submitting = true;
      try {
        const created = await todoApi.create(payload);
        ElMessage.success("待办已创建");
        await Promise.all([this.load({ autoSelect: false }), this.loadSummary()]);
        return created?.id ?? null;
      } catch (error) {
        ElMessage.error(errMessage(error, "新建待办失败"));
        return null;
      } finally {
        this.submitting = false;
      }
    },
    async refresh() {
      await Promise.all([this.load(), this.loadSummary(), this.loadTags()]);
    },
  },
});

// 开发态热更新时重建 store，避免页面拿到旧实例缺少新增 action
if (import.meta.hot) {
  import.meta.hot.accept(acceptHMRUpdate(useTodosStore, import.meta.hot));
}
