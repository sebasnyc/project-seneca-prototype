import { NextResponse } from 'next/server';
import { auth } from '../../../lib/auth';

export async function POST(req) {
  const client = await auth();
  if (!client) {
    return NextResponse.json({ error: 'Cloud backend is not configured.' }, { status: 503 });
  }

  const [{ data: userData }, { data: sessionData }] = await Promise.all([
    client.auth.getUser(),
    client.auth.getSession(),
  ]);
  const user = userData?.user;
  const token = sessionData?.session?.access_token;
  if (!user || !token) {
    return NextResponse.json({ error: 'Sign in required.' }, { status: 401 });
  }

  const supabaseUrl = (process.env.NEXT_PUBLIC_SUPABASE_URL || '').replace(/\/$/, '');
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || '';
  if (!supabaseUrl || !anonKey) {
    return NextResponse.json({ error: 'Supabase environment variables are missing.' }, { status: 500 });
  }

  const contentType = req.headers.get('content-type') || 'application/json';
  const bodyBuffer = await req.arrayBuffer();

  const upstream = await fetch(`${supabaseUrl}/functions/v1/generate-quiz`, {
    method: 'POST',
    headers: {
      apikey: anonKey,
      Authorization: `Bearer ${token}`,
      'Content-Type': contentType,
    },
    body: bodyBuffer,
  });

  const text = await upstream.text();
  let parsed;
  try {
    parsed = text ? JSON.parse(text) : {};
  } catch {
    parsed = { error: text.slice(0, 300) };
  }

  return NextResponse.json(parsed, { status: upstream.status });
}
