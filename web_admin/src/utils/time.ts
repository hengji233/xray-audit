export function parseApiDateTime(raw: string): Date {
  if (!raw) {
    return new Date(0);
  }
  const hasTz = /[zZ]|[+-]\d{2}:\d{2}$/.test(raw);
  return new Date(hasTz ? raw : `${raw}Z`);
}

export function formatDateTime(raw: string, useUtc: boolean): string {
  const date = parseApiDateTime(raw);
  if (Number.isNaN(date.getTime())) {
    return raw;
  }
  const formatter = new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
    timeZone: useUtc ? "UTC" : undefined,
  });
  return formatter.format(date);
}

export function formatUnixSeconds(unixSeconds: number, useUtc: boolean): string {
  return formatDateTime(new Date(unixSeconds * 1000).toISOString(), useUtc);
}

export function getRangeIso(hours: number): [string, string] {
  const end = Math.floor(Date.now() / 1000) * 1000;
  return [new Date(end - hours * 3600000).toISOString(), new Date(end).toISOString()];
}

export function getPickerInputValue(value: string, useUtc: boolean): string {
  if (!value) return "";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "";
  const localClock = useUtc ? date : new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return localClock.toISOString().slice(0, 19);
}

export function parsePickerInput(value: string, useUtc: boolean): string {
  if (!value) return "";
  const date = new Date(useUtc ? `${value}Z` : value);
  if (!Number.isFinite(date.getTime())) return "";
  const normalized = value.length === 16 ? `${value}:00` : value;
  return getPickerInputValue(date.toISOString(), useUtc) === normalized ? date.toISOString() : "";
}

export function isValidRange(range: [string, string]): boolean {
  const from = Date.parse(range[0]);
  const to = Date.parse(range[1]);
  return Number.isFinite(from) && Number.isFinite(to) && from <= to;
}

export function rangeFromQuery(from: unknown, to: unknown): [string, string] | undefined {
  if (typeof from !== "string" || typeof to !== "string") return;
  if (!isValidRange([from, to])) return;
  return [new Date(from).toISOString(), new Date(to).toISOString()];
}
