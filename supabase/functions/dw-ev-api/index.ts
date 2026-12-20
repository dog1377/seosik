// DW 행사 집계 연동 함수 (ChatGPT 행사수첩 등 서버끼리 연결용) — 2026.12.20
//
// 배포(대표가 ChatGPT 를 연결할 때 한 번):
//   supabase functions deploy dw-ev-api --no-verify-jwt --project-ref bruqeidlbougfdveomag
//   (또는 수파베이스 화면 Edge Functions → Deploy a new function → 이름 dw-ev-api, 이 파일 붙여넣기, 「Verify JWT」 끄기)
//
// 비밀 키는 이 파일 · 저장소 · 앱에 없습니다. SUPABASE_URL · SUPABASE_SERVICE_ROLE_KEY 는 수파베이스가 함수 안에 넣어 줍니다.
// 연동 키(dwk_…)는 대표 화면 → 설정 → 「연동 키」에서 만들고, 서버에는 SHA-256 값만 있습니다.
//
// 주는 것: 확정된 행사의 행사번호 · 담당자 · 업체명 · 분류 · 유골함 · 접수일 · 발인일 · 진행상태 · 등록/수정 시각만.
// 고인 · 유가족 · 연락처 · 정산 금액 · 행사보고 원문은 서버 함수(dw_api_events)가 아예 꺼내지 않습니다.
//
//   GET /dw-ev-api/events?from=2026-12-01&to=2026-12-31&basis=recv   행사 목록 (basis: recv 접수일 · depart 발인일)
//   GET /dw-ev-api/summary?from=…&to=…&basis=recv                     건수 집계 (분류 · 담당자 · 업체 · 유골함 · 일자)
//   GET /dw-ev-api/openapi.json                                          ChatGPT Actions 에 넣는 명세 (자료 없음)

import { createClient } from 'npm:@supabase/supabase-js@2';

const URL_ = Deno.env.get('SUPABASE_URL') ?? '';
const KEY_ = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '';
const sb = createClient(URL_, KEY_, { auth: { persistSession: false, autoRefreshToken: false } });

const HEAD = { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' };
const out = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: HEAD });
const fail = (status: number, code: string, message: string) => out(status, { ok: false, error: { code, message } });

const DAY = /^\d{4}-\d{2}-\d{2}$/;
const kst = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);

async function sha256(t: string): Promise<string> {
  const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join('');
}

type Row = {
  event_no: string; staff: string; company: string; group: string; urn: string;
  recv_date: string | null; depart_date: string | null; status: string; created_at: string | null; updated_at: string | null;
};

function range(q: URLSearchParams): { from: string; to: string; basis: 'recv' | 'depart' } | string {
  const t = kst();
  const from = q.get('from') || t.slice(0, 8) + '01';
  const to = q.get('to') || t;
  const basis = (q.get('basis') || 'recv') === 'depart' ? 'depart' : 'recv';
  if (!DAY.test(from) || !DAY.test(to)) return 'from · to 는 YYYY-MM-DD 형식이어야 합니다.';
  if (to < from) return 'to 가 from 보다 앞입니다.';
  if ((Date.parse(to) - Date.parse(from)) / 864e5 > 400) return '한 번에 400일까지만 조회할 수 있습니다.';
  return { from, to, basis };
}

function count<T>(rows: T[], key: (r: T) => string) {
  const m = new Map<string, number>();
  for (const r of rows) { const k = key(r) || '미확인'; m.set(k, (m.get(k) ?? 0) + 1); }
  const n = rows.length || 1;
  return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'ko'))
    .map(([name, cnt]) => ({ name, count: cnt, ratio: Math.round((cnt / n) * 1000) / 10 }));
}

function summary(rows: Row[], basis: string) {
  const staff = new Map<string, { name: string; total: number; hyunjin: number; others: number; unknown: number }>();
  for (const r of rows) {
    const k = r.staff || '미확인';
    const s = staff.get(k) ?? { name: k, total: 0, hyunjin: 0, others: 0, unknown: 0 };
    s.total++;
    if (r.group === '현진시닝') s.hyunjin++; else if (r.group === '그 외 타상조') s.others++; else s.unknown++;
    staff.set(k, s);
  }
  const day = basis === 'depart' ? (r: Row) => r.depart_date ?? '' : (r: Row) => r.recv_date ?? '';
  return {
    total: rows.length,
    by_group: count(rows, (r) => r.group),
    by_staff: [...staff.values()].sort((a, b) => b.total - a.total || a.name.localeCompare(b.name, 'ko')),
    by_company: count(rows, (r) => r.company),
    by_urn: count(rows, (r) => r.urn),
    by_day: count(rows, day).sort((a, b) => a.name.localeCompare(b.name)),
    urn_unknown: rows.filter((r) => r.urn === '미확인').map((r) => ({ event_no: r.event_no, staff: r.staff, company: r.company, recv_date: r.recv_date })),
  };
}

const SPEC = (server: string) => ({
  openapi: '3.1.0',
  info: { title: 'DW 행사 집계', version: '1.0.0', description: '디더블유 장례의전 확정 행사 집계 (개인정보 · 금액 없음). 날짜는 한국 시간 기준입니다.' },
  servers: [{ url: server }],
  components: {
    securitySchemes: { key: { type: 'http', scheme: 'bearer', description: '대표 화면 → 설정 → 연동 키 (dwk_…)' } },
    schemas: {
      Event: {
        type: 'object',
        properties: {
          event_no: { type: 'string', description: '행사번호' }, staff: { type: 'string', description: '담당자' },
          company: { type: 'string', description: '업체명 (현진시닝은 고객 회사 포함)' },
          group: { type: 'string', enum: ['현진시닝', '그 외 타상조', '미확인'] },
          urn: { type: 'string', description: '유골함 종류 · 사용 안 함 · 미확인' },
          recv_date: { type: ['string', 'null'], format: 'date', description: '접수일' },
          depart_date: { type: ['string', 'null'], format: 'date', description: '발인일' },
          status: { type: 'string', description: '진행 중 · 발인 완료 · 정산 완료 · 종결' },
          created_at: { type: ['string', 'null'] }, updated_at: { type: ['string', 'null'] },
        },
      },
    },
  },
  security: [{ key: [] }],
  paths: {
    '/events': {
      get: {
        operationId: 'listEvents', summary: '기간 안의 확정 행사 목록',
        parameters: [
          { name: 'from', in: 'query', schema: { type: 'string', format: 'date' }, description: '시작일 (기본: 이번 달 1일)' },
          { name: 'to', in: 'query', schema: { type: 'string', format: 'date' }, description: '끝일 (기본: 오늘)' },
          { name: 'basis', in: 'query', schema: { type: 'string', enum: ['recv', 'depart'] }, description: 'recv 접수일 기준(기본) · depart 발인일 기준' },
        ],
        responses: { '200': { description: '목록', content: { 'application/json': { schema: { type: 'object', properties: { ok: { type: 'boolean' }, from: { type: 'string' }, to: { type: 'string' }, basis: { type: 'string' }, count: { type: 'integer' }, events: { type: 'array', items: { $ref: '#/components/schemas/Event' } } } } } } } },
      },
    },
    '/summary': {
      get: {
        operationId: 'summarizeEvents', summary: '기간 안의 확정 행사 건수 집계 (분류 · 담당자 · 업체 · 유골함 · 일자)',
        parameters: [
          { name: 'from', in: 'query', schema: { type: 'string', format: 'date' } },
          { name: 'to', in: 'query', schema: { type: 'string', format: 'date' } },
          { name: 'basis', in: 'query', schema: { type: 'string', enum: ['recv', 'depart'] } },
        ],
        responses: { '200': { description: '집계', content: { 'application/json': { schema: { type: 'object' } } } } },
      },
    },
  },
});

Deno.serve(async (req) => {
  const u = new URL(req.url);
  const path = u.pathname.replace(/^.*\/dw-ev-api/, '') || '/';
  if (req.method === 'OPTIONS') return new Response(null, { status: 204 });
  if (req.method !== 'GET') return fail(405, 'method', 'GET 만 받습니다.');
  if (path === '/openapi.json') return out(200, SPEC(`${(URL_ || u.origin).replace(/\/$/, '')}/functions/v1/dw-ev-api`));
  if (path !== '/events' && path !== '/summary') return fail(404, 'not_found', '없는 주소입니다. /events · /summary · /openapi.json');
  if (!URL_ || !KEY_) return fail(500, 'setup', '서버 설정이 없습니다.');

  const tok = (req.headers.get('authorization') ?? '').replace(/^Bearer\s+/i, '').trim();
  if (!/^dwk_[0-9a-f]{40}$/.test(tok)) return fail(401, 'no_key', '연동 키가 없거나 형식이 맞지 않습니다.');
  const { data: a, error: ae } = await sb.rpc('dw_api_auth', { p_hash: await sha256(tok), p_path: path });
  if (ae) return fail(500, 'server', '확인하지 못했습니다.');
  if (!a?.ok) {
    if (a?.why === 'rate_limited') return fail(429, 'rate_limited', '1분에 60번까지만 부를 수 있습니다.');
    return fail(401, a?.why === 'revoked' ? 'revoked' : 'no_key', '쓸 수 없는 연동 키입니다.');
  }

  const r = range(u.searchParams);
  if (typeof r === 'string') return fail(400, 'bad_range', r);
  const { data, error } = await sb.rpc('dw_api_events', { p_from: r.from, p_to: r.to, p_basis: r.basis });
  if (error || !data?.ok) return fail(error ? 500 : 400, error ? 'server' : (data?.why ?? 'bad_range'), '조회하지 못했습니다.');
  const rows = (data.rows ?? []) as Row[];
  if (path === '/events') return out(200, { ok: true, ...r, count: rows.length, events: rows });
  return out(200, { ok: true, ...r, ...summary(rows, r.basis) });
});
