import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import { patchPost, useDeletePost, useToggleLike, useToggleRepost } from '../queries.js';
import { formatWhen, timeAgo } from '../util.js';
import Avatar from './Avatar.jsx';
import BookmarkButton from './BookmarkButton.jsx';
import { DotsIcon, HeartIcon, LockIcon, ReplyIcon, RepostIcon } from './Icons.jsx';
import PollBlock from './PollBlock.jsx';
import QuoteDialog from './QuoteDialog.jsx';
import ReportDialog from './ReportDialog.jsx';

const IMAGE_EXT = ['jpg', 'jpeg', 'png', 'gif', 'webp'];
const extOf = (url) => url.split('.').pop().toLowerCase();
const EDIT_MS = 30 * 60 * 1000;

// links={false} is for text inside another link (a link cannot contain a link).
function RichText({ text, links = true }) {
  return text.split(/(#\w+|@\w+)/g).map((part, i) => {
    if (part.startsWith('@') && part.length > 1) {
      return links ? <Link key={i} to={`/u/${part.slice(1)}`} className="mention">{part}</Link> : <span key={i} className="mention">{part}</span>;
    }
    if (part.startsWith('#') && part.length > 1) {
      return links ? <Link key={i} to={`/tag/${part.slice(1).toLowerCase()}`} className="hashtag">{part}</Link> : <span key={i} className="hashtag">{part}</span>;
    }
    return part;
  });
}

function MediaItem({ url }) {
  if (IMAGE_EXT.includes(extOf(url))) {
    return (
      <a href={url} target="_blank" rel="noreferrer noopener">
        <img src={url} alt="Attached to this post" loading="lazy" />
      </a>
    );
  }
  if (url.includes('/audio/') || ['mp3', 'wav'].includes(extOf(url))) return <audio src={url} controls preload="metadata" />;
  return <video src={url} controls playsInline preload="metadata" />;
}

function Original({ original }) {
  return (
    <Link to={`/post/${original.id}`} className="original">
      <span className="original-head">
        <Avatar username={original.author.username} size={20} />
        <strong>@{original.author.username}</strong>
        <time>{timeAgo(original.created_at)}</time>
      </span>
      {original.text && <span className="original-text"><RichText text={original.text} links={false} /></span>}
      {original.media_urls?.[0] && IMAGE_EXT.includes(extOf(original.media_urls[0])) && (
        <img src={original.media_urls[0]} alt="" loading="lazy" />
      )}
    </Link>
  );
}

function HistoryDialog({ post, onClose }) {
  const history = useQuery({ queryKey: ['history', post.id], queryFn: () => api(`/posts/${post.id}/history/`) });
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Edit history">
      <div className="sheet">
        <h2>Edit history</h2>
        {history.isLoading && <p className="hint">Loading…</p>}
        {history.data && (
          <ol className="versions">
            <li><strong>Current</strong><p>{history.data.current}</p></li>
            {[...history.data.versions].reverse().map((v, i) => (
              <li key={i}><strong>{formatWhen(v.at)}</strong><p>{v.text}</p></li>
            ))}
          </ol>
        )}
        <div className="sheet-actions"><button type="button" className="btn" onClick={onClose}>Close</button></div>
      </div>
    </div>
  );
}

function EditForm({ post, onDone }) {
  const qc = useQueryClient();
  const [text, setText] = useState(post.text);
  const save = useMutation({
    mutationFn: () => api(`/posts/${post.id}/`, { method: 'PATCH', body: { text } }),
    onSuccess: (updated) => {
      patchPost(qc, post.id, () => updated);
      onDone();
    },
  });
  return (
    <form
      className="edit-form"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <label className="sr-only" htmlFor={`edit-${post.id}`}>Edit your post</label>
      <textarea id={`edit-${post.id}`} rows={3} maxLength={280} autoFocus value={text} onChange={(e) => setText(e.target.value)} />
      {save.isError && <p className="error" role="alert">{save.error.message}</p>}
      <div className="row">
        <button className="btn small" type="submit" disabled={save.isPending || (!text.trim() && !post.media_urls?.length)}>Save</button>
        <button className="btn ghost small" type="button" onClick={onDone}>Cancel</button>
        <small className="hint">{text.length}/280. You can edit for 30 minutes after posting.</small>
      </div>
    </form>
  );
}

export default function PostCard({ post, linkToDetail = true }) {
  const { user } = useAuth();
  const qc = useQueryClient();
  const like = useToggleLike();
  const repost = useToggleRepost();
  const remove = useDeletePost();
  const [menu, setMenu] = useState(false);
  const [editing, setEditing] = useState(false);
  const [dialog, setDialog] = useState(null); // 'report' | 'quote' | 'history'
  const [revealed, setRevealed] = useState(!post.content_warning);
  const mine = post.author.id === user.id;

  // A plain repost is shown as a small card pointing at the original.
  if (post.is_repost) {
    return (
      <article className="post repost-row">
        <p className="repost-label">
          <RepostIcon />
          <Link to={`/u/${post.author.username}`}>{mine ? 'You' : `@${post.author.username}`}</Link> reposted
          {mine && post.original && (
            <button
              type="button"
              className="link-button tiny"
              onClick={() => api(`/posts/${post.original.id}/repost/`, { method: 'POST' }).then(() => qc.invalidateQueries({ queryKey: ['posts'] }))}
            >
              Undo
            </button>
          )}
        </p>
        {post.original ? <Original original={post.original} /> : <p className="hint">The original post was deleted.</p>}
      </article>
    );
  }

  const canEdit = mine && Date.now() - new Date(post.created_at).getTime() < EDIT_MS;
  const canQuote = post.visibility === 'public';
  const close = () => setMenu(false);

  return (
    <article className="post">
      <Link to={`/u/${post.author.username}`} className="post-avatar" tabIndex={-1} aria-hidden="true">
        <Avatar username={post.author.username} url={post.author.avatar_url} />
      </Link>
      <div className="post-main">
        <header className="post-head">
          <Link to={`/u/${post.author.username}`} className="post-author">{post.author.display_name || post.author.username}</Link>
          <span className="handle">@{post.author.username}</span>
          <time dateTime={post.created_at}>{timeAgo(post.created_at)}</time>
          {post.visibility === 'followers' && <span className="tag-pill" title="Only followers can see this"><LockIcon /> Followers</span>}
          {post.edited_at && (
            <button type="button" className="link-button tiny" onClick={() => setDialog('history')}>Edited</button>
          )}
        </header>

        {post.content_warning && !revealed ? (
          <div className="cw">
            <span><strong>Content warning:</strong> {post.content_warning}</span>
            <button type="button" className="btn ghost small" onClick={() => setRevealed(true)}>Show</button>
          </div>
        ) : (
          <>
            {editing ? (
              <EditForm post={post} onDone={() => setEditing(false)} />
            ) : (
              post.text && <p className="post-text"><RichText text={post.text} /></p>
            )}
            {post.media_urls?.length > 0 && (
              <div className={post.media_urls.every((u) => IMAGE_EXT.includes(extOf(u))) ? `media media-${post.media_urls.length}` : 'media media-stack'}>
                {post.media_urls.map((url) => <MediaItem key={url} url={url} />)}
              </div>
            )}
            {post.poll && <PollBlock post={post} />}
            {post.original && <Original original={post.original} />}
          </>
        )}

        <footer className="post-actions">
          {linkToDetail ? (
            <Link to={`/post/${post.id}`} className="action" aria-label={`Reply, ${post.reply_count} replies`}>
              <ReplyIcon /><span>{post.reply_count || ''}</span>
            </Link>
          ) : (
            <span className="action static"><ReplyIcon /><span>{post.reply_count || ''}</span></span>
          )}
          <button
            type="button"
            className={`action repost ${post.reposted_by_me ? 'on' : ''}`}
            aria-pressed={post.reposted_by_me}
            aria-label={post.reposted_by_me ? 'Undo repost' : 'Repost'}
            disabled={!canQuote || repost.isPending}
            onClick={() => repost.mutate(post)}
          >
            <RepostIcon /><span>{post.repost_count || ''}</span>
          </button>
          <button
            type="button"
            className={`action like ${post.liked_by_me ? 'on' : ''}`}
            aria-pressed={post.liked_by_me}
            aria-label={post.liked_by_me ? 'Unlike' : 'Like'}
            onClick={() => like.mutate(post)}
          >
            <HeartIcon filled={post.liked_by_me} /><span>{post.like_count || ''}</span>
          </button>
          <BookmarkButton post={post} />
          <span className="bookmark">
            <button type="button" className="action" aria-haspopup="menu" aria-expanded={menu} aria-label="More actions" onClick={() => setMenu((v) => !v)}>
              <DotsIcon />
            </button>
            {menu && (
              <>
                <button type="button" className="backdrop" aria-label="Close menu" onClick={close} />
                <div className="menu right" role="menu">
                  {canQuote && <button type="button" role="menuitem" onClick={() => { close(); setDialog('quote'); }}>Quote post</button>}
                  {canEdit && <button type="button" role="menuitem" onClick={() => { close(); setEditing(true); }}>Edit post</button>}
                  {post.edited_at && <button type="button" role="menuitem" onClick={() => { close(); setDialog('history'); }}>View edit history</button>}
                  {!mine && <button type="button" role="menuitem" onClick={() => { close(); setDialog('report'); }}>Report post</button>}
                  {mine && (
                    <button
                      type="button"
                      role="menuitem"
                      className="danger-text"
                      disabled={remove.isPending}
                      onClick={() => { close(); if (window.confirm('Delete this post?')) remove.mutate(post); }}
                    >
                      Delete post
                    </button>
                  )}
                </div>
              </>
            )}
          </span>
        </footer>
      </div>
      {dialog === 'report' && <ReportDialog postId={post.id} onClose={() => setDialog(null)} />}
      {dialog === 'quote' && <QuoteDialog post={post} onClose={() => setDialog(null)} />}
      {dialog === 'history' && <HistoryDialog post={post} onClose={() => setDialog(null)} />}
    </article>
  );
}
