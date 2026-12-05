-- Seneca Quiz Engine & FSRS Spaced Repetition (private per user, no sharing).

create table if not exists public.quizzes (
  id              uuid        primary key default gen_random_uuid(),
  user_id         uuid        not null references auth.users on delete cascade,
  title           text        not null check (char_length(btrim(title)) between 1 and 160),
  content_hash    text        not null check (char_length(content_hash) between 16 and 128),
  source_note_ids text[]      not null default '{}',
  source_chunks   jsonb       not null default '[]'::jsonb,
  provider        text        not null,
  model           text        not null,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  deleted_at      timestamptz
);

create unique index if not exists quizzes_user_content_hash
  on public.quizzes (user_id, content_hash)
  where deleted_at is null;

create index if not exists quizzes_user_updated
  on public.quizzes (user_id, updated_at desc);

create table if not exists public.quiz_questions (
  id              uuid        primary key default gen_random_uuid(),
  quiz_id         uuid        not null references public.quizzes (id) on delete cascade,
  user_id         uuid        not null references auth.users on delete cascade,
  position        integer     not null check (position >= 0),
  source_note_ids text[]      not null default '{}',
  source_chunk_id text        not null check (char_length(source_chunk_id) between 1 and 80),
  citation_quote  text        not null check (char_length(btrim(citation_quote)) between 1 and 1000),
  type            text        not null check (type in ('mcq', 'short', 'cloze', 'true_false')),
  question        text        not null check (char_length(btrim(question)) between 1 and 2000),
  options         jsonb       not null default '[]'::jsonb,
  answer          text        not null check (char_length(btrim(answer)) between 1 and 1000),
  explanation     text        not null check (char_length(btrim(explanation)) between 1 and 3000),
  difficulty      smallint    not null check (difficulty between 1 and 5),
  topic           text        not null check (char_length(btrim(topic)) between 1 and 120),
  created_at      timestamptz not null default now()
);

create index if not exists quiz_questions_quiz_pos
  on public.quiz_questions (user_id, quiz_id, position);

create table if not exists public.quiz_card_states (
  user_id        uuid             not null references auth.users on delete cascade,
  question_id    uuid             not null references public.quiz_questions (id) on delete cascade,
  quiz_id        uuid             not null references public.quizzes (id) on delete cascade,
  state          text             not null default 'new' check (state in ('new', 'learning', 'review', 'relearning')),
  stability      double precision not null default 0,
  difficulty     double precision not null default 5.0,
  elapsed_days   integer          not null default 0,
  scheduled_days integer          not null default 0,
  reps           integer          not null default 0,
  lapses         integer          not null default 0,
  due            timestamptz      not null default now(),
  last_review    timestamptz,
  updated_at     timestamptz      not null default now(),
  primary key (user_id, question_id)
);

create index if not exists quiz_card_states_due
  on public.quiz_card_states (user_id, due);

create table if not exists public.quiz_reviews (
  id           uuid        primary key default gen_random_uuid(),
  user_id      uuid        not null references auth.users on delete cascade,
  quiz_id      uuid        not null references public.quizzes (id) on delete cascade,
  question_id  uuid        not null references public.quiz_questions (id) on delete cascade,
  rating       smallint    not null check (rating in (1, 2, 3, 4)),
  correct      boolean     not null,
  user_answer  text,
  elapsed_ms   integer     check (elapsed_ms is null or elapsed_ms >= 0),
  reviewed_at  timestamptz not null default now(),
  device       text        not null default 'web' check (char_length(device) <= 24),
  client_op_id text        check (client_op_id is null or char_length(client_op_id) <= 80)
);

create unique index if not exists quiz_reviews_client_op
  on public.quiz_reviews (user_id, client_op_id)
  where client_op_id is not null;

create index if not exists quiz_reviews_user_question
  on public.quiz_reviews (user_id, question_id, reviewed_at desc);

create table if not exists public.quiz_daily_usage (
  user_id     uuid        not null references auth.users on delete cascade,
  usage_date  date        not null default (timezone('utc', now()))::date,
  generations integer     not null default 0 check (generations >= 0),
  updated_at  timestamptz not null default now(),
  primary key (user_id, usage_date)
);

create table if not exists public.quiz_token_logs (
  id                uuid        primary key default gen_random_uuid(),
  user_id           uuid        not null references auth.users on delete cascade,
  quiz_id           uuid        references public.quizzes (id) on delete set null,
  content_hash      text        not null,
  provider          text        not null,
  model             text        not null,
  prompt_tokens     integer     not null default 0 check (prompt_tokens >= 0),
  completion_tokens integer     not null default 0 check (completion_tokens >= 0),
  total_tokens      integer     not null default 0 check (total_tokens >= 0),
  cached            boolean     not null default false,
  created_at        timestamptz not null default now()
);

create index if not exists quiz_token_logs_user_date
  on public.quiz_token_logs (user_id, created_at desc);

-- Strict private-per-user RLS. No sharing, no public read.
alter table public.quizzes          enable row level security;
alter table public.quiz_questions   enable row level security;
alter table public.quiz_card_states enable row level security;
alter table public.quiz_reviews     enable row level security;
alter table public.quiz_daily_usage enable row level security;
alter table public.quiz_token_logs  enable row level security;

revoke all on public.quizzes          from public, anon, authenticated;
revoke all on public.quiz_questions   from public, anon, authenticated;
revoke all on public.quiz_card_states from public, anon, authenticated;
revoke all on public.quiz_reviews     from public, anon, authenticated;
revoke all on public.quiz_daily_usage from public, anon, authenticated;
revoke all on public.quiz_token_logs  from public, anon, authenticated;

grant select on public.quizzes          to authenticated;
grant select on public.quiz_questions   to authenticated;
grant select on public.quiz_card_states to authenticated;
grant select on public.quiz_reviews     to authenticated;
grant select on public.quiz_daily_usage to authenticated;
grant select on public.quiz_token_logs  to authenticated;

create policy quizzes_read_own on public.quizzes
  for select to authenticated
  using (user_id = (select auth.uid()) and (select seneca_private.live_session()));

create policy quiz_questions_read_own on public.quiz_questions
  for select to authenticated
  using (user_id = (select auth.uid()) and (select seneca_private.live_session()));

create policy quiz_card_states_read_own on public.quiz_card_states
  for select to authenticated
  using (user_id = (select auth.uid()) and (select seneca_private.live_session()));

create policy quiz_reviews_read_own on public.quiz_reviews
  for select to authenticated
  using (user_id = (select auth.uid()) and (select seneca_private.live_session()));

create policy quiz_daily_usage_read_own on public.quiz_daily_usage
  for select to authenticated
  using (user_id = (select auth.uid()) and (select seneca_private.live_session()));

create policy quiz_token_logs_read_own on public.quiz_token_logs
  for select to authenticated
  using (user_id = (select auth.uid()) and (select seneca_private.live_session()));

-- Atomic daily generation quota check/increment (called by Edge Function via user JWT or service role).
create or replace function public.seneca_consume_quiz_quota(
  target_user uuid,
  cap integer default 20
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  today date := (timezone('utc', now()))::date;
  current_count integer;
begin
  if target_user is null or cap is null or cap < 1 then
    raise exception 'Invalid quota request' using errcode = '22023';
  end if;
  if auth.role() <> 'service_role' and (auth.uid() is distinct from target_user or not seneca_private.live_session()) then
    raise exception 'Unauthorized' using errcode = '42501';
  end if;

  insert into public.quiz_daily_usage (user_id, usage_date, generations, updated_at)
  values (target_user, today, 0, now())
  on conflict (user_id, usage_date) do nothing;

  select generations into current_count
    from public.quiz_daily_usage
    where user_id = target_user and usage_date = today
    for update;

  if current_count >= cap then
    return jsonb_build_object('allowed', false, 'used', current_count, 'cap', cap);
  end if;

  update public.quiz_daily_usage
    set generations = generations + 1, updated_at = now()
    where user_id = target_user and usage_date = today
    returning generations into current_count;

  return jsonb_build_object('allowed', true, 'used', current_count, 'cap', cap);
end;
$$;

revoke all on function public.seneca_consume_quiz_quota(uuid, integer) from public, anon, authenticated;
grant execute on function public.seneca_consume_quiz_quota(uuid, integer) to service_role;

-- Idempotent batch sync of offline quiz reviews + FSRS card states.
create or replace function public.seneca_sync_quiz_reviews(payload jsonb)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  owner uuid := auth.uid();
  r jsonb;
  synced_reviews integer := 0;
  updated_states integer := 0;
  q_id uuid;
  qz_id uuid;
begin
  if owner is null or not seneca_private.live_session() then
    raise exception 'Sign-in required' using errcode = '42501';
  end if;
  if coalesce(jsonb_typeof(payload), '') <> 'object' then
    raise exception 'Invalid sync payload' using errcode = '22023';
  end if;

  for r in select * from jsonb_array_elements(coalesce(payload->'reviews', '[]'::jsonb)) loop
    q_id := (r->>'question_id')::uuid;
    select quiz_id into qz_id from public.quiz_questions where id = q_id and user_id = owner;
    if not found then
      continue;
    end if;
    insert into public.quiz_reviews (
      user_id, quiz_id, question_id, rating, correct, user_answer, elapsed_ms, reviewed_at, device, client_op_id
    ) values (
      owner,
      qz_id,
      q_id,
      (r->>'rating')::smallint,
      (r->>'correct')::boolean,
      r->>'user_answer',
      nullif(r->>'elapsed_ms', '')::integer,
      coalesce((r->>'reviewed_at')::timestamptz, now()),
      coalesce(nullif(r->>'device', ''), 'web'),
      r->>'client_op_id'
    )
    on conflict (user_id, client_op_id) where client_op_id is not null do nothing;
    if found then
      synced_reviews := synced_reviews + 1;
    end if;
  end loop;

  for r in select * from jsonb_array_elements(coalesce(payload->'states', '[]'::jsonb)) loop
    q_id := (r->>'question_id')::uuid;
    select quiz_id into qz_id from public.quiz_questions where id = q_id and user_id = owner;
    if not found then
      continue;
    end if;
    insert into public.quiz_card_states as t (
      user_id, question_id, quiz_id, state, stability, difficulty, elapsed_days,
      scheduled_days, reps, lapses, due, last_review, updated_at
    ) values (
      owner,
      q_id,
      qz_id,
      r->>'state',
      (r->>'stability')::double precision,
      (r->>'difficulty')::double precision,
      (r->>'elapsed_days')::integer,
      (r->>'scheduled_days')::integer,
      (r->>'reps')::integer,
      (r->>'lapses')::integer,
      (r->>'due')::timestamptz,
      nullif(r->>'last_review', '')::timestamptz,
      coalesce((r->>'updated_at')::timestamptz, now())
    )
    on conflict (user_id, question_id) do update
      set state          = excluded.state,
          stability      = excluded.stability,
          difficulty     = excluded.difficulty,
          elapsed_days   = excluded.elapsed_days,
          scheduled_days = excluded.scheduled_days,
          reps           = excluded.reps,
          lapses         = excluded.lapses,
          due            = excluded.due,
          last_review    = excluded.last_review,
          updated_at     = excluded.updated_at
      where t.updated_at < excluded.updated_at;
    if found then
      updated_states := updated_states + 1;
    end if;
  end loop;

  return jsonb_build_object('synced_reviews', synced_reviews, 'updated_states', updated_states);
end;
$$;

revoke all on function public.seneca_sync_quiz_reviews(jsonb) from public, anon;
grant execute on function public.seneca_sync_quiz_reviews(jsonb) to authenticated;
