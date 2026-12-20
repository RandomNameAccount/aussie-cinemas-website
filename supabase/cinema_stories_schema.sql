-- Film Cinemas Australia: member stories ("Share your story").
-- Run AFTER forum_schema.sql (it uses public.profiles, public.can_post() and public.is_moderator()).
-- Safe to re-run: objects are created only if missing; functions and policies are replaced.
--
-- How it works
--   * Only signed-in members with a profile (and not suspended) can send a story: a memory, a request to
--     identify a cinema, or an offer of photographs or papers.
--   * A story is never shown on the website straight from here. It waits in a queue for a moderator.
--   * A moderator marks it accepted, declined or needs more information, with a note the member can read.
--     A moderator can also attach it to the right cinema page and edit the text that would be shown
--     (for example to cut a living person's name to initials). The member's original text is kept unchanged.
--   * Accepted memories are downloaded by an editor and published to the cinema's page through the normal
--     build and sign-off process (tools/import_member_stories.py). The moderator then marks them published.
--   * A member can withdraw their own story at any time, even after it is published. A withdrawn story that
--     was published shows up in the moderators' "Removal requests" list and is taken off the site at the
--     next publish.
--   * Members see only their own stories; moderators see all of them. Nobody else can read them.

create table if not exists public.cinema_stories (
  id uuid primary key default gen_random_uuid(),
  author_id uuid not null references public.profiles (id) on delete cascade,
  kind text not null check (kind in ('memory', 'identify', 'material')),
  target_type text check (target_type in ('record', 'archive', 'lead')),
  target_id text check (target_id is null or target_id ~ '^[a-z0-9-]{2,60}$'),
  target_name text check (target_name is null or char_length(btrim(target_name)) between 2 and 160),
  place text check (place is null or char_length(place) <= 200),
  when_text text check (when_text is null or char_length(when_text) <= 60),
  story text not null check (char_length(btrim(story)) between 20 and 4000),
  materials text[] not null default '{}' check (materials <@ array['photo', 'print', 'docs', 'equip']::text[]),
  rights text not null default 'na' check (rights in ('mine', 'family', 'unsure', 'na')),
  credit text not null default 'name' check (credit in ('name', 'initials', 'anon')),
  own_words boolean not null check (own_words),
  public_text text check (public_text is null or char_length(btrim(public_text)) between 20 and 4000),
  status text not null default 'pending'
    check (status in ('pending', 'accepted', 'declined', 'needs_info', 'published', 'withdrawn')),
  review_note text check (review_note is null or char_length(review_note) <= 1000),
  reviewed_by uuid references public.profiles (id) on delete set null,
  reviewed_at timestamptz,
  published_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists cinema_stories_status_idx on public.cinema_stories (status, created_at);
create index if not exists cinema_stories_author_idx on public.cinema_stories (author_id, created_at);
create index if not exists cinema_stories_target_idx on public.cinema_stories (target_type, target_id);
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'cinema_stories_target_ck') then
    -- a story names a cinema page (type and id together) or describes the place in words, or both
    alter table public.cinema_stories add constraint cinema_stories_target_ck check (
      ((target_type is null) = (target_id is null))
      and (target_id is not null or char_length(btrim(coalesce(place, ''))) >= 2));
  end if;
end $$;

-- New stories: the author is whoever is signed in; status always starts as pending;
-- at most 5 stories a day per member.
create or replace function public.cinema_stories_before_insert() returns trigger
language plpgsql security definer set search_path = public as $$
declare recent int;
begin
  new.author_id := auth.uid();
  if new.author_id is null or not public.can_post() then
    raise exception 'You need to be signed in with a member profile to share a story.';
  end if;
  select count(*) into recent from cinema_stories where author_id = new.author_id and created_at > now() - interval '1 day';
  if recent >= 5 then
    raise exception 'You have shared 5 stories today. Thank you! Please send more tomorrow.';
  end if;
  new.status := 'pending'; new.review_note := null; new.reviewed_by := null; new.reviewed_at := null;
  new.public_text := null; new.published_at := null; new.created_at := now();
  new.story := btrim(new.story); new.target_name := nullif(btrim(new.target_name), ''); new.place := nullif(btrim(new.place), '');
  new.when_text := nullif(btrim(new.when_text), '');
  return new;
end $$;
drop trigger if exists cinema_stories_before_insert on public.cinema_stories;
create trigger cinema_stories_before_insert before insert on public.cinema_stories
  for each row execute function public.cinema_stories_before_insert();

-- Changes after sending:
--   * moderators may set the status, the note to the member, the text to publish and which cinema page it
--     belongs to (stamped with who and when). The member's own words and choices never change.
--   * the author may withdraw their own story at any time (nothing else).
create or replace function public.cinema_stories_before_update() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then return new; end if;  -- SQL editor / service role
  if old.author_id = auth.uid() and new.status = 'withdrawn' and old.status <> 'withdrawn' then
    new := old; new.status := 'withdrawn'; return new;
  end if;
  if public.is_moderator() then
    if old.status = 'withdrawn' and new.status is distinct from 'withdrawn' then
      raise exception 'The member withdrew this story, so it can''t be reopened.';
    end if;
    if new.status is distinct from old.status or new.review_note is distinct from old.review_note
       or new.public_text is distinct from old.public_text or new.target_id is distinct from old.target_id then
      new.reviewed_by := auth.uid(); new.reviewed_at := now();
    end if;
    if new.status = 'published' and old.status <> 'published' then new.published_at := now();
    else new.published_at := old.published_at; end if;
    new.author_id := old.author_id; new.kind := old.kind; new.place := old.place; new.when_text := old.when_text;
    new.story := old.story; new.materials := old.materials; new.rights := old.rights; new.credit := old.credit;
    new.own_words := old.own_words; new.created_at := old.created_at;
    return new;
  end if;
  raise exception 'Only a moderator can change a story after it is sent (you can still withdraw your own).';
end $$;
drop trigger if exists cinema_stories_before_update on public.cinema_stories;
create trigger cinema_stories_before_update before update on public.cinema_stories
  for each row execute function public.cinema_stories_before_update();

alter table public.cinema_stories enable row level security;
drop policy if exists "stories insert" on public.cinema_stories;
create policy "stories insert" on public.cinema_stories for insert to authenticated with check (public.can_post());
drop policy if exists "stories read own or moderate" on public.cinema_stories;
create policy "stories read own or moderate" on public.cinema_stories for select to authenticated
  using (author_id = auth.uid() or public.is_moderator());
drop policy if exists "stories withdraw own or moderate" on public.cinema_stories;
create policy "stories withdraw own or moderate" on public.cinema_stories for update to authenticated
  using (author_id = auth.uid() or public.is_moderator());
-- no delete policy: stories are kept as the record of where published text came from
revoke all on public.cinema_stories from anon;
