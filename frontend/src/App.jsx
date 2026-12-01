import { Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { useAuth } from './auth.jsx';
import Layout from './components/Layout.jsx';
import Home from './pages/Home.jsx';
import Chat from './pages/Chat.jsx';
import Messages from './pages/Messages.jsx';
import Requests from './pages/Requests.jsx';
import Staff from './pages/Staff.jsx';
import Tag from './pages/Tag.jsx';
import ArticleEditor from './pages/ArticleEditor.jsx';
import ArticleView from './pages/ArticleView.jsx';
import Articles from './pages/Articles.jsx';
import Bookmarks from './pages/Bookmarks.jsx';
import Events from './pages/Events.jsx';
import More from './pages/More.jsx';
import Privacy from './pages/Privacy.jsx';
import Scheduled from './pages/Scheduled.jsx';
import ForgotPassword from './pages/ForgotPassword.jsx';
import Login from './pages/Login.jsx';
import Notifications from './pages/Notifications.jsx';
import PostDetail from './pages/PostDetail.jsx';
import Profile from './pages/Profile.jsx';
import Register from './pages/Register.jsx';
import Search from './pages/Search.jsx';
import Verify from './pages/Verify.jsx';

function Protected() {
  const { user, loading } = useAuth();
  if (loading) return <div className="splash">Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return (
    <Layout>
      <Outlet />
    </Layout>
  );
}

function GuestOnly() {
  const { user, loading } = useAuth();
  if (loading) return <div className="splash">Loading…</div>;
  return user ? <Navigate to="/" replace /> : <Outlet />;
}

export default function App() {
  return (
    <Routes>
      <Route element={<GuestOnly />}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/verify" element={<Verify />} />
        <Route path="/forgot" element={<ForgotPassword />} />
      </Route>
      <Route element={<Protected />}>
        <Route path="/" element={<Home />} />
        <Route path="/u/:username" element={<Profile />} />
        <Route path="/post/:id" element={<PostDetail />} />
        <Route path="/search" element={<Search />} />
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/events" element={<Events />} />
        <Route path="/bookmarks" element={<Bookmarks />} />
        <Route path="/articles" element={<Articles />} />
        <Route path="/articles/new" element={<ArticleEditor />} />
        <Route path="/articles/:id" element={<ArticleView />} />
        <Route path="/scheduled" element={<Scheduled />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/more" element={<More />} />
        <Route path="/messages" element={<Messages />} />
        <Route path="/messages/:id" element={<Chat />} />
        <Route path="/tag/:tag" element={<Tag />} />
        <Route path="/requests" element={<Requests />} />
        <Route path="/staff" element={<Staff />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
