"""열 때 · 돌아올 때 늘 최신 점검 (2026.12.19, src/fresh.html)
  ① 같은 창에서 다시 불러오면 보던 화면 그대로
  ② 10분 넘게 안 보다 앱을 열면 첫 화면(홈) · 종결된 행사는 지금 행사에서 빠짐
  ③ 켜 둔 채 10분 안에 돌아오면 그대로, 10분 넘으면 홈으로 새로고침 · 뒤로 칸 되감음
  ④ 새 버전이 있으면 보던 화면 그대로 새로고침, 한 버전에 한 번만
  ⑤ 서식 첫 화면 · 회사 서류에서 10분 넘으면 장례업무 첫 화면
  ⑥ PC 도 새 창으로 열면 첫 화면

    python3 tools/test/fresh.py            (tools/test/run.sh 가 웹서버를 띄우고 부름)
"""
import json
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mock_server import Srv, wire  # noqa: E402

BASE = os.environ.get('DW_BASE', 'http://127.0.0.1:8765/')
MOCK = (HERE / 'mock_supabase.js').read_text(encoding='utf-8')
MIN = 60 * 1000
VIS = """(()=>{ if(window.__visHook) return; window.__visHook=1; window.__vis='visible';
  Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>window.__vis});
  Object.defineProperty(document,'hidden',{configurable:true,get:()=>window.__vis==='hidden'}); })()"""


def away(p, ms):
    """화면을 숨겼다가 ms 뒤에 다시 보이게 (시계를 앞으로 돌림)"""
    p.evaluate(VIS)
    p.evaluate("window.__vis='hidden'; document.dispatchEvent(new Event('visibilitychange'))")
    p.evaluate(f"(()=>{{ const n=Date.now.bind(Date), o={ms}; Date.now=()=>n()+o; try{{ localStorage.setItem('dw-last-act', String(Date.now())); }}catch(e){{}} }})()")
    p.evaluate("window.__vis='visible'; document.dispatchEvent(new Event('visibilitychange'))")


def main():
    srv = Srv()
    srv.add_user('seo', 'pw1111', leader=True, name='서영우')
    bad = []

    def want(name, got, exp):
        if got != exp:
            bad.append(f'{name}: {got!r} (기대 {exp!r})')

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        phone = dict(pw.devices['Pixel 5'])
        ctx = b.new_context(**phone, service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('mf.installDismissed','1');localStorage.setItem('funeral-installDismissed','1')}catch(e){}")
        ctx.route('https://**/*', lambda r: r.abort())
        wire(ctx, srv, MOCK)
        p = ctx.new_page()
        errs = []
        p.on('pageerror', lambda e: errs.append(str(e)))

        def ready():
            p.wait_for_function("typeof setTab==='function' && !document.documentElement.classList.contains('dw-gated')", timeout=15000)
            p.wait_for_timeout(700)

        p.goto(BASE + 'forms/funeral.html')
        p.wait_for_selector('#gtId')
        p.fill('#gtId', 'seo'); p.fill('#gtPw', 'pw1111'); p.click('#gtGo')
        ready()
        want('로그인 뒤 첫 화면', p.evaluate('db.tab'), 'home')
        ids = p.evaluate("""(()=>{ const co=db.companies.find(x=>x.name==='디더블유');
          startCase(co.id); const a=curCase(); Object.assign(a.f,{eventNo:'7',place:'부산전문 3호',name:'이열린'}); a.updated=Date.now()-5000;
          startCase(co.id); const c=curCase(); Object.assign(c.f,{eventNo:'8',place:'동래봉생 1호',name:'김종결'}); c.closed=Date.now(); c.updated=Date.now();
          db.cur=c.id; save(); setTab('settle'); return [a.id,c.id]; })()""")
        p.wait_for_timeout(300)

        # ① 같은 창에서 다시 불러오기 → 그대로
        p.reload(); ready()
        want('① 다시 불러오기 화면', p.evaluate('db.tab'), 'settle')
        want('① 지금 행사', p.evaluate('db.cur'), ids[1])

        # ② 10분 넘게 안 보다 열기 → 홈, 종결 행사 빠짐
        want('② 이 창 표시 남음', p.evaluate("sessionStorage.getItem('dw-landed')"), '1')
        p.goto(BASE + 'forms/version.json')   # 앱 밖 페이지에서 시계를 돌려 둠 (앱 페이지는 떠날 때 dw-seen 을 지금으로 적음)
        p.evaluate(f"localStorage.setItem('dw-seen', String(Date.now()-{11 * MIN}))")
        p.goto(BASE + 'forms/funeral.html#settle'); ready()
        want('② 10분 뒤 열기 화면', p.evaluate('db.tab'), 'home')
        want('② 종결 행사 빠짐', p.evaluate('db.cur'), ids[0])

        # ③ 켜 둔 채 돌아오기
        p.evaluate("setTab('list'); setTab('settle'); window.__keep=1")
        p.wait_for_timeout(300)
        want('③ 뒤로 칸 쌓임', p.evaluate('(history.state||{}).d||0') > 0, True)
        away(p, 3 * MIN)
        p.wait_for_timeout(1500)
        want('③ 3분 뒤 그대로', p.evaluate('[db.tab, window.__keep]'), ['settle', 1])
        with p.expect_navigation(timeout=10000):
            away(p, 11 * MIN)
        ready()
        want('③ 11분 뒤 홈', p.evaluate('db.tab'), 'home')
        want('③ 새로 불러옴', p.evaluate('window.__keep||0'), 0)
        want('③ 뒤로 칸 처음', p.evaluate('(history.state||{}).d||0'), 0)
        want('③ 주소', p.evaluate('location.pathname.split("/").pop()+location.hash'), 'funeral.html')

        # ④ 새 버전 → 보던 화면 그대로 새로고침, 한 번만
        p.evaluate("setTab('list'); window.__keep=1")
        ctx.route('**/forms/version.json*', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps({'version': '9999.01.01-1'})))
        with p.expect_navigation(timeout=10000):
            away(p, 1 * MIN)
        ready()
        want('④ 새 버전 새로고침', p.evaluate('window.__keep||0'), 0)
        want('④ 보던 화면', p.evaluate('db.tab'), 'list')
        want('④ 한 번 표시', p.evaluate("sessionStorage.getItem('dw-upd-for')"), '9999.01.01-1')
        p.evaluate('window.__keep=1')
        away(p, 1 * MIN)
        p.wait_for_timeout(2500)
        want('④ 두 번째는 그대로', p.evaluate('window.__keep||0'), 1)
        ctx.unroute('**/forms/version.json*')

        # ⑤ 서식 첫 화면 · 회사 서류 → 10분 넘으면 장례업무 첫 화면
        p.evaluate("sessionStorage.setItem('mf.tabS','board')")
        p.goto(BASE + 'forms/#board')
        p.wait_for_function("typeof showTab==='function' && !document.documentElement.classList.contains('dw-gated')", timeout=15000)
        p.wait_for_timeout(800)
        want('⑤ 게시판 열림', p.evaluate("location.pathname.endsWith('/forms/') || location.pathname.endsWith('index.html')"), True)
        with p.expect_navigation(timeout=10000):
            away(p, 11 * MIN)
        ready()
        want('⑤ 서식 → 장례업무 홈', p.evaluate("[location.pathname.split('/').pop(), db.tab]"), ['funeral.html', 'home'])
        p.goto(BASE + 'forms/version.json')   # 앱 밖 페이지에서 시계를 돌려 둠 (앱 페이지는 떠날 때 dw-seen 을 지금으로 적음)
        p.evaluate(f"localStorage.setItem('dw-seen', String(Date.now()-{11 * MIN}))")
        p.goto(BASE + 'forms/admin.html')
        ready()
        want('⑤ 회사 서류 → 장례업무 홈', p.evaluate("[location.pathname.split('/').pop(), db.tab]"), ['funeral.html', 'home'])
        ctx.close()

        # ⑥ PC: 새 창으로 열면 첫 화면, 같은 창은 그대로
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, service_workers='block')
        ctx.route('https://**/*', lambda r: r.abort())
        wire(ctx, srv, MOCK)
        p = ctx.new_page()
        p.on('pageerror', lambda e: errs.append(str(e)))
        p.goto(BASE + 'forms/funeral.html')
        p.wait_for_selector('#gtId')
        p.fill('#gtId', 'seo'); p.fill('#gtPw', 'pw1111'); p.click('#gtGo')
        ready()
        want('⑥ PC 로그인 뒤', p.evaluate('db.tab'), 'home')
        p.evaluate("setTab('list')"); p.wait_for_timeout(300)
        p.reload(); ready()
        want('⑥ PC 다시 불러오기', p.evaluate('db.tab'), 'list')
        p2 = ctx.new_page()
        p2.on('pageerror', lambda e: errs.append(str(e)))
        p2.goto(BASE + 'forms/funeral.html')
        p2.wait_for_function("typeof setTab==='function' && !document.documentElement.classList.contains('dw-gated')", timeout=15000)
        p2.wait_for_timeout(700)
        want('⑥ PC 새 창', p2.evaluate('db.tab'), 'home')
        ctx.close()
        b.close()

    if errs:
        bad.append('페이지 오류: ' + ' | '.join(errs[:5]))
    if bad:
        print('열 때 늘 최신 점검 실패:')
        for x in bad:
            print(' -', x)
        sys.exit(1)
    print('열 때 늘 최신 점검 통과')


if __name__ == '__main__':
    main()
