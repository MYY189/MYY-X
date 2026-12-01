import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import Avatar from './Avatar.jsx';
import { CloseIcon, ImageIcon } from './Icons.jsx';
import { timeAgo } from '../util.js';

const SECONDS = 5;

function StoryViewer({ group, onFinish, onClose }) {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [i, setI] = useState(0);
  const story = group.stories[i];
  const mine = group.author.id === user.id;

  const remove = useMutation({
    mutationFn: () => api(`/stories/${story.id}/`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['stories'] });
      onClose();
    },
  });

  const next = () => (i + 1 < group.stories.length ? setI(i + 1) : onFinish());
  const prev = () => setI(Math.max(0, i - 1));

  useEffect(() => {
    const t = setTimeout(next, SECONDS * 1000);
    return () => clearTimeout(t);
  }, [i]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
      if (e.key === 'ArrowRight') next();
      if (e.key === 'ArrowLeft') prev();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  return (
    <div className="overlay story-view" role="dialog" aria-modal="true" aria-label={`Story by ${group.author.username}`}>
      <div className="story-card">
        <div className="story-bars" aria-hidden="true">
          {group.stories.map((s, k) => (
            <span key={s.id} className={k < i ? 'done' : k === i ? 'run' : ''} />
          ))}
        </div>
        <header className="story-head">
          <Avatar username={group.author.username} size={32} />
          <strong>@{group.author.username}</strong>
          <time>{timeAgo(story.created_at)}</time>
          <span className="spacer" />
          {mine && (
            <button type="button" className="link-button" onClick={() => window.confirm('Delete this story?') && remove.mutate()}>
              Delete
            </button>
          )}
          <button type="button" className="icon-btn small light" aria-label="Close story" onClick={onClose}>
            <CloseIcon />
          </button>
        </header>
        <div className="story-body">
          {story.media_url && <img src={story.media_url} alt="" />}
          {story.text && <p>{story.text}</p>}
          <button type="button" className="tap left" aria-label="Previous story" onClick={prev} />
          <button type="button" className="tap right" aria-label="Next story" onClick={next} />
        </div>
      </div>
    </div>
  );
}

function StoryComposer({ onClose }) {
  const qc = useQueryClient();
  const [text, setText] = useState('');
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef(null);

  const upload = async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true);
    setError('');
    try {
      const form = new FormData();
      form.append('file', file);
      setUrl((await api('/uploads/', { method: 'POST', body: form })).url);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const post = useMutation({
    mutationFn: () => api('/stories/', { method: 'POST', body: { text, media_url: url } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['stories'] });
      onClose();
    },
    onError: (err) => setError(err.message),
  });

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="New story">
      <div className="sheet">
        <h2>New story</h2>
        <p className="hint">Stories disappear after 24 hours.</p>
        {url && <img className="story-preview" src={url} alt="Story preview" />}
        <label className="sr-only" htmlFor="story-text">Story note</label>
        <textarea id="story-text" rows={3} maxLength={200} value={text} placeholder="Add a short note" onChange={(e) => setText(e.target.value)} />
        <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/gif,image/webp" hidden onChange={upload} />
        {error && <p className="error" role="alert">{error}</p>}
        <div className="sheet-actions">
          <button type="button" className="btn ghost" onClick={() => fileRef.current?.click()} disabled={busy}>
            <ImageIcon /> {busy ? 'Uploading…' : url ? 'Change photo' : 'Add photo'}
          </button>
          <span className="spacer" />
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          <button type="button" className="btn" disabled={busy || post.isPending || (!text.trim() && !url)} onClick={() => post.mutate()}>
            Share
          </button>
        </div>
      </div>
    </div>
  );
}

export default function StoriesBar() {
  const { user } = useAuth();
  const groups = useQuery({ queryKey: ['stories'], queryFn: () => api('/stories/'), refetchInterval: 60_000 });
  const [viewing, setViewing] = useState(null);
  const [adding, setAdding] = useState(false);
  const list = groups.data || [];

  return (
    <>
      <div className="stories" role="list" aria-label="Stories">
        <button type="button" className="story-chip add" role="listitem" onClick={() => setAdding(true)}>
          <span className="story-ring plus" aria-hidden="true">+</span>
          <span>Your story</span>
        </button>
        {list.map((g, idx) => (
          <button key={g.author.id} type="button" className="story-chip" role="listitem" onClick={() => setViewing(idx)}>
            <span className="story-ring">
              <Avatar username={g.author.username} size={48} />
            </span>
            <span>{g.author.id === user.id ? 'You' : g.author.username}</span>
          </button>
        ))}
      </div>
      {viewing !== null && list[viewing] && (
        <StoryViewer
          key={list[viewing].author.id}
          group={list[viewing]}
          onClose={() => setViewing(null)}
          onFinish={() => setViewing(viewing + 1 < list.length ? viewing + 1 : null)}
        />
      )}
      {adding && <StoryComposer onClose={() => setAdding(false)} />}
    </>
  );
}
