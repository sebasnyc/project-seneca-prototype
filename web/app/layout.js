import Link from 'next/link';
import ThemeSwitcher from './theme-switcher';
import './style.css';

export const metadata = {
  title: { default: 'Seneca', template: '%s · Seneca' },
  description: 'A desktop study companion for your own pace.',
};

export default function Layout({ children }) {
  return <html lang="en" suppressHydrationWarning><body>
    <a className="skip" href="#main">Skip to content</a>
    <header><nav aria-label="Main"><Link className="brand" href="/"><span className="brand-mark" aria-hidden="true" />Seneca</Link>
      <div><Link href="/study">Study</Link><Link href="/download">Download</Link><Link href="/account">Account</Link><ThemeSwitcher /></div>
    </nav></header>
    <main id="main">{children}</main>
    <footer><span>Seneca</span><Link href="/privacy">Privacy policy</Link></footer>
  </body></html>;
}
