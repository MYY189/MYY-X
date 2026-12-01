import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import { BellIcon, MessageIcon, PlusIcon, SearchIcon } from './Icons.jsx';
import Logo from './Logo.jsx';

function Count({ n }) {
  if (!n) return null;
  return <b className="badge" aria-hidden="true">{n > 99 ? '99+' : n}</b>;
}

// The top bar: logo, search, "create post", messages, and notifications.
export default function TopBar() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [q, setQ] = useState('');

  // Polled as a fallback. The live WebSocket in Layout refreshes these instantly.
  const notices = useQuery({ queryKey: ['notifications', 'unread'], queryFn: () => api('/notifications/unread-count/'), refetchInterval: 30_000 });
  const chat = useQuery({ queryKey: ['chat', 'unread'], queryFn: () => api('/chat/unread-count/'), refetchInterval: 60_000 });
  const noticeCount = notices.data?.count || 0;
  const chatCount = chat.data?.count || 0;

  const search = (e) => {
    e.preventDefault();
    const text = q.trim();
    navigate(text ? `/search?q=${encodeURIComponent(text)}` : '/search');
  };

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link to="/" className="brand" aria-label="MYY home">
          <Logo variant="lockup" className="logo-full" />
          <Logo variant="mark" className="logo-compact" />
        </Link>

        <form className="topbar-search" role="search" onSubmit={search}>
          <SearchIcon />
          <label className="sr-only" htmlFor="top-search">Search MYY</label>
          <input id="top-search" type="search" value={q} placeholder="Search people, posts, #hashtags" onChange={(e) => setQ(e.target.value)} />
        </form>

        <nav className="topbar-actions" aria-label="Quick actions">
          <NavLink to="/search" className="top-btn search-only" aria-label="Search">
            <SearchIcon />
          </NavLink>
          <Link to={`/u/${user.username}?compose=1`} className="top-btn plus" aria-label="Create post" title="Create post">
            <PlusIcon />
          </Link>
          <NavLink to="/messages" className="top-btn" aria-label={chatCount ? `Messages, ${chatCount} unread` : 'Messages'} title="Messages">
            <MessageIcon />
            <Count n={chatCount} />
          </NavLink>
          <NavLink to="/notifications" className="top-btn" aria-label={noticeCount ? `Notifications, ${noticeCount} unread` : 'Notifications'} title="Notifications">
            <BellIcon />
            <Count n={noticeCount} />
          </NavLink>
        </nav>
      </div>
    </header>
  );
}
