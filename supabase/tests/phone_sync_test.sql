\set ON_ERROR_STOP 1
insert into auth.users values ('11111111-1111-1111-1111-111111111111'), ('22222222-2222-2222-2222-222222222222');

set role authenticated;
select set_config('request.jwt.claims', '{"sub":"11111111-1111-1111-1111-111111111111"}', false);
select public.push_records('[{"kind":"note","id":"n1","updated_at":"2026-12-04T10:00:00.000Z","deleted":false,"nonce":"AAAA","ciphertext":"v1","device":"desktop"}]') = 1 as first_insert \gset
\if :first_insert \else \echo FAIL first_insert \quit \endif
-- older write loses
select public.push_records('[{"kind":"note","id":"n1","updated_at":"2026-12-04T09:00:00.000Z","deleted":false,"nonce":"AAAA","ciphertext":"old"}]') = 0 as older_rejected \gset
\if :older_rejected \else \echo FAIL older_rejected \quit \endif
select ciphertext = 'v1' as kept from public.records where id = 'n1' \gset
\if :kept \else \echo FAIL kept \quit \endif
select seq as s1 from public.records where id = 'n1' \gset
-- newer write wins and gets a fresh seq
select public.push_records('[{"kind":"note","id":"n1","updated_at":"2026-12-04T11:00:00.000Z","deleted":false,"nonce":"AAAA","ciphertext":"v2","device":"mobile"}]') = 1 as newer_ok \gset
select (ciphertext = 'v2' and seq > :s1) as bumped from public.records where id = 'n1' \gset
\if :bumped \else \echo FAIL bumped \quit \endif
-- tombstone
select public.push_records('[{"kind":"deck","id":"d1","updated_at":"2026-12-04T11:00:00.000Z","deleted":true,"nonce":null,"ciphertext":null}]') = 1 as tomb \gset
\if :tomb \else \echo FAIL tomb \quit \endif
-- non-tombstone without ciphertext is refused
do $$ begin
  perform public.push_records('[{"kind":"deck","id":"d2","updated_at":"2026-12-04T11:00:00.000Z","deleted":false}]');
  raise exception 'FAIL missing ciphertext accepted';
exception when check_violation then null; end $$;
-- unknown kind refused
do $$ begin
  perform public.push_records('[{"kind":"chat","id":"c","updated_at":"2026-12-04T11:00:00.000Z","deleted":true}]');
  raise exception 'FAIL unknown kind accepted';
exception when check_violation then null; end $$;
-- direct writes are not granted
do $$ begin
  insert into public.records (kind, id, updated_at, deleted) values ('note', 'x', now(), true);
  raise exception 'FAIL direct insert allowed';
exception when insufficient_privilege then null; end $$;
do $$ begin
  update public.records set ciphertext = 'hack';
  raise exception 'FAIL direct update allowed';
exception when insufficient_privilege then null; end $$;
-- vault create once
insert into public.vaults (salt, kdf, check_nonce, check_ciphertext) values ('s', '{"alg":"scrypt"}', 'n', 'c');

-- user 2 sees nothing of user 1 and cannot forge user_id
select set_config('request.jwt.claims', '{"sub":"22222222-2222-2222-2222-222222222222"}', false);
select count(*) = 0 as isolated from public.records \gset
\if :isolated \else \echo FAIL isolated \quit \endif
select count(*) = 0 as vault_isolated from public.vaults \gset
\if :vault_isolated \else \echo FAIL vault_isolated \quit \endif
do $$ begin
  insert into public.vaults (user_id, salt, kdf, check_nonce, check_ciphertext) values ('11111111-1111-1111-1111-111111111111', 's', '{}', 'n', 'c');
  raise exception 'FAIL forged vault';
exception when insufficient_privilege or unique_violation then null; end $$;
select public.push_records('[{"kind":"note","id":"n1","updated_at":"2027-01-01T00:00:00.000Z","deleted":false,"nonce":"AAAA","ciphertext":"u2"}]') = 1 as own_row \gset
reset role;
select count(*) = 2 as two_rows from public.records where id = 'n1' \gset
\if :two_rows \else \echo FAIL two_rows \quit \endif
select ciphertext = 'v2' as u1_untouched from public.records where id = 'n1' and user_id = '11111111-1111-1111-1111-111111111111' \gset
\if :u1_untouched \else \echo FAIL u1_untouched \quit \endif
-- anonymous cannot call push
set role anon;
do $$ begin
  perform public.push_records('[]');
  raise exception 'FAIL anon push';
exception when insufficient_privilege then null; end $$;
reset role;
\echo SQL_SYNC_TESTS_PASSED
