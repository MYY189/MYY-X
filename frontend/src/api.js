const BASE = '/api';
const KEY = 'myy.tokens';

let tokens = null;
try {
  tokens = JSON.parse(localStorage.getItem(KEY));
} catch {
  tokens = null;
}

export const getTokens = () => tokens;

export function setTokens(next) {
  tokens = next;
  try {
    if (next) localStorage.setItem(KEY, JSON.stringify(next));
    else localStorage.removeItem(KEY);
  } catch {
    /* storage unavailable: stay signed in for this tab only */
  }
}

// Turns a DRF "next" link into a path our api() helper can call.
export const toPath = (url) => {
  const u = new URL(url, window.location.origin);
  return u.pathname.replace(/^\/api/, '') + u.search;
};

async function refreshAccess() {
  if (!tokens?.refresh) return false;
  const res = await fetch(`${BASE}/auth/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: tokens.refresh }),
  });
  if (!res.ok) {
    setTokens(null);
    window.dispatchEvent(new Event('myy:logout'));
    return false;
  }
  const data = await res.json();
  setTokens({ ...tokens, access: data.access });
  return true;
}

function messageFrom(data, fallback) {
  if (!data) return fallback;
  if (data.detail) return data.detail;
  if (data.errors) return Object.values(data.errors).join(' ');
  return fallback;
}

export async function api(path, { method = 'GET', body, retry = true } = {}) {
  const isForm = body instanceof FormData;
  const headers = isForm ? {} : { 'Content-Type': 'application/json' };
  if (tokens?.access) headers.Authorization = `Bearer ${tokens.access}`;

  const res = await fetch(path.startsWith('http') ? path : BASE + path, {
    method,
    headers,
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
  });

  if (res.status === 401 && retry && (await refreshAccess())) {
    return api(path, { method, body, retry: false });
  }
  if (res.status === 204) return null;

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = new Error(messageFrom(data, 'Something went wrong. Try again.'));
    err.status = res.status;
    err.fields = data?.errors || {};
    throw err;
  }
  return data;
}

// Downloads a file from the API (used for "Download my data").
export async function download(path, filename) {
  const res = await fetch(BASE + path, { headers: { Authorization: `Bearer ${tokens?.access}` } });
  if (!res.ok) throw new Error('Could not download your data. Try again.');
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

// Returns a valid access token, refreshing it first if it expires within a minute.
export async function freshAccessToken() {
  if (!tokens?.access) return null;
  try {
    const { exp } = JSON.parse(atob(tokens.access.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
    if (exp * 1000 - Date.now() < 60_000) await refreshAccess();
  } catch {
    await refreshAccess();
  }
  return tokens?.access ?? null;
}
