import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import Avatar from './Avatar.jsx';

export function Discover() {
  const qc = useQueryClient();
  const trending = useQuery({ queryKey: ['trending'], queryFn: () => api('/trending/'), staleTime: 60_000 });
  const suggestions = useQuery({ queryKey: ['suggestions'], queryFn: () => api('/suggestions/'), staleTime: 60_000 });
  const follow = useMutation({
    mutationFn: (username) => api(`/users/${username}/follow/`, { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['suggestions'] });
      qc.invalidateQueries({ queryKey: ['posts', 'feed'] });
    },
  });

  return (
    <>
      <section className="widget">
        <h2>Trending today</h2>
        {trending.data?.length === 0 && <p className="hint">No trending hashtags yet.</p>}
        {trending.data?.map((t) => (
          <Link key={t.tag} to={`/tag/${t.tag}`} className="trend">
            <strong>#{t.tag}</strong>
            <small>{t.count} {t.count === 1 ? 'post' : 'posts'}</small>
          </Link>
        ))}
      </section>
      <section className="widget">
        <h2>Who to follow</h2>
        {suggestions.data?.length === 0 && <p className="hint">No suggestions right now.</p>}
        {suggestions.data?.map((u) => (
          <div key={u.id} className="suggest">
            <Link to={`/u/${u.username}`} className="suggest-who">
              <Avatar username={u.username} url={u.avatar_url} size={32} />
              <span className="who"><strong>{u.display_name}</strong><small>@{u.username}</small></span>
            </Link>
            <button type="button" className="btn ghost small" disabled={follow.isPending} onClick={() => follow.mutate(u.username)}>
              {u.is_private ? 'Request' : 'Follow'}
            </button>
          </div>
        ))}
      </section>
    </>
  );
}

export default function Aside() {
  return (
    <aside className="aside" aria-label="Trending and suggestions">
      <Discover />
    </aside>
  );
}
