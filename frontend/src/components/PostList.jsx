import { useEffect, useRef } from 'react';
import PostCard from './PostCard.jsx';

export default function PostList({ query, empty }) {
  const { data, isLoading, isError, error, fetchNextPage, hasNextPage, isFetchingNextPage } = query;
  const sentinel = useRef(null);

  useEffect(() => {
    if (!hasNextPage || !sentinel.current) return undefined;
    const io = new IntersectionObserver(
      ([entry]) => entry.isIntersecting && fetchNextPage(),
      { rootMargin: '400px' },
    );
    io.observe(sentinel.current);
    return () => io.disconnect();
  }, [hasNextPage, fetchNextPage, data]);

  if (isLoading) return <p className="state">Loading posts…</p>;
  if (isError) return <p className="state error" role="alert">{error.message}</p>;

  const posts = data.pages.flatMap((page) => page.results);
  if (!posts.length) return <p className="state">{empty}</p>;

  return (
    <div>
      {posts.map((post) => (
        <PostCard key={post.id} post={post} />
      ))}
      <div ref={sentinel} />
      {isFetchingNextPage && <p className="state">Loading more…</p>}
    </div>
  );
}
