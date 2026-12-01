import { CloseIcon } from './Icons.jsx';

const DURATIONS = [
  [1, '1 hour'],
  [6, '6 hours'],
  [24, '1 day'],
  [72, '3 days'],
  [168, '7 days'],
];

export default function PollEditor({ value, onChange, onRemove, problem }) {
  const setOption = (i, text) => onChange({ ...value, options: value.options.map((o, k) => (k === i ? text : o)) });
  const removeOption = (i) =>
    onChange({
      ...value,
      options: value.options.filter((_, k) => k !== i),
      correct: value.correct >= i && value.correct > 0 ? value.correct - 1 : value.correct,
    });

  return (
    <fieldset className="poll-editor">
      <legend className="sr-only">Poll</legend>
      {value.options.map((text, i) => (
        <div className="poll-row" key={i}>
          {value.quiz && (
            <input
              type="radio"
              name="correct"
              aria-label={`Option ${i + 1} is the correct answer`}
              checked={value.correct === i}
              onChange={() => onChange({ ...value, correct: i })}
            />
          )}
          <input
            maxLength={40}
            value={text}
            placeholder={`Option ${i + 1}`}
            aria-label={`Option ${i + 1}`}
            onChange={(e) => setOption(i, e.target.value)}
          />
          {value.options.length > 2 && (
            <button type="button" className="icon-btn small" aria-label={`Remove option ${i + 1}`} onClick={() => removeOption(i)}>
              <CloseIcon />
            </button>
          )}
        </div>
      ))}
      <div className="poll-controls">
        {value.options.length < 4 && (
          <button type="button" className="link-button" onClick={() => onChange({ ...value, options: [...value.options, ''] })}>
            Add option
          </button>
        )}
        <label className="inline">
          <input type="checkbox" checked={value.quiz} onChange={(e) => onChange({ ...value, quiz: e.target.checked })} />
          Make it a quiz
        </label>
        <label className="inline">
          Runs for
          <select value={value.duration_hours} onChange={(e) => onChange({ ...value, duration_hours: Number(e.target.value) })}>
            {DURATIONS.map(([h, label]) => (
              <option key={h} value={h}>{label}</option>
            ))}
          </select>
        </label>
        <button type="button" className="link-button" onClick={onRemove}>Remove poll</button>
      </div>
      {value.quiz && <p className="hint">Select the correct answer. People see it after they vote.</p>}
      {problem && <p className="hint poll-problem" role="status">{problem}</p>}
    </fieldset>
  );
}
