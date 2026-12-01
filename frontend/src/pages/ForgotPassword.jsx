import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api.js';
import AuthShell from '../components/AuthShell.jsx';

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [step, setStep] = useState('email'); // email -> reset
  const [email, setEmail] = useState('');
  const [challenge, setChallenge] = useState(null);
  const [form, setForm] = useState({ code: '', password: '' });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const run = async (fn) => {
    setBusy(true);
    setError('');
    try {
      await fn();
    } catch (err) {
      setError(err.fields?.password || err.message);
    } finally {
      setBusy(false);
    }
  };

  const sendCode = (e) => {
    e.preventDefault();
    run(async () => {
      const data = await api('/auth/password/forgot/', { method: 'POST', body: { email } });
      setChallenge(data.challenge);
      setStep('reset');
    });
  };

  const reset = (e) => {
    e.preventDefault();
    run(async () => {
      await api('/auth/password/reset/', {
        method: 'POST',
        body: { challenge, code: form.code, password: form.password },
      });
      navigate('/login', { replace: true, state: { message: 'Password updated. Sign in with your new password.' } });
    });
  };

  if (step === 'email') {
    return (
      <AuthShell title="Reset your password" footer={<Link to="/login">Back to sign in</Link>}>
        <p className="lede">Enter your account email and we’ll send a 6-digit code.</p>
        <form className="form" onSubmit={sendCode}>
          <label>
            Email
            <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </label>
          {error && <p className="error" role="alert">{error}</p>}
          <button className="btn wide" type="submit" disabled={busy}>
            {busy ? 'Sending…' : 'Send code'}
          </button>
        </form>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Choose a new password"
      footer={
        <button type="button" className="link-button" onClick={() => setStep('email')}>
          Use a different email or request a new code
        </button>
      }
    >
      <p className="lede">If an account exists for that email, a code is on its way. It expires in 10 minutes.</p>
      <form className="form" onSubmit={reset}>
        <label>
          6-digit code
          <input
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            value={form.code}
            onChange={(e) => setForm({ ...form, code: e.target.value.replace(/\D/g, '') })}
            required
          />
        </label>
        <label>
          New password
          <input
            type="password"
            autoComplete="new-password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            required
          />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn wide" type="submit" disabled={busy}>
          {busy ? 'Updating…' : 'Update password'}
        </button>
      </form>
    </AuthShell>
  );
}
