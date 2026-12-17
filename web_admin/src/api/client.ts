import axios from "axios";

const client = axios.create({
  baseURL: "/api/v1",
  timeout: 10000,
  withCredentials: true,
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const path = String(error?.config?.url || "");
    const detail = String(error?.response?.data?.detail || "");
    if (status === 401 && !path.includes("/auth/login")) {
      if (window.location.pathname !== "/login") {
        window.location.href = "/login";
      }
    }
    if (status === 403 && detail === "password change required") {
      if (window.location.pathname !== "/settings") {
        window.location.href = "/settings?force_password_change=1";
      }
    }
    return Promise.reject(error);
  }
);

const apiMessages: Record<string, string> = {
  "MySQL connection failed. Check database connectivity and schema.": "MySQL 连接失败。请检查数据库连接和表结构。",
  "MySQL connection failed. Audit writes are paused.": "MySQL 连接失败，审计写入已暂停。",
  "invalid username or password": "用户名或密码不正确",
  "old password is incorrect": "当前密码不正确",
  "password change required": "请先修改密码",
  "password must be at least 10 characters": "密码至少需要 10 个字符",
  "password must be <= 128 characters": "密码不能超过 128 个字符",
  "password must contain at least 3 character categories": "密码须包含大写字母、小写字母、数字和符号中的至少三类",
  "unauthorized": "登录状态已失效，请重新登录",
  "auth is disabled": "服务未启用登录验证",
  "invalid level": "无效的日志级别",
  "from and to must be provided together": "请选择开始时间和结束时间",
  "'from' must be less than or equal to 'to'": "开始时间不能晚于结束时间",
  "collector lag is": "采集延迟",
};

export function translateApiDetail(detail?: string | null): string {
  if (!detail) return "";
  const translated = apiMessages[detail];
  if (translated) return translated;
  const lag = /^collector lag is (\d+)s$/.exec(detail);
  if (lag) return `采集延迟为 ${lag[1]} 秒`;
  const apiRate = /^api 5xx in 5m: (.+)$/.exec(detail);
  if (apiRate) return `近 5 分钟 API 5xx 错误 ${apiRate[1]}`;
  return detail;
}

export function apiErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail) return translateApiDetail(detail);
    if (error.code === "ECONNABORTED") return "请求超时，请重试";
    if (!error.response) return "无法连接到服务，请检查网络";
  }
  return fallback;
}

export default client;
