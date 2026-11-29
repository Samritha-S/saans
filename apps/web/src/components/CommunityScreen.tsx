import { useEffect, useState, type FormEvent } from 'react';
import {
  createCommunityGroup,
  fetchCommunityGroup,
  joinCommunityGroup,
  toggleCommunityChallenge,
  toggleCommunityPlan,
  type ApiCommunityGroup,
} from '../api/client';

export const COMMUNITY_CODE_KEY = 'airwise_community_code';

interface CommunityScreenProps {
  city: string;
  onBack?: () => void;
}

export function CommunityScreen({ city, onBack }: CommunityScreenProps) {
  const [group, setGroup] = useState<ApiCommunityGroup | null>(null);
  const [groupName, setGroupName] = useState('');
  const [inviteInput, setInviteInput] = useState('');
  const [status, setStatus] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let savedCode: string | null = null;
    try {
      savedCode = localStorage.getItem(COMMUNITY_CODE_KEY);
    } catch {
      savedCode = null;
    }
    if (!savedCode) return;
    fetchCommunityGroup(savedCode)
      .then((g) => {
        if (!cancelled) setGroup(g);
      })
      .catch(() => {
        // Ignore if session reset on server
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function saveCode(code: string) {
    try {
      localStorage.setItem(COMMUNITY_CODE_KEY, code);
    } catch {
      // Ignore storage errors
    }
  }

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    const trimmed = groupName.trim();
    if (trimmed.length < 2 || busy) return;
    setBusy(true);
    setStatus(null);
    try {
      const created = await createCommunityGroup(trimmed, city);
      saveCode(created.invite_code);
      setGroup(created);
      setGroupName('');
      setStatus(`Group created. Share invite code ${created.invite_code} with neighbours.`);
    } catch {
      setStatus('Could not create group right now. Try again shortly.');
    } finally {
      setBusy(false);
    }
  }

  async function handleJoin(e: FormEvent) {
    e.preventDefault();
    const code = inviteInput.trim().toUpperCase();
    if (code.length < 4 || busy) return;
    setBusy(true);
    setStatus(null);
    try {
      const joined = await joinCommunityGroup(code);
      saveCode(joined.invite_code);
      setGroup(joined);
      setInviteInput('');
      setStatus(`Joined ${joined.label}.`);
    } catch {
      setStatus('Invite code not found or rate limit reached.');
    } finally {
      setBusy(false);
    }
  }

  async function handleTogglePlan() {
    if (!group || busy) return;
    setBusy(true);
    try {
      const updated = await toggleCommunityPlan(group.invite_code, !group.user_following_plan);
      setGroup(updated);
    } catch {
      setStatus('Could not update count right now.');
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleChallenge() {
    if (!group || busy) return;
    setBusy(true);
    try {
      const updated = await toggleCommunityChallenge(
        group.invite_code,
        !group.user_joined_challenge,
      );
      setGroup(updated);
    } catch {
      setStatus('Could not update challenge count right now.');
    } finally {
      setBusy(false);
    }
  }

  function handleLeaveLocal() {
    try {
      localStorage.removeItem(COMMUNITY_CODE_KEY);
    } catch {
      // Ignore
    }
    setGroup(null);
    setStatus('Left group on this device.');
  }

  return (
    <div className="grid gap-6 py-2 pb-12">
      {onBack && (
        <div>
          <button
            type="button"
            onClick={onBack}
            className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-[15px] font-medium text-teal underline"
          >
            ← Back to More
          </button>
        </div>
      )}

      <section aria-labelledby="community-heading">
        <h1
          id="community-heading"
          className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Neighbourhood group
        </h1>
        <p className="mt-0 mb-4 text-[15px] text-ink-2">
          Privacy-first: groups show only anonymous household totals. No names, photos, or
          individual activity are ever stored or shared.
        </p>

        {group ? (
          <div className="grid gap-5 border-t border-rule pt-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2
                className="m-0 text-[20px] font-bold"
                style={{ fontFamily: 'var(--font-display)' }}
              >
                {group.label} ({group.city})
              </h2>
              <span className="tabular-nums text-[15px] font-bold text-ink">
                Invite code: {group.invite_code}
              </span>
            </div>

            <dl className="m-0 grid gap-2 border-t border-b border-rule py-3">
              <div className="flex justify-between">
                <dt className="text-ink-2">Households in group</dt>
                <dd className="tabular-nums m-0 font-bold">{group.member_count}</dd>
              </div>
              {group.aggregates_hidden ? (
                <p className="m-0 border-t border-rule pt-2 text-[15px] text-ink-2">
                  Not enough members yet to show group totals.
                </p>
              ) : (
                <>
                  <div className="flex justify-between border-t border-rule pt-2">
                    <dt className="text-ink-2">Current {group.city} AQI</dt>
                    <dd className="tabular-nums m-0 font-bold">{group.avg_aqi ?? '—'}</dd>
                  </div>
                  <div className="flex justify-between border-t border-rule pt-2">
                    <dt className="text-ink-2">Following today&apos;s plan</dt>
                    <dd className="tabular-nums m-0 font-bold">
                      {group.following_plan_count ?? 0}
                    </dd>
                  </div>
                  <div className="flex justify-between border-t border-rule pt-2">
                    <dt className="text-ink-2">{group.challenge_title}</dt>
                    <dd className="tabular-nums m-0 font-bold">
                      {group.challenge_participants ?? 0} joined
                    </dd>
                  </div>
                </>
              )}
            </dl>

            <div className="grid gap-3">
              <label className="flex min-h-12 items-center gap-3">
                <input
                  type="checkbox"
                  checked={group.user_following_plan}
                  onChange={() => void handleTogglePlan()}
                  disabled={busy}
                  className="h-5 w-5"
                />
                <span>Count my household as following today&apos;s plan (anonymous)</span>
              </label>

              <label className="flex min-h-12 items-center gap-3">
                <input
                  type="checkbox"
                  checked={group.user_joined_challenge}
                  onChange={() => void handleToggleChallenge()}
                  disabled={busy}
                  className="h-5 w-5"
                />
                <span>Join {group.challenge_title} (anonymous counter)</span>
              </label>
            </div>

            <div>
              <button
                type="button"
                onClick={handleLeaveLocal}
                className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-[15px] font-medium text-ink-2 underline"
              >
                Switch or leave group
              </button>
            </div>
          </div>
        ) : (
          <div className="grid gap-6 border-t border-rule pt-4">
            <form onSubmit={handleCreate} className="grid max-w-[26rem] gap-3">
              <h2
                className="m-0 text-[18px] font-bold"
                style={{ fontFamily: 'var(--font-display)' }}
              >
                Create a neighbourhood group
              </h2>
              <label className="grid gap-1">
                <span className="text-[15px] font-medium">Area or RWA name</span>
                <input
                  type="text"
                  value={groupName}
                  onChange={(e) => setGroupName(e.target.value)}
                  placeholder="e.g. Block B RWA"
                  maxLength={60}
                  className="min-h-12 border border-rule bg-paper px-3 text-ink"
                />
              </label>
              <div>
                <button
                  type="submit"
                  disabled={busy || groupName.trim().length < 2}
                  className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
                >
                  Create group
                </button>
              </div>
            </form>

            <form
              onSubmit={handleJoin}
              className="grid max-w-[26rem] gap-3 border-t border-rule pt-4"
            >
              <h2
                className="m-0 text-[18px] font-bold"
                style={{ fontFamily: 'var(--font-display)' }}
              >
                Join with an invite code
              </h2>
              <label className="grid gap-1">
                <span className="text-[15px] font-medium">Invite code</span>
                <input
                  type="text"
                  value={inviteInput}
                  onChange={(e) => setInviteInput(e.target.value.toUpperCase())}
                  placeholder="e.g. A7K9P2"
                  maxLength={12}
                  className="min-h-12 border border-rule bg-paper px-3 uppercase text-ink"
                />
              </label>
              <div>
                <button
                  type="submit"
                  disabled={busy || inviteInput.trim().length < 4}
                  className="min-h-12 cursor-pointer border border-rule bg-paper px-5 text-[15px] font-bold text-ink"
                >
                  Join group
                </button>
              </div>
            </form>
          </div>
        )}

        {status && (
          <p role="status" className="mt-4 mb-0 font-bold text-ink">
            {status}
          </p>
        )}
      </section>
    </div>
  );
}
