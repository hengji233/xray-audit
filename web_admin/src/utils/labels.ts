const eventLabels: Record<string, string> = {
  accepted: "已接受",
  rejected: "已拒绝",
  error: "错误",
  warning: "警告",
  info: "信息",
  debug: "调试",
  unknown: "未知",
};

export function eventLabel(value?: string): string {
  return value ? eventLabels[value] ?? value : "—";
}
