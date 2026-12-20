"""대표자 행사관리 점검 (2026.12.20) — forms/ceo.html 을 가짜 서버(mock_server.py)로 열어 본다.

    python3 tools/test/ceo.py            (tools/test/run.sh 가 웹서버를 띄우고 부름)

확인: 대표 계정만 집계가 보임(직원 · 다른 파트장은 「대표 전용」 안내만, 집계 함수도 안 부름) · 숫자(이번 달 · 분류 · 유골함 · 담당자) ·
자연어 검색 예시 7개 · 엑셀(요약 · 담당자마다 세부내역 · 행사 전체 · 통계 4시트, openpyxl · LibreOffice 로 열기) · 휴대폰 · 폴드 접힘/펼침 · PC, 밝은/어두운 화면 오류 0건 · 가로 밀림 없음 ·
장례업무 첫 화면 · 왼쪽 메뉴의 「대표 행사관리」는 대표 계정만. 화면 캡처는 tools/test/out/ceo-*.png
"""
import base64
import datetime
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mock_server import Srv, wire  # noqa: E402

BASE = os.environ.get('DW_BASE', 'http://127.0.0.1:8765/')
OUT = HERE / 'out'
OUT.mkdir(exist_ok=True)
MOCK = (HERE / 'mock_supabase.js').read_text(encoding='utf-8')
QUICK = os.environ.get('DW_QUICK') == '1'
HSCROLL = 'document.documentElement.scrollWidth > innerWidth + 1'

T = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=9)).date()
MS = T.replace(day=1)                                   # 이번 달 1일
PM = (MS - datetime.timedelta(days=1)).replace(day=5)   # 지난달 5일
D = lambda d: d.isoformat()
NOW = int(datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).timestamp() * 1000)


def case(cid, co, no='', staff='', recv=None, dep=None, urn='', ask='', out=True, sent=False, client='', extra=None):
    d = {'id': cid, 'created': NOW - 86400000, 'updated': NOW, 'companyId': co,
         'f': {'eventNo': no, 'staff': staff, 'company': client, 'recv': (D(recv) + 'T09:00') if recv else '',
               'depart': (D(dep) + 'T07:30') if dep else '', 'place': '부산전문', 'product': '일반 270', 'method': '화장', 'name': '홍길동', 'chief': '홍아들', 'chiefTel': '010-0000-0000'},
         's': {'urnType': urn, 'urnAsk': ask}}
    if out:
        d['steps'] = {'out': NOW}
    if sent:
        d['s']['sentAt'] = '2026-12-01T09:00:00Z'
    if extra:
        d.update(extra)
    return d


def seed(srv):
    S, K, L = 'uid-seo', 'uid-kim', 'uid-lee'
    def put(u, kind, i, data, deleted=False):
        srv.upsert(None, u, [{'user_id': u, 'app': 'funeral', 'kind': kind, 'id': i, 'data': data, 'deleted': deleted, 'updated_at': NOW, 'device': 't'}])
    put(S, 'state', 'settings', {'companies': [{'id': 'hj-s', 'name': '현진시닝'}, {'id': 'goi-s', 'name': '고이장례연구소'}, {'id': 'dw-s', 'name': '디더블유'}, {'id': 'etc', 'name': '기타 업체'}]})
    put(K, 'state', 'settings', {'companies': [{'id': 'hj-k', 'name': '현진시닝'}, {'id': 'nh-k', 'name': '농협상조'}, {'id': 'etc', 'name': '기타 업체'}]})
    put(L, 'state', 'settings', {'companies': [{'id': 'hj-l', 'name': '현진시닝'}, {'id': 'etc', 'name': '기타 업체'}]})
    put(S, 'case', 'S1', case('S1', 'hj-s', '1', '서영우 파트장', T, T + datetime.timedelta(days=2), '목함', 'yes', client='삼성전기'))
    put(S, 'case', 'S2', case('S2', 'hj-s', '2', '서영우', MS, MS + datetime.timedelta(days=2), '봉분골드천향', 'yes', client='현대중공업'))
    put(S, 'case', 'S3', case('S3', 'goi-s', '3', '서영우', T, T))
    put(S, 'case', 'S4', case('S4', 'dw-s', '4', '서영우', T, T, '', 'no', out=False, sent=True))
    put(S, 'case', 'S5', case('S5', 'hj-s', '', '서영우', T, None, out=False))                # 임시작성
    put(S, 'case', 'S6', case('S6', 'etc', '6', '서영우', T, T))                               # 업체 미확인
    put(K, 'case', 'K1', case('K1', 'hj-k', '11', '', T, T, '오동목함', 'yes'))
    put(K, 'case', 'K2', case('K2', 'nh-k', '12', '김철수', T, T, '목함', 'yes'))
    put(K, 'case', 'K3', case('K3', 'nh-k', '13', '김철수', T, T, '목함', 'yes'), deleted=True)   # 삭제
    put(K, 'case', 'K4', case('K4', 'hj-k', '14', '김철수', PM, PM))                             # 지난달
    put(L, 'case', 'L1', case('L1', 'hj-l', '21', '이기현', T, T, '목함', 'yes', client='삼성전기'))
    put(L, 'case', 'K1', case('K1', 'hj-l', '11', '김철수', T, T, '오동목함', 'yes'))             # 같은 행사가 두 계정에


EXP_MONTH = 8          # S1 S2 S3 S4 S6 K1 K2 L1 (S5 임시작성 · K3 삭제 빼고)
_Y = T.year if T.month == 12 else T.year - 1      # 「12월 1일부터 15일까지」 = 올해 12월(지금이 12월) 아니면 작년 12월
EXP_RANGE = sum(1 for r in [T, MS, T, T, T, T, T, T] if datetime.date(_Y, 12, 1) <= r <= datetime.date(_Y, 12, 15))


def main():
    srv = Srv()
    srv.add_user('seo', 'pw1111', leader=True, name='서영우', admin=True)
    srv.add_user('kim', 'pw2222', name='김철수')
    srv.add_user('lee', 'pw4444', leader=True, name='이기현')
    srv.CEO.add('uid-seo')
    seed(srv)
    problems, errs = [], []
    with sync_playwright() as pw:
        b = pw.chromium.launch()

        def page(w, h, sc):
            ctx = b.new_context(viewport={'width': w, 'height': h}, service_workers='block', color_scheme=sc, accept_downloads=True)
            wire(ctx, srv, MOCK)
            p = ctx.new_page()
            p.on('pageerror', lambda e: errs.append(f'{w}x{h} {sc}: {e}'))
            return ctx, p

        def login(p, who, pw_):
            p.goto(BASE + 'forms/')
            p.wait_for_selector('#gtId', timeout=10000)
            p.fill('#gtId', who); p.fill('#gtPw', pw_); p.click('#gtGo'); p.wait_for_timeout(1800)

        def ceo_open(p):
            p.goto(BASE + 'forms/ceo.html')
            p.wait_for_selector('.kp .big, .msg h2', timeout=10000)
            p.wait_for_timeout(300)

        # ---- 대표 계정: 숫자 ----
        ctx, p = page(390, 844, 'light')
        login(p, 'seo', 'pw1111')
        ceo_open(p)
        big = p.inner_text('.kp .big').replace('\n', '')
        if big != f'{EXP_MONTH}건':
            problems.append(f'이번 달 건수 {big} (기대 {EXP_MONTH}건)')
        tiles = p.eval_on_selector_all('#coBox .ln', 'els => els.map(e => e.innerText.replace(/\\s+/g, ""))')
        want = ['현진시닝50%4건', '그외타상조37.5%3건', '업체미확인확인1건']
        if tiles != want:
            problems.append(f'업체별 {tiles} (기대 {want})')
        subs = sorted(p.eval_on_selector_all('#coBox .lsub', 'els => els.map(e => e.innerText.replace(/\\s+/g, ""))'))
        if subs != ['고이장례연구소1건', '농협상조1건', '디더블유1건']:
            problems.append(f'업체별 타상조 업체 {subs}')
        chk = p.eval_on_selector_all('#chkBox .ln', 'els => els.map(e => e.innerText.replace(/\\s+/g, ""))')
        if '유골함미확인2건' not in chk or '임시작성1건' not in chk:
            problems.append(f'확인할 것 {chk}')
        staff = p.eval_on_selector_all('.lr .nm', 'els => els.map(e => e.firstChild.textContent.trim())')
        if staff[:3] != ['서영우', '김철수', '이기현']:
            problems.append(f'담당자 순위 {staff}')
        p.screenshot(path=str(OUT / 'ceo-home-390.png'), full_page=True)
        # 타일 누르면 목록
        p.click('#coBox .ln >> nth=1')
        p.wait_for_selector('#lcnt')
        if p.inner_text('#lcnt') != '3건':
            problems.append(f'타상조 목록 {p.inner_text("#lcnt")} (기대 3건)')
        rows = p.eval_on_selector_all('#lrows .rowb .s', 'els => els.map(e => e.textContent)')
        if sorted(r.split(' · ')[0] for r in rows) != ['고이장례연구소', '농협상조', '디더블유']:
            problems.append(f'타상조 목록 업체 {rows}')
        p.screenshot(path=str(OUT / 'ceo-list-390.png'))
        # 행사 상세 (개인정보 없음)
        p.click('#lrows .rowb >> nth=0'); p.wait_for_selector('#pane .kv')
        txt = p.inner_text('#pane')
        for bad in ['홍길동', '홍아들', '010-0000-0000']:
            if bad in txt:
                problems.append(f'상세에 개인정보 {bad}')
        p.wait_for_timeout(300); p.screenshot(path=str(OUT / 'ceo-case-390.png'))
        p.keyboard.press('Escape')
        # 통계 · 타상조 펼치기
        p.click('[data-tab="stat"]'); p.wait_for_selector('.card')
        p.click('[data-grp="그 외 타상조"]')
        sub = p.eval_on_selector_all('.sub button span', 'els => els.map(e => e.textContent)')
        if sorted(sub) != ['고이장례연구소', '농협상조', '디더블유']:
            problems.append(f'통계 타상조 펼침 {sub}')
        p.screenshot(path=str(OUT / 'ceo-stat-390.png'), full_page=True)
        # ---- 자연어 검색 7개 ----
        cases = [
            ('이번 달 행사 정리해 줘', EXP_MONTH, None),
            ('서영우 이번 달 행사 몇 건이야?', 5, None),
            ('이번 달 현진시닝 담당자별로 정리해 줘', 4, ['서영우 2', '김철수 1', '이기현 1']),
            ('지난달보다 행사가 얼마나 늘었어?', None, None),
            ('이번 달 목함 몇 개 나갔어?', 4, None),
            ('유골함 미입력 행사만 보여 줘', 2, None),
            ('12월 1일부터 15일까지 행사 정리해 줘', EXP_RANGE, None),
        ]
        p.click('[data-tab="search"]'); p.wait_for_selector('#nlq')
        for q, n, tbl in cases:
            p.fill('#nlq', q); p.press('#nlq', 'Enter'); p.wait_for_selector('#nlr'); p.wait_for_timeout(150)
            if n is None:
                cmp = p.eval_on_selector_all('.cmp2 b', 'els => els.map(e => e.textContent)')
                if cmp != [f'{EXP_MONTH}건', '1건']:
                    problems.append(f'「{q}」 비교 {cmp}')
                continue
            got = p.inner_text('#nlr .res b')
            if got != str(n):
                problems.append(f'「{q}」 {got}건 (기대 {n}건)')
            if tbl:
                t = p.eval_on_selector_all('#nlr .tb tbody tr', 'els => els.map(e => e.cells[0].innerText + " " + e.cells[1].innerText)')
                if t != tbl:
                    problems.append(f'「{q}」 표 {t}')
        p.screenshot(path=str(OUT / 'ceo-search-390.png'), full_page=True)
        # ---- 엑셀 ----
        b64 = p.evaluate("""async () => { const C = window.dwCeo, S = C.state, t = S.today, F = {a: t.slice(0, 8) + '01', b: t, l: '이번 달', st: 'count'};
            const blob = C.xlsx(C.sheets(F)); const u8 = new Uint8Array(await blob.arrayBuffer()); let s = ''; for (const x of u8) s += String.fromCharCode(x); return btoa(s); }""")
        xf = OUT / 'ceo-test.xlsx'
        xf.write_bytes(base64.b64decode(b64))
        try:
            import openpyxl
            wb = openpyxl.load_workbook(xf)
            names = wb.sheetnames
            if names != ['요약', '서영우', '김철수', '이기현', '행사 전체', '업체별', '유골함 종류별', '일자별', '월별 비교']:
                problems.append(f'엑셀 시트 {names}')
            ws = wb['행사 전체']
            if ws.max_row != EXP_MONTH + 1 or ws['A1'].value != '행사번호' or not isinstance(ws['C2'].value, datetime.datetime) or ws['G2'].value != '부산전문':
                problems.append(f'엑셀 행사 전체 줄 {ws.max_row} · A1 {ws["A1"].value} · C2 {type(ws["C2"].value)} · G2 {ws["G2"].value}')
            tot = [r for r in wb['요약'].iter_rows(values_only=True) if len(r) > 2 and r[1] == '합계']
            if not tot or tot[0][2] != EXP_MONTH:
                problems.append(f'엑셀 요약 합계 {tot}')
            sw = wb['서영우']
            rows7 = list(sw.iter_rows(values_only=True))
            if '서영우' not in str(rows7[0][0]) or rows7[6][0] != '행사번호':
                problems.append(f'엑셀 서영우 머리 {rows7[0][0]} · {rows7[6][:3]}')
            data = [r for r in rows7[7:] if r[0] != '합계']
            if len(data) != 5 or any(r[4] != '부산전문' or r[5] != '일반 270' or r[6] != '화장' for r in data) or rows7[-1][0] != '합계':
                problems.append(f'엑셀 서영우 세부내역 {data} · 끝 {rows7[-1][:4]}')
            if sw.freeze_panes != 'A8' or not sw.auto_filter.ref:
                problems.append(f'엑셀 서영우 고정 {sw.freeze_panes} · 거르기 {sw.auto_filter.ref}')
            s5 = wb['일자별']
            if s5.max_row - 1 != T.day:
                problems.append(f'엑셀 일자별 {s5.max_row - 1}일 (기대 {T.day}일)')
            for n in names:
                for r in wb[n].iter_rows(values_only=True):
                    if any(x in ('홍길동', '홍아들', '010-0000-0000') for x in r):
                        problems.append(f'엑셀 {n} 시트에 개인정보')
        except Exception as e:  # noqa: BLE001
            problems.append(f'엑셀 열기 실패(openpyxl): {e}')
        soffice = shutil.which('soffice') or shutil.which('libreoffice')
        if soffice:
            with tempfile.TemporaryDirectory() as td:
                r = subprocess.run([soffice, '--headless', '--convert-to', 'csv', '--outdir', td, str(xf)], capture_output=True, text=True, timeout=120)
                csv = list(pathlib.Path(td).glob('*.csv'))
                if r.returncode or not csv or '합계' not in csv[0].read_text(encoding='utf-8', errors='replace'):
                    problems.append(f'엑셀 열기 실패(LibreOffice): {r.stderr.strip()[:200]}')
        # 설정 · 연동 키
        p.click('[data-tab="set"]'); p.wait_for_selector('[data-act="newkey"]')
        p.click('[data-act="newkey"]'); p.wait_for_selector('#newkey')
        if not p.inner_text('#newkey').startswith('dwk_'):
            problems.append('연동 키 표시')
        p.screenshot(path=str(OUT / 'ceo-set-390.png'), full_page=True)
        # 장례업무 첫 화면 · 왼쪽 메뉴에 「대표 행사관리」
        p.goto(BASE + 'forms/funeral.html#home'); p.wait_for_timeout(2000)
        if not p.query_selector('[data-hk="ceo"]'):
            problems.append('대표 계정 첫 화면에 「대표 행사관리」 없음')
        p.click('#dwSideBtn'); p.wait_for_timeout(300)
        if not p.query_selector('#dwSide [data-dsn="ceo"]'):
            problems.append('대표 계정 왼쪽 메뉴에 「대표 행사관리」 없음')
        ctx.close()

        # ---- 화면 크기 · 밝기 ----
        sizes = [(390, 844, 'dark'), (1440, 900, 'light')] if QUICK else [(390, 844, 'dark'), (344, 882, 'light'), (344, 882, 'dark'), (884, 1104, 'light'), (884, 1104, 'dark'), (1440, 900, 'light')]
        for w, h, sc in sizes:
            ctx, p = page(w, h, sc)
            login(p, 'seo', 'pw1111'); ceo_open(p)
            for tab in ['home', 'list', 'stat', 'search', 'set']:
                p.click(f'[data-tab="{tab}"]'); p.wait_for_timeout(250)
                if p.evaluate(HSCROLL):
                    problems.append(f'{w}x{h} {sc} {tab}: 가로 밀림')
                if tab in ('home', 'stat'):
                    p.screenshot(path=str(OUT / f'ceo-{tab}-{w}-{sc}.png'), full_page=False)
            ctx.close()

        # ---- 대표가 아닌 계정 (직원 · 다른 파트장): 대표 화면 주소로 와도 아무것도 안 보이고 바로 DW장례업무로, 메뉴 · 첫 화면에 「대표」 글자 없음 ----
        for who, pw_ in [('kim', 'pw2222'), ('lee', 'pw4444')]:
            ctx, p = page(390, 844, 'light')
            srv.calls.clear()
            login(p, who, pw_)
            p.goto(BASE + 'forms/ceo.html'); p.wait_for_timeout(2200)
            if 'ceo.html' in p.url or p.query_selector('.kp .big'):
                problems.append(f'{who}: 대표 화면 주소에 그대로 있음 {p.url}')
            if 'dw_ceo_events' in srv.calls:
                problems.append(f'{who}: 집계 함수를 부름')
            r = srv.rpc(None, 'dw_ceo_events', 'uid-' + who, {'p_from': '2026-01-01', 'p_to': '2026-12-31'}, None)
            if (r.get('data') or {}).get('ok') is not False:
                problems.append(f'{who}: 서버가 집계를 줌')
            p.goto(BASE + 'forms/funeral.html#home'); p.wait_for_timeout(1800)
            if p.query_selector('[data-hk="ceo"]'):
                problems.append(f'{who}: 첫 화면에 「대표 행사관리」')
            if p.query_selector('#dwSideBtn'):
                p.click('#dwSideBtn'); p.wait_for_timeout(300)
            if p.query_selector('[data-dsn="ceo"]') or '대표' in p.evaluate('document.body.innerText'):
                problems.append(f'{who}: 화면 · 메뉴에 「대표」 글자')
            p.screenshot(path=str(OUT / f'ceo-deny-{who}.png'))
            ctx.close()

        # ---- 로그인 안 함 → 로그인 화면으로 ----
        ctx, p = page(390, 844, 'light')
        p.goto(BASE + 'forms/ceo.html'); p.wait_for_timeout(800)
        if not p.url.rstrip('/').endswith('/forms') and 'ceo.html' in p.url:
            problems.append(f'로그인 안 함: 그대로 {p.url}')
        ctx.close()
        b.close()
    for e in errs:
        problems.append('페이지 오류: ' + e)
    if problems:
        print('대표 화면 점검 실패:\n  ' + '\n  '.join(problems))
        sys.exit(1)
    print('대표 행사관리 점검 통과 (이번 달 %d건 · 자연어 7개 · 엑셀 9시트 · 화면 %d가지)' % (EXP_MONTH, 1 + (2 if QUICK else 6)))


if __name__ == '__main__':
    main()
