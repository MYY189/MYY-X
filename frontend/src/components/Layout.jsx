import { useEffect } from 'react';
import { NavLink } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../auth.jsx';
import { connectRealtime, disconnectRealtime, subscribe } from '../realtime.js';
import Aside from './Aside.jsx';
import { CalendarIcon, HomeIcon, MoreIcon, UserIcon } from './Icons.jsx';
import ThemeToggle from './ThemeToggle.jsx';
import TopBar from './TopBar.jsx';

export default function Layout({ children }) {
  const { user, logout } = useAuth();
  const qc = useQueryClient();

  // Live updates: the server pushes events so badges and chats refresh without polling.
  useEffect(() => {
    connectRealtime();
    const off = subscribe((event) => {
      if (event.type === 'notification') qc.invalidateQueries({ queryKey: ['notifications'] });
      if (event.type === 'message' || event.type === 'read' || event.type === 'deleted') {
        qc.invalidateQueries({ queryKey: ['chat'] });
        qc.invalidateQueries({ queryKey: ['conversations'] });
      }
    });
    return () => {
      off();
      disconnectRealtime();
    };
  }, [qc]);

  return (
    <div className="app">
      <TopBar />
      <div className="shell">
        <div className="rail">
          <nav aria-label="Main">
            <NavLink to="/" end>
              <HomeIcon />
              <span>Home</span>
            </NavLink>
            <NavLink to="/events">
              <CalendarIcon />
              <span>Events</span>
            </NavLink>
            <NavLink to={`/u/${user.username}`}>
              <UserIcon />
              <span>Profile</span>
            </NavLink>
            <NavLink to="/more">
              <MoreIcon />
              <span>More</span>
            </NavLink>
          </nav>
          <ThemeToggle />
          <button type="button" className="link-button signout" onClick={logout}>
            Sign out
          </button>
        </div>
        <main className="column">{children}</main>
        <Aside />
      </div>
    </div>
  );
}
