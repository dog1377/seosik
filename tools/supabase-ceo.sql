-- DW 대표자 행사관리 (2026.12.20) — 수파베이스 화면 왼쪽 「SQL Editor」 → 「New query」 → 이 글 전체를 붙여 넣고 → 「Run」.
-- 여러 번 실행해도 괜찮습니다. 먼저 tools/supabase-setup.sql · tools/supabase-part.sql 이 실행돼 있어야 합니다.
--
-- 하는 일
--   ① 이관 전 백업: dw_records 의 장례업무 기록(행사 · 봉투 · 설정)을 dw_records_bak_20261220 에 그대로 복사 (처음 한 번만)
--   ② 대표 지정: dw_ceo 표에 대표 계정의 고유번호(uuid)만 넣음 — 이름으로 권한을 주지 않음, 앱에서는 못 바꿈
--   ③ 대표 집계표 dw_ev: 행사 하나에 한 줄(행사번호 · 담당자 · 업체 · 장소 · 상품 · 화장/매장 · 유골함 · 접수일 · 발인일 · 상태 · 등록/수정일만)
--      직원이 저장해서 dw_records 가 바뀌면 서버 트리거가 바로 맞춤 → 앱 · PC 가 꺼져 있어도 됨
--      집계 오류가 나도 직원 저장은 막지 않음(dw_ev_err 에 적기만)
--   ④ 대표 화면 함수 (대표 계정만, 다른 계정은 denied)
--   ⑤ ChatGPT 행사수첩 연동 키 (키는 SHA-256 값만 저장) · Edge Function 이 쓰는 함수 (service_role 만)
--   ⑥ 기존 행사를 한 번에 채움
-- 직원 기록(dw_records)은 읽기만 합니다. 예외: 대표가 확인 창을 거쳐 누르는 「직원 기록 되살리기」(지움 표시만 풂).
-- 고인 · 유가족 이름과 연락처 · 직원 전화번호 · 보고 원문 · 정산 금액 · 봉투는 모으지 않습니다.

-- ---------- ① 백업 (처음 한 번만) ----------
do $$
begin
  if to_regclass('public.dw_records_bak_20261220') is null then
    create table public.dw_records_bak_20261220 as select * from public.dw_records where app = 'funeral';
  end if;
end $$;
alter table public.dw_records_bak_20261220 enable row level security;
revoke all on public.dw_records_bak_20261220 from anon, authenticated;

-- 행사 번호(case id)로 찾기 (인수인계 · 섞인 복사본은 같은 번호가 두 계정에 있음)
create index if not exists dw_records_case_id on public.dw_records (id) where app = 'funeral' and kind = 'case';

-- ---------- ② 대표 지정 ----------
create table if not exists public.dw_ceo (
  user_id  uuid        primary key references auth.users(id) on delete cascade,
  note     text        not null default '',
  added_at timestamptz not null default now()
);
alter table public.dw_ceo enable row level security;
revoke all on public.dw_ceo from anon, authenticated;

-- ---------- ③ 대표 집계표 ----------
create table if not exists public.dw_ev (
  case_id     text        primary key,             -- 행사 기록 번호 (인계해도 그대로)
  owner_id    uuid,                                -- 지금 이 행사를 가진 직원 계정
  event_no    text        not null default '',
  staff_name  text        not null default '',     -- 담당 (끝 직급은 뗌)
  co_name     text        not null default '',     -- 업체명
  co_client   text        not null default '',     -- 현진시닝 고객사 (삼성전기 등)
  co_group    text        not null default '미확인', -- 현진시닝 | 그 외 타상조 | 미확인
  urn_type    text        not null default '',
  urn_mode    text        not null default '',     -- yes(판매) | give(제공) | no(없음) | ''
  recv_date   date,                                -- 행사 접수일 (접수일 → 앱에 만든 날, 앱 「행사 달」과 같은 계산)
  depart_date date,
  confirmed   boolean     not null default false,
  confirm_by  text        not null default '',     -- copy(양식 복사) | sent(정산 완료) | closed(종결) | legacy(예전 행사)
  sent_at     timestamptz,
  closed_at   timestamptz,
  deleted     boolean     not null default false,
  skip        boolean     not null default false,  -- 대표가 집계에서 뺌 (직원 기록은 그대로)
  copies      int         not null default 1,      -- 같은 행사 번호가 살아 있는 계정 수
  created_ms  bigint,
  updated_ms  bigint,
  first_seen  timestamptz not null default now(),
  last_seen   timestamptz not null default now()
);
-- 세부내역 칸 (2026.12.20 추가 — 장례식장 · 상품 이름 · 화장/매장, 개인정보 아님)
alter table public.dw_ev add column if not exists place   text not null default '';
alter table public.dw_ev add column if not exists product text not null default '';
alter table public.dw_ev add column if not exists method  text not null default '';   -- 화장 | 매장 | ''
create index if not exists dw_ev_recv on public.dw_ev (recv_date);
create index if not exists dw_ev_depart on public.dw_ev (depart_date);
alter table public.dw_ev enable row level security;
revoke all on public.dw_ev from anon, authenticated;

create table if not exists public.dw_ev_log (
  id      bigserial   primary key,
  case_id text        not null,
  at      timestamptz not null default now(),
  action  text        not null,   -- new · confirm · update · owner(인계) · delete · restore · skip · unskip · restore_req
  by_user uuid,                   -- 비어 있으면 서버 자동
  before  jsonb,
  after   jsonb
);
create index if not exists dw_ev_log_case on public.dw_ev_log (case_id, at desc);
alter table public.dw_ev_log enable row level security;
revoke all on public.dw_ev_log from anon, authenticated;

create table if not exists public.dw_ev_err (
  id      bigserial   primary key,
  at      timestamptz not null default now(),
  case_id text,
  user_id uuid,
  msg     text,
  state   text
);
alter table public.dw_ev_err enable row level security;
revoke all on public.dw_ev_err from anon, authenticated;

-- ---------- 계산 도움 함수 ----------
create or replace function public.dw_ev_d(v text) returns date
language plpgsql immutable set search_path = '' as $$
begin
  if v is null or v !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' then return null; end if;
  return left(v, 10)::date;
exception when others then return null;
end $$;

create or replace function public.dw_ev_ts(v text) returns timestamptz
language plpgsql immutable set search_path = '' as $$
begin
  if v is null or v = '' then return null; end if;
  if v ~ '^[0-9]{12,13}$' then return to_timestamp(v::bigint / 1000.0); end if;
  if v ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' then return v::timestamptz; end if;
  return null;
exception when others then return null;
end $$;

-- 담당자 이름: 끝 직급을 떼서 같은 사람으로 묶음 (서영우 파트장 → 서영우)
create or replace function public.dw_ev_name(v text) returns text
language sql immutable set search_path = '' as $$
  select case when char_length(x) >= 2 then x else btrim(coalesce(v, '')) end
  from (select btrim(regexp_replace(btrim(coalesce(v, '')), '\s*(총괄실장|본부장|파트장|팀장|실장|과장|차장|부장|대리|주임|사원|대표|이사|소장|원장|지도사|님)$', '')) as x) s
$$;

-- 업체 분류: 「현진시닝」이 들어가면 현진시닝, 비었으면 미확인, 그 밖은 그 외 타상조
create or replace function public.dw_ev_group(nm text) returns text
language sql immutable set search_path = '' as $$
  select case when regexp_replace(coalesce(nm, ''), '\s', '', 'g') like '%현진시닝%' then '현진시닝'
              when btrim(coalesce(nm, '')) = '' then '미확인'
              else '그 외 타상조' end
$$;

-- 업체 이름: 업체 번호는 계정마다 다름 → 그 직원 설정(companies)에서 찾음. 기타 업체 = 직접 쓴 이름, 인계된 행사 = coNm
create or replace function public.dw_ev_company(p_owner uuid, d jsonb) returns text
language plpgsql stable security definer set search_path = '' as $$
declare cid text := coalesce(d ->> 'companyId', ''); nm text;
begin
  if coalesce(d ->> 'quick', '') = 'true' and coalesce(d ->> 'coPicked', '') <> 'true' then return ''; end if;   -- 정산만 바로 시작한 행사
  if cid = 'etc' then return btrim(coalesce(d #>> '{f,coName}', '')); end if;
  if cid <> '' then
    select btrim(coalesce(x ->> 'name', '')) into nm
    from public.dw_records s,
         jsonb_array_elements(case when jsonb_typeof(s.data -> 'companies') = 'array' then s.data -> 'companies' else '[]'::jsonb end) x
    where s.user_id = p_owner and s.app = 'funeral' and s.kind = 'state' and s.id = 'settings' and x ->> 'id' = cid
    limit 1;
    if coalesce(nm, '') <> '' then return nm; end if;
  end if;
  nm := btrim(coalesce(d ->> 'coNm', ''));
  if nm <> '' then return nm; end if;
  if cid = 'daehan' then return '대한선진(국향)'; end if;
  if cid = 'sjsanlim' then return '산림조합라이프'; end if;
  return '';
end $$;

-- 진행상태 (대표 화면과 같은 순서): 삭제 · 취소 → 집계 제외 → 임시작성 → 종결 → 정산 완료 → 발인 완료 → 진행 중
create or replace function public.dw_ev_status(p_deleted boolean, p_skip boolean, p_conf boolean, p_closed timestamptz, p_sent timestamptz, p_dep date)
returns text language sql stable set search_path = '' as $$
  select case when p_deleted then '삭제 · 취소' when p_skip then '집계 제외' when not p_conf then '임시작성'
              when p_closed is not null then '종결' when p_sent is not null then '정산 완료'
              when p_dep is not null and p_dep < (now() at time zone 'Asia/Seoul')::date then '발인 완료'
              else '진행 중' end
$$;

-- 행사 하나(case id)를 집계표 한 줄로 다시 계산
create or replace function public.dw_ev_sync(cid text) returns void
language plpgsql security definer set search_path = '' as $$
declare
  r record;
  live int;
  d jsonb; f jsonb; s jsonb;
  o public.dw_ev%rowtype;
  had boolean;
  v_staff text; v_co text; v_grp text; v_client text; v_no text; v_place text; v_prod text; v_meth text;
  v_recv date; v_dep date; v_cr bigint; v_up bigint;
  v_conf boolean := false; v_cby text := '';
  v_sent timestamptz; v_closed timestamptz;
  v_del boolean;
  today date := (now() at time zone 'Asia/Seoul')::date;
  nw jsonb; od jsonb; ch jsonb; bf jsonb; act text; k text;
begin
  if cid is null or cid = '' then return; end if;
  select * into o from public.dw_ev e where e.case_id = cid;
  had := found;
  select count(*) into live from public.dw_records x
  where x.app = 'funeral' and x.kind = 'case' and x.id = cid and not x.deleted and x.data is not null;
  select x.user_id, x.data, x.deleted, x.updated_at, x.device into r
  from public.dw_records x
  where x.app = 'funeral' and x.kind = 'case' and x.id = cid and x.data is not null
  order by (not x.deleted) desc, x.updated_at desc
  limit 1;
  if not found then
    if had and not o.deleted then
      update public.dw_ev set deleted = true, copies = 0, last_seen = now() where case_id = cid;
      insert into public.dw_ev_log (case_id, action, before, after) values (cid, 'delete', jsonb_build_object('deleted', false), jsonb_build_object('deleted', true));
    end if;
    return;
  end if;
  d := r.data; f := coalesce(d -> 'f', '{}'::jsonb); s := coalesce(d -> 's', '{}'::jsonb);
  v_del := live = 0;

  v_no := regexp_replace(btrim(coalesce(f ->> 'eventNo', '')), '\s*번$', '');
  v_staff := public.dw_ev_name(f ->> 'staff');
  if v_staff = '' then
    select public.dw_ev_name(coalesce(nullif(btrim(p.name), ''), p.login_id)) into v_staff from public.dw_profiles p where p.user_id = r.user_id;
    v_staff := coalesce(v_staff, '');
  end if;
  v_co := public.dw_ev_company(r.user_id, d);
  v_grp := public.dw_ev_group(v_co);
  v_client := case when v_grp = '현진시닝' then btrim(coalesce(f ->> 'company', '')) else '' end;
  v_place := left(btrim(coalesce(f ->> 'place', '')), 80);
  v_prod := left(btrim(coalesce(f ->> 'product', '')), 80);
  v_meth := case when btrim(coalesce(f ->> 'method', '')) = '매장' then '매장'
                 when btrim(coalesce(f ->> 'method', '')) = '화장' or btrim(coalesce(f ->> 'cremName', '')) <> '' or btrim(coalesce(f ->> 'cremDate', '')) <> '' then '화장'
                 else '' end;

  v_cr := case when coalesce(d ->> 'created', '') ~ '^[0-9]{12,13}$' then (d ->> 'created')::bigint end;
  v_up := greatest(coalesce(r.updated_at, 0), case when coalesce(d ->> 'updated', '') ~ '^[0-9]{12,13}$' then (d ->> 'updated')::bigint else 0 end);
  v_dep := public.dw_ev_d(f ->> 'depart');
  -- 행사 접수일 = 접수일 → 앱에 만든 날(발인 뒤에 만든 행사는 빼고) → 발인 · 화장 · 하관 · 임종 → 고친 날 (앱 caseMonth 와 같은 순서)
  v_recv := public.dw_ev_d(f ->> 'recv');
  if v_recv is null and v_cr is not null then
    v_recv := (to_timestamp(v_cr / 1000.0) at time zone 'Asia/Seoul')::date;
    if v_dep is not null and v_recv > v_dep then v_recv := null; end if;
  end if;
  if v_recv is null then v_recv := coalesce(v_dep, public.dw_ev_d(f ->> 'cremDate'), public.dw_ev_d(f ->> 'hagwanDate'), public.dw_ev_d(f ->> 'death')); end if;
  if v_recv is null and v_up > 0 then v_recv := (to_timestamp(v_up / 1000.0) at time zone 'Asia/Seoul')::date; end if;

  v_sent := public.dw_ev_ts(s ->> 'sentAt');
  v_closed := public.dw_ev_ts(d ->> 'closed');
  -- 확정: 양식 복사 · 정산 완료 · 종결 중 하나. 2026.10.30(복사 기록이 생긴 날) 전에 만든 행사는 발인이 지났고 업체 · 장소(또는 고인명)가 있으면 확정
  if coalesce(d #>> '{steps,out}', '') ~ '^[0-9]' then v_conf := true; v_cby := 'copy';
  elsif v_sent is not null then v_conf := true; v_cby := 'sent';
  elsif v_closed is not null then v_conf := true; v_cby := 'closed';
  elsif coalesce(v_cr, v_up) > 0 and coalesce(v_cr, v_up) < 1793286000000 and v_dep is not null and v_dep < today and v_co <> ''
        and (btrim(coalesce(f ->> 'place', '')) <> '' or btrim(coalesce(f ->> 'name', '')) <> '') then v_conf := true; v_cby := 'legacy';
  end if;

  nw := jsonb_build_object('owner_id', r.user_id, 'event_no', v_no, 'staff_name', v_staff, 'co_name', v_co, 'co_client', v_client, 'co_group', v_grp,
          'urn_type', btrim(coalesce(s ->> 'urnType', '')), 'urn_mode', coalesce(s ->> 'urnAsk', ''), 'recv_date', v_recv, 'depart_date', v_dep,
          'confirmed', v_conf, 'sent_at', v_sent, 'closed_at', v_closed, 'deleted', v_del, 'copies', live,
          'place', v_place, 'product', v_prod, 'method', v_meth);

  insert into public.dw_ev as e (case_id, owner_id, event_no, staff_name, co_name, co_client, co_group, urn_type, urn_mode, recv_date, depart_date,
                                 confirmed, confirm_by, sent_at, closed_at, deleted, copies, created_ms, updated_ms, place, product, method)
  values (cid, r.user_id, v_no, v_staff, v_co, v_client, v_grp, nw ->> 'urn_type', nw ->> 'urn_mode', v_recv, v_dep,
          v_conf, v_cby, v_sent, v_closed, v_del, live, v_cr, nullif(v_up, 0), v_place, v_prod, v_meth)
  on conflict (case_id) do update set
    owner_id = excluded.owner_id, event_no = excluded.event_no, staff_name = excluded.staff_name, co_name = excluded.co_name,
    co_client = excluded.co_client, co_group = excluded.co_group, urn_type = excluded.urn_type, urn_mode = excluded.urn_mode,
    recv_date = excluded.recv_date, depart_date = excluded.depart_date, confirmed = excluded.confirmed, confirm_by = excluded.confirm_by,
    sent_at = excluded.sent_at, closed_at = excluded.closed_at, deleted = excluded.deleted, copies = excluded.copies,
    created_ms = coalesce(excluded.created_ms, e.created_ms), updated_ms = excluded.updated_ms, last_seen = now(),
    place = excluded.place, product = excluded.product, method = excluded.method;

  -- 이력: 수집 항목이 바뀐 것만 (전후 값)
  if not had then
    insert into public.dw_ev_log (case_id, action, after) values (cid, 'new', nw);
    return;
  end if;
  od := jsonb_build_object('owner_id', o.owner_id, 'event_no', o.event_no, 'staff_name', o.staff_name, 'co_name', o.co_name, 'co_client', o.co_client, 'co_group', o.co_group,
          'urn_type', o.urn_type, 'urn_mode', o.urn_mode, 'recv_date', o.recv_date, 'depart_date', o.depart_date,
          'confirmed', o.confirmed, 'sent_at', o.sent_at, 'closed_at', o.closed_at, 'deleted', o.deleted, 'copies', o.copies,
          'place', o.place, 'product', o.product, 'method', o.method);
  ch := '{}'::jsonb; bf := '{}'::jsonb;
  for k in select jsonb_object_keys(nw) loop
    -- 세부내역 칸은 처음 채울 때(예전 값 없음)는 이력에 안 남김
    if k in ('place', 'product', 'method') and coalesce(od ->> k, '') = '' then continue; end if;
    if (nw -> k) is distinct from (od -> k) then ch := ch || jsonb_build_object(k, nw -> k); bf := bf || jsonb_build_object(k, od -> k); end if;
  end loop;
  if ch = '{}'::jsonb then return; end if;
  act := case when o.deleted and not v_del then 'restore'
              when v_del and not o.deleted then 'delete'
              when ch ? 'owner_id' then 'owner'
              when v_conf and not o.confirmed then 'confirm'
              else 'update' end;
  insert into public.dw_ev_log (case_id, action, before, after) values (cid, act, bf, ch);
end $$;

-- 한 직원의 행사 모두 다시 계산 (업체 목록이 바뀌었을 때)
create or replace function public.dw_ev_sync_owner(p_user uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare x record;
begin
  for x in select distinct r.id from public.dw_records r where r.user_id = p_user and r.app = 'funeral' and r.kind = 'case' loop
    perform public.dw_ev_sync(x.id);
  end loop;
end $$;

-- 트리거: 직원 기록이 들어오거나 바뀌면 자동 집계 (오류가 나도 저장은 그대로)
create or replace function public.dw_ev_on_record() returns trigger
language plpgsql security definer set search_path = '' as $$
declare cid text; uid uuid; kd text; ap text;
begin
  if tg_op = 'DELETE' then cid := old.id; uid := old.user_id; kd := old.kind; ap := old.app;
  else cid := new.id; uid := new.user_id; kd := new.kind; ap := new.app; end if;
  if ap is distinct from 'funeral' then return null; end if;
  begin
    if kd = 'case' then
      perform public.dw_ev_sync(cid);
    elsif kd = 'state' and cid = 'settings' and tg_op <> 'DELETE'
          and (tg_op = 'INSERT' or (new.data -> 'companies') is distinct from (old.data -> 'companies')) then
      perform public.dw_ev_sync_owner(uid);
    end if;
  exception when others then
    begin
      insert into public.dw_ev_err (case_id, user_id, msg, state) values (cid, uid, left(sqlerrm, 500), sqlstate);
    exception when others then null;
    end;
  end;
  return null;
end $$;
drop trigger if exists dw_ev_on_record on public.dw_records;
create trigger dw_ev_on_record after insert or update or delete on public.dw_records
  for each row execute function public.dw_ev_on_record();

-- 기존 행사 한 번에 채우기
create or replace function public.dw_ev_rebuild() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare x record; n int := 0;
begin
  for x in select distinct r.id from public.dw_records r where r.app = 'funeral' and r.kind = 'case' loop
    perform public.dw_ev_sync(x.id); n := n + 1;
  end loop;
  return jsonb_build_object('ok', true, 'cases', n);
end $$;

-- ---------- ④ 대표 화면 함수 ----------
create or replace function public.dw_is_ceo() returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce(auth.uid() is not null and exists (
    select 1 from public.dw_ceo c
    join auth.users u on u.id = c.user_id
    left join public.dw_profiles p on p.user_id = c.user_id
    where c.user_id = auth.uid() and (u.banned_until is null or u.banned_until < now()) and p.left_at is null), false)
$$;

drop policy if exists "dw ev ceo read" on public.dw_ev;
create policy "dw ev ceo read" on public.dw_ev for select to authenticated using ((select public.dw_is_ceo()));
grant select on public.dw_ev to authenticated;   -- 읽기 규칙(대표만)이 걸러 줌 · 실시간 알림용

create or replace function public.dw_ceo_me() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); bak bigint := null;
begin
  if me is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', true, 'ceo', false); end if;
  if to_regclass('public.dw_records_bak_20261220') is not null then
    execute 'select count(*) from public.dw_records_bak_20261220' into bak;
  end if;
  return jsonb_build_object('ok', true, 'ceo', true,
    'email', (select u.email from auth.users u where u.id = me),
    'name', coalesce((select p.name from public.dw_profiles p where p.user_id = me), ''),
    'stats', (select jsonb_build_object(
        'total', count(*),
        'confirmed', count(*) filter (where confirmed and not deleted and not skip),
        'draft', count(*) filter (where not confirmed and not deleted),
        'deleted', count(*) filter (where deleted),
        'skip', count(*) filter (where skip and not deleted),
        'copies', count(*) filter (where copies > 1 and not deleted),
        'legacy', count(*) filter (where confirm_by = 'legacy' and not deleted),
        'last', max(last_seen)) from public.dw_ev),
    'errors', (select count(*) from public.dw_ev_err where at > now() - interval '30 days'),
    'backup', bak);
end $$;

-- 기간 안의 행사 (접수일 또는 발인일이 기간 안) — 임시작성 · 삭제 · 제외도 같이 (화면에서 거름)
create or replace function public.dw_ceo_events(p_from text, p_to text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare a date := public.dw_ev_d(p_from); b date := public.dw_ev_d(p_to);
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  if a is null or b is null or b < a or b - a > 1200 then return jsonb_build_object('ok', false, 'why', 'range'); end if;
  return jsonb_build_object('ok', true, 'today', (now() at time zone 'Asia/Seoul')::date, 'from', a, 'to', b,
    'rows', coalesce((
      select jsonb_agg(jsonb_build_object(
        'id', e.case_id, 'no', e.event_no, 'staff', e.staff_name, 'co', e.co_name, 'client', e.co_client, 'grp', e.co_group,
        'urn', e.urn_type, 'um', e.urn_mode, 'recv', e.recv_date, 'dep', e.depart_date,
        'conf', e.confirmed, 'cby', e.confirm_by, 'sent', e.sent_at, 'closed', e.closed_at,
        'del', e.deleted, 'skip', e.skip, 'copies', e.copies, 'cr', e.created_ms, 'up', e.updated_ms,
        'owner', e.owner_id, 'oname', coalesce(nullif(btrim(p.name), ''), p.login_id, ''),
        'place', e.place, 'prod', e.product, 'meth', e.method)
        order by e.recv_date desc nulls last, e.case_id)
      from public.dw_ev e left join public.dw_profiles p on p.user_id = e.owner_id
      where (e.recv_date between a and b) or (e.depart_date between a and b)), '[]'::jsonb));
end $$;

-- 행사 하나의 변경 이력
create or replace function public.dw_ceo_case_log(p_case text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  return jsonb_build_object('ok', true, 'log', coalesce((
    select jsonb_agg(jsonb_build_object('at', l.at, 'action', l.action, 'by', case when l.by_user is null then '' else coalesce(nullif(btrim(p.name), ''), p.login_id, '') end,
                     'before', l.before, 'after', l.after) order by l.at desc)
    from (select * from public.dw_ev_log x where x.case_id = p_case order by x.at desc limit 60) l
    left join public.dw_profiles p on p.user_id = l.by_user), '[]'::jsonb));
end $$;

-- 집계에서 빼기 · 다시 넣기 (직원 기록은 그대로)
create or replace function public.dw_ceo_skip(p_case text, p_on boolean) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  update public.dw_ev set skip = coalesce(p_on, false) where case_id = p_case and skip is distinct from coalesce(p_on, false);
  if not found then return jsonb_build_object('ok', true, 'same', true); end if;
  insert into public.dw_ev_log (case_id, action, by_user, after) values (p_case, case when p_on then 'skip' else 'unskip' end, auth.uid(), jsonb_build_object('skip', coalesce(p_on, false)));
  return jsonb_build_object('ok', true);
end $$;

-- 직원 기록 되살리기: 지운 행사의 「지움」 표시만 풂 (내용은 서버에 그대로 있음) → 그 직원 앱이 다음에 받을 때 행사가 돌아옴
create or replace function public.dw_ceo_restore(p_case text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r record; t bigint := (extract(epoch from clock_timestamp()) * 1000)::bigint;
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  if exists (select 1 from public.dw_records x where x.app = 'funeral' and x.kind = 'case' and x.id = p_case and not x.deleted and x.data is not null)
    then return jsonb_build_object('ok', false, 'why', 'live'); end if;
  select x.user_id, x.updated_at into r from public.dw_records x
  where x.app = 'funeral' and x.kind = 'case' and x.id = p_case and x.deleted and x.data is not null
  order by x.updated_at desc limit 1 for update;
  if not found then return jsonb_build_object('ok', false, 'why', 'nocase'); end if;
  update public.dw_records x set deleted = false, updated_at = greatest(t, x.updated_at + 1), device = 'restore'
  where x.user_id = r.user_id and x.app = 'funeral' and x.kind = 'case' and x.id = p_case;
  insert into public.dw_ev_log (case_id, action, by_user, after) values (p_case, 'restore_req', auth.uid(), jsonb_build_object('owner_id', r.user_id));
  return jsonb_build_object('ok', true, 'owner_name', public.dw_name(r.user_id));
end $$;

-- 다시 집계 (대표만)
create or replace function public.dw_ceo_rebuild() returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  return public.dw_ev_rebuild();
end $$;

-- ---------- ⑤ ChatGPT 행사수첩 연동 ----------
create table if not exists public.dw_api_keys (
  id           uuid        primary key default gen_random_uuid(),
  name         text        not null default '',
  key_hash     text        not null unique,   -- SHA-256 (키 자체는 저장하지 않음)
  key_tail     text        not null default '',
  created_by   uuid,
  created_at   timestamptz not null default now(),
  last_used_at timestamptz,
  revoked_at   timestamptz
);
alter table public.dw_api_keys enable row level security;
revoke all on public.dw_api_keys from anon, authenticated;

create table if not exists public.dw_api_log (
  id     bigserial   primary key,
  key_id uuid,
  at     timestamptz not null default now(),
  path   text        not null default '',
  ok     boolean     not null default false,
  why    text        not null default ''
);
create index if not exists dw_api_log_key on public.dw_api_log (key_id, at desc);
alter table public.dw_api_log enable row level security;
revoke all on public.dw_api_log from anon, authenticated;

create or replace function public.dw_ceo_api_keys() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  return jsonb_build_object('ok', true, 'keys', coalesce((
    select jsonb_agg(jsonb_build_object('id', k.id, 'name', k.name, 'tail', k.key_tail, 'created_at', k.created_at, 'last_used_at', k.last_used_at,
                     'revoked_at', k.revoked_at, 'calls', (select count(*) from public.dw_api_log l where l.key_id = k.id and l.ok and l.at > now() - interval '30 days'))
                     order by k.revoked_at nulls first, k.created_at desc)
    from public.dw_api_keys k), '[]'::jsonb));
end $$;

create or replace function public.dw_ceo_api_key_new(p_name text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare k text; nid uuid;
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  if (select count(*) from public.dw_api_keys where revoked_at is null) >= 5 then return jsonb_build_object('ok', false, 'why', 'many'); end if;
  k := 'dwk_' || encode(extensions.gen_random_bytes(20), 'hex');
  insert into public.dw_api_keys (name, key_hash, key_tail, created_by)
  values (left(coalesce(nullif(btrim(p_name), ''), 'ChatGPT 행사수첩'), 40), encode(extensions.digest(k, 'sha256'), 'hex'), right(k, 4), auth.uid())
  returning id into nid;
  return jsonb_build_object('ok', true, 'id', nid, 'key', k);
end $$;

create or replace function public.dw_ceo_api_key_off(p_id uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then return jsonb_build_object('ok', false, 'why', 'login'); end if;
  if not public.dw_is_ceo() then return jsonb_build_object('ok', false, 'why', 'denied'); end if;
  update public.dw_api_keys set revoked_at = now() where id = p_id and revoked_at is null;
  return jsonb_build_object('ok', found);
end $$;

-- Edge Function(dw-ev-api) 전용: 키 확인 · 분당 60회 · 호출 기록
create or replace function public.dw_api_auth(p_hash text, p_path text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare k public.dw_api_keys%rowtype; n int;
begin
  select * into k from public.dw_api_keys where key_hash = coalesce(p_hash, '');
  if not found then
    insert into public.dw_api_log (key_id, path, ok, why) values (null, left(coalesce(p_path, ''), 80), false, 'no_key');
    return jsonb_build_object('ok', false, 'why', 'no_key');
  end if;
  if k.revoked_at is not null then
    insert into public.dw_api_log (key_id, path, ok, why) values (k.id, left(coalesce(p_path, ''), 80), false, 'revoked');
    return jsonb_build_object('ok', false, 'why', 'revoked');
  end if;
  select count(*) into n from public.dw_api_log l where l.key_id = k.id and l.at > now() - interval '1 minute';
  if n >= 60 then
    insert into public.dw_api_log (key_id, path, ok, why) values (k.id, left(coalesce(p_path, ''), 80), false, 'rate_limited');
    return jsonb_build_object('ok', false, 'why', 'rate_limited');
  end if;
  update public.dw_api_keys set last_used_at = now() where id = k.id;
  insert into public.dw_api_log (key_id, path, ok, why) values (k.id, left(coalesce(p_path, ''), 80), true, '');
  return jsonb_build_object('ok', true, 'id', k.id, 'name', k.name);
end $$;

-- Edge Function 전용: 확정 행사만 (삭제 · 제외 · 임시작성 빼고), 수집 항목만
create or replace function public.dw_api_events(p_from text, p_to text, p_basis text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare a date := public.dw_ev_d(p_from); b date := public.dw_ev_d(p_to); dep boolean := coalesce(p_basis, '') = 'depart';
begin
  if a is null or b is null or b < a or b - a > 400 then return jsonb_build_object('ok', false, 'why', 'bad_range'); end if;
  return jsonb_build_object('ok', true, 'rows', coalesce((
    select jsonb_agg(jsonb_build_object(
      'event_no', e.event_no, 'staff', e.staff_name,
      'company', case when e.co_client <> '' and position(e.co_client in e.co_name) = 0 then e.co_name || '(' || e.co_client || ')' else e.co_name end,
      'group', e.co_group, 'urn', case when e.urn_type <> '' then e.urn_type when e.urn_mode = 'no' then '사용 안 함' else '미확인' end,
      'recv_date', e.recv_date, 'depart_date', e.depart_date,
      'status', public.dw_ev_status(e.deleted, e.skip, e.confirmed, e.closed_at, e.sent_at, e.depart_date),
      'created_at', case when e.created_ms is not null then to_char(to_timestamp(e.created_ms / 1000.0) at time zone 'Asia/Seoul', 'YYYY-MM-DD"T"HH24:MI:SS"+09:00"') end,
      'updated_at', case when e.updated_ms is not null then to_char(to_timestamp(e.updated_ms / 1000.0) at time zone 'Asia/Seoul', 'YYYY-MM-DD"T"HH24:MI:SS"+09:00"') end)
      order by case when dep then e.depart_date else e.recv_date end, e.event_no)
    from public.dw_ev e
    where e.confirmed and not e.deleted and not e.skip
      and (case when dep then e.depart_date else e.recv_date end) between a and b), '[]'::jsonb));
end $$;

-- 실행 권한: 앱(로그인한 사람)은 대표 화면 함수만, 내부 함수는 막음
revoke all on function public.dw_ev_d(text), public.dw_ev_ts(text), public.dw_ev_name(text), public.dw_ev_group(text),
  public.dw_ev_company(uuid, jsonb), public.dw_ev_status(boolean, boolean, boolean, timestamptz, timestamptz, date),
  public.dw_ev_sync(text), public.dw_ev_sync_owner(uuid), public.dw_ev_on_record(), public.dw_ev_rebuild(),
  public.dw_api_auth(text, text), public.dw_api_events(text, text, text) from public, anon, authenticated;
grant execute on function public.dw_api_auth(text, text), public.dw_api_events(text, text, text) to service_role;
revoke all on function public.dw_is_ceo(), public.dw_ceo_me(), public.dw_ceo_events(text, text), public.dw_ceo_case_log(text),
  public.dw_ceo_skip(text, boolean), public.dw_ceo_restore(text), public.dw_ceo_rebuild(),
  public.dw_ceo_api_keys(), public.dw_ceo_api_key_new(text), public.dw_ceo_api_key_off(uuid) from public, anon;
grant execute on function public.dw_is_ceo(), public.dw_ceo_me(), public.dw_ceo_events(text, text), public.dw_ceo_case_log(text),
  public.dw_ceo_skip(text, boolean), public.dw_ceo_restore(text), public.dw_ceo_rebuild(),
  public.dw_ceo_api_keys(), public.dw_ceo_api_key_new(text), public.dw_ceo_api_key_off(uuid) to authenticated;

-- 실시간 (대표 화면이 켜져 있으면 바로 바뀌게 — 읽기 규칙 때문에 대표에게만 감)
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime')
     and not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'dw_ev') then
    alter publication supabase_realtime add table public.dw_ev;
  end if;
end $$;

-- ---------- 대표 계정 지정 (처음 한 번) ----------
-- 관리자(app_metadata.dw_admin) 이면서 내 정보 이름이 서영우인 계정이 딱 하나일 때만, 그 계정의 고유번호(uuid)를 넣습니다.
-- 그 뒤로는 이름이 바뀌어도 이 고유번호로만 판단합니다. 대표 계정을 바꾸려면 아래 주석 두 줄의 이메일을 고쳐서 실행하십시오.
--   delete from public.dw_ceo;
--   insert into public.dw_ceo (user_id, note) select id, '직접 지정' from auth.users where lower(email) = lower('아이디@dwfuneral.com');
insert into public.dw_ceo (user_id, note)
select u.id, '자동 지정 ' || coalesce(u.email, '')
from auth.users u join public.dw_profiles p on p.user_id = u.id
where coalesce(u.raw_app_meta_data ->> 'dw_admin', '') = 'true' and public.dw_ev_name(p.name) = '서영우' and p.left_at is null
  and not exists (select 1 from public.dw_ceo)
  and (select count(*) from auth.users u2 join public.dw_profiles p2 on p2.user_id = u2.id
       where coalesce(u2.raw_app_meta_data ->> 'dw_admin', '') = 'true' and public.dw_ev_name(p2.name) = '서영우' and p2.left_at is null) = 1
on conflict do nothing;

-- ---------- ⑥ 기존 행사 채우기 ----------
select public.dw_ev_rebuild() as "기존 행사 채우기";

select coalesce((select string_agg(coalesce(u.email, '') || ' (' || coalesce(p.name, '') || ')', ', ')
                 from public.dw_ceo c join auth.users u on u.id = c.user_id left join public.dw_profiles p on p.user_id = c.user_id),
                '대표 계정이 아직 없습니다 — 파일 끝 「대표 계정 지정」의 주석 두 줄을 이메일로 고쳐 실행하십시오') as "대표 계정",
       (select count(*) from public.dw_ev where confirmed and not deleted) as "집계 행사",
       (select count(*) from public.dw_ev where not confirmed and not deleted) as "임시작성",
       (select count(*) from public.dw_ev where deleted) as "삭제 · 취소",
       (select count(*) from public.dw_ev where copies > 1 and not deleted) as "같은 행사 여러 계정",
       (select count(*) from public.dw_records_bak_20261220) as "백업한 기록";
