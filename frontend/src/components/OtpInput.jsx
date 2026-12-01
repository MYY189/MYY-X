import { useEffect, useRef, useState } from 'react';

export default function OtpInput({ length = 6, onComplete, disabled, resetKey }) {
  const [digits, setDigits] = useState(() => Array(length).fill(''));
  const refs = useRef([]);

  useEffect(() => {
    setDigits(Array(length).fill(''));
    refs.current[0]?.focus();
  }, [resetKey, length]);

  const commit = (next) => {
    setDigits(next);
    if (next.every(Boolean)) onComplete(next.join(''));
  };

  const onChange = (i, value) => {
    const typed = value.replace(/\D/g, '');
    const next = [...digits];
    if (!typed) {
      next[i] = '';
      setDigits(next);
      return;
    }
    // Handles typing one digit, and pasting or autofilling the whole code.
    typed
      .slice(0, length - i)
      .split('')
      .forEach((ch, k) => {
        next[i + k] = ch;
      });
    refs.current[Math.min(i + typed.length, length - 1)]?.focus();
    commit(next);
  };

  const onKeyDown = (i, e) => {
    if (e.key === 'Backspace' && !digits[i] && i > 0) refs.current[i - 1]?.focus();
    if (e.key === 'ArrowLeft' && i > 0) refs.current[i - 1]?.focus();
    if (e.key === 'ArrowRight' && i < length - 1) refs.current[i + 1]?.focus();
  };

  return (
    <div className="otp" role="group" aria-label="6-digit verification code">
      {digits.map((d, i) => (
        <input
          key={i}
          ref={(el) => {
            refs.current[i] = el;
          }}
          className="otp-box"
          inputMode="numeric"
          pattern="[0-9]*"
          autoComplete={i === 0 ? 'one-time-code' : 'off'}
          aria-label={`Digit ${i + 1}`}
          value={d}
          disabled={disabled}
          onChange={(e) => onChange(i, e.target.value)}
          onKeyDown={(e) => onKeyDown(i, e)}
          onFocus={(e) => e.target.select()}
        />
      ))}
    </div>
  );
}
