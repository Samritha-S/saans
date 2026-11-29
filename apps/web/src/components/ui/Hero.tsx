import { useEffect, useState } from 'react';
import type { NaqiCategory } from '@airwise/shared';
import { aqiFieldTokens } from '../../utils/ist';
import { AqiMarker } from '../Icons';

interface HeroProps {
  aqi: number;
  category: NaqiCategory;
  verdict: string;
  isEstimated: boolean;
  simpleMode?: boolean;
}

export function Hero({ aqi, category, verdict, isEstimated, simpleMode = false }: HeroProps) {
  const { bg, fg } = aqiFieldTokens(category);
  const [speaking, setSpeaking] = useState(false);
  const [speechNotice, setSpeechNotice] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  function handleReadAloud() {
    if (
      typeof window === 'undefined' ||
      !('speechSynthesis' in window) ||
      typeof SpeechSynthesisUtterance === 'undefined'
    ) {
      setSpeechNotice('Read-aloud is not supported in this browser.');
      return;
    }
    setSpeechNotice(null);
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(`AQI ${aqi}, ${category}. ${verdict}`);
    utterance.lang = 'en-IN';
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => {
      setSpeaking(false);
      setSpeechNotice('Read-aloud could not start in this browser.');
    };
    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  }

  return (
    <section
      className="hero-field w-full"
      aria-label={`AQI ${aqi}, ${category}`}
      style={{ backgroundColor: bg, color: fg }}
    >
      <div className="mx-auto max-w-[960px] px-5 py-6">
        {isEstimated && <div className="mb-1 text-[13px] font-medium">Estimated AQI</div>}

        <div
          role="status"
          aria-live="polite"
          aria-label={`AQI ${aqi}, ${category}`}
          className="tabular-nums text-[clamp(88px,12vw,128px)] font-bold leading-[0.95] tracking-[-0.03em]"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          {aqi}
        </div>

        <div className="mt-2 flex items-center gap-2 text-[22px] font-bold">
          <AqiMarker category={category} size={22} />
          <span>{category}</span>
        </div>

        <p className="mt-3 mb-0 max-w-[42ch] text-[18px] font-bold leading-[1.35] md:text-[22px]">
          {verdict}
        </p>

        <div className="mt-3 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={handleReadAloud}
            className="min-h-12 cursor-pointer border border-current bg-transparent px-3 py-1.5 text-[15px] font-bold text-current underline"
          >
            {speaking ? 'Stop reading' : simpleMode ? 'Listen to verdict' : 'Read aloud'}
          </button>
          {speechNotice && (
            <span role="status" className="text-[15px]">
              {speechNotice}
            </span>
          )}
        </div>
      </div>
    </section>
  );
}
