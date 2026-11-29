import { AirDayRibbon, type RibbonHour } from './AirDayRibbon';

interface RibbonSeries {
  label: string;
  hours: RibbonHour[];
}

interface StackedRibbonsProps {
  series: RibbonSeries[];
  summaryText?: string;
}

export function StackedRibbons({ series, summaryText }: StackedRibbonsProps) {
  return (
    <div style={{ display: 'grid', gap: 'var(--space-3)' }}>
      {series.map((item) => (
        <AirDayRibbon key={item.label} title={item.label} hours={item.hours} compact />
      ))}
      {summaryText && (
        <p style={{ margin: 0, fontSize: 'var(--size-body)', color: 'var(--ink)' }}>
          {summaryText}
        </p>
      )}
    </div>
  );
}
