import { useEffect, useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import Avatar from './Avatar.jsx';
import Banner, { BANNER_PRESETS } from './Banner.jsx';
import { CameraIcon, CloseIcon } from './Icons.jsx';

const nameOk = (v) => v.trim().length >= 1 && v.trim().length <= 30;
const BIO_MAX = 160;

async function upload(file) {
  const form = new FormData();
  form.append('file', file);
  return (await api('/uploads/', { method: 'POST', body: form })).url;
}

// "Edit profile": banner, photo, name, bio, and privacy, with a live preview at the top.
export default function EditProfileDialog({ profile, onClose }) {
  const qc = useQueryClient();
  const { refreshUser } = useAuth();
  const [first, setFirst] = useState(profile.first_name || '');
  const [last, setLast] = useState(profile.last_name || '');
  const [bio, setBio] = useState(profile.bio || '');
  const [avatar, setAvatar] = useState(profile.avatar_url || '');
  const [banner, setBanner] = useState(profile.banner_url || '');
  const [isPrivate, setIsPrivate] = useState(Boolean(profile.is_private));
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [fields, setFields] = useState({});
  const avatarRef = useRef(null);
  const bannerRef = useRef(null);

  const dirty =
    first !== (profile.first_name || '') || last !== (profile.last_name || '') || bio !== (profile.bio || '') ||
    avatar !== (profile.avatar_url || '') || banner !== (profile.banner_url || '') || isPrivate !== Boolean(profile.is_private);
  const valid = nameOk(first) && nameOk(last) && bio.length <= BIO_MAX;

  const close = () => {
    if (dirty && !window.confirm('Discard your changes?')) return;
    onClose();
  };

  // Escape closes, and the page behind does not scroll while the dialog is open.
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && close();
    window.addEventListener('keydown', onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      window.removeEventListener('keydown', onKey);
      document.body.style.overflow = previous;
    };
  }); // eslint-disable-line react-hooks/exhaustive-deps

  const pick = (kind) => async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    setBusy(kind);
    setError('');
    try {
      const url = await upload(file);
      if (kind === 'avatar') setAvatar(url);
      else setBanner(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy('');
    }
  };

  const save = useMutation({
    mutationFn: async () => {
      let data = await api(`/users/${profile.username}/`, {
        method: 'PATCH',
        body: { first_name: first.trim(), last_name: last.trim(), bio: bio.trim(), avatar_url: avatar, banner_url: banner },
      });
      if (isPrivate !== Boolean(profile.is_private)) {
        await api('/privacy/', { method: 'PATCH', body: { is_private: isPrivate } });
        data = { ...data, is_private: isPrivate };
      }
      return data;
    },
    onSuccess: async (data) => {
      qc.setQueryData(['user', profile.username], data);
      qc.invalidateQueries({ queryKey: ['posts'] });
      await refreshUser();
      onClose();
    },
    onError: (err) => {
      setFields(err.fields || {});
      setError(Object.keys(err.fields || {}).length ? '' : err.message);
    },
  });

  const submit = (e) => {
    e.preventDefault();
    setError('');
    setFields({});
    if (valid && dirty) save.mutate();
  };

  const preview = `${first} ${last}`.trim() || profile.username;

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-labelledby="edit-title">
      <form className="sheet edit-dialog" onSubmit={submit}>
        <header className="edit-head">
          <button type="button" className="icon-btn" aria-label="Close" onClick={close}><CloseIcon /></button>
          <h2 id="edit-title">Edit profile</h2>
          <button className="btn small" type="submit" disabled={!dirty || !valid || save.isPending || Boolean(busy)}>
            {save.isPending ? 'Saving…' : 'Save'}
          </button>
        </header>

        <div className="edit-body">
          {/* Live preview: this is how your profile header will look */}
          <div className="edit-preview">
            <Banner value={banner} />
            <input ref={bannerRef} type="file" accept="image/jpeg,image/png,image/gif,image/webp" hidden onChange={pick('banner')} />
            <div className="edit-banner-actions">
              <button type="button" className="banner-btn" disabled={busy === 'banner'} onClick={() => bannerRef.current?.click()}>
                <CameraIcon /> {busy === 'banner' ? 'Uploading…' : 'Banner'}
              </button>
              {banner && !banner.startsWith('preset:') && (
                <button type="button" className="banner-btn" aria-label="Remove banner image" onClick={() => setBanner('')}><CloseIcon /></button>
              )}
            </div>
            <input ref={avatarRef} type="file" accept="image/jpeg,image/png,image/gif,image/webp" hidden onChange={pick('avatar')} />
            <div className="edit-avatar">
              <Avatar username={profile.username} url={avatar} size={88} />
              <button type="button" className="avatar-cam" aria-label="Change profile photo" disabled={busy === 'avatar'} onClick={() => avatarRef.current?.click()}>
                <CameraIcon />
              </button>
            </div>
          </div>
          <div className="edit-preview-text">
            <strong>{preview}</strong>
            <span>@{profile.username}</span>
            {avatar && <button type="button" className="link-button tiny" onClick={() => setAvatar('')}>Remove photo</button>}
            {busy === 'avatar' && <small className="hint">Uploading photo…</small>}
          </div>

          <section className="edit-section">
            <h3>Banner colour</h3>
            <div className="presets" role="group" aria-label="Banner colours">
              {BANNER_PRESETS.map(([value, label]) => (
                <button
                  key={label}
                  type="button"
                  className={`preset swatch-${value ? value.slice(7) : 'default'} ${banner === value ? 'on' : ''}`}
                  aria-pressed={banner === value}
                  title={label}
                  aria-label={`${label} banner`}
                  onClick={() => setBanner(value)}
                />
              ))}
            </div>
            <p className="hint">Or use the Banner button above to upload a wide image (about 3 to 1).</p>
          </section>

          <section className="edit-section">
            <h3>Name</h3>
            <div className="name-row">
              <label className="field">
                First name
                <input value={first} maxLength={30} autoComplete="given-name" onChange={(e) => setFirst(e.target.value)} aria-invalid={!nameOk(first)} />
                {(fields.first_name || !nameOk(first)) && <span className="error" role="alert">{fields.first_name || 'Enter your first name.'}</span>}
              </label>
              <label className="field">
                Last name
                <input value={last} maxLength={30} autoComplete="family-name" onChange={(e) => setLast(e.target.value)} aria-invalid={!nameOk(last)} />
                {(fields.last_name || !nameOk(last)) && <span className="error" role="alert">{fields.last_name || 'Enter your last name.'}</span>}
              </label>
            </div>
            <label className="field">
              Username
              <input value={`@${profile.username}`} readOnly aria-readonly="true" />
              <small>Your username can’t be changed.</small>
            </label>
          </section>

          <section className="edit-section">
            <h3>Bio</h3>
            <label className="field">
              <span className="sr-only">Bio</span>
              <textarea rows={4} maxLength={BIO_MAX} value={bio} placeholder="Tell people about yourself" onChange={(e) => setBio(e.target.value)} />
              <small className={bio.length > BIO_MAX - 20 ? 'warn' : ''}>{bio.length}/{BIO_MAX}</small>
              {fields.bio && <span className="error" role="alert">{fields.bio}</span>}
            </label>
          </section>

          <section className="edit-section">
            <label className="toggle">
              <span>
                <strong>Private account</strong>
                <small>{isPrivate ? 'People must request to follow you, and only followers see your posts.' : 'Anyone can follow you and see your public posts.'}</small>
              </span>
              <input type="checkbox" role="switch" checked={isPrivate} onChange={(e) => setIsPrivate(e.target.checked)} />
            </label>
          </section>

          {(error || fields.avatar_url || fields.banner_url) && (
            <p className="error edit-error" role="alert">{error || fields.avatar_url || fields.banner_url}</p>
          )}
        </div>
      </form>
    </div>
  );
}
