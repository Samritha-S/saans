import { useState, type ReactNode } from 'react';
import { IconChevronDown } from '../Icons';

interface ExpanderProps {
  label: string;
  children: ReactNode;
  defaultOpen?: boolean;
}

export function Expander({ label, children, defaultOpen = false }: ExpanderProps) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className="border-t border-rule">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex min-h-12 w-full cursor-pointer items-center justify-between border-0 bg-transparent py-3 text-left text-[15px] font-medium text-teal"
      >
        <span>{label}</span>
        <span
          className="inline-flex"
          style={{
            transform: open ? 'rotate(180deg)' : 'rotate(0deg)',
            transition: 'transform var(--motion-fast) ease',
          }}
        >
          <IconChevronDown size={20} />
        </span>
      </button>
      {open && <div className="pb-4">{children}</div>}
    </div>
  );
}
