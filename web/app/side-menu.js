import Link from 'next/link';

export default function SideMenu({ current }) {
  return <aside className="study-rail" aria-label="Seneca menu">
    <Link className="rail-brand" href="/">Seneca</Link>
    <Link href="/" aria-current={current === '/' ? 'page' : undefined}>Home</Link>
    <Link href="/study" aria-current={current === '/study' ? 'page' : undefined}>Study</Link>
    <Link href="/download">Download</Link>
    <Link className="rail-account" href="/account">Account settings</Link>
  </aside>;
}
