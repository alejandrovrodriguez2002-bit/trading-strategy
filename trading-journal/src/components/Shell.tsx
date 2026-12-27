import {
  BookOpen, CalendarDays, CandlestickChart, FileText, Images, LayoutDashboard,
  type LucideIcon, Mic, Settings, Sigma, TriangleAlert,
} from "lucide-react";
import { NavLink, Outlet } from "react-router";

const SECTIONS: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/calendario", label: "Calendario", icon: CalendarDays },
  { to: "/trades", label: "Trades", icon: BookOpen },
  { to: "/estadisticas", label: "Estadísticas", icon: Sigma },
  { to: "/errores", label: "Errores", icon: TriangleAlert },
  { to: "/capturas", label: "Capturas", icon: Images },
  { to: "/notas-de-voz", label: "Notas de voz", icon: Mic },
  { to: "/reportes", label: "Reportes", icon: FileText },
];

function Item({ to, label, icon: Icon }: (typeof SECTIONS)[number]) {
  return (
    <NavLink
      to={to}
      end={to === "/"}
      className={({ isActive }) =>
        `flex items-center gap-3 rounded-lg px-3 py-2 transition ${
          isActive ? "bg-raised font-medium text-ink" : "text-muted hover:bg-raised/60 hover:text-ink"
        }`
      }
    >
      <Icon aria-hidden className="size-4.5" strokeWidth={1.75} />
      {label}
    </NavLink>
  );
}

export function Shell() {
  return (
    <div className="flex h-full">
      <nav aria-label="Principal" className="flex w-56 shrink-0 flex-col gap-1 border-r border-line bg-surface p-3">
        <div className="mb-4 flex items-center gap-2.5 px-3 pt-3">
          <CandlestickChart aria-hidden className="size-5 text-accent" />
          <span className="leading-tight font-semibold">Trading Intelligence Journal</span>
        </div>
        {SECTIONS.map((section) => (
          <Item key={section.to} {...section} />
        ))}
        <div className="mt-auto">
          <Item to="/configuracion" label="Configuración" icon={Settings} />
        </div>
      </nav>
      <div className="min-w-0 flex-1 overflow-y-auto">
        <Outlet />
      </div>
    </div>
  );
}
