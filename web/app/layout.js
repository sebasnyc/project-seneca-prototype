import Link from 'next/link';
import './style.css';

export const metadata = {
  title: { default: 'Seneca — Offline-first study companion', template: '%s · Seneca' },
  description: 'Turn class notes into a plan, a guided hint, and a quick review—offline-first for Windows and macOS.',
};

export default function Layout({ children }) {
  return <html lang="en"><body>
    <a className="skip" href="#main">Skip to content</a>
    <header><nav aria-label="Main">
      <Link className="brand" href="/"><span className="brand-mark" aria-hidden="true" />Seneca</Link>
      <div>
        <Link href="/#workflow">How it works</Link>
        <Link href="/download">Download</Link>
        <Link href="/study">Cloud Study</Link>
        <Link href="/account">Account</Link>
      </div>
    </nav></header>
    <main id="main">{children}</main>
    <footer>
      <span>Seneca · Offline-first student study companion</span>
      <div className="row">
        <Link href="/download">Download</Link>
        <Link href="/login">Sign in</Link>
        <Link href="/privacy">Privacy policy</Link>
      </div>
    </footer>
  </body></html>;
}
