// The MYY logo. It is drawn from the brand PNGs as a mask, so one file works in
// light mode, dark mode, and on the black sign-in panel (set className="on-dark").
export default function Logo({ variant = 'lockup', className = '' }) {
  return <span className={`logo logo-${variant} ${className}`} role="img" aria-label="MYY" />;
}
