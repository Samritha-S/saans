import type { NaqiCategory } from '@airwise/shared';

interface IconProps {
  size?: number;
  title?: string;
}

function SvgIcon({ size = 22, title, children }: IconProps & { children: React.ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="square"
      strokeLinejoin="miter"
      aria-hidden={title ? undefined : true}
      role={title ? 'img' : undefined}
    >
      {title ? <title>{title}</title> : null}
      {children}
    </svg>
  );
}

export function IconToday(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v3M12 19v3M2 12h3M19 12h3" />
    </SvgIcon>
  );
}

export function IconPlan(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M4 6h16M4 12h16M4 18h10" />
    </SvgIcon>
  );
}

export function IconAsk(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M4 4h16v12H8l-4 4V4z" />
    </SvgIcon>
  );
}

export function IconImpact(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M4 20V12M10 20V6M16 20V10M22 20H2" />
    </SvgIcon>
  );
}

export function IconMore(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <rect x="4" y="10" width="3" height="3" fill="currentColor" />
      <rect x="10.5" y="10" width="3" height="3" fill="currentColor" />
      <rect x="17" y="10" width="3" height="3" fill="currentColor" />
    </SvgIcon>
  );
}

export function IconChevronRight(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M9 6l6 6-6 6" />
    </SvgIcon>
  );
}

export function IconChevronDown(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M6 9l6 6 6-6" />
    </SvgIcon>
  );
}

export function IconWindow(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <rect x="4" y="4" width="16" height="16" />
      <path d="M12 4v16M4 12h16" />
    </SvgIcon>
  );
}

export function IconMask(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M4 10h16v5c0 3-4 5-8 5s-8-2-8-5v-5z" />
      <path d="M4 11L2 9M20 11l2-2" />
    </SvgIcon>
  );
}

export function IconWalk(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <circle cx="12" cy="5" r="2" />
      <path d="M12 7v6l-3 7M12 13l3 7M8 11l4-2 4 2" />
    </SvgIcon>
  );
}

export function IconHome(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M3 11l9-8 9 8v10H3V11z" />
      <path d="M9 21v-6h6v6" />
    </SvgIcon>
  );
}

export function IconClock(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </SvgIcon>
  );
}

export function IconLocation(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M12 21s-6-6-6-11a6 6 0 1 1 12 0c0 5-6 11-6 11z" />
      <circle cx="12" cy="10" r="2" />
    </SvgIcon>
  );
}

export function IconPurifier(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <rect x="6" y="3" width="12" height="18" />
      <path d="M9 8h6M9 12h6M10 17h4" />
    </SvgIcon>
  );
}

export function IconAlert(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M12 3l9 16H3L12 3z" />
      <path d="M12 10v4M12 17h.01" />
    </SvgIcon>
  );
}

export function IconOffline(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M3 3l18 18M6 16h12a3 3 0 0 0 0-6h-1" />
    </SvgIcon>
  );
}

export function IconPhone(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M5 4h4l2 5-3 2a12 12 0 0 0 5 5l2-3 5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z" />
    </SvgIcon>
  );
}

export function IconCheck(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M5 12l5 5L20 7" />
    </SvgIcon>
  );
}

export function IconClose(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <path d="M6 6l12 12M18 6L6 18" />
    </SvgIcon>
  );
}

export function IconInfo(props: IconProps) {
  return (
    <SvgIcon {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5M12 8h.01" />
    </SvgIcon>
  );
}

/**
 * Six distinct AQI marker shapes (ui-design.md §5.5):
 * Good = open circle, Satisfactory = filled circle, Moderate = square,
 * Poor = triangle, Very Poor = diamond, Severe = filled diamond with bar.
 */
export function AqiMarker({ category, size = 20 }: { category: NaqiCategory; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      aria-hidden="true"
      style={{ flexShrink: 0 }}
    >
      {category === 'Good' && (
        <circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" strokeWidth="2.5" />
      )}
      {category === 'Satisfactory' && <circle cx="12" cy="12" r="8" fill="currentColor" />}
      {category === 'Moderate' && <rect x="5" y="5" width="14" height="14" fill="currentColor" />}
      {category === 'Poor' && <polygon points="12,3 21,20 3,20" fill="currentColor" />}
      {category === 'Very Poor' && (
        <polygon
          points="12,2 22,12 12,22 2,12"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
        />
      )}
      {category === 'Severe' && (
        <>
          <polygon points="12,2 21,11 12,20 3,11" fill="currentColor" />
          <rect x="4" y="21" width="16" height="2.5" fill="currentColor" />
        </>
      )}
    </svg>
  );
}
