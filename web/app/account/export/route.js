import { auth } from '../../../lib/auth';

export async function GET() {
  const client = await auth({ writable: true });
  if (!client) return new Response('Account access is unavailable.', { status: 503 });
  const { data, error } = await client.rpc('seneca_account', { action: 'export' });
  if (error) return new Response('Sign in again to download your export.', { status: 403 });
  const study_items = [];
  const pageSize = 25;
  for (let offset = 0; ; offset += pageSize) {
    const page = await client.from('study_items').select('*').order('id').range(offset, offset + pageSize - 1);
    if (page.error?.code === 'PGRST205') break;
    if (page.error) return new Response('Study export is temporarily unavailable.', { status: 503 });
    study_items.push(...page.data);
    if (page.data.length < pageSize) break;
  }
  return new Response(JSON.stringify({ ...data, study_items }, null, 2), {
    headers: {
      'Content-Type': 'application/json',
      'Content-Disposition': 'attachment; filename="seneca-cloud-export.json"',
      'Cache-Control': 'private, no-store',
    },
  });
}
