import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth.jsx';

export const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || '';
const SRC = 'https://accounts.google.com/gsi/client';

let loader = null;
function loadGoogle() {
  if (window.google?.accounts?.id) return Promise.resolve(window.google);
  if (!loader) {
    loader = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = SRC;
      script.async = true;
      script.onload = () => resolve(window.google);
      script.onerror = () => {
        loader = null;
        reject(new Error('load failed'));
      };
      document.head.appendChild(script);
    });
  }
  return loader;
}

// "Continue with Google". Hidden unless VITE_GOOGLE_CLIENT_ID is set.
export default function GoogleButton({ onError }) {
  const { googleLogin } = useAuth();
  const navigate = useNavigate();
  const box = useRef(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return undefined;
    let cancelled = false;
    loadGoogle()
      .then((google) => {
        if (cancelled || !box.current) return;
        google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: async ({ credential }) => {
            try {
              await googleLogin(credential);
              navigate('/verify', { replace: true });
            } catch (err) {
              onError?.(err.message);
            }
          },
        });
        google.accounts.id.renderButton(box.current, {
          theme: 'outline',
          size: 'large',
          text: 'continue_with',
          shape: 'pill',
          width: Math.min(box.current.clientWidth || 320, 400),
        });
      })
      .catch(() => setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (!GOOGLE_CLIENT_ID) {
    // In development, show where the button will appear and how to switch it on.
    if (!import.meta.env.DEV) return null;
    return (
      <div className="google">
        <div className="divider"><span>or</span></div>
        <button type="button" className="google-fake" disabled>
          <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
            <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.5 5.4 2.6 13.2l7.9 6.1C12.4 13.5 17.7 9.5 24 9.5z" />
            <path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8c4.4-4.1 7.1-10.1 7.1-17.5z" />
            <path fill="#FBBC05" d="M10.5 28.7a14.5 14.5 0 0 1 0-9.4l-7.9-6.1a24 24 0 0 0 0 21.6l7.9-6.1z" />
            <path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.5-5.8c-2.1 1.4-4.9 2.3-8.4 2.3-6.3 0-11.6-4.2-13.5-9.9l-7.9 6.1C6.5 42.6 14.6 48 24 48z" />
          </svg>
          Continue with Google
        </button>
        <p className="hint center">Google sign-in is switched off. Add <code>VITE_GOOGLE_CLIENT_ID</code> to <code>frontend/.env</code> and <code>GOOGLE_CLIENT_ID</code> to <code>backend/.env</code>, then restart both.</p>
      </div>
    );
  }
  return (
    <div className="google">
      <div className="divider"><span>or</span></div>
      <div ref={box} className="google-box" />
      {failed && <p className="error">Google sign-in could not load. Check your connection.</p>}
    </div>
  );
}
