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
                want('긴휴무 빨간 글씨', f.evaluate("()=>{ const s=kkState(), k=JSON.stringify(s.breaks); s.breaks.push({id:'j',sid:'나',dep:'2026-12-19',len:4,auto:true}); renderAll(); const a=[...document.querySelectorAll('.hf-it.join')].map(e=>e.innerText.replace(/\\s+/g,' ').trim()+getComputedStyle(e).color); s.breaks=JSON.parse(k); renderAll(); return a; }"), ['나 19~24rgb(184, 0, 0)'])
                want('수습 휴무', f.evaluate("()=>{ const s=kkState(), k=JSON.stringify(s); s.staff.push({id:'수',name:'하정훈',mode:'split',trainee:true,noCheck:false,region:'busan'}); s.breaks.push({id:'t1',sid:'수',dep:'2026-12-07',len:1,day:true,auto:false},{id:'t2',sid:'수',dep:'2026-12-20',len:2,auto:false}); renderAll(); const a=[...document.querySelectorAll('.hf-it.trn')].map(e=>e.closest('[data-date]').dataset.date.slice(8)+' '+e.innerText.replace(/\\s+/g,' ').trim()+getComputedStyle(e).color+(getComputedStyle(e).textDecorationLine==='none'?'':'밑줄')); Object.assign(s,JSON.parse(k)); renderAll(); return a; }"), ['07 하정훈 휴무rgb(106, 27, 154)','21 하정훈 휴무rgb(106, 27, 154)','22 하정훈 휴무rgb(106, 27, 154)'])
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
                # 이대홍(가) 휴무마다 정현철(나) A: 이미 B 로 잡힌 자동 당직이 있어도 A 로 바뀜 · B 만 서면 경고 (2026.12.25)
                r = f.evaluate("""()=>{ const s=kkState(); s.staff=[...'가나다라마바사아'].map(n=>({id:n,name:n,mode:'split',trainee:false,noCheck:false,region:'busan'})); s.pairs=[]; s.wishes=[]; s.covers=[{id:'c',off:'가',by:'나'}]; goMonth('2027-01');
                  s.breaks=[{id:'x',sid:'가',dep:'2027-01-05',len:2,auto:false},{id:'y',sid:'가',dep:'2027-01-19',len:2,auto:false}]; let bad=0;
                  for(let i=0;i<20;i++){ s.checks={}; ['06','07','20','21'].forEach(d=>{ s.checks['2027-01-'+d]={A:{sid:'다',fixed:false},B:{sid:'나',fixed:false}}; }); autoChecks(true);
                    if(!['06','07'].some(d=>getChk('2027-01-'+d,'A').sid==='나')||!['20','21'].some(d=>getChk('2027-01-'+d,'A').sid==='나')) bad++;
                    if(monthDates().some(d=>!getChk(d,'A')||!getChk(d,'B')||getChk(d,'A').sid===getChk(d,'B').sid)) bad++; }
                  s.checks={'2027-01-06':{A:{sid:'다',fixed:true},B:{sid:'나',fixed:true}},'2027-01-07':{A:{sid:'다',fixed:true},B:{sid:'라',fixed:true}}};
                  return [bad, computeWarnings().filter(w=>/나 발인확인 A가 없음/.test(w.t)).length]; }""")
                want('이대홍 휴무 때 정현철 A', r, [0, 2])
                # 임의배정 (2026.12.25): 모두 규칙대로 배정 · 순위대로 · 「이대로 쓰기」 전에는 그대로 · 생략
                r = f.evaluate("""()=>{ const s=kkState(); let bad=0, quota=0, empty=0, same=0, slow=0, n=0;
                  const mk=(k)=>Array.from({length:k},(_,i)=>({id:'p'+i,name:'직원'+i,mode:i%4===3?'joined':'split',trainee:i===k-1,noCheck:false,region:[1,6,7].includes(i)?'ulsan':'busan'}));
                  for(const k of [9,13,17,20]) for(let z=0;z<3;z++){ s.staff=mk(k); s.pairs=[{a:'p0',b:'p1'}]; s.covers=[{id:'c',off:'p2',by:'p5'}]; s.checks={}; s.breaks=[]; s.wishes=[]; goMonth(['2027-01','2027-02','2027-03'][z]);
                    s.breaks=[{id:'f',sid:'p4',dep:cur+'-11',len:2,auto:false}];
                    s.wishes=Array.from({length:6},(_,i)=>({id:'w'+i,sid:'p'+i,dep:cur+'-'+(i<5?'11':'19'),len:i===3?4:2,pri:'',at:i}));
                    const b0=JSON.stringify(s), t0=Date.now(); rnOpen(); const R=rnMake(); slow=Math.max(slow,Date.now()-t0); if(JSON.stringify(s)!==b0) same++;
                    s.breaks=R.breaks; s.wishes=R.wishes; s.checks=R.checks; n++;
                    const idx=buildIndex(s.breaks); s.breaks.filter(b=>b.auto).forEach(b=>{ const o=s.breaks.filter(x=>x!==b); if(wishBlock(b,o,buildIndex(o),staffById(b.sid))) bad++; });
                    if(monthDates().some(d=>info(idx,d).off.length>3)) bad++;
                    s.staff.forEach(x=>{ const L=s.breaks.filter(b=>b.sid===x.id).map(b=>b.len).sort().join(); if(x.trainee?L!=='':(L!=='2,2'&&L!=='4')) quota++; });
                    empty+=R.empty+R.unplaced.length+computeWarnings().length; const dp={}; s.breaks.forEach(b=>{ dp[b.dep]=(dp[b.dep]||0)+1; }); if(Object.values(dp).some(v=>v<2||v>3)) bad++;
                    const U=s.breaks.filter(b=>['p1','p6','p7'].includes(b.sid)); U.forEach((a,i)=>U.slice(i+1).forEach(b=>{ if(a.sid!==b.sid){ const o=new Set(bOffDays(a)); if(bOffDays(b).some(d=>o.has(d))) bad++; } })); }
                  /* 같은 날 희망 5명 · 하루 3명까지: 순위 3 · 1 · 4 → 그 셋이 들어감 */
                  s.staff=mk(12); s.pairs=[]; s.covers=[]; s.breaks=[]; s.checks={}; s.wishes=[0,1,2,4,5].map(i=>({id:'w'+i,sid:'p'+i,dep:cur+'-11',len:2,pri:'',at:i})); goMonth('2027-01');
                  s.wishes.forEach(w=>{ w.dep=cur+'-11'; }); rnOpen();
                  const T=RN.groups.map(g=>g.ws.length+'/'+g.max).join(); ['w5','w1','w2'].forEach(rnTap); let ok=0; for(let i=0;i<4;i++){ const R=rnMake(); if(R.breaks.filter(b=>b.wishId).map(b=>b.wishId).sort().join()==='w1,w2,w5') ok++; }
                  rnTap('w5'); const re=JSON.stringify(RN.rank); s.wishes[4].pri=1; s.wishes[0].pri=2; rnOpen(); const pre=JSON.stringify(RN.rank); rnClose();
                  return [n,bad,quota,empty,same,T,ok,re,pre,slow<8000,slow]; }""")
                # 순위 밀린 희망 → 한 명만 가는 날(직접 넣은 5일 · 희망 23일)에 끼움
                r2 = f.evaluate("""()=>{ const s=kkState(), k0=JSON.stringify(s); let ok=0; s.staff=[0,1,2,3,4,5,6,7,8,9].map(i=>({id:'p'+i,name:'직원'+i,mode:'split',trainee:false,noCheck:false,region:'busan'})); s.pairs=[]; s.covers=[]; s.checks={}; goMonth('2027-01');
                  s.breaks=[{id:'f',sid:'p9',dep:'2027-01-05',len:2,auto:false}]; s.wishes=[0,1,2,3,4].map(i=>({id:'w'+i,sid:'p'+i,dep:'2027-01-13',len:2,pri:i+1,at:i})).concat([{id:'w9',sid:'p8',dep:'2027-01-23',len:2,pri:'',at:9}]);
                  for(let i=0;i<10;i++){ rnOpen(); const R=rnMake(), n=d=>R.breaks.filter(b=>b.dep==='2027-01-'+d).length; if(!R.lonely.length && n('13')===3 && n('05')>1 && n('23')>1 && ['p3','p4'].every(p=>R.breaks.some(b=>b.sid===p&&['2027-01-05','2027-01-23'].includes(b.dep)))) ok++; } rnClose(); Object.assign(s,JSON.parse(k0)); renderAll(); return ok; }""")
                # 울산 직원끼리: 같은 날 희망 → 순위 앞사람만 · 겹치게 직접 넣으면 경고 · 부산 직원은 상관없음
                r3 = f.evaluate("""()=>{ const s=kkState(), k0=JSON.stringify(s), out=[]; s.staff=[0,1,2,3,4,5,6,7,8,9].map(i=>({id:'p'+i,name:'직원'+i,mode:'split',trainee:false,noCheck:false,region:i<3?'ulsan':'busan'})); s.pairs=[]; s.covers=[]; s.checks={}; s.breaks=[]; goMonth('2027-01');
                  s.wishes=[0,1,5].map(i=>({id:'w'+i,sid:'p'+i,dep:'2027-01-13',len:2,pri:i===1?1:i===0?2:'',at:i})); let ok=0, tight=0;
                  for(let i=0;i<10;i++){ rnOpen(); const R=rnMake(), g=R.breaks.filter(b=>b.wishId).map(b=>b.sid).sort().join(); if(g==='p1,p5' && /울산 직원끼리/.test(R.wishes[0].fail) && !R.unplaced.length && !R.lonely.length) ok++; tight+=R.breaks.reduce((a,b)=>{ const u=s.breaks; return a+ulsanTight(b,R.breaks); },0)/2; }
                  rnClose(); s.wishes=[]; s.breaks=[{id:'a',sid:'p0',dep:'2027-01-05',len:2},{id:'b',sid:'p1',dep:'2027-01-05',len:2},{id:'c',sid:'p5',dep:'2027-01-05',len:2}];
                  const w=computeWarnings().filter(x=>/울산 직원끼리/.test(x.t)).length; Object.assign(s,JSON.parse(k0)); renderAll(); return [ok,w,tight]; }""")
                print('  울산 복귀 전날 저녁 겹침(10번 합계):', r3.pop()); want('울산 직원끼리', r3, [10, 1])
                print('  임의배정 가장 오래 걸린 시간(ms):', r.pop())
                want('밀린 희망 끼우기', r2, 10)
                want('임의배정', r, [12, 0, 0, 0, 0, '5/3', 4, '{"w1":1,"w2":2}', '{"w0":2,"w5":1}', True])
                f.evaluate("()=>{ const s=kkState(); s.wishes.forEach(w=>{ w.pri=''; }); s.wishes.push({id:'wt',sid:'p11',dep:cur+'-12',len:1,day:true,pri:'',at:9}); renderAll(); }")
                f.click('#autoAll')
                for i in (4, 1, 0): f.click(f'#rnBody .rn-w >> nth={i}')
                p.wait_for_timeout(200); p.screenshot(path=str(HERE / 'out' / 'duty-rn1.png'))
                f.click('[data-rna=rank]'); f.wait_for_selector('[data-rna=use]', timeout=20000)
                want('이대로 쓰기 전', f.evaluate('kkState().breaks.length'), 0)
                p.screenshot(path=str(HERE / 'out' / 'duty-rn2.png'))
                f.click('[data-rna=use]')
                # 못 넣은 희망(수습 포함)은 다른 날로 들어가고 휴무표 · 근무표 · 목록에 희망으로 안 남음
                want('희망 안 띄움', f.evaluate("[hfCells(true).flatMap?JSON.stringify(hfCells(true)).includes('\"pend\":true'):null, document.querySelectorAll('.hf-it.pend').length, kkState().wishes.filter(w=>!wishGranted(w)).length, kkState().wishes.filter(wishOpen).length, kkState().breaks.filter(b=>b.sid==='p11').length]"), [False, 0, 3, 0, 1])
                want('이대로 쓰기', f.evaluate("[kkState().breaks.filter(b=>b.wishId).map(b=>b.sid).sort().join(), new Set(kkState().breaks.map(b=>b.sid)).size, document.querySelector('#ctBg').classList.contains('show')]"), ['p0,p1,p5', 12, True])
            if errs:
                bad.append(f'{who} 페이지 오류: {errs[:2]}')
            ctx.close()
        b.close()
    if bad:
        print('휴무표 점검 실패'); [print(' -', x) for x in bad]; sys.exit(1)
    print('휴무표 점검 통과')


if __name__ == '__main__':
    main()
