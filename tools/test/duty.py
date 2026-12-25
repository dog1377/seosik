"""휴무표 점검 (2026.12.25) — 「휴무 및 발인확인자」 양식 글(출발~복귀 · 밑줄 = 확정 · 지난달 출발 · 다음 달 복귀) · A4 그림 · 서영우 계정에만 보이는지.

    python3 tools/test/duty.py            (tools/test/run.sh 가 웹서버를 띄우고 부름)
"""
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mock_server import Srv, wire  # noqa: E402

BASE = os.environ.get('DW_BASE', 'http://127.0.0.1:8765/')
MOCK = (HERE / 'mock_supabase.js').read_text(encoding='utf-8')
bad = []


def want(name, got, exp):
    if got != exp:
        bad.append(f'{name}: {got!r} (기대 {exp!r})')


def main():
    srv = Srv()
    srv.add_user('seo', 'pw1111', leader=True, name='서영우')
    srv.add_user('lee', 'pw4444', leader=True, name='이기현')
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for who, pw_, ok in (('seo', 'pw1111', True), ('lee', 'pw4444', False)):
            ctx = b.new_context(viewport={'width': 1440, 'height': 900}, service_workers='block')
            ctx.route('https://**/*', lambda r: r.abort())
            wire(ctx, srv, MOCK)
            p = ctx.new_page()
            errs = []
            p.on('pageerror', lambda e: errs.append(str(e)))
            p.goto(BASE + 'forms/funeral.html')
            p.wait_for_selector('#gtId')
            p.fill('#gtId', who); p.fill('#gtPw', pw_); p.click('#gtGo')
            p.wait_for_function("typeof burialLater==='function' && !document.documentElement.classList.contains('dw-gated')", timeout=15000)
            p.wait_for_timeout(1200)
            want(who + ' 휴무 보임', p.evaluate('dwDutyOk()'), ok)
            p.evaluate("setTab('duty')")
            p.wait_for_timeout(1500)
            want(who + ' 휴무 화면', p.evaluate('db.tab'), 'duty' if ok else 'list')
            want(who + ' 휴무 메뉴', p.evaluate("[...document.querySelectorAll('[data-dsn=duty],[data-dws=duty],[data-hk=duty],[data-nav=duty]')].some(e=>e.offsetParent)"), ok)
            if ok:
                f = next(x for x in p.frames if x != p.main_frame and x.evaluate("typeof kkState==='function'"))
                got = f.evaluate("""()=>{ const s=kkState(), B=(sid,dep,len,auto,x)=>Object.assign({id:sid+dep,sid,dep,len,auto},x);
                  s.staff=['가','나','다'].map(n=>({id:n,name:n,mode:'split',trainee:false,noCheck:false,region:'busan'}));
                  s.breaks=[B('가','2026-11-29',4,false,{long:true,memo:'예비군'}),B('나','2026-12-05',2,true),B('다','2026-12-05',2,false),B('가','2026-12-29',2,true)];
                  s.wishes=[{id:'w',sid:'나',dep:'2026-12-15',len:2,pri:'',at:1}]; s.checks={'2026-12-01':{A:{sid:'가'},B:{sid:'나'}}}; goMonth('2026-12');
                  const c=[...document.querySelectorAll('.hf-c')], t=e=>e.innerText.replace(/\\s+/g,' ').trim(), d=n=>document.querySelector('.hf-c[data-date="2026-12-'+n+'"]');
                  return [document.body.classList.contains('cv-cal'), c.length, t(c[0]), t(d('01')), [...d('05').querySelectorAll('.hf-it')].map(e=>t(e)+(e.classList.contains('fix')?'_':'')), t(d('29').querySelector('.hf-it')), t(d('15').querySelector('.hf-it'))]; }""")
                want('휴무표 글', got, [True, 35, '11/29 휴무출발 가 29~04(예비군)', '1 발인확인자 A: 가 B: 나', ['다 5~8_', '나 5~8'], '가 29~01', '희망 나 15~18'])
                f.click('#hfOut')
                f.wait_for_selector('#shPages img', timeout=10000)
                want('A4 그림', f.evaluate("(async()=>{const i=document.querySelector('#shPages img');await i.decode();return [document.querySelectorAll('#shPages img').length,i.naturalWidth,i.naturalHeight]})()"), [1, 2246, 1588])
                f.click('#shClose')
            if errs:
                bad.append(f'{who} 페이지 오류: {errs[:2]}')
            ctx.close()
        b.close()
    if bad:
        print('휴무표 점검 실패'); [print(' -', x) for x in bad]; sys.exit(1)
    print('휴무표 점검 통과')


if __name__ == '__main__':
    main()
