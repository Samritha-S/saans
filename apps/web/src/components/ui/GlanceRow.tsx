import { IconChevronRight } from '../Icons';

interface GlanceRowProps {
  label: string;
  advice: string;
  onClick?: () => void;
}

export function GlanceRow({ label, advice, onClick }: GlanceRowProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex min-h-14 w-full items-center justify-between gap-3 border-0 border-t border-rule bg-transparent py-3 text-left text-ink"
      style={{ cursor: onClick ? 'pointer' : 'default' }}
    >
      <div>
        <div className="text-[15px] font-medium text-ink-2">{label}</div>
        <div className="text-[18px] font-normal">{advice}</div>
      </div>
      <IconChevronRight size={20} />
    </button>
  );
}
