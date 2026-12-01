import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../auth.jsx';
import Avatar from '../components/Avatar.jsx';
import PostList from '../components/PostList.jsx';
import StoriesBar from '../components/StoriesBar.jsx';
import { useInfinitePosts } from '../queries.js';

// Posts are created from your profile, so Home is for reading.
export default function Home() {
  const { user } = useAuth();
  const [tab, setTab] = useState('following');
  const feed = useInfinitePosts(['feed'], '/feed/');
  const local = useInfinitePosts(['local'], '/feed/local/', tab === 'local');
  const polls = useInfinitePosts(['polls'], '/feed/polls/', tab === 'polls');

  return (
    <>
      <h1 className="page-title">Home</h1>
      <StoriesBar />
      <Link to={`/u/${user.username}?compose=1`} className="compose-prompt">
        <Avatar username={user.username} url={user.avatar_url} />
        <span className="fake-input">Share something. Posts are created on your profile.</span>
        <span className="btn small">Create post</span>
      </Link>
      <div className="tabs" role="tablist" aria-label="Feed">
        {[['following', 'Following'], ['local', 'Local'], ['polls', 'Polls']].map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'on' : ''} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>
      {tab === 'following' && (
        <PostList query={feed} empty="Your feed is empty. Follow people to see their posts here, or create your first post from your profile." />
      )}
      {tab === 'local' &&
        (local.isError ? (
          <p className="state">
            {local.error.message} <Link to="/privacy">Open privacy settings</Link>
          </p>
        ) : (
          <PostList query={local} empty="No local posts yet. Posts appear here from people in your city who joined the local feed." />
        ))}
      {tab === 'polls' && (
        <>
          <div className="polls-banner">
            <p>Vote in polls and quizzes from everyone.</p>
            <Link to={`/u/${user.username}?compose=1&poll=1`} className="btn small">Create a poll</Link>
          </div>
          <PostList query={polls} empty="No polls yet. Be the first to create one." />
        </>
      )}
    </>
  );
}
