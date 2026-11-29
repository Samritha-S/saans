import { IconChevronRight } from './Icons';
import { Expander } from './ui/Expander';

interface MoreScreenProps {
  textSize: 'normal' | 'large' | 'xlarge';
  highContrast: boolean;
  simpleMode: boolean;
  onTextSizeChange: (size: 'normal' | 'large' | 'xlarge') => void;
  onToggleHighContrast: () => void;
  onToggleSimpleMode: () => void;
  onNavigateSubView: (view: 'indoor' | 'onboarding' | 'settings' | 'community') => void;
}

export function MoreScreen({
  textSize,
  highContrast,
  simpleMode,
  onTextSizeChange,
  onToggleHighContrast,
  onToggleSimpleMode,
  onNavigateSubView,
}: MoreScreenProps) {
  return (
    <div className="py-2">
      <h1
        className="mt-0 mb-4 text-[22px] font-bold md:text-[26px]"
        style={{ fontFamily: 'var(--font-display)' }}
      >
        More
      </h1>

      <ul className="m-0 list-none divide-y divide-rule border-t border-b border-rule p-0">
        <li>
          <button
            type="button"
            onClick={() => onNavigateSubView('indoor')}
            className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-3 border-0 bg-transparent py-3 text-left text-ink"
          >
            <div>
              <div className="font-bold">Indoor</div>
              <div className="text-[15px] text-ink-2">
                Home summary, purifier size check and indoor reading
              </div>
            </div>
            <IconChevronRight size={18} />
          </button>
        </li>

        <li>
          <button
            type="button"
            onClick={() => onNavigateSubView('community')}
            className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-3 border-0 bg-transparent py-3 text-left text-ink"
          >
            <div>
              <div className="font-bold">Neighbourhood group</div>
              <div className="text-[15px] text-ink-2">
                Aggregate AQI totals and no-burn week challenge (no names)
              </div>
            </div>
            <IconChevronRight size={18} />
          </button>
        </li>

        <li>
          <button
            type="button"
            onClick={() => onNavigateSubView('settings')}
            className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-3 border-0 bg-transparent py-3 text-left text-ink"
          >
            <div>
              <div className="font-bold">Alerts</div>
              <div className="text-[15px] text-ink-2">AQI threshold, quiet hours and daily cap</div>
            </div>
            <IconChevronRight size={18} />
          </button>
        </li>

        <li>
          <button
            type="button"
            onClick={() => onNavigateSubView('community')}
            className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-3 border-0 bg-transparent py-3 text-left text-ink"
          >
            <div>
              <div className="font-bold">Neighbourhood group</div>
              <div className="text-[15px] text-ink-2">
                Aggregate AQI totals and no-burn week challenge (no names)
              </div>
            </div>
            <IconChevronRight size={18} />
          </button>
        </li>

        <li>
          <button
            type="button"
            onClick={() => onNavigateSubView('settings')}
            className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-3 border-0 bg-transparent py-3 text-left text-ink"
          >
            <div>
              <div className="font-bold">Settings and Privacy</div>
              <div className="text-[15px] text-ink-2">
                Profile, consent switches, export and delete data
              </div>
            </div>
            <IconChevronRight size={18} />
          </button>
        </li>

        <li className="flex min-h-14 items-center justify-between gap-3 py-3">
          <label htmlFor="more-language-select" className="font-bold text-ink">
            Language
          </label>
          <select
            id="more-language-select"
            aria-label="Language"
            defaultValue="en"
            className="min-h-12 border border-rule bg-paper px-3 text-[15px] text-ink"
          >
            <option value="en">English</option>
            <option value="hi" disabled>
              Hindi (coming in v1.1)
            </option>
            <option value="ta" disabled>
              Tamil (coming in v1.1)
            </option>
          </select>
        </li>

        <li className="flex min-h-14 items-center justify-between gap-3 py-3">
          <label htmlFor="more-text-size-select" className="font-bold text-ink">
            Text size
          </label>
          <select
            id="more-text-size-select"
            aria-label="Text size"
            value={textSize}
            onChange={(e) => onTextSizeChange(e.target.value as 'normal' | 'large' | 'xlarge')}
            className="min-h-12 border border-rule bg-paper px-3 text-[15px] text-ink"
          >
            <option value="normal">Normal</option>
            <option value="large">Large</option>
            <option value="xlarge">Extra Large</option>
          </select>
        </li>

        <li>
          <button
            type="button"
            aria-pressed={highContrast}
            onClick={onToggleHighContrast}
            className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-3 border-0 bg-transparent py-3 text-left text-ink"
          >
            <div>
              <div className="font-bold">High contrast</div>
              <div className="text-[15px] text-ink-2">Stronger black-and-white contrast</div>
            </div>
            <span className="text-[15px] font-bold underline">{highContrast ? 'On' : 'Off'}</span>
          </button>
        </li>

        <li>
          <button
            type="button"
            aria-pressed={simpleMode}
            onClick={onToggleSimpleMode}
            className="flex min-h-14 w-full cursor-pointer items-center justify-between gap-3 border-0 bg-transparent py-3 text-left text-ink"
          >
            <div>
              <div className="font-bold">Simple mode</div>
              <div className="text-[15px] text-ink-2">
                Larger type, fewer rows and one task at a time
              </div>
            </div>
            <span className="text-[15px] font-bold underline">{simpleMode ? 'On' : 'Off'}</span>
          </button>
        </li>
      </ul>

      <div className="mt-4">
        <Expander label="About this data">
          <div className="grid gap-2 text-[15px] text-ink-2">
            <p className="m-0">
              <strong className="text-ink">Sources:</strong> CPCB and state monitoring stations
              where nearby; Open-Meteo weather-model estimates when no station is within range.
            </p>
            <p className="m-0">
              <strong className="text-ink">Updates:</strong> Hourly readings when online; cached on
              this device for offline viewing.
            </p>
            <p className="m-0">
              <strong className="text-ink">Confidence:</strong> &ldquo;measured&rdquo; means direct
              inputs, &ldquo;good estimate&rdquo; means modeled with verified factors, and
              &ldquo;rough estimate&rdquo; means default routine assumptions or unverified constants
              were used.
            </p>
            <p className="m-0">
              <strong className="text-ink">About Saans:</strong> Saans (Hindi for breath) helps
              families plan their day around the air.
            </p>
          </div>
        </Expander>

        <Expander label="Help">
          <div className="grid gap-3 text-[15px] text-ink-2">
            <p className="m-0">
              If anyone has trouble breathing, chest pain, or dizziness, call{' '}
              <strong className="text-ink">112</strong> right away.
            </p>
            <p className="m-0">
              Offline mode keeps your last air reading and plan on this device. Ask requires an
              internet connection.
            </p>
            <div>
              <button
                type="button"
                onClick={() => onNavigateSubView('onboarding')}
                className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-[15px] font-medium text-teal underline"
              >
                Run household setup again
              </button>
            </div>
          </div>
        </Expander>
      </div>
    </div>
  );
}
