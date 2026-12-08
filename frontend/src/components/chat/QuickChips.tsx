import type { ChatPayload, QuickAction } from '../../types';

export const QUICK_ACTIONS: readonly QuickAction[] = [
  {
    id: 'profile',
    label: 'My profile',
    payload: { action: 'profile' },
  },
  {
    id: 'balance',
    label: 'My leave balance',
    payload: { action: 'balance' },
  },
  {
    id: 'history',
    label: 'My leave history',
    payload: { action: 'history' },
  },
  {
    id: 'casual-policy',
    label: 'Casual leave policy',
    payload: { message: 'How many casual leaves do I get per year?' },
  },
  {
    id: 'carry-forward',
    label: 'Carry-forward policy',
    payload: { message: 'Can I carry forward 12 leaves?' },
  },
] as const;

interface QuickChipsProps {
  onSelect: (label: string, payload: ChatPayload) => void;
  disabled?: boolean;
}

export function QuickChips({ onSelect, disabled = false }: QuickChipsProps) {
  return (
    <div
      role="region"
      aria-label="Quick actions"
      className="flex items-center gap-1.5 sm:gap-2 overflow-x-auto pb-1 no-scrollbar"
    >
      {QUICK_ACTIONS.map((item) => (
        <button
          key={item.id}
          type="button"
          disabled={disabled}
          onClick={() => onSelect(item.label, item.payload)}
          className="px-3 py-1.5 rounded-full border border-border bg-surface text-xs sm:text-[13px] font-medium text-ink whitespace-nowrap shrink-0 hover:bg-subtle transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:opacity-45 disabled:cursor-not-allowed"
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
