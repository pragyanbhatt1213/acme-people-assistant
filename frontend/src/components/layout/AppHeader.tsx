import type { Theme } from '../../hooks/useTheme';
import type { EmployeeSummary } from '../../types';
import { Button } from '../ui/Button';
import { ThemeToggle } from './ThemeToggle';

interface AppHeaderProps {
  employee: EmployeeSummary;
  theme: Theme;
  onToggleTheme: () => void;
  onSignOut: () => void;
  isSigningOut?: boolean;
}

export function AppHeader({
  employee,
  theme,
  onToggleTheme,
  onSignOut,
  isSigningOut = false,
}: AppHeaderProps) {
  return (
    <header className="w-full border-b border-border bg-surface shrink-0">
      <div className="max-w-6xl mx-auto px-3.5 sm:px-6 h-14 flex items-center justify-between gap-2 sm:gap-4">
        <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
          <div
            aria-hidden="true"
            className="w-8 h-8 rounded-lg bg-accent text-accent-ink flex items-center justify-center text-sm font-semibold select-none"
          >
            A
          </div>
          <span className="text-[15px] font-semibold tracking-tight text-ink whitespace-nowrap">
            Acme People
          </span>
        </div>

        <div className="flex items-center justify-end gap-1.5 sm:gap-3 min-w-0 flex-1">
          <span
            title={`${employee.name} · EMP-${employee.employee_code}`}
            className="text-xs sm:text-sm text-muted truncate tabular-nums min-w-0"
          >
            {employee.name} · EMP-{employee.employee_code}
          </span>
          <ThemeToggle theme={theme} onToggle={onToggleTheme} />
          <Button
            variant="outline"
            size="sm"
            onClick={onSignOut}
            isLoading={isSigningOut}
          >
            Sign out
          </Button>
        </div>
      </div>
    </header>
  );
}
