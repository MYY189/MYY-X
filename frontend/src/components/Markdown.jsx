// A tiny, safe renderer for articles: headings (# and ##), bullets (-), quotes (>),
// **bold**, links, and images that were uploaded here. It builds React elements only,
// never raw HTML, so article text can't inject scripts.
function inline(text, keyPrefix) {
  return text.split(/(\*\*[^*]+\*\*|https?:\/\/[^\s)]+)/g).map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) return <strong key={`${keyPrefix}${i}`}>{part.slice(2, -2)}</strong>;
    if (/^https?:\/\//.test(part)) {
      return (
        <a key={`${keyPrefix}${i}`} href={part} target="_blank" rel="noreferrer noopener nofollow">
          {part}
        </a>
      );
    }
    return part;
  });
}

export default function Markdown({ source }) {
  const blocks = [];
  let paragraph = [];
  let list = [];
  const flush = () => {
    if (paragraph.length) blocks.push({ type: 'p', text: paragraph.join(' ') });
    if (list.length) blocks.push({ type: 'ul', items: list });
    paragraph = [];
    list = [];
  };

  source.split('\n').forEach((raw) => {
    const line = raw.trim();
    let m;
    if (!line) return flush();
    if ((m = line.match(/^!\[([^\]]*)\]\((\/media\/[^)\s]+)\)$/))) {
      flush();
      blocks.push({ type: 'img', alt: m[1], src: m[2] });
    } else if ((m = line.match(/^(#{1,2})\s+(.*)$/))) {
      flush();
      blocks.push({ type: m[1].length === 1 ? 'h2' : 'h3', text: m[2] });
    } else if ((m = line.match(/^>\s?(.*)$/))) {
      flush();
      blocks.push({ type: 'quote', text: m[1] });
    } else if ((m = line.match(/^[-*]\s+(.*)$/))) {
      if (paragraph.length) flush();
      list.push(m[1]);
    } else {
      if (list.length) flush();
      paragraph.push(line);
    }
  });
  flush();

  return (
    <div className="prose">
      {blocks.map((b, i) => {
        if (b.type === 'h2') return <h2 key={i}>{inline(b.text, i)}</h2>;
        if (b.type === 'h3') return <h3 key={i}>{inline(b.text, i)}</h3>;
        if (b.type === 'quote') return <blockquote key={i}>{inline(b.text, i)}</blockquote>;
        if (b.type === 'img') return <img key={i} src={b.src} alt={b.alt} loading="lazy" />;
        if (b.type === 'ul') return <ul key={i}>{b.items.map((t, k) => <li key={k}>{inline(t, `${i}-${k}`)}</li>)}</ul>;
        return <p key={i}>{inline(b.text, i)}</p>;
      })}
    </div>
  );
}
