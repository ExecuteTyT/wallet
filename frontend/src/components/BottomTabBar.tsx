import { NavLink } from "react-router-dom";

const tabs = [
  { to: "/", label: "Главная", icon: "🏠" },
  { to: "/transactions", label: "Операции", icon: "📋" },
  { to: "/analytics", label: "Аналитика", icon: "📊" },
  { to: "/goals", label: "Цели", icon: "🎯" },
  { to: "/settings", label: "Ещё", icon: "⚙️" },
];

export function BottomTabBar() {
  return (
    <nav className="fixed bottom-0 left-0 right-0 z-30 flex h-14 items-stretch border-t border-tg-hint/20 bg-tg-bg pb-[env(safe-area-inset-bottom)]">
      {tabs.map((t) => (
        <NavLink
          key={t.to}
          to={t.to}
          end={t.to === "/"}
          className={({ isActive }) =>
            `flex flex-1 flex-col items-center justify-center gap-0.5 text-xs ${
              isActive ? "text-tg-button" : "text-tg-hint"
            }`
          }
        >
          <span className="text-lg leading-none">{t.icon}</span>
          <span>{t.label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
