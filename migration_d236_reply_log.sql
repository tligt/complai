-- D-236, 4 Dec: every reply kept (the user: accounts.replied_at only held the
-- latest one).
--
-- lifecycle_replies: one row per "Mark as replied" and per "Resume emails"
-- in the back office (Lifecycle → an account), in order. accounts.replied_at
-- and resumed_at stay as the latest of each, which the email job reads
-- (onboarding.paused); the back office writes both.
--
-- Service role only, like lifecycle_emails; deleted with the account.
-- Existing marks are copied in once. Idempotent.

create table if not exists public.lifecycle_replies (
    id          bigint generated always as identity primary key,
    account_id  uuid not null references public.accounts(id) on delete cascade,
    kind        text not null check (kind in ('replied', 'resumed')),
    at          timestamptz not null default now(),
    by_user_id  uuid
);
create index if not exists lifecycle_replies_account_idx on public.lifecycle_replies (account_id, at);
alter table public.lifecycle_replies enable row level security;

insert into public.lifecycle_replies (account_id, kind, at)
select a.id, 'replied', a.replied_at from public.accounts a
where a.replied_at is not null
  and not exists (select 1 from public.lifecycle_replies r
                  where r.account_id = a.id and r.kind = 'replied' and r.at = a.replied_at);
insert into public.lifecycle_replies (account_id, kind, at)
select a.id, 'resumed', a.resumed_at from public.accounts a
where a.resumed_at is not null
  and not exists (select 1 from public.lifecycle_replies r
                  where r.account_id = a.id and r.kind = 'resumed' and r.at = a.resumed_at);

notify pgrst, 'reload schema';
