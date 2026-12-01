import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import { formatWhen } from '../util.js';

function EventForm({ onDone }) {
  const [form, setForm] = useState({ title: '', description: '', location: '', starts_at: '' });
  const [errors, setErrors] = useState({});
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const create = useMutation({
    mutationFn: () =>
      api('/events/', { method: 'POST', body: { ...form, starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : '' } }),
    onSuccess: onDone,
    onError: (err) => setErrors(err.fields || { title: err.message }),
  });

  return (
    <form
      className="form card-form"
      onSubmit={(e) => {
        e.preventDefault();
        setErrors({});
        create.mutate();
      }}
    >
      <label>
        Title
        <input value={form.title} maxLength={80} onChange={set('title')} required />
        {errors.title && <span className="error" role="alert">{errors.title}</span>}
      </label>
      <label>
        Starts
        <input type="datetime-local" value={form.starts_at} onChange={set('starts_at')} required />
        {errors.starts_at && <span className="error" role="alert">{errors.starts_at}</span>}
      </label>
      <label>
        Where (optional)
        <input value={form.location} maxLength={80} onChange={set('location')} />
      </label>
      <label>
        Details (optional)
        <textarea rows={3} value={form.description} maxLength={500} onChange={set('description')} />
      </label>
      <button className="btn" type="submit" disabled={create.isPending}>{create.isPending ? 'Creating…' : 'Create event'}</button>
    </form>
  );
}

export default function Events() {
  const qc = useQueryClient();
  const [creating, setCreating] = useState(false);
  const events = useQuery({ queryKey: ['events'], queryFn: () => api('/events/') });

  const rsvp = useMutation({
    mutationFn: ({ id, status }) => api(`/events/${id}/rsvp/`, { method: 'POST', body: { status } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['events'] }),
  });
  const cancel = useMutation({
    mutationFn: (id) => api(`/events/${id}/`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['events'] }),
  });

  return (
    <>
      <h1 className="page-title">Events</h1>
      <div className="toolbar">
        <p className="hint">Say you’re going and we’ll remind you an hour before it starts.</p>
        <button type="button" className="btn" onClick={() => setCreating((v) => !v)}>{creating ? 'Close' : 'New event'}</button>
      </div>
      {creating && (
        <EventForm
          onDone={() => {
            setCreating(false);
            qc.invalidateQueries({ queryKey: ['events'] });
          }}
        />
      )}
      {events.isLoading && <p className="state">Loading events…</p>}
      {events.isError && <p className="state error" role="alert">{events.error.message}</p>}
      {events.data && !events.data.length && <p className="state">No upcoming events. Create the first one.</p>}
      {events.data?.map((ev) => (
        <article className="event" key={ev.id}>
          <div className="event-when">{formatWhen(ev.starts_at)}</div>
          <h2>{ev.title}</h2>
          <p className="event-meta">
            Hosted by <Link to={`/u/${ev.host.username}`}>@{ev.host.username}</Link>
            {ev.location && <> · {ev.location}</>}
          </p>
          {ev.description && <p>{ev.description}</p>}
          <p className="event-meta">{ev.going} going · {ev.interested} interested</p>
          <div className="event-actions" role="group" aria-label="Your reply">
            {['going', 'interested'].map((status) => (
              <button
                key={status}
                type="button"
                className={`btn ${ev.my_rsvp === status ? '' : 'ghost'}`}
                aria-pressed={ev.my_rsvp === status}
                disabled={rsvp.isPending}
                onClick={() => rsvp.mutate({ id: ev.id, status: ev.my_rsvp === status ? 'none' : status })}
              >
                {status === 'going' ? 'Going' : 'Interested'}
              </button>
            ))}
            {ev.is_host && (
              <button type="button" className="link-button" onClick={() => window.confirm('Cancel this event?') && cancel.mutate(ev.id)}>
                Cancel event
              </button>
            )}
          </div>
        </article>
      ))}
    </>
  );
}
