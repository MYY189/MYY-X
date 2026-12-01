import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';

export default function QuoteDialog({ post, onClose }) {
  const qc = useQueryClient();
  const [text, setText] = useState('');
  const send = useMutation({
    mutationFn: () => api('/posts/', { method: 'POST', body: { text, quote_of: post.id } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['posts'] });
      onClose();
    },
  });

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Quote post">
      <div className="sheet">
        <h2>Quote post</h2>
        <label className="sr-only" htmlFor="quote-text">Your comment</label>
        <textarea id="quote-text" rows={3} maxLength={280} autoFocus value={text} placeholder="Add your comment" onChange={(e) => setText(e.target.value)} />
        <blockquote className="quoted">
          <strong>@{post.author.username}</strong>
          <span>{post.text}</span>
        </blockquote>
        {send.isError && <p className="error" role="alert">{send.error.message}</p>}
        <div className="sheet-actions">
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          <button type="button" className="btn" disabled={!text.trim() || send.isPending} onClick={() => send.mutate()}>
            {send.isPending ? 'Posting…' : 'Quote'}
          </button>
        </div>
      </div>
    </div>
  );
}
