import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth.jsx';
import AuthShell from '../components/AuthShell.jsx';
import GoogleButton from '../components/GoogleButton.jsx';

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ username: '', password: '' });
  const [error, setError] = useState(location.state?.message || '');
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await login(form.username.trim(), form.password);
      navigate('/verify', { replace: true });
    } catch (err) {
      setError(err.status === 401 ? 'Username or password is incorrect.' : err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Sign in" footer={<>New here? <Link to="/register">Create an account</Link></>}>
      <form onSubmit={submit} className="form">
        <label>
          Username
          <input
            autoComplete="username"
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            required
          />
          <Link to="/forgot" className="forgot">Forgot password?</Link>
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn wide" type="submit" disabled={busy}>
          {busy ? 'Sending code…' : 'Continue'}
        </button>
      </form>
      <GoogleButton onError={setError} />
    </AuthShell>
  );
}
