import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import Markdown from '../components/Markdown.jsx';
import { formatWhen } from '../util.js';

export default function ArticleView() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const article = useQuery({ queryKey: ['article', id], queryFn: () => api(`/articles/${id}/`) });
  const remove = useMutation({
    mutationFn: () => api(`/articles/${id}/`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['articles'] });
      navigate('/articles', { replace: true });
    },
  });

  return (
    <>
      <h1 className="page-title"><Link to="/articles" className="back" aria-label="Back to articles">←</Link> Article</h1>
      {article.isLoading && <p className="state">Loading…</p>}
      {article.isError && <p className="state error" role="alert">That article could not be found.</p>}
      {article.data && (
        <article className="article">
          {article.data.cover_url && <img className="cover" src={article.data.cover_url} alt="" />}
          <h2>{article.data.title}</h2>
          <p className="event-meta">
            <Link to={`/u/${article.data.author.username}`}>@{article.data.author.username}</Link> · {formatWhen(article.data.created_at)}
          </p>
          <Markdown source={article.data.body} />
          {article.data.author.id === user.id && (
            <button type="button" className="link-button" onClick={() => window.confirm('Delete this article?') && remove.mutate()}>Delete article</button>
          )}
        </article>
      )}
    </>
  );
}
