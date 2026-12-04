-- Seneca phone sync v1. End-to-end encrypted: the server stores ids, timestamps, tombstones and ciphertext only.

create sequence if not exists public.sync_seq;

create table if not exists public.records (
  user_id    uuid        not null default auth.uid() references auth.users (id) on delete cascade,
  kind       text        not null check (kind in ('subject', 'note', 'deck', 'attempt', 'review')),
  id         text        not null check (char_length(id) between 1 and 80),
  updated_at timestamptz not null,
  deleted    boolean     not null default false,
  nonce      text        check (nonce is null or char_length(nonce) <= 24),
  ciphertext text        check (ciphertext is null or char_length(ciphertext) <= 200000),
  device     text        check (device is null or char_length(device) <= 20),
  seq        bigint      not null default nextval('public.sync_seq'),
  primary key (user_id, kind, id),
  check (deleted or (nonce is not null and ciphertext is not null))
);

create index if not exists records_user_seq on public.records (user_id, seq);

create table if not exists public.vaults (
  user_id          uuid primary key default auth.uid() references auth.users (id) on delete cascade,
  salt             text  not null check (char_length(salt) <= 64),
  kdf              jsonb not null,
  check_nonce      text  not null check (char_length(check_nonce) <= 24),
  check_ciphertext text  not null check (char_length(check_ciphertext) <= 200),
  created_at       timestamptz not null default now()
);

alter table public.records enable row level security;
alter table public.vaults  enable row level security;

drop policy if exists records_read on public.records;
create policy records_read on public.records for select to authenticated using (user_id = auth.uid());

drop policy if exists vault_read on public.vaults;
create policy vault_read on public.vaults for select to authenticated using (user_id = auth.uid());
drop policy if exists vault_create on public.vaults;
create policy vault_create on public.vaults for insert to authenticated with check (user_id = auth.uid());

revoke all on public.records from anon, authenticated;
revoke all on public.vaults  from anon, authenticated;
grant select on public.records to authenticated;
grant select, insert on public.vaults to authenticated;

-- Writes go through this function only (security definer, scoped to auth.uid(); clients have no direct write grants): last writer wins per record, by client updated_at.
-- Every accepted write takes a fresh seq so other devices pull it.
create or replace function public.push_records(rows jsonb)
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
  uid uuid := auth.uid();
  accepted integer := 0;
  r jsonb;
begin
  if uid is null then raise exception 'not signed in' using errcode = '28000'; end if;
  if jsonb_typeof(rows) <> 'array' or jsonb_array_length(rows) > 500 then
    raise exception 'push at most 500 rows' using errcode = '22023';
  end if;
  for r in select * from jsonb_array_elements(rows) loop
    insert into public.records as t (user_id, kind, id, updated_at, deleted, nonce, ciphertext, device)
    values (uid, r->>'kind', r->>'id', (r->>'updated_at')::timestamptz, coalesce((r->>'deleted')::boolean, false),
            r->>'nonce', r->>'ciphertext', r->>'device')
    on conflict (user_id, kind, id) do update
      set updated_at = excluded.updated_at, deleted = excluded.deleted, nonce = excluded.nonce,
          ciphertext = excluded.ciphertext, device = excluded.device, seq = nextval('public.sync_seq')
      where t.updated_at < excluded.updated_at;
    if found then accepted := accepted + 1; end if;
  end loop;
  return accepted;
end;
$$;

revoke all on function public.push_records(jsonb) from public, anon;
grant execute on function public.push_records(jsonb) to authenticated;
