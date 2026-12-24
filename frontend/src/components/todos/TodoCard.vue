<template>
  <div
    class="card"
    :class="{
      active: active,
      done: isDone,
      overdue: overdue,
      'has-actions': hasActions,
      'has-decide': item.can_decide,
      'review-only': reviewOnly,
    }"
    @click="$emit('open')"
  >
    <div class="card-main">
      <label
        v-if="selectionMode && !reviewOnly"
        class="check check-pick"
        title="选择这条待办用于批量处理"
        @click.stop
      >
        <input type="checkbox" :checked="selected" @change="$emit('pick')" />
        <span class="box"><AppIcon name="check" :size="11" /></span>
      </label>
      <label
        v-else-if="!reviewOnly"
        class="check"
        :title="checkTitle"
        @click.stop
      >
        <input
          type="checkbox"
          :checked="isDone"
          :disabled="readonly"
          @change="$emit('toggle')"
        />
        <span class="box"><AppIcon name="check" :size="11" /></span>
      </label>
      <div class="card-body">
        <div class="title-row">
          <span class="title">{{ item.title }}</span>
          <span class="source" :class="`source-${item.source_tag}`">{{
            item.source_label
          }}</span>
        </div>
        <div class="meta-row">
          <span
            v-if="item.asset_name"
            class="meta-item"
            :title="assetFullLabel"
          >
            <AppIcon name="folder" :size="12" />
            <span class="meta-text">{{ assetFullLabel }}</span>
          </span>
          <span v-else class="meta-item muted">未关联案件</span>
          <span v-if="item.stage" class="stage">{{ item.stage }}</span>
        </div>
        <div class="foot-row" :style="footPad">
          <span class="assignee">
            <AppIcon name="user" :size="12" />
            {{ item.assignee || "待分配" }}
            <template v-if="item.external_owner">
              · 对接 {{ item.external_owner }}</template
            >
            <template v-if="item.reviewer">
              · 复核 {{ item.reviewer }}</template
            >
          </span>
          <span v-if="item.priority === '高'" class="priority">高优先级</span>
          <span class="due" :class="{ late: overdue && !isDone }">
            <AppIcon name="clock" :size="12" />
            {{ isDone ? item.status : item.due_label }}
          </span>
          <span v-for="tag in item.tags" :key="tag" class="tag">{{ tag }}</span>
        </div>
      </div>
    </div>
    <div v-if="!readonly" class="card-more-wrap" @click.stop>
      <el-dropdown
        trigger="click"
        popper-class="todo-card-menu-popper"
        @command="onMenuCommand"
      >
        <button class="card-more" type="button" title="更多操作">
          <AppIcon name="more" :size="16" />
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="edit">编辑</el-dropdown-item>
            <el-dropdown-item command="delete" class="danger-item">
              删除
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
    <div class="card-actions" @click.stop>
      <button
        v-if="business"
        type="button"
        class="act"
        :class="business === 'deadline' ? 'act-blue' : 'act-red'"
        @click="$emit('handle', item.id)"
      >
        {{ business === "deadline" ? "办理期限" : "处理逾期" }}
        <AppIcon name="arrow-right" :size="12" />
      </button>
      <button
        v-else-if="item.asset_id && !isDone"
        type="button"
        class="act act-green"
        @click="$emit('open-asset')"
      >
        现在处理
        <AppIcon name="arrow-right" :size="12" />
      </button>
      <button
        v-if="item.can_decide"
        type="button"
        class="act act-violet"
        @click="$emit('decide')"
      >
        去复核
        <AppIcon name="arrow-right" :size="12" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import AppIcon from "@/components/AppIcon.vue";
import type { TodoItem } from "@/types/todo";

const props = defineProps<{
  item: TodoItem;
  active: boolean;
  selected: boolean;
  readonly: boolean;
  selectionMode: boolean;
}>();
const emit = defineEmits<{
  (e: "open"): void;
  (e: "toggle"): void;
  (e: "pick"): void;
  (e: "handle", id: number): void;
  (e: "decide"): void;
  (e: "open-asset"): void;
  (e: "edit", id: number): void;
  (e: "delete", id: number): void;
}>();

function onMenuCommand(command: string) {
  if (command === "edit") emit("edit", props.item.id);
  if (command === "delete") emit("delete", props.item.id);
}

const isDone = computed(() => ["已完成", "已取消"].includes(props.item.status));
// 案件名称 + 案号在第二行合并展示；过长时省略，hover 由 title 属性显示全名
const assetFullLabel = computed(() =>
  props.item.case_no
    ? `${props.item.asset_name} · ${props.item.case_no}`
    : props.item.asset_name || "",
);
// 待复核的复核任务只能通过右侧「通过复核 / 退回修改」推进，
// 不渲染勾选框，避免用户误以为勾选就能关掉复核任务
const reviewOnly = computed(
  () => props.item.source_type === "review" && props.item.status === "待复核",
);
// 由业务规则自动生成、且关联具体业务对象的待办：直接给「办理」入口，
// 让用户在待办页内完成真正闭环，而不是只关掉提醒后又被扫描重建
const business = computed<"deadline" | "overdue" | null>(() => {
  if (isDone.value) return null;
  if (
    (props.item.is_deadline_reminder || props.item.rule_key === "deadline_warning") &&
    props.item.source_id
  )
    return "deadline";
  if (props.item.rule_key === "asset_overdue" && props.item.asset_id)
    return "overdue";
  return null;
});
const checkTitle = computed(() => {
  if (isDone.value) {
    return props.item.is_deadline_reminder
      ? "对应期限已办结，不能恢复为未完成"
      : "恢复待处理";
  }
  if (props.item.is_deadline_reminder) return "标记完成并同步办结对应期限";
  if (props.item.source_type === "review" && props.item.status === "待复核") {
    return "复核任务请在右侧完成复核决策";
  }
  return "标记完成（仅关闭事项，不改案件阶段）";
});
const overdue = computed(
  () =>
    !isDone.value &&
    props.item.days_left !== null &&
    props.item.days_left < 0,
);
const hasActions = computed(
  () =>
    props.item.can_decide || Boolean(props.item.asset_id) || !props.readonly,
);
// 右下角按钮是绝对定位浮在卡片上的，按按钮总宽度给信息行留出让位，避免文字压到按钮
const footPad = computed(() => {
  let width = 0;
  if (business.value || props.item.asset_id) width += 96;
  if (props.item.can_decide) width += 76;
  return { paddingRight: width ? `${width + 12}px` : undefined };
});
</script>

<style scoped>
.card {
  position: relative;
  padding: 12px 14px;
  /* 统一中性边框，不加粗左侧、不按状态着色 */
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  cursor: pointer;
  transition: background 0.14s ease;
}
.card:hover {
  background: var(--surface-soft);
}
/* 选中仅用背景色区分，不改边框颜色 */
.card.active {
  background: var(--primary-soft);
}
.card.done {
  opacity: 0.66;
}
.card-main {
  display: flex;
  align-items: flex-start;
  gap: 11px;
}
.check {
  position: relative;
  display: flex;
  flex: none;
  margin-top: 2px;
  cursor: pointer;
}
/* 待复核任务不显示勾选框，正文直接从卡片左侧起排 */
.card.review-only .card-main {
  padding-left: 0;
}
.check input {
  position: absolute;
  width: 17px;
  height: 17px;
  margin: 0;
  opacity: 0;
  cursor: pointer;
}
.box {
  display: flex;
  width: 17px;
  height: 17px;
  align-items: center;
  justify-content: center;
  border: 1.5px solid var(--muted);
  border-radius: 5px;
  /* 未勾选时也常驻一枚灰色对勾，提示这里可点击「消除/完成」该待办 */
  color: var(--muted);
  transition:
    border-color 0.14s ease,
    background-color 0.14s ease,
    color 0.14s ease,
    box-shadow 0.14s ease;
}
.check:hover .box {
  border-color: var(--primary);
  color: var(--primary);
}
.check input:focus-visible + .box {
  border-color: var(--primary);
  box-shadow: var(--focus-ring);
}
.check input:checked + .box {
  border-color: var(--primary);
  background: var(--primary);
  color: #fff;
}
.check input:disabled + .box {
  cursor: not-allowed;
  opacity: 0.5;
}
.card-body {
  flex: 1;
  min-width: 0;
}
.title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-right: 26px;
}
.title {
  /* 不主动撑满整行，让来源标签紧跟标题；过长时才收缩省略 */
  flex: 0 1 auto;
  min-width: 0;
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.done .title {
  text-decoration: line-through;
  color: var(--muted-strong);
}
.source {
  flex: none;
  padding: 1px 7px;
  border-radius: 6px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
/* 来源标签统一用中性淡灰底，不按语义区分颜色 */
.source-review,
.source-overdue,
.source-deadline,
.source-response {
  background: var(--surface-soft);
  color: var(--muted-strong);
}
.star {
  flex: none;
  display: flex;
  border: 0;
  border-radius: 6px;
  background: none;
  color: var(--muted);
  cursor: pointer;
}
.star:hover:not(:disabled) {
  color: var(--amber-ink);
}
.star:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}
.star:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.star.on {
  color: var(--amber-ink);
}
.meta-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 7px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}
.meta-item {
  display: inline-flex;
  /* 不主动撑满整行，让 stage 标签紧跟案件名；过长时才收缩省略 */
  flex: 0 1 auto;
  align-items: center;
  gap: 4px;
  min-width: 0;
}
/* 案件名称占满剩余宽度，过长省略；hover 由 title 属性展示全名 */
.meta-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.meta-item.muted {
  color: var(--muted-strong);
}
.stage {
  flex: none;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--beige);
  color: var(--beige-ink);
  font-size: var(--fs-2xs);
}
.foot-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
  flex-wrap: wrap;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
/* 右下角的操作按钮是绝对定位浮在卡片上的，信息行通过 footPad 留出让位 */
.assignee,
.due {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.due.late {
  color: var(--red-ink);
  font-weight: 600;
}
.priority {
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--red);
  color: var(--red-ink);
}
.tag {
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--primary-soft);
  color: var(--primary);
}
.card-more-wrap {
  position: absolute;
  top: 8px;
  right: 10px;
  z-index: 2;
}
.card-more {
  display: grid;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
}
.card-more:hover:not(:disabled) {
  background: var(--primary-soft);
  color: var(--primary);
}
.card-more:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.card-more:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.card-actions {
  position: absolute;
  right: 12px;
  bottom: 10px;
  display: flex;
  gap: 6px;
  z-index: 1;
}
.act {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 11px;
  border: 1px solid transparent;
  /* 方形带圆角，不用胶囊 */
  border-radius: 6px;
  background: var(--act-bg);
  color: var(--act-ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 1.5;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 0.14s ease,
    border-color 0.14s ease,
    color 0.14s ease;
}
.act:hover {
  border-color: var(--act-ink);
  background: var(--act-ink);
  color: #fff;
}
/* 按文字内容区分底色：办理期限=蓝、现在处理=绿、处理逾期=红、去复核=紫 */
.act.act-blue {
  --act-bg: var(--blue);
  --act-ink: var(--blue-ink);
}
.act.act-green {
  --act-bg: var(--green);
  --act-ink: var(--green-ink);
}
.act.act-red {
  --act-bg: var(--red);
  --act-ink: var(--red-ink);
}
.act.act-violet {
  --act-bg: var(--violet);
  --act-ink: var(--violet-ink);
}
</style>

<style>
.todo-card-menu-popper.el-popper {
  border: 1px solid var(--line);
  border-radius: 10px;
  box-shadow: 0 8px 24px rgba(31, 45, 35, 0.12);
}
.todo-card-menu-popper .el-popper__arrow,
.todo-card-menu-popper .el-popper__arrow::before {
  display: none !important;
}
.todo-card-menu-popper .el-dropdown-menu {
  width: 88px;
  min-width: 88px;
  padding: 4px;
  border-radius: 10px;
}
.todo-card-menu-popper .el-dropdown-menu__item {
  min-height: 28px;
  padding: 0 10px;
  border-radius: 7px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 28px;
}
.todo-card-menu-popper .el-dropdown-menu__item:hover {
  background: var(--primary-soft);
  color: var(--primary);
}
.todo-card-menu-popper .el-dropdown-menu__item.danger-item {
  color: var(--red-ink);
}
.todo-card-menu-popper .el-dropdown-menu__item.danger-item:hover {
  background: rgba(180, 84, 74, 0.08);
  color: var(--red-ink);
}
</style>
