const releases = 'https://github.com/sebasnyc/project-seneca-downloads/releases';
const releaseApi = 'https://api.github.com/repos/sebasnyc/project-seneca-downloads/releases';
export const metadata = { title: 'Download' };

async function getRelease(path) {
  try {
    const response = await fetch(releaseApi + path, {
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

export default async function Download() {
  const [release, preview] = await Promise.all([getRelease('/latest'), getRelease('/tags/v0.16.3')]);
  const showPreview = preview?.prerelease && !preview.draft && preview.assets?.length > 0;
  const packages = (release?.assets ?? []).filter(({ name, browser_download_url }) =>
    /\.(exe|dmg|zip|7z|pkg)$/i.test(name) && browser_download_url.startsWith(releases + '/download/'));
  return <section className="narrow">
    <h1>Download Seneca</h1>
    {release && packages.length > 0 ? <>
      <p>Latest stable release <strong>{release.tag_name}</strong></p>
      <ul className="downloads">{packages.map(asset => <li key={asset.id}>
        <a href={asset.browser_download_url}>{asset.name}</a> <span>{Math.round(asset.size / 1048576)} MB</span>
      </li>)}</ul>
    </> : <p>Installer details are available on the releases page.</p>}
    {showPreview && <section className="panel framed">
      <h2>Cloud Study desktop preview</h2>
      <p>Use this build to open your synced notes and assignments on desktop.</p>
      <a className="button" href={releases + '/tag/v0.16.3'}>Download the Cloud Study preview</a>
    </section>}
    <a className="button" href={releases + '/latest'}>Open the latest stable release on GitHub</a>
  </section>;
}
