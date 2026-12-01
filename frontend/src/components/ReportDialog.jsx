import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { api } from '../api.js';

const REASONS = [
  ['spam', 'Spam'],
  ['harassment', 'Harassment'],
  ['hate', 'Hate'],
  ['violence', 'Violence or threats'],
  ['self_harm', 'Self-harm'],
  ['misinformation', 'Misinformation'],
  ['other', 'Something else'],
];

// Reports a post (postId) or an account (username).
export default function ReportDialog({ postId, username, onClose }) {
  const [reason, setReason] = useState('');
  const [details, setDetails] = useState('');
  const send = useMutation({
    mutationFn: () => api('/reports/', { method: 'POST', body: { reason, details, post_id: postId, username } }),
  });

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Report">
      <div className="sheet">
        <h2>{postId ? 'Report this post' : `Report @${username}`}</h2>
        {send.isSuccess ? (
          <>
            <p>Thanks. Our team will review it. You can also block or mute this account.</p>
            <div className="sheet-actions"><button type="button" className="btn" onClick={onClose}>Done</button></div>
          </>
        ) : (
          <>
            <fieldset className="reasons">
              <legend className="sr-only">Reason</legend>
              {REASONS.map(([value, label]) => (
                <label key={value} className="inline">
                  <input type="radio" name="reason" value={value} checked={reason === value} onChange={() => setReason(value)} />
                  {label}
                </label>
              ))}
            </fieldset>
            <label className="sr-only" htmlFor="report-details">Details (optional)</label>
            <textarea id="report-details" rows={3} maxLength={500} value={details} placeholder="Details (optional)" onChange={(e) => setDetails(e.target.value)} />
            {send.isError && <p className="error" role="alert">{send.error.message}</p>}
            <div className="sheet-actions">
              <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
              <button type="button" className="btn" disabled={!reason || send.isPending} onClick={() => send.mutate()}>
                {send.isPending ? 'Sending…' : 'Send report'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
