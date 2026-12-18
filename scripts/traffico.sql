-- Contatore del traffico video e immagini servito da Vercel (tetto mensile in cloud.py).
-- Da eseguire una volta nell'editor SQL di Supabase.
create table if not exists lume.traffic (
  day date primary key,
  bytes bigint not null default 0 check (bytes >= 0)
);
alter table lume.traffic enable row level security;
drop policy if exists traffic_sync on lume.traffic;
create policy traffic_sync on lume.traffic for all to lume_watching_sync using (true) with check (true);
grant usage on schema lume to lume_watching_sync;
grant select, insert, update on lume.traffic to lume_watching_sync;
