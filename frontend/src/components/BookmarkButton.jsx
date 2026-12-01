import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api.js';
import { useToggleBookmark } from '../queries.js';
import { BookmarkIcon } from './Icons.jsx';

export default function BookmarkButton({ post }) {
  const [open, setOpen] = useState(false);
  const toggle = useToggleBookmark();
  const folders = useQuery({ queryKey: ['folders'], queryFn: () => api('/bookmark-folders/'), enabled: open });

  const choose = (folderId) => {
    toggle.mutate({ post, folderId });
    setOpen(false);
  };

  return (
    <span className="bookmark">
      <button
        type="button"
        className={`action ${post.bookmarked_by_me ? 'saved' : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={post.bookmarked_by_me ? 'Saved. Change folder or remove' : 'Save post'}
        onClick={() => setOpen((v) => !v)}
      >
        <BookmarkIcon filled={post.bookmarked_by_me} />
      </button>
      {open && (
        <>
          <button type="button" className="backdrop" aria-label="Close menu" onClick={() => setOpen(false)} />
          <div className="menu" role="menu">
            {!post.bookmarked_by_me && (
              <button type="button" role="menuitem" onClick={() => choose(null)}>Save (no folder)</button>
            )}
            {folders.data?.folders.map((f) => (
              <button key={f.id} type="button" role="menuitem" onClick={() => choose(f.id)}>
                {post.bookmarked_by_me ? 'Move to' : 'Save to'} {f.name}
              </button>
            ))}
            {post.bookmarked_by_me && (
              <button type="button" role="menuitem" className="danger-text" onClick={() => choose(null)}>
                Remove from saved
              </button>
            )}
            {folders.isLoading && <span className="menu-note">Loading folders…</span>}
          </div>
        </>
      )}
    </span>
  );
}
