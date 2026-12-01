import { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, toPath } from '../api.js';
import { useAuth } from '../auth.jsx';
import { sendRealtime, subscribe } from '../realtime.js';
import { timeAgo } from '../util.js';

export default function Chat() {
  const { id } = useParams();
  const { user } = useAuth();
  const qc = useQueryClient();
  const [text, setText] = useState('');
  const [typing, setTyping] = useState(false);
  const lastTyping = useRef(0);
  const typingTimer = useRef(null);
  const bottom = useRef(null);

  const conversations = useQuery({ queryKey: ['conversations'], queryFn: () => api('/conversations/') });
  const other = conversations.data?.find((c) => c.id === id)?.with;

  const messages = useInfiniteQuery({
    queryKey: ['chat', 'messages', id],
    queryFn: ({ pageParam }) => api(pageParam ?? `/conversations/${id}/messages/`),
    initialPageParam: null,
    getNextPageParam: (last) => (last.next ? toPath(last.next) : undefined),
  });
  const newestFirst = messages.data?.pages.flatMap((p) => p.results) || [];
  const thread = [...newestFirst].reverse();
  const lastMineId = [...newestFirst].find((m) => m.sender.id === user.id)?.id;

  const markRead = () =>
    api(`/conversations/${id}/read/`, { method: 'POST' }).then(() => {
      qc.invalidateQueries({ queryKey: ['chat', 'unread'] });
      qc.invalidateQueries({ queryKey: ['conversations'] });
    });

  useEffect(() => {
    markRead().catch(() => {});
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const off = subscribe((event) => {
      if (event.conversation !== id) return;
      if (event.type === 'message' || event.type === 'read' || event.type === 'deleted') {
        qc.invalidateQueries({ queryKey: ['chat', 'messages', id] });
        if (event.type === 'message' && event.message.sender.id !== user.id) markRead().catch(() => {});
      }
      if (event.type === 'typing') {
        setTyping(true);
        clearTimeout(typingTimer.current);
        typingTimer.current = setTimeout(() => setTyping(false), 3000);
      }
    });
    return () => {
      off();
      clearTimeout(typingTimer.current);
    };
  }, [id, qc, user.id]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' });
  }, [thread.length, typing]);

  const send = useMutation({
    mutationFn: () => api(`/conversations/${id}/messages/`, { method: 'POST', body: { text } }),
    onSuccess: () => {
      setText('');
      qc.invalidateQueries({ queryKey: ['chat', 'messages', id] });
      qc.invalidateQueries({ queryKey: ['conversations'] });
    },
  });
  const remove = useMutation({
    mutationFn: (messageId) => api(`/conversations/${id}/messages/${messageId}/`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['chat', 'messages', id] }),
  });

  const onChange = (e) => {
    setText(e.target.value);
    const now = Date.now();
    if (now - lastTyping.current > 2000) {
      lastTyping.current = now;
      sendRealtime({ type: 'typing', conversation: id });
    }
  };

  return (
    <div className="chat">
      <h1 className="page-title">
        <Link to="/messages" className="back" aria-label="Back to messages">←</Link>{' '}
        {other ? <Link to={`/u/${other.username}`}>{other.display_name || other.username}</Link> : 'Chat'}
      </h1>
      <div className="thread" role="log" aria-live="polite" aria-label="Messages">
        {messages.hasNextPage && (
          <button type="button" className="link-button" onClick={() => messages.fetchNextPage()}>
            {messages.isFetchingNextPage ? 'Loading…' : 'Load earlier messages'}
          </button>
        )}
        {messages.isError && <p className="state error" role="alert">{messages.error.message}</p>}
        {messages.data && !thread.length && <p className="state">Say hello.</p>}
        {thread.map((m) => {
          const mine = m.sender.id === user.id;
          return (
            <div key={m.id} className={`bubble-row ${mine ? 'mine' : ''}`}>
              <div className="bubble">
                {m.media_url && <img src={m.media_url} alt="" />}
                {m.text && <p>{m.text}</p>}
                <small>
                  {timeAgo(m.created_at)}
                  {mine && m.id === lastMineId && m.read_at ? ' · Seen' : ''}
                </small>
              </div>
              {mine && (
                <button type="button" className="link-button tiny" onClick={() => window.confirm('Delete this message?') && remove.mutate(m.id)}>
                  Delete
                </button>
              )}
            </div>
          );
        })}
        {typing && <p className="typing" role="status">{other?.username ? `@${other.username} is typing…` : 'Typing…'}</p>}
        <div ref={bottom} />
      </div>
      <form
        className="chat-form"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim()) send.mutate();
        }}
      >
        <label className="sr-only" htmlFor="chat-text">Message</label>
        <input id="chat-text" value={text} maxLength={2000} placeholder="Write a message" onChange={onChange} autoComplete="off" />
        <button className="btn" type="submit" disabled={!text.trim() || send.isPending}>Send</button>
      </form>
      {send.isError && <p className="error pad" role="alert">{send.error.message}</p>}
    </div>
  );
}
