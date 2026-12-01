import { useEffect, useRef } from 'react';
import { resolvedTheme } from '../theme.js';

// Cloudflare Turnstile. The default key is Cloudflare's always-pass test key.
const SITE_KEY = import.meta.env.VITE_TURNSTILE_SITE_KEY || '1x00000000000000000000AA';
const SRC = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';

let loader = null;
function loadTurnstile() {
  if (window.turnstile) return Promise.resolve(window.turnstile);
  if (!loader) {
    loader = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = SRC;
      script.async = true;
      script.onload = () => resolve(window.turnstile);
      script.onerror = () => {
        loader = null;
        reject(new Error('load failed'));
      };
      document.head.appendChild(script);
    });
  }
  return loader;
}

export default function Turnstile({ onToken, onError }) {
  const box = useRef(null);
  const handlers = useRef({ onToken, onError });
  handlers.current = { onToken, onError };

  useEffect(() => {
    let widgetId;
    let cancelled = false;
    loadTurnstile()
      .then((turnstile) => {
        if (cancelled || !box.current) return;
        widgetId = turnstile.render(box.current, {
          sitekey: SITE_KEY,
          theme: resolvedTheme(),
          callback: (token) => handlers.current.onToken(token),
          'expired-callback': () => handlers.current.onToken(null),
          'error-callback': () => handlers.current.onError?.('The captcha hit an error. Try again.'),
        });
      })
      .catch(() =>
        handlers.current.onError?.('The captcha could not load. Check your connection and try again.'),
      );
    return () => {
      cancelled = true;
      if (widgetId !== undefined && window.turnstile) window.turnstile.remove(widgetId);
    };
  }, []);

  return <div ref={box} className="captcha" />;
}
