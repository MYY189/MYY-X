// The pending sign-in lives in sessionStorage so a page refresh keeps the user on
// their current step. The server still enforces the order (code first, then CAPTCHA).
const KEY = 'myy.challenge';

export function loadChallenge() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY));
  } catch {
    return null;
  }
}

export function saveChallenge(data) {
  const value = { key: data.challenge, email_hint: data.email_hint, stage: data.stage, method: data.method || 'email' };
  try {
    sessionStorage.setItem(KEY, JSON.stringify(value));
  } catch {
    /* ignore */
  }
  return value;
}

export function clearChallenge() {
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}
