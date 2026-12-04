create table public.study_items (
  id uuid not null,
  user_id uuid not null references auth.users on delete cascade,
  kind text not null check (kind in ('note', 'task')),
  data jsonb not null,
  version bigint not null check (version > 0),
  change_cursor bigint not null,
  updated_at timestamptz not null,
  deleted_at timestamptz,
  conflict_of uuid,
  primary key (user_id, id)
);
create index study_items_feed on public.study_items (user_id, change_cursor);
alter table public.study_items enable row level security;
revoke all on public.study_items from public, anon, authenticated;
grant select on public.study_items to authenticated;
create policy read_own on public.study_items for select to authenticated
  using (user_id = (select auth.uid()) and (select seneca_private.live_session()));

create table seneca_private.study_receipts (
  user_id uuid not null references auth.users on delete cascade,
  operation_id uuid not null,
  record_id uuid not null,
  result_id uuid not null,
  outcome text not null,
  result_version bigint,
  primary key (user_id, operation_id)
);
alter table seneca_private.study_receipts enable row level security;

create function public.seneca_study_write(
  record_id uuid, operation_id uuid, base_version bigint, item_kind text,
  payload jsonb, tombstone boolean default false
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  owner uuid := auth.uid();
  current_item public.study_items;
  next_item public.study_items;
  next_cursor bigint;
  acknowledged_version bigint;
  outcome text := 'saved';
  target uuid := record_id;
  stamp timestamptz;
begin
  if owner is null then raise exception 'Sign-in required' using errcode = '42501'; end if;
  perform pg_advisory_xact_lock(hashtextextended(owner::text, 0));
  if not seneca_private.live_session() then
    raise exception 'Session ended' using errcode = '42501';
  end if;
  if record_id is null or operation_id is null or base_version is null or base_version < 0
     or item_kind is null or item_kind not in ('note', 'task') or tombstone is null
     or coalesce(jsonb_typeof(payload), '') <> 'object'
     or octet_length(payload::text) > 110000
     or payload - array['title','body','done','due'] <> '{}' then
    raise exception 'Invalid study item' using errcode = '22023';
  end if;
  if not tombstone and (
    coalesce(jsonb_typeof(payload->'title'), '') <> 'string'
    or char_length(btrim(payload->>'title')) not between 1 and 120
    or coalesce(jsonb_typeof(payload->'body'), '') <> 'string'
    or char_length(payload->>'body') > 24000
    or (item_kind = 'note' and payload ?| array['done','due'])
    or (item_kind = 'task' and (
      coalesce(jsonb_typeof(payload->'done'), '') <> 'boolean'
      or coalesce(payload->>'due', '') !~ '^([0-9]{4}-[0-9]{2}-[0-9]{2})?$'
      or (coalesce(payload->>'due', '') <> '' and not pg_catalog.pg_input_is_valid(payload->>'due', 'date'))
    ))
  ) then
    raise exception 'Invalid study content' using errcode = '22023';
  end if;

  select d.outcome, d.result_id, d.result_version into outcome, target, acknowledged_version
    from seneca_private.study_receipts d
    where d.user_id = owner and d.operation_id = seneca_study_write.operation_id
      and d.record_id = seneca_study_write.record_id;
  if found then
    select * into next_item from public.study_items where user_id = owner and id = target;
    return jsonb_build_object('outcome', outcome, 'version', acknowledged_version,
      'item', case when next_item.id is not null then to_jsonb(next_item) end);
  end if;
  target := record_id;
  outcome := 'saved';
  select * into current_item from public.study_items where user_id = owner and id = record_id;
  if found and current_item.kind <> item_kind then
    raise exception 'Study item type cannot change' using errcode = '22023';
  end if;
  if tombstone and (current_item.id is null or current_item.deleted_at is not null
                     or current_item.version <> base_version) then
    outcome := 'delete_skipped';
    next_item := current_item;
  else
    if not tombstone and ((current_item.id is null and base_version <> 0)
      or (current_item.id is not null and (current_item.version <> base_version or current_item.deleted_at is not null))) then
      outcome := 'conflict';
      target := gen_random_uuid();
    end if;
    insert into seneca_private.account_state as state (user_id, cursor) values (owner, 1)
      on conflict (user_id) do update set cursor = state.cursor + 1 returning cursor into next_cursor;
    stamp := clock_timestamp();
    insert into public.study_items as item
      (id,user_id,kind,data,version,change_cursor,updated_at,deleted_at,conflict_of)
    values (target,owner,item_kind,case when tombstone then '{}'::jsonb else payload end,
            1,next_cursor,stamp,case when tombstone then stamp end,
            case when outcome = 'conflict' then record_id end)
    on conflict (user_id,id) do update
      set data=excluded.data, version=item.version+1, change_cursor=excluded.change_cursor,
          updated_at=excluded.updated_at, deleted_at=excluded.deleted_at
    returning * into next_item;
  end if;
  insert into seneca_private.study_receipts (user_id,operation_id,record_id,result_id,outcome,result_version)
    values (owner,operation_id,record_id,target,outcome,next_item.version);
  return jsonb_build_object('outcome', outcome, 'version', next_item.version, 'item', case when next_item.id is not null then to_jsonb(next_item) end);
end
$$;

create function public.seneca_study_pull(after_cursor bigint default 0)
returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  if not seneca_private.live_session() then
    raise exception 'Session ended' using errcode = '42501';
  end if;
  return coalesce((select jsonb_agg(to_jsonb(feed) order by feed.change_cursor) from (
    select * from public.study_items where user_id=auth.uid() and change_cursor>after_cursor
    order by change_cursor limit 10
  ) feed),'[]'::jsonb);
end
$$;

revoke execute on function public.seneca_study_write(uuid,uuid,bigint,text,jsonb,boolean),
  public.seneca_study_pull(bigint) from public, anon;
grant execute on function public.seneca_study_write(uuid,uuid,bigint,text,jsonb,boolean),
  public.seneca_study_pull(bigint) to authenticated;
