import { NextResponse } from 'next/server';
import { auth } from '../../../lib/auth';

async function loadPrivateQuizData(client) {
  const [quizzesRes, questionsRes, statesRes, reviewsRes] = await Promise.all([
    client
      .from('quizzes')
      .select('id,title,content_hash,source_note_ids,source_chunks,provider,model,created_at')
      .order('created_at', { ascending: false })
      .limit(50),
    client
      .from('quiz_questions')
      .select('id,quiz_id,position,source_note_ids,source_chunk_id,citation_quote,type,question,options,answer,explanation,difficulty,topic')
      .order('position', { ascending: true })
      .limit(600),
    client
      .from('quiz_card_states')
      .select('question_id,quiz_id,state,stability,difficulty,elapsed_days,scheduled_days,reps,lapses,due,last_review,updated_at')
      .limit(600),
    client
      .from('quiz_reviews')
      .select('id,question_id,quiz_id,rating,correct,user_answer,elapsed_ms,reviewed_at,device,client_op_id')
      .order('reviewed_at', { ascending: false })
      .limit(1000),
  ]);

  return {
    quizzes: quizzesRes.data ?? [],
    questions: questionsRes.data ?? [],
    states: statesRes.data ?? [],
    reviews: reviewsRes.data ?? [],
  };
}

export async function GET() {
  const client = await auth();
  if (!client) return NextResponse.json({ error: 'Unavailable' }, { status: 503 });
  const { data: { user } } = await client.auth.getUser();
  if (!user) return NextResponse.json({ error: 'Sign in required' }, { status: 401 });

  const data = await loadPrivateQuizData(client);
  return NextResponse.json(data);
}

export async function POST(req) {
  const client = await auth();
  if (!client) return NextResponse.json({ error: 'Unavailable' }, { status: 503 });
  const { data: { user } } = await client.auth.getUser();
  if (!user) return NextResponse.json({ error: 'Sign in required' }, { status: 401 });

  let body;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: 'Invalid JSON' }, { status: 400 });
  }

  const reviews = Array.isArray(body?.reviews) ? body.reviews : [];
  const states = Array.isArray(body?.states) ? body.states : [];

  let syncResult = { synced_reviews: 0, updated_states: 0 };
  if (reviews.length > 0 || states.length > 0) {
    const { data, error } = await client.rpc('seneca_sync_quiz_reviews', {
      p_reviews: reviews,
      p_states: states,
    });
    if (error) {
      return NextResponse.json({ error: error.message }, { status: 400 });
    }
    syncResult = data || syncResult;
  }

  const fresh = await loadPrivateQuizData(client);
  return NextResponse.json({ ...syncResult, ...fresh });
}
