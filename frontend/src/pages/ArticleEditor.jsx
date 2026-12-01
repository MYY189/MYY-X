import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import { api } from '../api.js';
import Markdown from '../components/Markdown.jsx';

export default function ArticleEditor() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ title: '', body: '', cover_url: '' });
  const [preview, setPreview] = useState(false);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const coverRef = useRef(null);
  const inlineRef = useRef(null);

  const upload = async (file) => {
    const data = new FormData();
    data.append('file', file);
    return (await api('/uploads/', { method: 'POST', body: data })).url;
  };

  const pick = (kind) => async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true);
    try {
      const url = await upload(file);
      setForm((f) => (kind === 'cover' ? { ...f, cover_url: url } : { ...f, body: `${f.body}${f.body.endsWith('\n') || !f.body ? '' : '\n\n'}![](${url})\n\n` }));
    } catch (err) {
      setErrors({ body: err.message });
    } finally {
      setBusy(false);
    }
  };

  const publish = useMutation({
    mutationFn: () => api('/articles/', { method: 'POST', body: form }),
    onSuccess: (a) => navigate(`/articles/${a.id}`),
    onError: (err) => setErrors(err.fields && Object.keys(err.fields).length ? err.fields : { body: err.message }),
  });

  return (
    <>
      <h1 className="page-title"><Link to="/articles" className="back" aria-label="Back to articles">←</Link> New article</h1>
      <form
        className="form card-form"
        onSubmit={(e) => {
          e.preventDefault();
          setErrors({});
          publish.mutate();
        }}
      >
        <label>
          Title
          <input value={form.title} maxLength={120} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
          {errors.title && <span className="error" role="alert">{errors.title}</span>}
        </label>
        <div className="row">
          <input ref={coverRef} type="file" accept="image/*" hidden onChange={pick('cover')} />
          <input ref={inlineRef} type="file" accept="image/*" hidden onChange={pick('inline')} />
          <button type="button" className="btn ghost" disabled={busy} onClick={() => coverRef.current?.click()}>{form.cover_url ? 'Change cover' : 'Add cover image'}</button>
          <button type="button" className="btn ghost" disabled={busy} onClick={() => inlineRef.current?.click()}>Insert image</button>
          <button type="button" className="btn ghost" onClick={() => setPreview((v) => !v)} aria-pressed={preview}>{preview ? 'Edit' : 'Preview'}</button>
        </div>
        {form.cover_url && <img className="cover" src={form.cover_url} alt="Cover preview" />}
        {preview ? (
          <Markdown source={form.body || 'Nothing to preview yet.'} />
        ) : (
          <label>
            Body
            <textarea
              rows={14}
              value={form.body}
              onChange={(e) => setForm({ ...form, body: e.target.value })}
              placeholder={'# Heading\n\nWrite your article. Use ## for subheadings, - for bullets, **bold**, and > for quotes.'}
              required
            />
            {errors.body && <span className="error" role="alert">{errors.body}</span>}
          </label>
        )}
        {errors.cover_url && <p className="error" role="alert">{errors.cover_url}</p>}
        <button className="btn" type="submit" disabled={publish.isPending || busy}>{publish.isPending ? 'Publishing…' : 'Publish'}</button>
      </form>
    </>
  );
}
