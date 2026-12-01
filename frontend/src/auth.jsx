import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { api, getTokens, setTokens } from './api.js';
import { clearChallenge, loadChallenge, saveChallenge } from './challenge.js';

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const qc = useQueryClient();
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(getTokens()));

  useEffect(() => {
    if (!getTokens()) return;
    api('/auth/me/')
      .then(setUser)
      .catch(() => setTokens(null))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const onLogout = () => setUser(null);
    window.addEventListener('myy:logout', onLogout);
    return () => window.removeEventListener('myy:logout', onLogout);
  }, []);

  // Step 1: password (or sign-up details). The server emails a code and returns a
  // pending challenge. No tokens are issued yet.
  const login = useCallback(async (username, password) => {
    saveChallenge(await api('/auth/login/', { method: 'POST', body: { username, password } }));
  }, []);

  const register = useCallback(async (form) => {
    saveChallenge(await api('/auth/register/', { method: 'POST', body: form }));
  }, []);

  // Google: the server verifies the Google token, then continues with the same last steps.
  const googleLogin = useCallback(async (credential) => {
    saveChallenge(await api('/auth/google/', { method: 'POST', body: { credential } }));
  }, []);

  // Step 2: the 6-digit email code.
  const verifyOtp = useCallback(async (code) => {
    const ch = loadChallenge();
    const data = await api('/auth/otp/verify/', { method: 'POST', body: { challenge: ch?.key, code } });
    return saveChallenge(data);
  }, []);

  const resendOtp = useCallback(async () => {
    const ch = loadChallenge();
    return api('/auth/otp/resend/', { method: 'POST', body: { challenge: ch?.key } });
  }, []);

  // Step 3: CAPTCHA. Only now do we receive tokens.
  const completeCaptcha = useCallback(async (token) => {
    const ch = loadChallenge();
    const d = await api('/auth/captcha/', { method: 'POST', body: { challenge: ch?.key, token } });
    setTokens({ access: d.access, refresh: d.refresh });
    clearChallenge();
    setUser(d.user);
  }, []);

  const refreshUser = useCallback(async () => setUser(await api('/auth/me/')), []);

  const logout = useCallback(() => {
    setTokens(null);
    clearChallenge();
    setUser(null);
    qc.clear();
  }, [qc]);

  const value = useMemo(
    () => ({ user, loading, login, register, googleLogin, verifyOtp, resendOtp, completeCaptcha, logout, refreshUser }),
    [user, loading, login, register, googleLogin, verifyOtp, resendOtp, completeCaptcha, logout, refreshUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
