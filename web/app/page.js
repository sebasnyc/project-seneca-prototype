import Image from 'next/image';
import Link from 'next/link';

const walkthrough = [
  {
    step: '01 / Today',
    title: 'Pick up right where you left off',
    body: 'See your next study block, upcoming deadlines, quick captures, and tonight’s review queue in one calm workspace with a built-in focus timer.',
    src: '/images/home.jpg',
    width: 1100,
    height: 720,
    alt: 'Seneca Today view showing next study block, due dates, review queue, and a 25-minute focus timer',
  },
  {
    step: '02 / Second Brain',
    title: 'Ask your notes—keep the exact source',
    body: 'Write Markdown notes with math and code, link concepts with [[wikilinks]], and inspect the exact passage behind a hint or step check.',
    src: '/images/editor.png',
    width: 1320,
    height: 830,
    alt: 'Seneca Second Brain note editor displaying Fourier Series math equations, Python code, and linked notes',
  },
  {
    step: '03 / Knowledge Graph',
    title: 'See how your classes connect',
    body: 'Jump straight into linked topics across lectures so exam review starts with the big picture instead of hunting through folders.',
    src: '/images/graph.png',
    width: 1320,
    height: 830,
    alt: 'Seneca interactive knowledge graph highlighting Fourier Series and connected study notes',
  },
  {
    step: '04 / Opportunities',
    title: 'Apply for what comes after class',
    body: 'Track internships, jobs, research projects, and scholarships with a deadline, a step-by-step checklist, and an unsent draft for Seneca to help with each application.',
    src: '/images/opportunities.png',
    width: 1100,
    height: 720,
    alt: 'Seneca Opportunities view listing a saved internship and scholarship, with deadline, status, and application steps',
  },
];

const pillars = [
  {
    title: 'Guided help, not answer dumps',
    body: 'Start with a guiding question, request one hint or step check at a time, and pick your reply language while keeping course terminology intact.',
  },
  {
    title: 'Works 100% offline',
    body: 'Open your notes, calendar, flashcards, and focus timer on a commute or without Wi-Fi. No subscription or always-on connection required.',
  },
  {
    title: 'You see what leaves your laptop',
    body: 'Your study library lives in an encrypted local profile on your device. If you connect cloud AI, Seneca previews the exact outgoing text before sending.',
  },
  {
    title: 'Bring your own AI—or none at all',
    body: 'Use local Ollama models, a free OpenRouter tier, or skip AI completely and use Seneca purely for linked notes, planning, and spaced review.',
  },
];

export default function Home() {
  return <div className="landing-main">
    <section className="hero">
      <div>
        <span className="chrome-rule" aria-hidden="true" />
        <p className="eyebrow">Free · Offline-first · Windows 11 &amp; macOS 14+</p>
        <h1>Turn class notes into clear next steps.</h1>
        <p className="lead">
          Seneca is a desktop study companion for students balancing classes, commutes, and deadlines. Organize Markdown notes, inspect exact source passages, and get one step of help at a time.
        </p>
        <div className="row">
          <Link className="button primary" href="/download">Download Seneca</Link>
          <a className="button" href="#workflow">See how it works</a>
        </div>
        <ul className="reassure" aria-label="Key facts for new students">
          <li>No account needed to start</li>
          <li>Notes stay on your device</li>
          <li>Optional Cloud Study sync</li>
        </ul>
      </div>
      <div className="portrait-wrap">
        <div className="portrait">
          <Image
            src="/seneca.png"
            width={640}
            height={800}
            sizes="(max-width: 768px) 224px, 328px"
            alt="Seneca, a small two-legged illustrated study companion"
            priority
          />
        </div>
        <p className="portrait-caption">Desktop companion · Built for the CUNY AI Innovation Challenge</p>
      </div>
    </section>

    <section id="workflow" className="landing-section" aria-labelledby="workflow-heading">
      <div className="section-head">
        <div>
          <p className="eyebrow">Inside the desktop app</p>
          <h2 id="workflow-heading">One calm workspace from lecture note to review</h2>
        </div>
        <Link className="button" href="/download">Get the app</Link>
      </div>
      <div className="showcase">
        {walkthrough.map((item) => <article key={item.step} className="framed showcase-card">
          <span className="step-tag">{item.step}</span>
          <h3>{item.title}</h3>
          <p>{item.body}</p>
          <div className="shot-frame">
            <Image
              src={item.src}
              width={item.width}
              height={item.height}
              sizes="(max-width: 63rem) 100vw, 50vw"
              alt={item.alt}
            />
          </div>
        </article>)}
      </div>
    </section>

    <section className="landing-section" aria-labelledby="why-heading">
      <div className="section-head">
        <div>
          <p className="eyebrow">Built for real student schedules</p>
          <h2 id="why-heading">Why students trust Seneca with their coursework</h2>
        </div>
      </div>
      <div className="pillars">
        {pillars.map((pillar) => <article key={pillar.title} className="panel">
          <h3>{pillar.title}</h3>
          <p>{pillar.body}</p>
        </article>)}
      </div>
    </section>

    <section className="cta-band" aria-label="Get started">
      <div>
        <p className="eyebrow cta-eyebrow">Ready in two minutes</p>
        <h2>Try Seneca free—no sign-up required.</h2>
        <p>Install the desktop app for Windows or Mac to study offline right away, or sign in later if you want to sync notes across devices.</p>
      </div>
      <div className="row">
        <Link className="button primary cta-primary" href="/download">Download Seneca</Link>
        <Link className="button cta-secondary" href="/login?next=/study">Open Cloud Study</Link>
      </div>
    </section>
  </div>;
}
