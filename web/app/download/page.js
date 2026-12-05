import Link from 'next/link';

const releases = 'https://github.com/sebasnyc/project-seneca-prototype/releases';
const releaseApi = 'https://api.github.com/repos/sebasnyc/project-seneca-prototype/releases';
export const metadata = { title: 'Download' };

async function getRelease(url) {
  try {
    const response = await fetch(url, {
      headers: { Accept: 'application/vnd.github+json' },
      next: { revalidate: 300 },
      signal: AbortSignal.timeout(4500),
    });
    if (response.ok) return await response.json();
  } catch {
    return null;
  }
  return null;
}

function formatMb(bytes) {
  return `${Math.max(1, Math.round(bytes / 1048576))} MB`;
}

function describeAsset(name) {
  if (/setup\.exe$/i.test(name)) return 'Recommended Windows installer';
  if (/portable.*\.zip$/i.test(name)) return 'Portable Windows ZIP (no install)';
  if (/portable.*\.7z$/i.test(name)) return 'Compact portable 7z (Windows 11 24H2 / 7-Zip)';
  if (/arm64/i.test(name)) return 'Apple Silicon (M1, M2, M3, M4)';
  if (/x86_64|intel/i.test(name)) return 'Intel Mac';
  return 'Desktop package';
}

export default async function Download() {
  const [stable, recent] = await Promise.all([
    getRelease(releaseApi + '/latest'),
    getRelease(releaseApi + '?per_page=20'),
  ]);
  const preview = Array.isArray(recent) && recent.find((item) =>
    item.prerelease && !item.draft && /^desktop-preview-\d+\.\d+\.\d+$/.test(item.tag_name) &&
    item.assets?.some(({ name, browser_download_url }) =>
      /-Windows-x64-Setup\.exe$|-macOS-(arm64|x86_64)\.zip$/.test(name) &&
      browser_download_url.startsWith(releases + '/download/')));
  const release = stable ?? (preview || null);
  const previewVersion = preview && preview.tag_name.replace('desktop-preview-', '');
  const packages = (release?.assets ?? []).filter(({ name, browser_download_url }) =>
    /\.(exe|dmg|zip|7z|pkg|apk)$/i.test(name) && browser_download_url.startsWith(releases + '/download/'));

  const windowsAssets = packages.filter(({ name }) => /windows|setup\.exe/i.test(name));
  const winInstaller = windowsAssets.find(({ name }) => /setup\.exe$/i.test(name)) ?? windowsAssets[0];
  const winOthers = windowsAssets.filter((asset) => asset.id !== winInstaller?.id);

  const macAssets = packages.filter(({ name }) => /macos|darwin|\.dmg$/i.test(name));
  const macArm = macAssets.find(({ name }) => /arm64/i.test(name));
  const macIntel = macAssets.find(({ name }) => /x86_64|intel/i.test(name));
  const apkAssets = [
    ...packages.filter(({ name }) => /\.apk$/i.test(name)),
    ...(Array.isArray(recent) ? recent.flatMap(r => r?.assets ?? []) : []).filter(
      ({ name, browser_download_url }) =>
        /\.apk$/i.test(name) && browser_download_url?.startsWith('https://github.com/sebasnyc/'),
    ),
  ];
  const androidApk = apkAssets[0] ?? null;
  const otherAssets = packages.filter((asset) => !windowsAssets.includes(asset) && !macAssets.includes(asset) && !/\.apk$/i.test(asset.name));

  return <section className="download-page">
    <div className="download-head">
      <p className="eyebrow">Free · No account required · Works offline</p>
      <h1>Download Seneca</h1>
      <p className="study-intro">
        {release?.tag_name
          ? <>{stable ? 'Latest stable release' : 'Desktop preview'}: <strong>{stable ? release.tag_name : previewVersion}</strong>. Everything you need runs locally on your laptop—no Python, Node, or sign-in required.</>
          : <>Everything you need runs locally on your laptop—no Python, Node, or sign-in required. Open GitHub Releases for the latest installers.</>}
      </p>
      {stable && <p className="asset-meta">
        Upgrading from Seneca 0.16.5 or earlier? Install this release once to switch your app to the new update source.
      </p>}
    </div>

    {packages.length > 0 ? <div className="download-grid">
      <article className="panel framed download-card">
        <h2>Windows 11 (x64)</h2>
        <p>Best if you want Start menu shortcuts and automatic idle updates while keeping your notes safe across upgrades.</p>
        {winInstaller ? <div className="download-actions">
          <a className="button primary" href={winInstaller.browser_download_url}>
            Download Windows Installer ({formatMb(winInstaller.size)})
          </a>
          <p className="asset-meta">{winInstaller.name} · {describeAsset(winInstaller.name)}</p>
        </div> : <p>Check the releases page for Windows packages.</p>}
        {winOthers.length > 0 && <ul className="downloads">
          {winOthers.map((asset) => <li key={asset.id}>
            <a href={asset.browser_download_url}>{describeAsset(asset.name)}</a>{' '}
            <span>({formatMb(asset.size)})</span>
          </li>)}
        </ul>}
      </article>

      <article className="panel framed download-card">
        <h2>Mac (macOS 14+)</h2>
        <p>Unzip the download and drag <strong>Seneca.app</strong> into your Applications folder.</p>
        <div className="download-actions">
          {macArm && <a className="button primary" href={macArm.browser_download_url}>
            Apple Silicon M1–M4 ({formatMb(macArm.size)})
          </a>}
          {macIntel && <a className="button" href={macIntel.browser_download_url}>
            Intel Mac x86_64 ({formatMb(macIntel.size)})
          </a>}
          {!macArm && !macIntel && macAssets.map((asset) => <a key={asset.id} className="button" href={asset.browser_download_url}>
            {asset.name} ({formatMb(asset.size)})
          </a>)}
        </div>
        <p className="asset-meta">Not sure which Mac? Open <strong>Apple menu → About This Mac</strong>: “Apple M…” uses Apple Silicon; “Intel” uses x86_64.</p>
      </article>

      <article className="panel framed download-card">
        <h2>Android (APK · Commute Mode)</h2>
        <p>Take your E2EE notes and FSRS spaced-repetition quizzes offline. Reviews automatically sync back when you reconnect.</p>
        <div className="download-actions">
          {androidApk ? (
            <a className="button primary" href={androidApk.browser_download_url}>
              Download Android APK ({formatMb(androidApk.size)})
            </a>
          ) : (
            <a className="button" href="https://github.com/sebasnyc/project-seneca-prototype/releases">
              Check Prototype Releases for APK
            </a>
          )}
        </div>
        <p className="asset-meta">{androidApk ? androidApk.name : 'Built via GitHub Actions android-package workflow.'}</p>
      </article>
    </div> : <section className="panel framed">
      <h2>Installers on GitHub</h2>
      <p>Live release metadata could not be loaded right now. Use the button below to grab the latest Windows or macOS package directly from GitHub.</p>
    </section>}

    {otherAssets.length > 0 && <section className="panel">
      <h2>Additional downloads</h2>
      <ul className="downloads">{otherAssets.map((asset) => <li key={asset.id}>
        <a href={asset.browser_download_url}>{asset.name}</a> <span>{formatMb(asset.size)}</span>
      </li>)}</ul>
    </section>}

    {stable && preview && previewVersion.localeCompare(stable.tag_name.replace(/^v/, ''), undefined, { numeric: true }) > 0 &&
      <section className="panel framed">
        <h2>Seneca {previewVersion} desktop preview</h2>
        <a className="button" href={releases + '/tag/' + preview.tag_name}>Download the {previewVersion} preview</a>
      </section>}

    <section className="landing-section" aria-labelledby="first-run-heading">
      <h2 id="first-run-heading">Your first two minutes</h2>
      <div className="guide-steps">
        <article className="panel">
          <span className="step-tag">Step 1</span>
          <h3>Allow the unsigned student build</h3>
          <p>Prototype builds aren’t code-signed yet. On Windows SmartScreen, click <strong>More info → Run anyway</strong>. On Mac, open <strong>System Settings → Privacy &amp; Security → Open Anyway</strong>.</p>
        </article>
        <article className="panel">
          <span className="step-tag">Step 2</span>
          <h3>Start studying offline</h3>
          <p>Add your classes, create Markdown notes, and track deadlines right away. No Seneca account is needed unless you choose Cloud Study sync later.</p>
        </article>
        <article className="panel">
          <span className="step-tag">Step 3</span>
          <h3>Choose optional AI (or none)</h3>
          <p>Connect local Ollama or a free OpenRouter key in Settings—or leave AI off and use Seneca purely for linked notes, graphs, and spaced review.</p>
        </article>
      </div>
    </section>

    <div className="row links">
      <a className="button" href={stable ? releases + '/latest' : releases}>View release notes &amp; checksums on GitHub</a>
      <Link className="button" href="/login?next=/study">Optional: Sign in to Cloud Study</Link>
    </div>
  </section>;
}
