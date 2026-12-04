import Link from 'next/link';
import { login } from '../actions';
import { googleSignInEnabled, nextPath } from '../../lib/auth';

export const metadata = { title: 'Sign in' };
const messages = {
  failed: 'Could not complete sign-in. Check your details or try again.',
  confirm: 'Check your email for a confirmation or recovery link.',
  unavailable: 'Account access is unavailable here.',
  'google-unavailable': 'Google sign-in is currently unavailable.',
  deleted: 'Your cloud account was deleted.',
  deleting: 'Your account is locked while cloud deletion finishes.',
  'signed-out': 'Signed out on all devices.',
};

export default async function Login({ searchParams }) {
  const params = await searchParams;
  const mode = ['signup', 'recover'].includes(params.mode) ? params.mode : 'signin';
  const next = nextPath(params.next);
  const label = { signup: 'Create an account', recover: 'Reset your password', signin: 'Sign in' }[mode];
  const showGoogle = mode !== 'recover' && await googleSignInEnabled();
  return <section className="panel narrow">
    <h1>{label}</h1>
    <p className="auth-note">
      Accounts are optional—the <Link href="/download">desktop app</Link> works offline without signing in. Use a Seneca account when you want to sync notes and assignments through Cloud Study.
    </p>
    {messages[params.status] && <p role="status">{messages[params.status]}</p>}
    <form action={login}>
      <input type="hidden" name="next" value={next} />
      <label>Email<input type="email" name="email" autoComplete="email" required maxLength={254} /></label>
      {mode !== 'recover' && <label>Password<input type="password" name="password" required
        autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} minLength={mode === 'signup' ? 8 : 1} /></label>}
      <button className="primary" name="action" value={mode}>{mode === 'recover' ? 'Send reset link' : label}</button>
      {showGoogle && <button formNoValidate name="action" value="google">Continue with Google</button>}
    </form>
    <div className="row links">
      {mode !== 'signin' && <Link href={'/login?' + new URLSearchParams({ next })}>Sign in</Link>}
      {mode !== 'signup' && <Link href={'/login?' + new URLSearchParams({ next, mode: 'signup' })}>Create an account</Link>}
      {mode !== 'recover' && <Link href={'/login?' + new URLSearchParams({ next, mode: 'recover' })}>Forgot password?</Link>}
    </div>
  </section>;
}
