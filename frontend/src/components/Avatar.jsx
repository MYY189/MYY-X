import { avatarHue } from '../util.js';

export default function Avatar({ username, url, size = 40 }) {
  const style = { width: size, height: size, fontSize: size * 0.42 };
  if (url) return <img className="avatar" src={url} alt="" style={style} />;
  return (
    <span
      className="avatar"
      aria-hidden="true"
      style={{ ...style, background: `hsl(${avatarHue(username)} 52% 40%)` }}
    >
      {username.slice(0, 1).toUpperCase()}
    </span>
  );
}
