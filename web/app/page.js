import Image from 'next/image';
import Link from 'next/link';

export default function Home() {
  return <>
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
      <article><h2>Pick up where you left off</h2><p>Keep classes, notes and practice in one desktop workspace.</p></article>
      <article><h2>Keep working offline</h2><p>Open your local workspace and change your preferences with or without a connection.</p></article>
      <article><h2>Make it comfortable</h2><p>Adjust text size and use an optional account to carry it across connected devices.</p></article>
    </section>
  </>;
}
