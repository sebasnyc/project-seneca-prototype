import Link from 'next/link';
import { redirect } from 'next/navigation';
import StudyWorkspace from './StudyWorkspace';
import { auth } from '../../lib/auth';
import SideMenu from '../side-menu';
import { saveStudy } from './actions';

export const metadata = { title: 'Study' };

const messages = {
  saved: 'Saved to Cloud Study.',
  conflict: 'Someone edited this on another device. Both edits were kept. You’re viewing the conflict copy.',
  deleted: 'Cloud item deleted.',
  'delete-skipped': 'This item was changed or removed elsewhere. Open the current version before deleting.',
  invalid: 'Check the title, date and text length, then try again.',
  failed: 'The change could not be saved. Try again.',
};
const pageSize = 24;

export default async function Study({ searchParams }) {
  const params = await searchParams;
  const client = await auth();
  if (!client) redirect('/login?status=unavailable&next=/study');
  const { data: { user } } = await client.auth.getUser();
  if (!user) redirect('/login?next=/study');
  const [quizzesRes, quizQuestionsRes, quizStatesRes, quizReviewsRes, studyNotesRes] = await Promise.all([
    client.from('quizzes').select('id,title,content_hash,source_note_ids,source_chunks,provider,model,created_at').order('created_at', { ascending: false }).limit(50),
    client.from('quiz_questions').select('id,quiz_id,position,source_note_ids,source_chunk_id,citation_quote,type,question,options,answer,explanation,difficulty,topic').order('position', { ascending: true }).limit(600),
    client.from('quiz_card_states').select('question_id,quiz_id,state,stability,difficulty,elapsed_days,scheduled_days,reps,lapses,due,last_review,updated_at').limit(600),
    client.from('quiz_reviews').select('id,question_id,quiz_id,rating,correct,user_answer,elapsed_ms,reviewed_at,device,client_op_id').order('reviewed_at', { ascending: false }).limit(1000),
    client.from('study_items').select('id,title,body,updated_at').eq('kind', 'note').eq('deleted', false).order('updated_at', { ascending: false }).limit(200),
  ]);
  const quizInitialData = {
    quizzes: quizzesRes.data ?? [],
    questions: quizQuestionsRes.data ?? [],
    states: quizStatesRes.data ?? [],
    reviews: quizReviewsRes.data ?? [],
  };
  const studyNotesList = studyNotesRes.data ?? [];

  const page = Math.max(1, Math.min(100000, parseInt(params.page, 10) || 1));
  const selected = typeof params.item === 'string' && /^[0-9a-f-]{36}$/i.test(params.item) ? params.item : '';
  const [items, active] = await Promise.all([
    client.from('study_items').select('id,kind,conflict_of,title:data->>title')
      .is('deleted_at', null).order('updated_at', { ascending: false }).order('id')
      .range((page - 1) * pageSize, page * pageSize),
    selected ? client.from('study_items').select('id,kind,data,version,conflict_of')
      .eq('id', selected).is('deleted_at', null).maybeSingle() : Promise.resolve({ data: null }),
  ]);
  const item = active.data;
  const kind = item?.kind || (params.new === 'task' ? 'task' : 'note');
  const labels = { note: 'Note', task: 'Assignment' };
  const error = items.error || active.error;

  return <section className="study-shell">
    <SideMenu current="/study" />
    <div className="study-main">
      <h1>Study</h1>
      <p className="study-intro">Open your synced notes and assignments. On desktop, go to Settings → Account → Cloud Study to copy an existing item or work offline.</p>
      {Object.hasOwn(messages, params.status) && <p role="status">{messages[params.status]}</p>}
      {error ? <section className="panel framed"><h2>Cloud Study is temporarily unavailable</h2><p>Refresh this page to try again.</p></section> : <div className="study-workspace">
        <section className="panel framed study-library">
          <h2>Library</h2>
          <div className="row"><Link className="button" href="/study">New note</Link><Link className="button" href="/study?new=task">New assignment</Link></div>
          {items.data.length ? <ul className="study-items">{items.data.slice(0, pageSize).map(row => <li key={row.id}>
            <Link href={`/study?page=${page}&item=${row.id}`} aria-current={row.id === selected ? 'true' : undefined}>
              <span>{row.title}</span><small>{labels[row.kind]}{row.conflict_of ? ' · Conflict copy' : ''}</small>
            </Link>
          </li>)}</ul> : <p>{page === 1 ? 'No cloud items yet. Create a note or assignment here, or copy existing local items from the desktop app via Settings → Account → Cloud Study.' : 'No items on this page.'}</p>}
          <div className="row">
            {page > 1 && <Link href={`/study?page=${page - 1}`}>Previous page</Link>}
            {items.data.length > pageSize && <Link href={`/study?page=${page + 1}`}>Next page</Link>}
          </div>
        </section>
        <section className="panel framed study-editor">
          <h2>{item ? `Edit ${labels[kind].toLowerCase()}` : `New ${labels[kind].toLowerCase()}`}</h2>
          {selected && !item && <p>The selected item is no longer available.</p>}
          {item?.conflict_of && <p>This is a conflict copy.</p>}
          <form action={saveStudy} key={item ? `${item.id}:${item.version}` : kind}>
            <input type="hidden" name="id" value={item?.id || ''} />
            <input type="hidden" name="version" value={item?.version || 0} />
            <input type="hidden" name="kind" value={kind} />
            <label>Title<input name="title" required maxLength={120} defaultValue={item?.data.title} /></label>
            <label>{kind === 'note' ? 'Markdown text' : 'Assignment details'}
              <textarea name="body" rows={10} maxLength={24000} defaultValue={item?.data.body} />
            </label>
            {kind === 'task' && <>
              <label>Due date<input type="date" name="due" defaultValue={item?.data.due} /></label>
              <label className="checkbox"><input type="checkbox" name="done" defaultChecked={item?.data.done} /> Completed</label>
            </>}
            <button className="primary" name="action" value="save">Save to Cloud Study</button>
          </form>
          {item && <details className="study-delete">
            <summary>Delete cloud item</summary>
            <form action={saveStudy}>
              <input type="hidden" name="id" value={item.id} />
              <input type="hidden" name="version" value={item.version} />
              <input type="hidden" name="kind" value={kind} />
              <p>This removes the item from Cloud Study on all connected devices.</p>
              <button className="danger" name="action" value="delete">Confirm deletion</button>
            </form>
          </details>}
        </section>
      </div>}
      <StudyWorkspace notes={studyNotesList} initialData={quizInitialData} />
    </div>
  </section>;
}
