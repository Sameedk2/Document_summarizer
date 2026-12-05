import { CheckCircle, Moon, PencilSimpleLine, Sun, WarningCircle } from "@phosphor-icons/react";
import { Link, NavLink } from "react-router-dom";
import { APP_NAME } from "@/config";
import { useHealth } from "@/hooks/documents";
import { useTheme } from "@/hooks/useTheme";
import { cn } from "@/lib/utils";

function ApiStatus() {
  const health = useHealth();
  const label = health.isSuccess ? "API online" : health.isError ? "API offline" : "Checking API";
  const Icon = health.isError ? WarningCircle : CheckCircle;
  return (
    <span
      role="status"
      className={cn(
        "hidden items-center gap-1.5 text-sm sm:inline-flex",
        health.isError ? "text-danger" : "text-muted",
      )}
    >
      <Icon size={16} weight={health.isPending ? "regular" : "fill"} aria-hidden />
      {label}
    </span>
  );
}

export function Header() {
  const { theme, toggle } = useTheme();
  return (
    <header className="sticky top-0 z-40 h-16 border-b border-line bg-paper">
      <div className="mx-auto flex h-full max-w-[1400px] items-center justify-between px-4 sm:px-6 lg:px-10">
        <Link to="/" className="flex items-center gap-2 rounded-full text-lg font-semibold tracking-tight">
          <PencilSimpleLine size={22} className="text-accent" aria-hidden />
          {APP_NAME}
        </Link>
        <nav aria-label="Main" className="flex items-center gap-1 sm:gap-3">
          <NavLink
            to="/library"
            className={({ isActive }) =>
              cn(
                "rounded-full px-4 py-2 text-sm font-medium transition-colors",
                isActive ? "bg-sheet-2 text-ink" : "text-muted hover:bg-sheet-2 hover:text-ink",
              )
            }
          >
            Library
          </NavLink>
          <ApiStatus />
          <button
            type="button"
            onClick={toggle}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            className="grid size-10 place-items-center rounded-full text-muted transition-colors hover:bg-sheet-2 hover:text-ink active:scale-95"
          >
            {theme === "dark" ? <Sun size={20} aria-hidden /> : <Moon size={20} aria-hidden />}
          </button>
        </nav>
      </div>
    </header>
  );
}
