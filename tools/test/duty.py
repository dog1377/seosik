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
                # 규칙 2가지 고정 · 「가」 휴무 때 「나」 발인확인 최소 1번 · 카톡 문구 (2026.12.25)
                r = f.evaluate("""()=>{ const s=kkState(); s.staff=[...'가나다라마바사아자차카타'].map((n,i)=>({id:n,name:n,mode:i%4===3?'joined':'split',trainee:false,noCheck:false,region:'busan'}));
                  s.pairs=[]; s.wishes=[]; s.covers=[{id:'c',off:'가',by:'나'}]; let miss=0, len=0, empty=0, refill=0; const M=['2026-12','2027-01','2027-02'];
                  for(let i=0;i<12;i++){ s.breaks=[]; s.checks={}; goMonth(M[i%3]); autoBreaks(); autoChecks(false);
                    const bad=()=>s.breaks.filter(b=>b.sid==='가'&&bOffDays(b).some(d=>d.slice(0,7)===cur)).filter(b=>!coverMet(s.covers[0],b,coverAt)).length;
                    miss+=bad(); len+=s.breaks.filter(b=>b.len!==2&&b.len!==4).length; empty+=monthDates().filter(d=>!getChk(d,'A')||!getChk(d,'B')).length;
                    const g=s.breaks.find(b=>b.sid==='가'); bOffDays(g).forEach(d=>['A','B'].forEach(k=>{ const c=getChk(d,k); if(c&&c.sid==='나') setChk(d,k,{sid:s.staff.find(x=>x.id!=='나'&&canSlot(buildIndex(s.breaks),x.id,d,k)&&!['A','B'].some(q=>getChk(d,q).sid===x.id)).id,fixed:false}); }));
                    afterBreakChange(); refill+=bad(); }
                  /* 긴휴무 1번이면 끝 · 단일휴무는 2번 (반대쪽을 직접 넣어 둔 사람 · 긴휴무 뒤 단일 희망도) */
                  s.breaks=[{id:'m1',sid:'나',dep:cur+'-03',len:4,auto:false},{id:'m2',sid:'라',dep:cur+'-05',len:2,auto:false}]; s.wishes=[{id:'q',sid:'나',dep:cur+'-19',len:2,pri:'',at:1}]; autoBreaks();
                  len+=s.staff.filter(x=>x.id!=='나').filter(x=>{ const L=s.breaks.filter(b=>b.sid===x.id&&bMonth(b)===cur).map(b=>b.len).join(); return L!==(x.id!=='라'&&x.mode==='joined'?'4':'2,2'); }).length + (s.breaks.filter(b=>b.sid==='나').map(b=>b.len).join()==='4'?0:1) + (/긴휴무/.test(s.wishes[0].fail)?0:1);
                  autoChecks(false); renderAll(); const T=ctText().split('\\n'), n=monthDates().length*2, sum=T.slice(2).reduce((t,l)=>t+Number(/총 (\\d+)개/.exec(l)[1]),0);
                  const old=normalize({staff:[{id:'x',name:'이대홍'},{id:'y',name:'정현철'}],settings:{splitLen:3,joinLen:5,splitCount:1,useJoin:false}});
                  return [miss,len,empty,refill,T[0],T.length,sum===n,wLenOpts('가').match(/>[^<]+</g).map(x=>x.slice(1,-1)).join(),[old.settings.splitLen,old.settings.splitCount,old.settings.joinLen,old.settings.joinCount,old.settings.useJoin].join(),old.covers.map(c=>c.off+c.by).join()]; }""")
                want('규칙 · 꼭 설 사람 · 횟수', r, [0, 0, 0, 0, '[2월 발인확인자 횟수]', 14, True, '단일휴무 2일,긴휴무 4일', '2,2,4,1,true', 'xy'])
            if errs:
                bad.append(f'{who} 페이지 오류: {errs[:2]}')
            ctx.close()
        b.close()
    if bad:
        print('휴무표 점검 실패'); [print(' -', x) for x in bad]; sys.exit(1)
    print('휴무표 점검 통과')


if __name__ == '__main__':
    main()
