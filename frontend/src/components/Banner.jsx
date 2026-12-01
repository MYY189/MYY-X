export const BANNER_PRESETS = [
  ['', 'Default'],
  ['preset:aurora', 'Teal'],
  ['preset:sunset', 'Orange'],
  ['preset:ocean', 'Blue'],
  ['preset:forest', 'Green'],
  ['preset:midnight', 'Midnight'],
  ['preset:rose', 'Rose'],
];

// The cover strip at the top of a profile: a flat colour preset, an uploaded image, or the default.
export default function Banner({ value, children }) {
  const preset = value?.startsWith('preset:') ? value.slice(7) : '';
  const style = value && !preset ? { backgroundImage: `url(${value})` } : undefined;
  return (
    <div className={`profile-banner ${preset ? `banner-${preset}` : ''} ${style ? 'has-image' : ''}`} style={style} aria-hidden={children ? undefined : 'true'}>
      {children}
    </div>
  );
}
