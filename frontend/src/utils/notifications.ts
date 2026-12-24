import type { DeadlineItem } from "@/types/ip";
import type { TodoItem, TodoStatus } from "@/types/todo";

/** 消息提醒面板里的一条提醒：由期限 / 待办实时推导，不在后端落库。 */
export type NoticeScope = "deadline" | "todo";
export type NoticeTone = "fee" | "workflow" | "review" | "todo";

export interface NoticeTarget {
  path: string;
  query: Record<string, string>;
}

export interface ReminderNotice {
  /** 稳定标识：期限改期或待办状态变化会生成新 key，从而重新变为未读 */
  key: string;
  scope: NoticeScope;
  tone: NoticeTone;
  /** 类型标签：缴费期限 / 案件流程 / 复核任务 / 待办事项 */
  tag: string;
  title: string;
  /** 次要信息：关联案件、类型或负责人 */
  meta: string;
  /** 时间提示：已逾期 N 天 / 今天到期 / N 天后到期 / 待复核 */
  timing: string;
  overdue: boolean;
  today: boolean;
  daysLeft: number | null;
  dueOn: string;
  target: NoticeTarget;
}

/** 消息提醒只覆盖「已逾期 + 未来 7 天内到期」的事项，与概览「一周到期」口径一致。 */
export const NOTICE_WINDOW_DAYS = 7;

export const OPEN_TODO_STATUSES: TodoStatus[] = [
  "待处理",
  "处理中",
  "待复核",
  "稍后处理",
];

const READ_CAP = 400;

function timingMeta(
  daysLeft: number | null | undefined,
  overdueDays = 0,
): { text: string; overdue: boolean; today: boolean } {
  if (daysLeft === null || daysLeft === undefined) {
    return { text: "", overdue: false, today: false };
  }
  if (daysLeft < 0) {
    const days = overdueDays > 0 ? overdueDays : Math.abs(daysLeft);
    return { text: `已逾期 ${days} 天`, overdue: true, today: false };
  }
  if (daysLeft === 0) return { text: "今天到期", overdue: false, today: true };
  return { text: `${daysLeft} 天后到期`, overdue: false, today: false };
}

function dateOnly(value?: string | null): string {
  return (value ?? "").slice(0, 10);
}

/** 期限 → 提醒（未完成且已逾期 / 7 天内到期）。 */
export function deadlineNotice(item: DeadlineItem): ReminderNotice | null {
  if (item.status === "已完成") return null;
  if (item.days_left === null || item.days_left === undefined) return null;
  if (item.days_left > NOTICE_WINDOW_DAYS) return null;

  const fee = item.category === "fee";
  const timing = timingMeta(item.days_left, item.overdue_days ?? 0);
  const dueOn = dateOnly(item.due_on);
  const meta = [item.asset_name, item.kind].map((part) => (part ?? "").trim()).filter(Boolean);

  return {
    key: `deadline:${item.id}:${dueOn}`,
    scope: "deadline",
    tone: fee ? "fee" : "workflow",
    tag: fee ? "缴费期限" : "案件流程",
    title: item.title,
    meta: meta.join(" · "),
    timing: timing.text,
    overdue: Boolean(item.overdue) || timing.overdue,
    today: timing.today,
    daysLeft: item.days_left,
    dueOn,
    target: {
      path: "/deadlines",
      query: {
        view: "list",
        scope: "all",
        category: fee ? "fee" : "workflow",
        focus: String(item.id),
      },
    },
  };
}

/** 待办 → 提醒：期限提醒由期限本身覆盖（避免重复），只保留复核任务与已到期 / 7 天内到期的待办。 */
export function todoNotice(item: TodoItem): ReminderNotice | null {
  if (!OPEN_TODO_STATUSES.includes(item.status)) return null;
  if (item.is_deadline_reminder || item.rule_key === "deadline_warning") return null;

  const review = item.source_type === "review" && item.status === "待复核";
  const daysLeft = item.days_left ?? null;
  const withinWindow = daysLeft !== null && daysLeft <= NOTICE_WINDOW_DAYS;
  if (!review && !withinWindow) return null;

  const timing = timingMeta(daysLeft);
  const dueOn = dateOnly(item.due_on);
  const meta = [item.asset_name, item.assignee || item.owner]
    .map((part) => (part ?? "").trim())
    .filter(Boolean);

  return {
    key: `todo:${item.id}:${dueOn}:${item.status}`,
    scope: "todo",
    tone: review ? "review" : "todo",
    tag: review ? "复核任务" : "待办事项",
    title: item.title,
    meta: meta.join(" · ") || "未关联案件",
    timing: timing.text || (review ? "待复核" : ""),
    overdue: timing.overdue,
    today: timing.today,
    daysLeft,
    dueOn,
    target: {
      path: "/todos",
      query: { view: "all", id: String(item.id) },
    },
  };
}

function sortRank(notice: ReminderNotice): [number, number, number, string] {
  let bucket = 3;
  if (notice.overdue) bucket = 0;
  else if (notice.today) bucket = 1;
  else if (notice.daysLeft !== null && notice.daysLeft <= NOTICE_WINDOW_DAYS) bucket = 2;
  const days = notice.daysLeft === null ? 999 : notice.daysLeft;
  return [bucket, days, notice.scope === "deadline" ? 0 : 1, notice.key];
}

/** 汇总并排序：最紧急的逾期在前，其次今天到期、7 天内到期，无截止的复核任务排最后。 */
export function buildReminderNotices(
  deadlines: DeadlineItem[],
  todos: TodoItem[],
): ReminderNotice[] {
  const list: ReminderNotice[] = [];
  for (const item of deadlines) {
    const notice = deadlineNotice(item);
    if (notice) list.push(notice);
  }
  for (const item of todos) {
    const notice = todoNotice(item);
    if (notice) list.push(notice);
  }
  return list.sort((a, b) => {
    const ra = sortRank(a);
    const rb = sortRank(b);
    for (let index = 0; index < 4; index += 1) {
      if (ra[index] < rb[index]) return -1;
      if (ra[index] > rb[index]) return 1;
    }
    return 0;
  });
}

/** 期限 / 待办数据变更后，通知铃铛据此立即刷新（避免等轮询） */
export const NOTICE_REFRESH_EVENT = "folio:notices-changed";

export function requestNoticeRefresh(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(NOTICE_REFRESH_EVENT));
  }
}

export function noticeStorageKey(username: string): string {
  return `folio.notice.read.${username || "guest"}`;
}

/** 读取当前用户已读的提醒 key（localStorage 损坏时按全部未读处理）。 */
export function loadReadNoticeKeys(
  storage: Pick<Storage, "getItem">,
  username: string,
): Set<string> {
  try {
    const raw = storage.getItem(noticeStorageKey(username));
    if (!raw) return new Set();
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return new Set();
    return new Set(parsed.filter((item): item is string => typeof item === "string"));
  } catch {
    return new Set();
  }
}

export function saveReadNoticeKeys(
  storage: Pick<Storage, "setItem">,
  username: string,
  keys: Iterable<string>,
): void {
  const list = Array.from(new Set(keys)).slice(-READ_CAP);
  try {
    storage.setItem(noticeStorageKey(username), JSON.stringify(list));
  } catch {
    /* 存储不可用（隐私模式 / 配额满）时仅本次会话生效 */
  }
}

/** 只保留仍然存在的提醒 key，避免已完成事项的旧记录长期堆积。 */
export function pruneReadNoticeKeys(
  readKeys: Set<string>,
  liveKeys: Iterable<string>,
): Set<string> {
  const live = new Set(liveKeys);
  const next = new Set<string>();
  for (const key of readKeys) {
    if (live.has(key)) next.add(key);
  }
  return next;
}
