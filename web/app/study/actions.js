'use server';

import { randomUUID } from 'node:crypto';
import { redirect } from 'next/navigation';
import { auth } from '../../lib/auth';

export async function saveStudy(form) {
  const client = await auth({ writable: true });
  if (!client) redirect('/login?next=/study');
  const id = String(form.get('id') || '');
  const version = Number(form.get('version'));
  const kind = form.get('kind');
  const tombstone = form.get('action') === 'delete';
  const title = String(form.get('title') || '').trim();
  const body = String(form.get('body') || '').replace(/\r\n/g, '\n');
  const due = String(form.get('due') || '');
  if ((id && !/^[a-f0-9-]{36}$/i.test(id)) || !Number.isSafeInteger(version) || version < 0 ||
      !['note', 'task'].includes(kind) || (tombstone && !id)) redirect('/study?status=invalid');
  const target = id ? `item=${id}&` : '';
  if (!tombstone && (!title || title.length > 120 || body.length > 24000)) {
    redirect(`/study?${target}status=invalid`);
  }
  const payload = tombstone ? {} : { title, body };
  if (!tombstone && kind === 'task') Object.assign(payload, { due, done: form.get('done') === 'on' });
  const { data, error } = await client.rpc('seneca_study_write', {
    record_id: id || randomUUID(), operation_id: randomUUID(), base_version: version,
    item_kind: kind, payload, tombstone,
  });
  if (error?.code === '42501') redirect('/login?next=/study');
  if (error || !data) redirect(`/study?${target}status=failed`);
  if (data.outcome === 'delete_skipped') redirect('/study?status=delete-skipped');
  if (tombstone) redirect('/study?status=deleted');
  redirect(`/study?item=${data.item.id}&status=${data.outcome}`);
}
