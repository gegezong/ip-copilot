import { describe, expect, it } from "vitest";

import type { DeadlineItem } from "@/types/ip";
import type { TodoItem } from "@/types/todo";
import {
  buildReminderNotices,
  deadlineNotice,
  loadReadNoticeKeys,
  noticeStorageKey,
  pruneReadNoticeKeys,
  saveReadNoticeKeys,
  todoNotice,
} from "./notifications";

function deadline(overrides: Partial<DeadlineItem> = {}): DeadlineItem {
  return {
    id: 1,
    asset_id: 11,
    asset_name: "一种储能电池热管理方法",
    case_no: "CN2026001",
    owner: "林悦",
    title: "第 3 年年费缴纳",
    kind: "年费缴纳",
    category: "fee",
    due_on: "2026-12-27",
    days_left: 3,
    due_label: "3 天后到期",
    status: "待处理",
    verified: false,
    amount: 1200,
    ...overrides,
  };
}

function todo(overrides: Partial<TodoItem> = {}): TodoItem {
  return {
    id: 21,
    title: "补交客户签字文件",
    source_type: "manual",
    source_tag: "manual",
    source_label: "手动",
    kind: "手动待办",
    source_id: null,
    rule_key: "",
    asset_id: 11,
    asset_name: "一种储能电池热管理方法",
    case_no: "CN2026001",
    stage: "实审",
    owner: "林悦",
    assignee: "周宁",
    external_owner: "",
    reviewer: "",
    created_by: "管理员",
    status: "待处理",
    review_status: "",
    priority: "普通",
    due_on: "2026-12-26",
    due_label: "2 天后到期",
    days_left: 2,
    starred: false,
    tags: [],
    note: "",
    reminder_enabled: null,
    reminder_days_before: null,
    reminder_time: "09:00",
    checklist: [],
    checklist_checked: [],
    manual_override: false,
    can_decide: false,
    created_at: null,
    updated_at: null,
    completed_at: null,
    actions: [],
    ...overrides,
  };
}

describe("deadlineNotice", () => {
  it("缴费期限生成橙色提醒并定位到缴费清单", () => {
    const notice = deadlineNotice(deadline());
    expect(notice).not.toBeNull();
    expect(notice?.tone).toBe("fee");
    expect(notice?.tag).toBe("缴费期限");
    expect(notice?.timing).toBe("3 天后到期");
    expect(notice?.key).toBe("deadline:1:2026-12-27");
    expect(notice?.target).toEqual({
      path: "/deadlines",
      query: { view: "list", scope: "all", category: "fee", focus: "1" },
    });
  });

  it("流程期限归入案件流程，逾期优先展示逾期天数", () => {
    const notice = deadlineNotice(
      deadline({
        id: 2,
        title: "审查意见答复",
        kind: "审查意见答复",
        category: "workflow",
        due_on: "2026-12-20",
        days_left: -4,
        overdue: true,
        overdue_days: 4,
      }),
    );
    expect(notice?.tone).toBe("workflow");
    expect(notice?.tag).toBe("案件流程");
    expect(notice?.timing).toBe("已逾期 4 天");
    expect(notice?.overdue).toBe(true);
    expect(notice?.target.query.category).toBe("workflow");
  });

  it("今天到期单独标记", () => {
    const notice = deadlineNotice(deadline({ days_left: 0, due_on: "2026-12-24" }));
    expect(notice?.today).toBe(true);
    expect(notice?.overdue).toBe(false);
    expect(notice?.timing).toBe("今天到期");
  });

  it("排除已完成与 7 天以外的期限", () => {
    expect(deadlineNotice(deadline({ status: "已完成" }))).toBeNull();
    expect(deadlineNotice(deadline({ days_left: 8 }))).toBeNull();
    expect(deadlineNotice(deadline({ days_left: null }))).toBeNull();
    expect(deadlineNotice(deadline({ days_left: 7 }))).not.toBeNull();
  });
});

describe("todoNotice", () => {
  it("排除期限提醒待办，避免与期限提醒重复", () => {
    expect(
      todoNotice(
        todo({
          source_type: "deadline",
          rule_key: "deadline_warning",
          source_id: 1,
          is_deadline_reminder: true,
          kind: "缴费提醒",
        }),
      ),
    ).toBeNull();
  });

  it("7 天内的普通待办生成提醒并定位到待办详情", () => {
    const notice = todoNotice(todo());
    expect(notice?.tag).toBe("待办事项");
    expect(notice?.tone).toBe("todo");
    expect(notice?.timing).toBe("2 天后到期");
    expect(notice?.meta).toBe("一种储能电池热管理方法 · 周宁");
    expect(notice?.target).toEqual({ path: "/todos", query: { view: "all", id: "21" } });
    expect(notice?.key).toBe("todo:21:2026-12-26:待处理");
  });

  it("待复核任务即使没有截止日也会提醒，逾期则展示逾期", () => {
    const pending = todoNotice(
      todo({
        id: 22,
        title: "复核：审查意见初稿",
        source_type: "review",
        status: "待复核",
        due_on: null,
        days_left: null,
      }),
    );
    expect(pending?.tag).toBe("复核任务");
    expect(pending?.tone).toBe("review");
    expect(pending?.timing).toBe("待复核");

    const late = todoNotice(
      todo({
        id: 23,
        source_type: "review",
        status: "待复核",
        due_on: "2026-12-21",
        days_left: -3,
      }),
    );
    expect(late?.timing).toBe("已逾期 3 天");
    expect(late?.overdue).toBe(true);
  });

  it("排除已完成、已取消与 7 天以外的普通待办", () => {
    expect(todoNotice(todo({ status: "已完成" }))).toBeNull();
    expect(todoNotice(todo({ status: "已取消" }))).toBeNull();
    expect(todoNotice(todo({ days_left: 8 }))).toBeNull();
    expect(todoNotice(todo({ due_on: null, days_left: null }))).toBeNull();
  });
});

describe("buildReminderNotices", () => {
  it("按逾期 → 今天 → 7 天内 → 无截止排序", () => {
    const notices = buildReminderNotices(
      [
        deadline({ id: 1, days_left: 5, due_on: "2026-12-29" }),
        deadline({ id: 2, days_left: -1, due_on: "2026-12-23", overdue: true, overdue_days: 1 }),
        deadline({ id: 3, days_left: 0, due_on: "2026-12-24" }),
      ],
      [
        todo({
          id: 21,
          title: "待复核事项",
          source_type: "review",
          status: "待复核",
          due_on: null,
          days_left: null,
        }),
      ],
    );
    expect(notices.map((item) => item.key)).toEqual([
      "deadline:2:2026-12-23",
      "deadline:3:2026-12-24",
      "deadline:1:2026-12-29",
      "todo:21::待复核",
    ]);
  });
});

describe("已读记录存储", () => {
  function memoryStorage() {
    const map = new Map<string, string>();
    return {
      getItem: (key: string) => map.get(key) ?? null,
      setItem: (key: string, value: string) => {
        map.set(key, value);
      },
    };
  }

  it("按用户分别保存与读取，损坏数据按未读处理", () => {
    const storage = memoryStorage();
    saveReadNoticeKeys(storage, "管理员", ["deadline:1:2026-12-27"]);
    saveReadNoticeKeys(storage, "周宁", ["todo:21:2026-12-26:待处理"]);
    expect(Array.from(loadReadNoticeKeys(storage, "管理员"))).toEqual(["deadline:1:2026-12-27"]);
    expect(Array.from(loadReadNoticeKeys(storage, "周宁"))).toEqual(["todo:21:2026-12-26:待处理"]);
    expect(loadReadNoticeKeys(storage, "林悦").size).toBe(0);

    storage.setItem(noticeStorageKey("林悦"), "{bad json");
    expect(loadReadNoticeKeys(storage, "林悦").size).toBe(0);
    storage.setItem(noticeStorageKey("林悦"), JSON.stringify({ a: 1 }));
    expect(loadReadNoticeKeys(storage, "林悦").size).toBe(0);
  });

  it("清理已不存在提醒的已读记录", () => {
    const next = pruneReadNoticeKeys(new Set(["a", "b", "c"]), ["b", "c", "d"]);
    expect(Array.from(next).sort()).toEqual(["b", "c"]);
  });
});
