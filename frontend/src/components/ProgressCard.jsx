import { useState } from 'react';
import { ChevronIcon, FlameIcon, HeartIcon, PenIcon, UsersIcon } from './Icons.jsx';

const ICON = { first: PenIcon, ten: PenIcon, hundred: PenIcon, streak: FlameIcon, followers: UsersIcon, likes: HeartIcon };
const iconFor = (id) => ICON[id.split('_')[0]] || PenIcon;
const GROUPS = [
  ['Posting', ['first_post', 'ten_posts', 'hundred_posts']],
  ['Streaks', ['streak_3', 'streak_7', 'streak_30']],
  ['Community', ['followers_10', 'followers_100', 'likes_100']],
];

function StreakRing({ value, target }) {
  const r = 36;
  const c = 2 * Math.PI * r;
  return (
    <div className="streak-ring" role="img" aria-label={`${value} day streak, goal ${target} days`}>
      <svg viewBox="0 0 88 88" width="88" height="88">
        <circle cx="44" cy="44" r={r} className="ring-bg" />
        <circle cx="44" cy="44" r={r} className="ring-fg" strokeDasharray={c} strokeDashoffset={c * (1 - Math.min(value / target, 1))} transform="rotate(-90 44 44)" />
      </svg>
      <span className="streak-num"><strong>{value}</strong><small>{value === 1 ? 'day' : 'days'}</small></span>
    </div>
  );
}

export default function ProgressCard({ data }) {
  const { streak, week, week_start: weekStart, badges, next_milestone: next } = data;
  const [open, setOpen] = useState(false);
  const byId = Object.fromEntries(badges.map((b) => [b.id, b]));
  const earned = badges.filter((b) => b.earned).length;
  const target = [3, 7, 30].find((t) => streak.current < t) ?? 30;
  const dayLabel = (i) => {
    const d = new Date(`${weekStart}T00:00:00Z`);
    d.setUTCDate(d.getUTCDate() + i);
    return d.toLocaleDateString(undefined, { weekday: 'narrow', timeZone: 'UTC' });
  };

  return (
    <section className="progress-card" aria-label="Streaks and badges">
      <div className="progress-top">
        <StreakRing value={streak.current} target={target} />
        <div className="progress-text">
          <h2>{streak.current > 0 ? `${streak.current}-day streak` : 'Start a streak'}</h2>
          <p>
            {streak.current > 0
              ? `Post once a day to reach ${target} days.`
              : 'Post today to begin your streak.'}
            {' '}Best: {streak.longest}.
          </p>
          <ol className="week" aria-label="Posts in the last 7 days">
            {week.map((on, i) => (
              <li key={i} className={on ? 'on' : ''} title={on ? 'Posted' : 'No post'}>
                <span className="dot">{on && <FlameIcon />}</span>
                <small>{dayLabel(i)}</small>
              </li>
            ))}
          </ol>
        </div>
      </div>

      {next && (
        <div className="next" aria-label={`Next milestone: ${next.label}`}>
          <div className="next-head">
            <span>Next milestone</span>
            <strong>{next.label}</strong>
          </div>
          <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={next.target} aria-valuenow={next.progress}>
            <i style={{ width: `${(next.progress / next.target) * 100}%` }} />
          </div>
          <small>{next.progress} of {next.target}</small>
        </div>
      )}

      <h3 className="badges-head">
        <button type="button" className="badges-toggle" aria-expanded={open} aria-controls="badge-panel" onClick={() => setOpen((v) => !v)}>
          <span className="badges-title">Badges <small>{earned} of {badges.length} earned</small></span>
          {!open && (
            <span className="peek" aria-hidden="true">
              {badges.filter((b) => b.earned).slice(0, 5).map((b) => {
                const Icon = iconFor(b.id);
                return <span key={b.id} className="peek-icon"><Icon /></span>;
              })}
            </span>
          )}
          <span className={`chev ${open ? 'open' : ''}`}><ChevronIcon /></span>
        </button>
      </h3>
      {open && (
        <div id="badge-panel" className="badge-panel">
          {GROUPS.map(([title, ids]) => (
            <div key={title} className="badge-group">
              <h4>{title}</h4>
              <ul className="tiles">
                {ids.map((id) => {
                  const b = byId[id];
                  const Icon = iconFor(id);
                  return (
                    <li key={id} className={`tile ${b.earned ? 'earned' : ''}`}>
                      <span className="tile-icon"><Icon /></span>
                      <strong>{b.label}</strong>
                      {b.earned ? (
                        <small>Earned</small>
                      ) : (
                        <>
                          <span className="tile-bar"><i style={{ width: `${(b.progress / b.target) * 100}%` }} /></span>
                          <small>{b.progress} / {b.target}</small>
                        </>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
