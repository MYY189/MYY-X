import { useEffect, useMemo, useRef, useState } from 'react';
import { api } from '../api.js';

const LIMIT = 60; // seconds

export default function Recorder({ onDone, onClose }) {
  const [kind, setKind] = useState('video');
  const [phase, setPhase] = useState('idle'); // idle, recording, review
  const [error, setError] = useState('');
  const [blob, setBlob] = useState(null);
  const [seconds, setSeconds] = useState(0);
  const [busy, setBusy] = useState(false);
  const live = useRef(null);
  const stream = useRef(null);
  const recorder = useRef(null);
  const chunks = useRef([]);

  const previewUrl = useMemo(() => (blob ? URL.createObjectURL(blob) : null), [blob]);
  useEffect(() => () => previewUrl && URL.revokeObjectURL(previewUrl), [previewUrl]);
  useEffect(() => () => stream.current?.getTracks().forEach((t) => t.stop()), []);

  const stop = () => recorder.current?.state === 'recording' && recorder.current.stop();

  useEffect(() => {
    if (phase !== 'recording') return undefined;
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [phase]);

  useEffect(() => {
    if (phase === 'recording' && seconds >= LIMIT) stop();
  }, [seconds, phase]);

  const start = async () => {
    setError('');
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('Recording is not supported in this browser.');
      return;
    }
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true, video: kind === 'video' });
      stream.current = media;
      if (live.current && kind === 'video') {
        live.current.srcObject = media;
        live.current.play?.();
      }
      const rec = new MediaRecorder(media);
      chunks.current = [];
      rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      rec.onstop = () => {
        media.getTracks().forEach((t) => t.stop());
        setBlob(new Blob(chunks.current, { type: rec.mimeType }));
        setPhase('review');
      };
      rec.start();
      recorder.current = rec;
      setSeconds(0);
      setPhase('recording');
    } catch {
      setError('Allow camera and microphone access to record.');
    }
  };

  const useClip = async () => {
    setBusy(true);
    setError('');
    try {
      const ext = blob.type.includes('mp4') ? 'mp4' : 'webm';
      const form = new FormData();
      form.append('file', new File([blob], `clip.${ext}`, { type: blob.type }));
      form.append('kind', kind);
      const { url } = await api('/uploads/', { method: 'POST', body: form });
      onDone(url);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  const retake = () => {
    setBlob(null);
    setPhase('idle');
  };

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Record a clip">
      <div className="sheet">
        <h2>Record a clip</h2>
        {phase === 'idle' && (
          <div className="seg" role="group" aria-label="Clip type">
            <button type="button" className={kind === 'video' ? 'on' : ''} aria-pressed={kind === 'video'} onClick={() => setKind('video')}>Video</button>
            <button type="button" className={kind === 'audio' ? 'on' : ''} aria-pressed={kind === 'audio'} onClick={() => setKind('audio')}>Audio</button>
          </div>
        )}
        {kind === 'video' && phase !== 'review' && <video ref={live} className="recorder-view" muted playsInline />}
        {phase === 'review' && previewUrl && (kind === 'video'
          ? <video className="recorder-view" src={previewUrl} controls playsInline />
          : <audio src={previewUrl} controls />)}
        {phase === 'recording' && <p className="rec" role="status">● Recording {seconds}s / {LIMIT}s</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <div className="sheet-actions">
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          {phase === 'idle' && <button type="button" className="btn" onClick={start}>Start recording</button>}
          {phase === 'recording' && <button type="button" className="btn" onClick={stop}>Stop</button>}
          {phase === 'review' && (
            <>
              <button type="button" className="btn ghost" onClick={retake} disabled={busy}>Retake</button>
              <button type="button" className="btn" onClick={useClip} disabled={busy}>{busy ? 'Uploading…' : 'Use clip'}</button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
