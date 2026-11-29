import { IconOffline } from '../Icons';

interface OfflineLineProps {
  timeLabel: string;
}

export function OfflineLine({ timeLabel }: OfflineLineProps) {
  return (
    <p
      role="status"
      className="mt-0 mb-3 flex items-center gap-2 border-b border-rule pb-2 text-[15px] text-ink"
    >
      <IconOffline size={18} />
      <span>You&apos;re offline. Showing data from {timeLabel}.</span>
    </p>
  );
}
