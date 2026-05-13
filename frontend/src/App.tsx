import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "./lib/api";
import { isInsideTelegram } from "./lib/telegram";

interface AuthMeResponse {
  user: {
    id: string;
    tg_id: number;
    first_name: string;
    last_name?: string;
    language_code?: string;
  };
  is_new: boolean;
  accounts_count: number;
}

export function App() {
  const enabled = isInsideTelegram();
  const { data, isLoading, error } = useQuery({
    queryKey: ["auth", "me"],
    queryFn: () => api<AuthMeResponse>("/v1/auth/me"),
    enabled,
  });

  if (!enabled) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-4 p-6 text-center">
        <h1 className="text-xl font-semibold">Hisab</h1>
        <p className="text-tg-hint">
          Откройте это приложение из Telegram: бот → кнопка «Открыть Hisab».
        </p>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center p-6">
        <p className="text-tg-hint">Загрузка…</p>
      </div>
    );
  }

  if (error) {
    const message =
      error instanceof ApiError ? `${error.code}: ${error.message}` : (error as Error).message;
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
        <p className="text-red-500">Не удалось подключиться</p>
        <p className="text-tg-hint text-sm">{message}</p>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 p-6 text-center">
      <h1 className="text-2xl font-semibold">Привет, {data?.user.first_name} 👋</h1>
      <p className="text-tg-hint">Hisab v0.1 — скоро здесь будет dashboard.</p>
      <p className="text-tg-hint text-xs">
        Счетов: {data?.accounts_count ?? 0} {data?.is_new ? "· новый пользователь" : ""}
      </p>
    </div>
  );
}
