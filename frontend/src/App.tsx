import { Suspense, lazy } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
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
import { Onboarding } from "@/pages/Onboarding";
import { AccountsList } from "@/pages/Accounts/List";
import { AccountDetail } from "@/pages/Accounts/Detail";
import { NewAccount } from "@/pages/Accounts/New";
import { TransactionsFeed } from "@/pages/Transactions/Feed";
import { TransactionDetail } from "@/pages/Transactions/Detail";
import { AddTransaction } from "@/pages/AddTransaction";
import { GoalsList } from "@/pages/Goals/List";
import { GoalDetail } from "@/pages/Goals/Detail";
import { NewGoal } from "@/pages/Goals/New";
import { Settings } from "@/pages/Settings";
import { YookassaIntegration } from "@/pages/Settings/Integrations";
import { ImportStatement } from "@/pages/Settings/Import";
import { ReconcileAccount } from "@/pages/Reconcile";
import { ApiError } from "@/lib/api";
import { fetchMe, queryKeys } from "@/lib/queries";
import { isInsideTelegram } from "@/lib/telegram";

// Lazy-load Analytics — Recharts is ~110KB gzipped, only paid on first visit.
const Analytics = lazy(() =>
  import("@/pages/Analytics").then((m) => ({ default: m.Analytics })),
);

function AuthGate({
  children,
}: {
  children: (state: { firstName: string; onboarded: boolean }) => React.ReactNode;
}) {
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
        <p className="text-tg-hint">Откройте приложение из Telegram-бота.</p>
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
    const msg =
      error instanceof ApiError ? `${error.code}: ${error.message}` : (error as Error).message;
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
        <p className="text-red-500">Не удалось подключиться</p>
        <p className="text-xs text-tg-hint">{msg}</p>
      </div>
    );
  }

  return (
    <>
      {children({
        firstName: data?.user.first_name ?? "друг",
        onboarded: data?.onboarded ?? false,
      })}
    </>
  );
}

function Layout() {
  const location = useLocation();
  // Hide tab bar on full-screen flows.
  const fullScreen =
    location.pathname.startsWith("/add") ||
    location.pathname.startsWith("/onboarding") ||
    location.pathname.startsWith("/settings/") ||
    /^\/transactions\/[^/]+$/.test(location.pathname) ||
    /^\/accounts\/[^/]+$/.test(location.pathname) ||
    /^\/goals\/[^/]+$/.test(location.pathname);
  return (
    <>
      <main className="min-h-screen bg-tg-bg text-tg-text">
        <Outlet />
      </main>
      {!fullScreen && <BottomTabBar />}
    </>
  );
}

export function App() {
  const qc = useQueryClient();
  return (
    <AuthGate>
      {({ firstName, onboarded }) => (
        <BrowserRouter>
          {!onboarded ? (
            <Onboarding
              firstName={firstName}
              onDone={() => qc.invalidateQueries({ queryKey: queryKeys.authMe })}
            />
          ) : (
            <Routes>
              <Route element={<Layout />}>
                <Route path="/" element={<Dashboard firstName={firstName} />} />
                <Route path="/transactions" element={<TransactionsFeed />} />
                <Route path="/transactions/:id" element={<TransactionDetail />} />
                <Route path="/add" element={<AddTransaction />} />
                <Route path="/accounts" element={<AccountsList />} />
                <Route path="/accounts/new" element={<NewAccount />} />
                <Route path="/accounts/:id" element={<AccountDetail />} />
                <Route
                  path="/accounts/:id/reconcile"
                  element={<ReconcileAccount />}
                />
                <Route
                  path="/analytics"
                  element={
                    <Suspense
                      fallback={
                        <div className="flex h-full items-center justify-center p-6 text-tg-hint">
                          Загрузка графиков…
                        </div>
                      }
                    >
                      <Analytics />
                    </Suspense>
                  }
                />
                <Route path="/goals" element={<GoalsList />} />
                <Route path="/goals/new" element={<NewGoal />} />
                <Route path="/goals/:id" element={<GoalDetail />} />
                <Route path="/settings" element={<Settings />} />
                <Route
                  path="/settings/integrations/yookassa"
                  element={<YookassaIntegration />}
                />
                <Route path="/settings/import" element={<ImportStatement />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          )}
        </BrowserRouter>
      )}
    </AuthGate>
  );
}
