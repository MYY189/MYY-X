import { useEffect, useState } from 'react';
import { getTheme, setTheme } from '../theme.js';
import { MonitorIcon, MoonIcon, SunIcon } from './Icons.jsx';

const MODES = [
  ['light', 'Light', SunIcon],
  ['dark', 'Dark', MoonIcon],
  ['system', 'System', MonitorIcon],
];

function useThemeMode() {
  const [mode, setMode] = useState(getTheme);
  useEffect(() => {
    const sync = () => setMode(getTheme());
    window.addEventListener('myy:theme', sync);
    window.addEventListener('storage', sync); // another tab changed it
    return () => {
      window.removeEventListener('myy:theme', sync);
      window.removeEventListener('storage', sync);
    };
  }, []);
  return mode;
}

// segmented: three labelled buttons. Otherwise a single button that cycles Light, Dark, System.
export default function ThemeToggle({ segmented = false, className = '' }) {
  const mode = useThemeMode();

  if (segmented) {
    return (
      <div className={`theme-seg ${className}`} role="group" aria-label="Color theme">
        {MODES.map(([value, label, Icon]) => (
          <button key={value} type="button" aria-pressed={mode === value} onClick={() => setTheme(value)}>
            <Icon />
            {label}
          </button>
        ))}
      </div>
    );
  }

  const index = MODES.findIndex(([value]) => value === mode);
  const [, label, Icon] = MODES[index];
  const [nextValue, nextLabel] = MODES[(index + 1) % MODES.length];
  return (
    <button
      type="button"
      className={`theme-cycle ${className}`}
      aria-label={`Theme: ${label}. Switch to ${nextLabel}`}
      onClick={() => setTheme(nextValue)}
    >
      <Icon />
      <span>{label}</span>
    </button>
  );
}
