import { useQuery } from "@tanstack/react-query";
import {
  BrowserRouter,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { BottomTabBar } from "@/components/BottomTabBar";
import { Dashboard } from "@/pages/Dashboard";
import { Stub } from "@/pages/Stub";
import { TransactionsFeed } from "@/pages/Transactions/Feed";
import { TransactionDetail } from "@/pages/Transactions/Detail";
import { AddTransaction } from "@/pages/AddTransaction";
import { ApiError } from "@/lib/api";
import { fetchMe, queryKeys } from "@/lib/queries";
import { isInsideTelegram } from "@/lib/telegram";

function AuthGate({ children }: { children: (firstName: string) => React.ReactNode }) {
  const enabled = isInsideTelegram();
  const { data, isLoading, error } = useQuery({
    queryKey: queryKeys.authMe,
    queryFn: fetchMe,
    enabled,
  });

  if (!enabled) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-4 p-6 text-center">
        <h1 className="text-xl font-semibold">Hisab</h1>
        <p className="text-tg-hint">
          Откройте приложение из Telegram-бота.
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
    const msg = error instanceof ApiError ? `${error.code}: ${error.message}` : (error as Error).message;
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
        <p className="text-red-500">Не удалось подключиться</p>
        <p className="text-xs text-tg-hint">{msg}</p>
      </div>
    );
  }

  return <>{children(data?.user.first_name ?? "друг")}</>;
}

function Layout() {
  const location = useLocation();
  // Hide tab bar on full-screen flows (add/edit, detail).
  const hideTabBar =
    location.pathname.startsWith("/add") || /^\/transactions\/[^/]+$/.test(location.pathname);
  return (
    <>
      <main className="min-h-screen bg-tg-bg text-tg-text">
        <Outlet />
      </main>
      {!hideTabBar && <BottomTabBar />}
    </>
  );
}

export function App() {
  return (
    <AuthGate>
      {(firstName) => (
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<Dashboard firstName={firstName} />} />
              <Route path="/transactions" element={<TransactionsFeed />} />
              <Route path="/transactions/:id" element={<TransactionDetail />} />
              <Route path="/add" element={<AddTransaction />} />
              <Route path="/analytics" element={<Stub title="Аналитика" />} />
              <Route path="/goals" element={<Stub title="Цели" />} />
              <Route path="/settings" element={<Stub title="Настройки" />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      )}
    </AuthGate>
  );
}
