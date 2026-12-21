export type NotifyChannelKind = "wecom_bot" | "dingtalk_bot";

export interface NotifyChannel {
  id: number;
  name: string;
  kind: NotifyChannelKind;
  kind_label: string;
  webhook: string;
  has_secret: boolean;
  enabled: boolean;
  created_at: string;
}

export interface NotifyChannelInput {
  name: string;
  kind: NotifyChannelKind;
  webhook: string;
  secret: string;
  enabled: boolean;
}

export interface NotifyPolicy {
  enabled: boolean;
  auto_dispatch: boolean;
  interval_minutes: number;
  deadline_days: number;
  include_overdue: boolean;
  review_enabled: boolean;
  alarm_enabled: boolean;
  alarm_days_before: number;
  alarm_time: string;
  alarm_at_assignee: boolean;
}

export interface NotifyEventPreview {
  event: string;
  event_label: string;
  title: string;
  body: string;
}

export interface NotifyDispatchItem {
  channel: string;
  event: string;
  title: string;
  status: string;
  error: string;
}

export interface NotifyDispatchResult {
  enabled: boolean;
  message: string;
  events: number;
  channels?: number;
  sent: number;
  failed: number;
  skipped: number;
  items: NotifyDispatchItem[];
}

export interface NotifyDelivery {
  id: number;
  channel_name: string;
  event: string;
  event_label: string;
  title: string;
  status: string;
  attempts: number;
  error: string;
  created_at: string;
  sent_at: string | null;
}
