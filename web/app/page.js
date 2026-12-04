import Image from 'next/image';
import Link from 'next/link';
import SideMenu from './side-menu';

export default function Home() {
  return <div className="study-shell landing-shell">
    <SideMenu current="/" />
    <div className="landing-main">
      <section className="hero">
        <div>
          <span className="chrome-rule" aria-hidden="true" />
          <h1>Study at your own pace.</h1>
          <p className="lead">Seneca is a desktop companion for keeping up with classes, reviewing notes, and practicing what you learned.</p>
          <div className="row"><Link className="button primary" href="/download">Download Seneca</Link><Link className="button" href="/login">Sign in</Link></div>
        </div>
        <div className="portrait"><Image src="/seneca.png" width={640} height={800} sizes="(max-width: 768px) 224px, 328px" alt="Seneca, a small two-legged illustrated study companion" priority /></div>
      </section>
      <section className="features" aria-label="What you can do">
        <article className="framed"><h2>Pick up where you left off</h2><p>Keep classes, notes and practice in one desktop workspace.</p></article>
        <article className="framed"><h2>Keep working offline</h2><p>Open your local workspace and change your preferences with or without a connection.</p></article>
        <article className="framed"><h2>Open your study data anywhere</h2><p>Choose a desktop theme and use a Seneca account to sync the notes and assignments you add to Cloud Study.</p></article>
      </section>
    </div>
  </div>;
}
