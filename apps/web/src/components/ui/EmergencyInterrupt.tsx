import { useEffect, useState } from 'react';
import { IconPhone } from '../Icons';

interface EmergencyInterruptProps {
  message?: string;
  onDismiss: () => void;
}

export function EmergencyInterrupt({
  message = 'This sounds like a medical emergency. Seek urgent medical care right away.',
  onDismiss,
}: EmergencyInterruptProps) {
  const [secondsLeft, setSecondsLeft] = useState(5);

  useEffect(() => {
    if (secondsLeft <= 0) return;
    const timer = window.setTimeout(() => setSecondsLeft((s) => s - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [secondsLeft]);

  return (
    <div
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="emergency-title"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 80,
        backgroundColor: 'var(--paper)',
        color: 'var(--ink)',
        padding: 'var(--space-7) 20px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        gap: 'var(--space-5)',
      }}
    >
      <div style={{ maxWidth: '560px', margin: '0 auto', width: '100%' }}>
        <h1
          id="emergency-title"
          style={{
            margin: '0 0 var(--space-3)',
            fontFamily: 'var(--font-display)',
            fontSize: 'var(--size-h1)',
          }}
        >
          Call 112 now
        </h1>
        <p style={{ margin: '0 0 var(--space-5)', fontSize: 'var(--size-h2)', lineHeight: 1.35 }}>
          {message}
        </p>

        <a
          href="tel:112"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 'var(--space-3)',
            backgroundColor: 'var(--aqi-very-poor)',
            color: 'var(--aqi-text-very-poor)',
            textDecoration: 'none',
            fontFamily: 'var(--font-display)',
            fontSize: 'var(--size-h1)',
            fontWeight: 700,
            minHeight: '72px',
            padding: 'var(--space-4)',
            borderRadius: 'var(--radius-1)',
          }}
        >
          <IconPhone size={28} />
          <span>Call 112</span>
        </a>

        <div style={{ marginTop: 'var(--space-5)' }}>
          <button type="button" className="btn" disabled={secondsLeft > 0} onClick={onDismiss}>
            {secondsLeft > 0 ? `Return available in ${secondsLeft}s` : 'Return to app'}
          </button>
        </div>
      </div>
    </div>
  );
}
