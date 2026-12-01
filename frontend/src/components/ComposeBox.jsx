import { useEffect, useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import Avatar from './Avatar.jsx';
import { CloseIcon, ImageIcon, MicIcon, PollIcon } from './Icons.jsx';
import PollEditor from './PollEditor.jsx';
import Recorder from './Recorder.jsx';

const MAX = 280;
const MAX_FILES = 4;
const IMAGE_EXT = ['jpg', 'jpeg', 'png', 'gif', 'webp'];
const NEW_POLL = { options: ['', ''], duration_hours: 24, quiz: false, correct: 0 };

function Ring({ used }) {
  const r = 11;
  const c = 2 * Math.PI * r;
  const progress = Math.min(used / MAX, 1);
  const state = used > MAX ? 'over' : used > MAX - 20 ? 'near' : '';
  return (
    <span className="counter" title={`${MAX - used} characters left`}>
      <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
        <circle cx="14" cy="14" r={r} className="ring-track" />
        <circle cx="14" cy="14" r={r} className={`ring-fill ${state}`} strokeDasharray={c} strokeDashoffset={c * (1 - progress)} transform="rotate(-90 14 14)" />
      </svg>
      {state && <span className={`counter-num ${state}`}>{MAX - used}</span>}
    </span>
  );
}

function Preview({ url, onRemove }) {
  const isImage = IMAGE_EXT.includes(url.split('.').pop().toLowerCase());
  return (
    <div className="preview">
      {isImage ? <img src={url} alt="Attached preview" /> : <span className="clip">{url.includes('/audio/') ? 'Audio clip' : 'Video clip'}</span>}
      <button type="button" aria-label="Remove attachment" onClick={onRemove}><CloseIcon /></button>
    </div>
  );
}

// Finds an @mention or #hashtag being typed right before the cursor.
function tokenBeforeCaret(value, caret) {
  const m = value.slice(0, caret).match(/(^|\s)([@#])(\w{0,30})$/);
  return m ? { kind: m[2], query: m[3], start: caret - m[3].length - 1 } : null;
}

export default function ComposeBox({ parentId, placeholder = 'What is happening?', button = 'Post', onDone, startWithPoll = false }) {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [text, setText] = useState('');
  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(0);
  const [uploadError, setUploadError] = useState('');
  const [poll, setPoll] = useState(startWithPoll ? NEW_POLL : null);
  const [recording, setRecording] = useState(false);
  const [visibility, setVisibility] = useState('public');
  const [warning, setWarning] = useState(null); // null = off, string = on
  const [sugg, setSugg] = useState(null); // { kind, start, items, index }
  const ref = useRef(null);
  const fileRef = useRef(null);
  const timer = useRef(null);
  const isPrivate = user.settings?.is_private;

  useEffect(() => () => clearTimeout(timer.current), []);

  // Blank options are dropped when posting, so "the correct answer" must be re-mapped to the
  // position it will have in the saved list (otherwise a quiz could mark the wrong option).
  const entries = poll ? poll.options.map((text, i) => ({ text: text.trim(), i })).filter((o) => o.text) : [];
  const names = entries.map((o) => o.text.toLowerCase());
  const duplicate = new Set(names).size !== names.length;
  const correctIndex = poll?.quiz ? entries.findIndex((o) => o.i === poll.correct) : -1;
  const pollProblem = !poll
    ? ''
    : entries.length < 2
      ? 'Add at least two options.'
      : duplicate
        ? 'Each option must be different.'
        : poll.quiz && correctIndex < 0
          ? 'Select which option is the correct answer.'
          : '';
  const pollReady = !pollProblem;
  const pollPayload = poll
    ? { options: entries.map((o) => o.text), duration_hours: poll.duration_hours, correct: poll.quiz ? correctIndex : null }
    : undefined;

  const mutation = useMutation({
    mutationFn: () =>
      api('/posts/', {
        method: 'POST',
        body: {
          text,
          media_urls: files,
          parent_id: parentId,
          poll: pollPayload,
          visibility: isPrivate ? 'followers' : visibility,
          content_warning: warning || '',
        },
      }),
    onSuccess: () => {
      setText('');
      setFiles([]);
      setPoll(null);
      setWarning(null);
      setSugg(null);
      if (ref.current) ref.current.style.height = 'auto';
      qc.invalidateQueries({ queryKey: ['posts'] });
      onDone?.();
    },
  });

  const used = text.length;
  const empty = !text.trim() && files.length === 0 && !poll;
  const disabled = empty || used > MAX || uploading > 0 || mutation.isPending || !pollReady;

  const lookup = (token) => {
    clearTimeout(timer.current);
    if (!token || (token.kind === '@' && !token.query)) {
      setSugg(null);
      return;
    }
    timer.current = setTimeout(async () => {
      try {
        const path = token.kind === '@' ? `/users/suggest/?q=${encodeURIComponent(token.query)}` : `/hashtags/suggest/?q=${encodeURIComponent(token.query)}`;
        const items = (await api(path)).map((i) => i.username ?? i.tag);
        setSugg(items.length ? { ...token, items, index: 0 } : null);
      } catch {
        setSugg(null);
      }
    }, 150);
  };

  const onInput = (e) => {
    setText(e.target.value);
    e.target.style.height = 'auto';
    e.target.style.height = `${e.target.scrollHeight}px`;
    lookup(tokenBeforeCaret(e.target.value, e.target.selectionStart));
  };

  const choose = (value) => {
    const caret = ref.current.selectionStart;
    const next = `${text.slice(0, sugg.start)}${sugg.kind}${value} ${text.slice(caret)}`;
    const pos = sugg.start + value.length + 2;
    setText(next);
    setSugg(null);
    requestAnimationFrame(() => {
      ref.current?.focus();
      ref.current?.setSelectionRange(pos, pos);
    });
  };

  const onKeyDown = (e) => {
    if (sugg) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        const step = e.key === 'ArrowDown' ? 1 : -1;
        setSugg({ ...sugg, index: (sugg.index + step + sugg.items.length) % sugg.items.length });
        return;
      }
      if (e.key === 'Enter' || e.key === 'Tab') {
        e.preventDefault();
        choose(sugg.items[sugg.index]);
        return;
      }
      if (e.key === 'Escape') {
        setSugg(null);
        return;
      }
    }
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && !disabled) mutation.mutate();
  };

  const onFiles = async (e) => {
    const picked = [...e.target.files].slice(0, MAX_FILES - files.length);
    e.target.value = '';
    setUploadError('');
    for (const file of picked) {
      setUploading((n) => n + 1);
      try {
        const form = new FormData();
        form.append('file', file);
        const { url } = await api('/uploads/', { method: 'POST', body: form });
        setFiles((prev) => (prev.length < MAX_FILES ? [...prev, url] : prev));
      } catch (err) {
        setUploadError(err.message);
      } finally {
        setUploading((n) => n - 1);
      }
    }
  };

  const id = `compose-${parentId || 'new'}`;
  return (
    <form
      className="compose"
      onSubmit={(e) => {
        e.preventDefault();
        if (!disabled) mutation.mutate();
      }}
    >
      <Avatar username={user.username} url={user.avatar_url} />
      <div className="compose-body">
        <label className="sr-only" htmlFor={id}>{button === 'Reply' ? 'Write a reply' : 'Write a post'}</label>
        <div className="suggest-wrap">
          <textarea
            id={id}
            ref={ref}
            rows={2}
            value={text}
            placeholder={placeholder}
            onChange={onInput}
            onKeyDown={onKeyDown}
            onBlur={() => setTimeout(() => setSugg(null), 120)}
            aria-autocomplete="list"
            aria-controls={sugg ? `${id}-list` : undefined}
          />
          {sugg && (
            <ul className="suggest-list" id={`${id}-list`} role="listbox" aria-label={sugg.kind === '@' ? 'People' : 'Hashtags'}>
              {sugg.items.map((item, i) => (
                <li key={item} role="option" aria-selected={i === sugg.index}>
                  <button type="button" className={i === sugg.index ? 'on' : ''} onMouseDown={(e) => { e.preventDefault(); choose(item); }}>
                    {sugg.kind}{item}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        {warning !== null && (
          <input className="cw-input" value={warning} maxLength={100} placeholder="Content warning (people tap to reveal)" aria-label="Content warning" onChange={(e) => setWarning(e.target.value)} />
        )}
        {poll && <PollEditor value={poll} onChange={setPoll} onRemove={() => setPoll(null)} problem={pollProblem} />}
        {(files.length > 0 || uploading > 0) && (
          <div className="previews">
            {files.map((url) => <Preview key={url} url={url} onRemove={() => setFiles(files.filter((u) => u !== url))} />)}
            {uploading > 0 && <div className="preview loading">Uploading…</div>}
          </div>
        )}
        {uploadError && <p className="error" role="alert">{uploadError}</p>}
        {mutation.isError && <p className="error" role="alert">{mutation.error.message}</p>}
        <div className="compose-bar">
          <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/gif,image/webp,video/mp4,video/webm,audio/mpeg,audio/wav,audio/ogg" multiple hidden onChange={onFiles} />
          <button type="button" className="tool-btn" aria-label="Add images, audio, or video" disabled={files.length >= MAX_FILES} onClick={() => fileRef.current?.click()}><ImageIcon /><span className="lbl">Photo / video</span></button>
          <button type="button" className="tool-btn" aria-label="Record audio or video" disabled={files.length >= MAX_FILES} onClick={() => setRecording(true)}><MicIcon /><span className="lbl">Record</span></button>
          <button type="button" className="tool-btn" aria-label="Add a poll" disabled={Boolean(poll)} onClick={() => setPoll(NEW_POLL)}><PollIcon /><span className="lbl">Poll</span></button>
          <button type="button" className={`chip-btn ${warning !== null ? 'on' : ''}`} aria-pressed={warning !== null} onClick={() => setWarning(warning === null ? '' : null)}>CW</button>
          <label className="visibility">
            <span className="sr-only">Who can see this</span>
            <select value={isPrivate ? 'followers' : visibility} disabled={isPrivate} onChange={(e) => setVisibility(e.target.value)} title={isPrivate ? 'Your account is private, so only followers see your posts' : 'Who can see this'}>
              <option value="public">Everyone</option>
              <option value="followers">Followers</option>
            </select>
          </label>
          <span className="compose-submit">
            <Ring used={used} />
            <button className="btn" type="submit" disabled={disabled}>{mutation.isPending ? 'Posting…' : button}</button>
          </span>
        </div>
      </div>
      {recording && (
        <Recorder
          onClose={() => setRecording(false)}
          onDone={(url) => {
            setFiles((prev) => [...prev, url].slice(0, MAX_FILES));
            setRecording(false);
          }}
        />
      )}
    </form>
  );
}
