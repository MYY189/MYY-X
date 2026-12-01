import { ReplyIcon, GlobeIcon, TrendIcon, UsersIcon } from './Icons.jsx';
import Logo from './Logo.jsx';
import ThemeToggle from './ThemeToggle.jsx';

const FEATURES = [
  ['Post', ReplyIcon],
  ['Connect', UsersIcon],
  ['Explore', TrendIcon],
  ['Be Global', GlobeIcon],
];

export default function AuthShell({ title, children, footer }) {
  return (
    <div className="auth">
      <ThemeToggle className="auth-theme" />
      <div className="auth-art">
        <Logo variant="lockup" className="on-dark" />
        <p className="tagline">Share More. Be More.</p>
        <h2>Your voice, your people, your world.</h2>
        <ul className="auth-features">
          {FEATURES.map(([label, Icon]) => (
            <li key={label}>
              <span><Icon /></span>
              {label}
            </li>
          ))}
        </ul>
      </div>
      <div className="auth-main">
        <div className="auth-panel">
          <div className="brand auth-brand">
            <Logo variant="lockup" />
          </div>
          <h1>{title}</h1>
          {children}
          <p className="auth-footer">{footer}</p>
        </div>
      </div>
    </div>
  );
}
