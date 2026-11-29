import { useState } from 'react';
import { Sheet } from './Sheet';

export interface SourceItem {
  index: number;
  title: string;
  source: string;
  url: string;
  fetchedAt: string;
}

export function SourceRef({ item }: { item: SourceItem }) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={`Source ${item.index}: ${item.title}`}
        style={{
          appearance: 'none',
          background: 'transparent',
          border: 'none',
          color: 'var(--teal)',
          textDecoration: 'underline',
          fontFamily: 'var(--font-body)',
          fontSize: 'var(--size-small)',
          fontWeight: 500,
          padding: '0 4px',
          minHeight: '48px',
          cursor: 'pointer',
        }}
      >
        [{item.index}]
      </button>
      <Sheet open={open} title={`Source [${item.index}]`} onClose={() => setOpen(false)}>
        <div style={{ display: 'grid', gap: 'var(--space-3)' }}>
          <div>
            <strong>{item.title}</strong> ({item.source})
          </div>
          <div style={{ fontSize: 'var(--size-small)', color: 'var(--ink-2)' }}>
            Checked on {item.fetchedAt}
          </div>
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            style={{ color: 'var(--teal)', wordBreak: 'break-all' }}
          >
            {item.url}
          </a>
        </div>
      </Sheet>
    </>
  );
}
