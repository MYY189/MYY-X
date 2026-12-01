import { useVote } from '../queries.js';
import { timeLeft } from '../util.js';

export default function PollBlock({ post }) {
  const vote = useVote();
  const poll = post.poll;
  const showResults = poll.my_vote !== null || poll.ended;
  const pct = (n) => (poll.total ? Math.round((n / poll.total) * 100) : 0);
  const rightPct = poll.correct !== null ? pct(poll.options[poll.correct].votes) : null;

  return (
    <div className="poll">
      {poll.is_quiz && <span className="poll-tag">Quiz</span>}
      {showResults ? (
        <ul className="poll-results" aria-label="Poll results">
          {poll.options.map((o, i) => (
            <li key={i} className={`${poll.my_vote === i ? 'mine' : ''} ${poll.correct === i ? 'correct' : ''}`}>
              <span className="bar" style={{ width: `${pct(o.votes)}%` }} />
              <span className="label">
                {o.text}
                {poll.correct === i && ' ✓'}
              </span>
              <span className="pct">{pct(o.votes)}%</span>
            </li>
          ))}
        </ul>
      ) : (
        <div className="poll-options">
          {poll.options.map((o, i) => (
            <button
              key={i}
              type="button"
              className="poll-option"
              disabled={vote.isPending}
              onClick={() => vote.mutate({ post, option: i })}
            >
              {o.text}
            </button>
          ))}
        </div>
      )}
      {vote.isError && <p className="error" role="alert">{vote.error.message}</p>}
      {poll.is_quiz && poll.my_vote !== null && poll.correct !== null && (
        <p className="poll-score" role="status">
          {poll.my_vote === poll.correct ? 'Correct!' : 'Not quite.'} {rightPct}% got it right.
        </p>
      )}
      <p className="poll-meta">
        {poll.total} {poll.total === 1 ? 'vote' : 'votes'} · {poll.ended ? 'Final results' : `Ends ${timeLeft(poll.ends_at)}`}
      </p>
    </div>
  );
}
