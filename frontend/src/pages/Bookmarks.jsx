import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api.js';
import PostList from '../components/PostList.jsx';
import { useInfinitePosts } from '../queries.js';

export default function Bookmarks() {
  const qc = useQueryClient();
  const [folder, setFolder] = useState('all'); // all, none, or a folder id
  const [name, setName] = useState('');
  const folders = useQuery({ queryKey: ['folders'], queryFn: () => api('/bookmark-folders/') });
  const query = folder === 'all' ? '' : `?folder=${folder}`;
  const posts = useInfinitePosts(['bookmarks', folder], `/bookmarks/${query}`);

  const create = useMutation({
    mutationFn: () => api('/bookmark-folders/', { method: 'POST', body: { name } }),
    onSuccess: (f) => {
      setName('');
      setFolder(f.id);
      qc.invalidateQueries({ queryKey: ['folders'] });
    },
  });
  const remove = useMutation({
    mutationFn: () => api(`/bookmark-folders/${folder}/`, { method: 'DELETE' }),
    onSuccess: () => {
      setFolder('all');
      qc.invalidateQueries({ queryKey: ['folders'] });
      qc.invalidateQueries({ queryKey: ['posts', 'bookmarks'] });
    },
  });

  const data = folders.data;
  const chip = (id, label, count) => (
    <button key={id} type="button" className={`chip ${folder === id ? 'on' : ''}`} aria-pressed={folder === id} onClick={() => setFolder(id)}>
      {label} {count !== undefined && <small>{count}</small>}
    </button>
  );

  return (
    <>
      <h1 className="page-title">Saved</h1>
      <div className="chips">
        {chip('all', 'All', data?.total)}
        {chip('none', 'Unsorted', data?.unsorted)}
        {data?.folders.map((f) => chip(f.id, f.name, f.count))}
      </div>
      <form
        className="inline-form"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim()) create.mutate();
        }}
      >
        <label className="sr-only" htmlFor="folder-name">New folder name</label>
        <input id="folder-name" value={name} maxLength={40} placeholder="New folder" onChange={(e) => setName(e.target.value)} />
        <button className="btn ghost" type="submit" disabled={!name.trim() || create.isPending}>Create</button>
        {!['all', 'none'].includes(folder) && (
          <button type="button" className="link-button" onClick={() => window.confirm('Delete this folder? Your saved posts stay in Unsorted.') && remove.mutate()}>
            Delete folder
          </button>
        )}
      </form>
      {create.isError && <p className="error pad" role="alert">{create.error.message}</p>}
      <PostList query={posts} empty="Nothing saved here yet. Use the bookmark icon on any post." />
    </>
  );
}
