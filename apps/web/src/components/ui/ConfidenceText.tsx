interface ConfidenceTextProps {
  confidence: 'high' | 'medium' | 'low';
}

export function ConfidenceText({ confidence }: ConfidenceTextProps) {
  const label =
    confidence === 'high'
      ? 'measured'
      : confidence === 'medium'
        ? 'good estimate'
        : 'rough estimate';

  return <span style={{ color: 'var(--ink-2)', fontSize: 'var(--size-small)' }}>{label}</span>;
}
