import { Link } from 'react-router-dom';
import { useInfiniteQuery } from '@tanstack/react-query';
import { api, toPath } from '../api.js';
import { timeAgo } from '../util.js';

export default function Articles() {
  const query = useInfiniteQuery({
    queryKey: ['articles'],
    queryFn: ({ pageParam }) => api(pageParam ?? '/articles/'),
    initialPageParam: null,
    getNextPageParam: (last) => (last.next ? toPath(last.next) : undefined),
  });
  const items = query.data?.pages.flatMap((p) => p.results) || [];

  return (
    <>
      <h1 className="page-title">Articles</h1>
      <div className="toolbar">
        <p className="hint">Long-form writing, beyond 280 characters.</p>
        <Link className="btn" to="/articles/new">Write an article</Link>
      </div>
      {query.isLoading && <p className="state">Loading articles…</p>}
      {query.isError && <p className="state error" role="alert">{query.error.message}</p>}
      {query.data && !items.length && <p className="state">No articles yet. Be the first to write one.</p>}
      {items.map((a) => (
        <Link key={a.id} to={`/articles/${a.id}`} className="article-row">
          {a.cover_url && <img src={a.cover_url} alt="" loading="lazy" />}
          <span>
            <strong>{a.title}</strong>
            <small>@{a.author.username} · {timeAgo(a.created_at)}</small>
            <span className="excerpt">{a.excerpt.replace(/[#>*\-!\[\]()]/g, ' ').slice(0, 140)}…</span>
          </span>
        </Link>
      ))}
      {query.hasNextPage && (
        <button type="button" className="btn ghost more" onClick={() => query.fetchNextPage()}>
          {query.isFetchingNextPage ? 'Loading…' : 'Load more'}
        </button>
      )}
    </>
  );
}
