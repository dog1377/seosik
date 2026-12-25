"""돈 계산 검산 — 고친 뒤 반드시 이 값이 그대로 나와야 함 (03_정산_봉투_수당_규칙.md 의 검산 예시).

    python3 tools/test/money.py            (tools/test/run.sh 가 웹서버를 띄우고 부름)

빌드된 forms/funeral.html 을 브라우저로 열어 실제 계산 함수(settleCalc · caseEnvelope · commText · rcptForms)를 부른다.
하나라도 다르면 실패(종료 코드 1).
"""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get('DW_BASE', 'http://127.0.0.1:8765/')

SETUP = r"""(()=>{
 const co=n=>db.companies.find(x=>x.name===n).id; rules().mgrName='이승구실장';
 startCase(co('현진시닝')); let c=curCase(), s=S(c);
 Object.assign(c.f,{eventNo:'1',place:'부산착한 VIP2호',name:'홍길동',depart:'2026-10-10T07:00',collect:'257.5',customer:'서재원',company:'넥센타이어',helper:'김정단',helperHours:'50',vehType:'버스 리무진',vehCo:'한맥장의차',mournBrand:'한맥',burial:'창원상복-부산추모(벽식)'});
 Object.assign(s,{pay:'현금',altarAmt:'100',altarPay:'현금',urnAsk:'yes',urnCollect:'90',urnCost:'25',urnDisc:'5',urnPay:'현금',urnType:'봉분골드천향',
   extras:[{id:'e1',text:'남상복 6세트 추가',amt:'30',pay:'현금'},{id:'e2',text:'여상복 4벌 추가',amt:'12',pay:'현금'}],flower:'경북 5만원',flowerPay:'월말 법카결제',flowerSale:'30',flowerSalePay:'현금',trib:'영호 5만원',tribPay:'월말 법카결제',
   hall:'10',burialAmt:'300',burialType:'tree',burialSea:'no',chodo:'5',kit:'3',lunch:'6'});
 const c1=c;
 startCase(co('디더블유')); c=curCase(); s=S(c);
 Object.assign(c.f,{eventNo:'3',place:'창원한마음',depart:'2026-10-12T07:00',collect:'389'});
 Object.assign(s,{pay:'카드',altarAmt:'30',altarPay:'현금',urnAsk:'yes',urnCollect:'120',urnCost:'36',urnPay:'카드',extras:[{id:'e3',text:'도우미 6시간 추가',amt:'12',pay:'카드'}],flower:'삼미 5만원',flowerPay:'월말 법카결제'});
 const c2=c;
 startCase(co('디더블유')); c=curCase(); s=S(c);
 Object.assign(c.f,{eventNo:'5',place:'김해복음',depart:'2026-10-14T07:00',collect:'300'}); Object.assign(s,{pay:'현금',altarAmt:'24',altarPay:'현금'});
 const before3=settleCalc(c).sendWon;
 s.carry=[{id:'r1',from:c2.id,label:caseTag(c2),won:settleCalc(c2).sendWon}];
 save();
 const v=caseEnvelope(c1);   // 원 단위
 setBType(S(c1),'sea'); const sea=caseEnvelope(c1); setBType(S(c1),'tree'); caseEnvelope(c1);
 const line=(k)=>(commText(c1).split('\n').find(l=>l.startsWith(k+' :'))||''), tot=()=>(commText(c1).match(/총계 : .*/)||[''])[0];
 const bt={tree:[line('수목장'),tot()]}; setBType(S(c1),'sea'); bt.sea=[line('바다장'),tot()]; setBType(S(c1),'ossuary'); bt.oss=[line('납골'),tot()];
 delete S(c1).burialType; S(c1).burialSea='no'; bt.oldNo=[line('수목장'),line('바다장'),line('납골'),tot()]; S(c1).burialSea='yes'; bt.oldYes=[line('바다장'),tot()];
 setBType(S(c1),'tree'); caseEnvelope(c1);
 return {ex1:settleCalc(c1).sendWon, ex2:settleCalc(c2).sendWon, tag2:caseTag(c2), ex3before:before3, ex3:settleCalc(c).sendWon,
   part:v.part, mgr:v.manager, seaBur:[sea.partBurial,sea.managerBurial],
   comm:(commText(c1).match(/총계 : .*/)||[''])[0], bt, rc:rcptForms(c1).map(f=>f.text).join('\n'), t1:settleText(c1),
   altar:(()=>{ startCase(co('디더블유')); const a=curCase(); Object.assign(a.f,{collect:'300',altar:'20'}); Object.assign(S(a),{pay:'현금'});   // 제단공제 20 · 2026.10.29 법인카드결제
     const ded=settleCalc(a).sendWon; a.f.altarCard=true; const card=settleCalc(a).sendWon, txt=vals(a)['제단공제'], band=(bandOut(a).match(/제단공제 : .*/)||[''])[0]; a.f.altarCard=false; return [ded,card,txt,band]; })(),
   goiDed:(()=>{ startCase(co('고이장례연구소')); const g=curCase(); g.f.collect='300'; S(g).pay='현금';   // 2026.11.14 고이 공제 · 추가 항목 「할인」도 뺌
     g.deductions=[{id:'d1',text:'헌화30송이 5만원공제'},{id:'d2',text:'장례식장 할인 10만원'},{id:'d3',text:'도우미 6시간 추가 120,000원'}];
     return [collectNetWon(g), settleCalc(g).sendWon, dedAmtText(g,g.deductions[1])]; })(),
   goiCert:(()=>{ startCase(co('고이장례연구소')); const g=curCase(); g.f.collect='300'; S(g).pay='현금';   // 2026.11.14 이행완료확인서 = 기존 납입금 + 할인 금액 공제
     Object.assign(g.f,{paidAsk:'yes',paid:'1',discAsk:'yes',certDisc:'10'}); g.deductions=[{id:'d1',text:'헌화30송이 5만원공제'}];
     const r=[vals(g)['공제항목'], collectNetWon(g)];
     g.f.discAsk='no'; r.push(vals(g)['공제항목'].split('\n')[0], collectNetWon(g)); g.f.discAsk='yes';
     g.deductions.push({id:'d2',text:'이행완료확인서 11만원 공제'}); r.push(collectNetWon(g)); return r; })(),
   goiBand:(()=>{ startCase(co('고이장례연구소')); const g=curCase();   // 2026.11.24 상품 289 자동 · 이행완료확인서(기납입 1 + 할인 10) · 밴드 납입 · 잔액 · 수금액
     g.f.product='2026 가족장 289'; goiAutoCollect(g); S(g).pay='현금'; Object.assign(g.f,{certAsk:'yes',paid:'1',certDisc:'10'}); g.deductions=[{id:'d1',text:'헌화30송이 5만원공제'}];
     const v=vals(g), r=[g.f.collect, v['납입'], v['잔액'], v['수금액'], vals(g)['공제항목'], settleCalc(g).sendWon];
     g.f.certAsk='no'; g.f.paid=''; g.f.certDisc=''; const v2=vals(g); r.push(v2['납입'], v2['잔액'], v2['수금액']);
     r.push(prodWon('289 4일장'), prodWon('2026 가족장'), prodWon('삼성전기 270 일반형'));
     g.f.collect='300'; delete g.f.collectAuto; g.f.product='2026 가족장 320'; r.push(goiAutoCollect(g), g.f.collect); return r; })(),
   basket:(()=>{ startCase(co('디더블유')); const b=curCase();   // 2026.11.24 꽃바구니 줄 · 입관꽃장식 제공
     Object.assign(b.f,{eventNo:'9',place:'양산농협 VIP1호',depart:'2026-11-20T07:00',collect:'250',helper:'김정단',helperHours:'20',vehType:'버스 리무진',vehCo:'한맥장의차',mournBrand:'한맥',burial:'진주화장-양산선영(평장)'});
     Object.assign(S(b),{pay:'현금',altarAmt:'38',altarPay:'현금',extras:[{id:'x1',text:'여상복 1벌',amt:'3',pay:'현금'}],flower:'경북 5만원',flowerPay:'월말 법카결제',basket:'영호 2만원',basketPay:'월말 법카결제'});
     const t1=settleText(b).split('\n').slice(-6).join('\n'), w1=settleCalc(b).sendWon;
     S(b).basketPay='현장결제'; const w2=settleCalc(b).sendWon;
     S(b).basket=''; S(b).basketPay=''; const t3=settleText(b), none=!/꽃바구니/.test(t3);
     S(b).basket='영호 2만원'; S(b).basketPay='월말 법카결제'; const ck=checkSettleKakao(settleText(b)); const ckOk=!ck.money.length&&!ck.form.length;
     S(b).flowerFree='yes'; const skip=!scrOn(b,SCR[SCR_I('fsAsk')]); S(b).flowerFree=''; const ask=scrOn(b,SCR[SCR_I('fsAsk')]);
     return [t1,w1,w2,none,ckOk,skip,ask]; })(),
   crem:(()=>{ startCase(co('디더블유')); const c=curCase(), r=[];   // 2026.11.24 화장장 이름: 회사 보고 = 정식 이름, 밴드 · 배차 = 짧은 이름
     for(const n of ['부산영락','김해추모의공원','창원','마산화장장']){ Object.assign(c.f,{method:'화장',cremName:n,cremDate:'2026-11-25',cremTime:'09:00',cremRound:'3',burial:'창원상복-부산추모(벽식)'});
       r.push(reportFill('화장 : {화장}\n장법 : {장법화장장}\n장지 : {장지}',c), fillTpl('화장 : {화장}',c), cremOrHagwan(c.f), (bandOut(c).match(/화장 : .*/)||[''])[0]); }
     r.push(['부산영락공원','마산','함안','진주시안락공원','울산하늘공원','서울추모공원','진주안락공원','신어추모',''].map(cremRegion).join(','));   // 2026.11.28 밴드 · 변경 안내 = 지역 이름만
     return r; })(),
   bmark:(()=>{ startCase(co('현진시닝')); const c=curCase();   // 2026.11.24 밴드 장법 괄호 (부산추모(봉안)) · 회사 보고에는 안 들어감
     Object.assign(c.f,{burial1:'부산영락',burial2:'부산추모',burialMark:'봉안'}); const r=[bandBurial(c.f), reportFill('장지 : {장지}\n2차 : {2차장지}',c), (bandOut(c).match(/장\s*지 : .*/)||[''])[0]];
     c.f.burial='창원상복-부산추모(벽식)'; c.f.burialMark='자차'; r.push(bandBurial(c.f), reportFill('장지 : {장지}',c));
     c.f.burial=''; c.f.burial1='안동선영'; c.f.burial2=''; c.f.burialMark='산골,자차'; r.push(bandBurial(c.f), reportFill('장지 : {장지}',c), settleText(c).split('\n').find(l=>/^장지 :/.test(l))||'');
     c.f.burial1='부산영락공원'; c.f.burial2='부산추모'; c.f.burialMark='평장,자차'; Object.assign(c.f,{method:'화장',cremName:'부산영락'}); r.push(reportFill('장지 : {장지}\n1차 : {1차장지}\n2차 : {2차장지}\n장법 : {장법화장장}',c));   // 2026.11.30 현진시닝 보고 = 짧은 이름 + 장법 괄호
     startCase(co('디더블유')); const d=curCase(); Object.assign(d.f,{burial1:'부산영락',burial2:'부산추모',burialMark:'평장,자차'}); r.push(reportFill('장지 : {장지}',d));   // 다른 업체는 그대로
     const keep=db.lists.burialMarks; db.lists.burialMarks=['봉안','평장']; r.push(markList().join(',')); db.lists.burialMarks=keep;   // 자차는 늘 있음
     return r; })(),
   chg:(()=>{ const r=[];   // 2026.11.27 변경 안내: 양식을 복사한 때 값과 비교 → 카톡 한 통
     startCase(co('현진시닝')); let c=curCase();
     Object.assign(c.f,{place:'부산한중 401호',company:'신한은행',name:'김철수',casket:'2026-11-26T11:00',depart:'2026-11-27T07:00',method:'화장',cremName:'부산영락',cremDate:'2026-11-27',cremTime:'09:00',cremRound:'3',burial1:'부산영락',burial2:''});
     chgPost(c); r.push(chgText(c));
     c.f.burial2='신어추모'; c.f.burialMark='봉안'; r.push(chgText(c));
     startCase(ETC); c=curCase(); Object.assign(c.f,{coName:'고려라이프',place:'양산농협 VIP1호',casket:'2026-11-22T11:00',depart:'2026-11-23T10:00',method:'화장',cremName:'진주',cremDate:'2026-11-23',cremRound:'4',vehType:'버스 리무진'});
     chgPost(c); Object.assign(c.f,{cremName:'경주',cremDate:'2026-11-13',depart:'2026-11-23T07:30'}); r.push(chgText(c));
     chgSent(c); r.push(chgPending(c), chgDiff(c).length);
     c.f.casket='2026-11-22T13:00'; r.push(chgText(c), chgPending(c));
     c.f.vehNone=true; c.f.depart='2026-11-23T08:00'; r.push(chgText(c));
     startCase(ETC); c=curCase(); Object.assign(c.f,{coName:'신한은행',place:'부산한중 401호',casket:'2026-11-14T11:00',depart:'2026-11-15T10:00',method:'화장',cremName:'함안',cremDate:'2026-11-15',cremTime:'12:00',cremRound:'3',burial1:'부산영락',burial2:'미정',burialMark:'봉안'});   // 2026.11.28 미정 → 확정 + 변경 한 통
     chgPost(c); c.f.burialMark=''; r.push(chgDiff(c).length); c.f.burialMark='봉안';
     Object.assign(c.f,{burial2:'신어추모',cremName:'부산',cremRound:'5',cremTime:'10:20',depart:'2026-11-15T08:30'}); r.push(chgText(c));
     c.f.cremDate='2026-11-16'; c.f.burial2='미정'; r.push(chgText(c).split('\n').slice(1,4).join(' / '));
     return r; })(),
   help:(()=>{ const r=[];   // 2026.11.27 도우미 배치 양식 = 모든 업체 (현진시닝은 업체 양식 「관리사 시간배치」 그대로)
     startCase(co('고이장례연구소')); let c=curCase(); Object.assign(c.f,{place:'부산메리놀 특2호',eventNo:'5'});
     c.mgr=[{id:'m2',date:'2026-11-24',sh:'09',sm:'00',eh:'22',em:'00',n:'2'},{id:'m1',date:'2026-11-23',sh:'12',sm:'30',eh:'22',em:'00',n:'1'}];
     const ov=outViews(c).map(x=>x[0]); r.push(helpText(c), ov.indexOf('help')>0&&ov.indexOf('help')===ov.indexOf('disp')-1);
     startCase(co('현진시닝')); r.push(outViews(curCase()).some(([k])=>k==='help'));
     startCase(ETC); c=curCase(); Object.assign(c.f,{coName:'고려라이프',place:'양산농협 VIP1호'}); r.push(helpText(c));
     r.push(db.companies.filter(x=>x.name!=='현진시닝').every(x=>{ startCase(x.id); return outViews(curCase()).some(([k])=>k==='help'); }));
     return r; })(),
   hjShroud:(()=>{ startCase(co('현진시닝')); const c=curCase(), r=[], ln=t=>(bandOut(c).match(t)||[''])[0];   // 2026.11.28 현진시닝 수의대체 「상품금액에서 공제」
     Object.assign(c.f,{collect:'300',altar:'20',shroud:'10'}); Object.assign(S(c),{pay:'현금'});
     r.push(collectNetWon(c), ln(/수의대체 : .*/), ln(/수금액 : .*/));
     c.f.shroudDed=true; r.push(collectNetWon(c), ln(/수금액 : .*/), settleCalc(c).sendWon, rcptSums(c).cash);
     c.f.altarDed=true; r.push(collectNetWon(c), ln(/수금액 : .*/));
     c.f.shroud='개인수의 사용 15만원 공제'; r.push(collectNetWon(c), ln(/수의대체 : .*/));
     c.f.shroud='개인수의 사용'; r.push(collectNetWon(c));
     startCase(co('고이장례연구소')); const g=curCase(); Object.assign(g.f,{collect:'300',shroud:'10',shroudDed:true}); r.push(collectNetWon(g), fillTpl('{수의대체}',g));
     return r; })(),
   mgEnd:(()=>{ const r=[], step=(m,k,v)=>{ const o={sh:m.sh,sm:m.sm}; m[k]=v; mgAutoEnd(m,o); };   // 2026.11.28 도우미 시작 시간 → 끝 = 시작 + 10시간
     const m={sh:'',sm:'',eh:'',em:''}; step(m,'sh','12'); step(m,'sm','00'); r.push(m.eh+':'+m.em);
     step(m,'sm','30'); r.push(m.eh+':'+m.em);
     m.eh='20'; m.em='00'; step(m,'sh','13'); r.push(m.eh+':'+m.em);
     const n={sh:'',sm:'',eh:'',em:''}; step(n,'sh','16'); step(n,'sm','00'); r.push(n.eh+':'+n.em);   // 2026.11.28 23시를 넘으면 23시까지
     step(n,'sh','15'); r.push(n.eh+':'+n.em); step(n,'sh','13'); step(n,'sm','30'); r.push(n.eh+':'+n.em); step(n,'sh','23'); step(n,'sm','00'); r.push(n.eh+':'+n.em);
     return r; })(),
   mgBal:(()=>{ const r=[];   // 2026.11.28 발인 날 5시간 미만 = (발인) · 발인도우미 체크 · 발인 날은 끝 = 발인 시간
     startCase(co('디더블유')); const c=curCase(); c.f.depart='2026-11-15T08:00';
     const a={id:'a',date:'2026-11-14',sh:'',sm:'',eh:'',em:'',n:'2'}, b={id:'b',date:'2026-11-15',sh:'',sm:'',eh:'',em:'',n:'2'}, st=(m,k,v)=>{ const o={sh:m.sh,sm:m.sm}; m[k]=v; mgAutoEnd(m,o,null,c.f.depart); };
     c.mgr=[a,b]; st(a,'sh','12'); st(a,'sm','00'); st(b,'sh','06'); st(b,'sm','00');
     r.push(mgrRows(c).map(m=>m.line).join(' / '));
     b.eh='13'; r.push(mgrRows(c)[1].line); b.bal=true; r.push(mgrRows(c)[1].line); b.eh='08'; b.bal=false; r.push(mgrRows(c)[1].line);
     r.push(JSON.stringify(psMgr(['15일 : 06시-08시 (발인) 2명','14일 : 12시-22시 2명'])));
     return r; })(),
   bandCrem:(()=>{ const r=[];   // 2026.12.13 1차장지 화장장 = 밴드 짧은 이름 · 제공내역 화장 줄 두 글자 · 회사 보고 정식 이름
     startCase(co('고이장례연구소')); const c=curCase();
     for(const [cn,b1] of [['부산영락','부산영락공원'],['함안하늘','함안하늘공원'],['','고성군공설화장장'],['','경주하늘마루'],['울산하늘','울산하늘'],['','사천시누리원'],['','남해추모누리 영화원'],['','부산추모']]){
       Object.assign(c.f,{method:'화장',cremName:cn,cremDate:'2026-12-15',cremTime:'09:00',cremRound:'3',burial1:b1,burial2:'부산추모',burialMark:'봉안',burial:''});
       const band=bandOut(c); r.push([(band.match(/장\s*지 : (.*)/)||[])[1],(band.match(/화장 : .*\((.*)\)/)||[])[1],reportFill('{1차장지}|{화장}',c)].join(' / ')); }
     return r; })(),
   off:(()=>{ const r=[], T=window.__todayYMD;   // 2026.11.28 퇴근 = 앱을 연 지금 시간 (전에는 19시)
     startCase(co('디더블유')); const c=curCase(); Object.assign(c.f,{place:'부산한중 401호',casket:'2026-11-28T10:00',depart:'2026-11-29T07:00'});
     window.__todayYMD='2026-11-27'; window.__nowHM=[18,14]; let o=offWork(c); r.push(o.off,o.on);
     window.__nowHM=[19,0]; o=offWork(c); r.push(o.off);
     window.__nowHM=[18,12]; r.push(offWork(c).off); window.__nowHM=[23,58]; r.push(offWork(c).off);   // 2026.12.13 5분 단위 (가까운 5분 · 23시 55분까지)
     const keepMe={...me()}; me().name='서영우'; me().rank='파트장'; c.f.staff='서영우'; r.push(offStaff(c)); c.f.staff='이기현 과장'; r.push(offStaff(c)); c.f.staff='김철수'; r.push(offStaff(c));   // 담당 = 이름 직급
     c.f.staff='서영우'; window.__nowHM=[18,14]; r.push(fillTpl(OFF_TPL,c,{'담당':offStaff(c)}).split('\n').slice(0,3).join('/')); Object.assign(me(),keepMe);
     window.__todayYMD='2026-11-29'; r.push(offWork(c).ended);
     delete window.__nowHM; if(T) window.__todayYMD=T; else delete window.__todayYMD;
     return r; })(),
   hqAll:(()=>{ const r=[];   // 2026.11.29 현진시닝 본사 일괄 카드결제 → 수금 · 유골함 · 기타추가 모두 본사송금
     startCase(co('현진시닝')); const c=curCase(); db.settleRules.mgrName='이승구실장';
     Object.assign(c.f,{place:'부산착한 VIP2호',eventNo:'1',depart:'2026-11-30T08:00',collect:'257.5'});
     Object.assign(S(c),{pay:'현금',altarAmt:'100',altarPay:'현금',urnCollect:'90',urnCost:'25',urnDisc:'5',urnPay:'현금',urnType:'봉분골드천향',
       extras:[{id:'a',text:'남상복 6세트 추가',amt:'30',pay:'현금'},{id:'b',text:'여상복 4벌 추가',amt:'12',pay:'카드'}]});
     hqAllSet(c,'yes'); const t=settleText(c).split('\n');
     r.push(t.filter(l=>/^(수금|유골함 |기타추가|\s+여상복|이승구|보내는금액)/.test(l)).map(l=>l.trim()).join(' / '), settleCalc(c).send, JSON.stringify(rcptSums(c).card+rcptSums(c).cash));
     r.push(scrOn(c,SCR[SCR_I('pay')]), scrOn(c,SCR[SCR_I('hqAll')]));
     hqAllSet(c,'no'); r.push(S(c).pay+','+S(c).urnPay+','+S(c).extras.map(x=>x.pay).join(','), settleCalc(c).send);
     const it=ckItem('남상복 6세트 추가 30만원(본사송금)'); r.push(it.text+'|'+it.won+'|'+it.pay);
     startCase(co('디더블유')); r.push(scrOn(curCase(),SCR[SCR_I('hqAll')]));
     return r; })(),
   hqCard:(()=>{ const r=[];   // 2026.12.25 현진시닝 모두 카드 · 모두 현금 → 카톡 표시 · 영수증 양식 · 보내는금액
     startCase(co('현진시닝')); const c=curCase(); db.settleRules.mgrName='이승구실장';
     Object.assign(c.f,{place:'부산착한 VIP2호',eventNo:'1',depart:'2026-11-30T08:00',collect:'257.5',company:'넥센타이어',customer:'서재원'});
     Object.assign(S(c),{pay:'현금',altarAmt:'100',altarPay:'현금',urnCollect:'90',urnCost:'25',urnDisc:'5',urnPay:'현금',urnType:'봉분골드천향',
       extras:[{id:'a',text:'남상복 6세트 추가',amt:'30',pay:'현금'},{id:'b',text:'여상복 4벌 추가',amt:'12',pay:'카드'}]});
     const kk=()=>settleText(c).split('\n').filter(l=>/^(수금|유골함 |기타추가|\s+여상복|이승구|보내는금액)/.test(l)).map(l=>l.trim()).join(' / ');
     const rc=()=>rcptForms(c).map(x=>x.title+' '+(x.text.match(/[\d,]+원/)||[''])[0]).join(' / ');
     hqAllSet(c,'card'); r.push(kk(), rc(), scrOn(c,SCR[SCR_I('pay')]), scrOn(c,SCR[SCR_I('rcCard')]), exPay0(c));
     hqAllSet(c,'cash'); r.push(kk(), rc());
     hqAllSet(c,'yes'); r.push(rc()); hqAllSet(c,'no'); r.push(S(c).pay+','+S(c).urnPay+','+S(c).extras.map(x=>x.pay).join(','), rc());
     return r; })(),
   urnGive:(()=>{ const r=[];   // 2026.11.29 유골함 제공 → 카톡에 이름(제공) · 원가만, 보내는금액 · 봉투 · 수당 · 영수증 그대로
     startCase(co('디더블유')); const h=curCase(), s=S(h); db.settleRules.mgrName='이승구실장';
     Object.assign(h.f,{place:'부산착한 VIP2호',eventNo:'1',depart:'2026-11-30T08:00',collect:'257.5'});
     Object.assign(s,{pay:'현금',altarAmt:'100',altarPay:'현금',urnAsk:'yes',urnCollect:'90',urnCost:'25',urnDisc:'5',urnType:'봉분골드천향',urnPay:'현금'}); s.extras=[];
     r.push(settleCalc(h).send);
     s.urnAsk='give'; s.urnCollect=''; s.urnDisc='';
     const t=settleText(h).split('\n'); r.push(t.filter(l=>/^유골함/.test(l)).join(' / '), settleCalc(h).send, rcptSums(h).cash, (commText(h).match(/유골함 :.*/)||[''])[0]);
     const P=parseSettleKakao(settleText(h)); r.push(P.s.urnAsk+'|'+P.s.urnType+'|'+P.s.urnCost+'|'+(P.s.urnCollect||''));
     s.urnCollect='90'; r.push(settleCalc(h).send);   /* 제공인데 수금이 남아 있어도 계산에 안 들어감 */
     r.push(scrOn(h,SCR[SCR_I('urnCollect')]), scrOn(h,SCR[SCR_I('urnCost')]), scrOn(h,SCR[SCR_I('urnType')]));
     return r; })(),
   coFix:(()=>{ const r=[];   // 2026.11.30 넘겨받은 행사: 내 계정에 없는 업체 번호 → 같은 이름의 내 업체로 (없으면 기타 업체 + 업체명)
     for(const nm of ['현진시닝','없는상조','']){ startCase(co('디더블유')); const c=curCase(); c.companyId='남의번호'; c.coNm=nm; r.push(coFix(c)+'|'+caseCoName(c)+'|'+(c.companyId===ETC)); }
     return r; })(),
   etc:(()=>{ const e=coById(ETC), g=db.companies.find(x=>x.name==='고이장례연구소'), r=[activeReports(e).length, activeReports(g).length>0];   // 2026.11.24 기타 업체 = 고이 양식 없음
     const keep=e.reports; e.reports=[{id:'a',name:'보고 양식',body:GOI_REPORT},{id:'b',name:'내 양식',body:'장소 : {장소}'}]; e.reportsEnabled=true; etcNoGoi(); r.push(e.reports.map(x=>x.name).join(',')); e.reports=keep; delete e.reportsEnabled;
     startCase(ETC); r.push(outViews(curCase()).some(([k])=>/^rep/.test(k))); return r; })(),
   goiBal:(()=>{ const goi=co('고이장례연구소'), r=[];   // 2026.11.24 사용자 실제 행사: 잔액 2,781,100원 · 공제 1만원 → 수금액 2,771,100원 (이행완료확인서 두 번 빠지던 것)
     startCase(goi); let g=curCase(); psApply(g,psParse('장례행사 일정표\n장   소 : 부산메리놀 특2호\n기   간 : 23일-25일 3일\n회사명 : 고이장례연구소\n회원명 : 한봉재\n관    계 : 자\n연락처 : 010-9990-7287\n고인명 : 김정자 여자 86세(본관/안동)\n상주명 : 한봉재\n연락처 : 010-9990-7287\n종    교 : 불교\n임    종 : 23일 06시 20분\n입    관 : 24일 14시\n발    인 : 25일 08시 30분\n장    지 : 부산영락-부산추모공원(봉안)\n상    품 : 2026 가족장 289\n납    입 : 108,900원\n잔    액 : 2,781,100원\n수금액 : 2,781,100원\n담    당 : 서영우\n연락처 : 010-7799-7720\n특이사항 :'),false); g.deductions.push({id:'x',text:'헌화 1만원 공제'});
     r.push(bandCollect(g), g.f.certAsk, g.f.collect, settleCalc(g).sendWon);
     startCase(goi); g=curCase(); Object.assign(g.f,{product:'2026 가족장 289',paid:'108900',balance:'2781100',collect:'278.11'}); g.dedNet=true; certFromOld(g,'yes'); g.deductions=[{id:'y',text:'헌화 1만원 공제'}]; r.push(bandCollect(g));
     startCase(goi); g=curCase(); Object.assign(g.f,{product:'2026 가족장 289',collect:'289',collectAuto:'289',certAsk:'yes',paid:'8900',certDisc:'10'}); g.deductions=[{id:'b',text:'1.이행완료확인서 108,900원 공제'},{id:'a',text:'헌화 1만원 공제'}]; r.push(bandCollect(g), goiSumVals(g).bal);
     g.deductions=[{id:'a',text:'헌화 1만원 공제'},{id:'d',text:'상복 추가 5만원'}]; g.f.altar='20'; r.push(bandCollect(g), altarNotes(g).collect);
     return r; })(),
   live:(()=>{ const r=[];   // 2026.11.25 금액을 고치면 정산 카톡도 바로: 고이 붙여넣은 잔액 고정 풀기 · 지난 마이너스 금액 따라가기
     startCase(co('고이장례연구소')); const g=curCase(); Object.assign(g.f,{product:'2026 가족장 289',paid:'108900',balance:'2781100',collect:'278.11',certAsk:'yes'}); g.dedNet=true; g.deductions=[{id:'y',text:'헌화 1만원 공제'}];
     r.push(goiNorm(g), g.f.collect, g.f.balance, bandCollect(g)); g.f.certDisc='3'; r.push(bandCollect(g), settleCalc(g).sendWon); g.f.collect='300'; r.push(bandCollect(g));
     startCase(co('디더블유')); const a=curCase(); Object.assign(a.f,{eventNo:'3',place:'창원한마음',depart:'2026-10-12T08:00',collect:'389'}); Object.assign(S(a),{pay:'카드',altarAmt:'30',altarPay:'현금',urnCollect:'120',urnCost:'36',urnPay:'카드'});
     startCase(co('디더블유')); const b=curCase(); Object.assign(b.f,{eventNo:'5',place:'김해복음',depart:'2026-10-14T08:00',collect:'300'}); Object.assign(S(b),{pay:'현금',altarAmt:'24',altarPay:'현금'}); S(b).carry=[{id:'k1',from:a.id,label:caseTag(a),won:settleCalc(a).sendWon}];
     const tail=()=>settleText(b).split('\n').slice(-2).join(' / ');
     r.push(tail()); S(a).urnCollect='100'; r.push(tail()); S(a).pay='현금'; r.push(tail());
     S(a).carry=[{id:'k2',from:b.id,label:'돌기',won:-10000}]; r.push(settleCalc(a).sendWon>0);   // 서로 빼 줘도 계산이 돌지 않음
     return r; })(),
   urnHq:(()=>{ startCase(co('현진시닝')); const h=curCase(), s=S(h);   // 2026.11.25 현진시닝 유골함 본사송금: 카드처럼 우리 몫 실장 줄 · 카톡 유골함 끝 (본사송금)
     Object.assign(h.f,{place:'부산착한 VIP2호',collect:'257.5'}); Object.assign(s,{pay:'현금',altarAmt:'100',altarPay:'현금',urnAsk:'yes',urnCollect:'90',urnCost:'25',urnDisc:'5',urnType:'봉분골드천향',urnPay:'본사송금'}); s.extras=[];
     const t=settleText(h).split('\n'), rs=rcptSums(h);
     const P=parseSettleKakao(settleText(h));
     return [t.find(l=>/^유골함 :/.test(l)), t.find(l=>/: -33만원$/.test(l))||'', settleCalc(h).sendWon, rs.cash, P&&P.s?P.s.urnPay:'', P&&P.s?P.s.urnType:'']; })(),
   rcLive:(()=>{ const r=[], line=c=>(reportFill(GOI_END_REPORT,c).match(/-결제 금액 : .*/)||[''])[0];   // 2026.11.25 직접 넣은 영수증 금액 → 금액이 바뀌면 자동 (고이 장례 종료 보고 결제 금액)
     startCase(co('고이장례연구소')); const g=curCase(); Object.assign(g.f,{product:'2026 가족장 289',collect:'289',collectAuto:'289',certAsk:'yes',paid:'8900',certDisc:'10'}); g.deductions=[{id:'a',text:'헌화 1만원 공제'}]; S(g).pay='현금';
     S(g).rcCashAmt='2662200'; r.push(line(g)); r.push(rcStale(g), S(g).rcCashAmt, S(g).rcCashAmtWas);   // 예전에 넣어 둔 값(기준 없음) → 자동
     S(g).rcCashAmt='270'; S(g).rcCashBase=rcptSums(g).cash; r.push(line(g)); g.f.certDisc='12'; r.push(line(g));   // 넣을 때 기준 → 금액이 바뀌면 자동
     g.closed=Date.now(); S(g).rcCashAmt='250'; delete S(g).rcCashBase; r.push(line(g)); delete g.closed;   // 종결한 행사는 그대로
     startCase(co('현진시닝')); const h=curCase(); S(h).pay='카드'; h.f.collect=''; S(h).rcCashAmt='5'; r.push(rcAmt(h,'cash'));   // 자동 0원이면 예전 값 그대로
     return r; })(),
   hjAltar:(()=>{ startCase(co('현진시닝')); const c=curCase(), r=[], ln=t=>(bandOut(c).match(t)||[''])[0];   // 2026.11.26 현진시닝 「상품금액에서 공제」 체크 (체크할 때만 수금액에서 뺌)
     Object.assign(c.f,{collect:'300',altar:'20'}); Object.assign(S(c),{pay:'현금'});
     r.push(c.f.altarDed, collectNetWon(c), ln(/제단공제 : .*/), ln(/수금액 : .*/), settleCalc(c).sendWon);   // 새 행사 = 안 뺌
     c.f.altarDed=true; r.push(collectNetWon(c), ln(/수금액 : .*/), settleCalc(c).sendWon);                    // 체크 = 뺌
     delete c.f.altarDed; r.push(collectNetWon(c)); c.f.altarCard=true; r.push(collectNetWon(c), fillTpl('{제단공제}',c)); delete c.f.altarCard;   // 값 없는 예전 행사도 같은 규칙(안 뺌 · 법인카드결제 안 씀, 같은 날 「이미 만든 행사도 다 적용」)
     startCase(co('디더블유')); const d=curCase(); Object.assign(d.f,{collect:'300',altar:'20'}); r.push(collectNetWon(d)); changeCaseCo(d,coById(co('현진시닝'))); r.push(d.f.altarDed, collectNetWon(d));   // 현진시닝으로 바꾸면 꺼짐부터
     return r; })(),
   span:(()=>{ startCase(co('현진시닝')); const c=curCase(), r=[], ln=t=>(bandOut(c).match(t)||[''])[0];   // 2026.11.26 장례 시작일: 25일 23:30 임종 · 26일부터 3일장
     Object.assign(c.f,{place:'부산영락 2호',name:'홍길동',death:'2026-11-25T23:30',casket:'2026-11-27T10:00',depart:'2026-11-28T07:00'});
     r.push(ln(/기\s*간 : .*/), daysSpan(c.f), funeralSpan(c.f), schedSpan(c.f));
     c.f.spanNext=true; r.push(ln(/기\s*간 : .*/), daysSpan(c.f), funeralSpan(c.f), schedSpan(c.f), fillTpl('임종 : {임종}',c));
     const T0=window.__todayYMD; window.__todayYMD='2026-11-26'; const R=psParse(bandOut(c)); if(T0) window.__todayYMD=T0; else delete window.__todayYMD; r.push(!!R.f.spanNext, R.f.death);   // 붙여 넣으면 다음 날부터로 다시 읽음 (달 없는 날짜는 오늘과 가까운 달로 읽으므로 오늘을 고정, 2026.12.13)
     c.f.depart='2026-11-25T18:00'; r.push(spanDeath(c.f), spanPickHtml(c.f));   // 발인이 임종 다음 날보다 앞이면 다음 날부터를 안 씀
     c.f.death='2026-11-30T22:10'; c.f.depart='2026-12-03T07:00'; r.push(fillTpl('기간 : {기간}',c), daysSpan(c.f));   // 달 넘김
     return r; })(),
   hq:(()=>{ const p0=S(c1).pay; S(c1).pay='본사송금'; const t=settleText(c1), r=[settleCalc(c1).sendWon, t.split('\n').find(l=>/^수금 :/.test(l)), rcptSums(c1).cash]; S(c1).pay=p0; return r; })()};   // 2026.11.13 상품 수금 본사송금
})()"""

EXPECT = [
    ('제단공제 20 · 수금 300 현금 → 공제 / 법인카드결제(공제 안 함, 밴드 양식은 「20만원 공제」)', 'altar', [2800000, 3000000, '20만원 법인카드결제', '제단공제 : 20만원 공제']),
    ('고이 공제 · 추가 항목 (5만원공제 · 할인 10만원 · 추가 12만원, 수금 300 현금)', 'goiDed', [2970000, 2970000, '수금액에서 10만원 뺍니다']),
    ('고이 이행완료확인서 (납입 1 + 할인 10 → 1번 「이행완료확인서 11만원 공제」, 할인 없음 → 1만원, 직접 적은 줄이 있으면 두 번 안 뺌)', 'goiCert', ['1.이행완료확인서 11만원 공제\n2.헌화30송이 5만원공제', 2840000, '1.이행완료확인서 1만원 공제', 2940000, 2840000]),
    ('꽃바구니 줄 (헌화 다음, 법카 · 현장결제는 안 더함, 없으면 줄 없음, 카톡 검사 통과) · 입관꽃장식 제공이면 추가 판매 안 물음', 'basket', ['기타추가 : 여상복 1벌 3만원(현금)\n이송 :\n입관꽃장식 : 경북 5만원(월말 법카결제)\n헌화 :\n꽃바구니 : 영호 2만원(월말 법카결제)\n보내는금액 : 277만원', 2770000, 2770000, True, True, True, True]),
    ('고이 상품 「2026 가족장 289」 → 수금액 289 자동 · 이행완료확인서 있음(1+10) → 밴드 납입 11 · 잔액 278 · 수금액 273 / 없음 → 납입 그대로 · 잔액 289 · 수금액 284 · 직접 고친 수금액은 그대로', 'goiBand', ['289', '11만원', '278만원', '273만원', '1.이행완료확인서 11만원 공제\n2.헌화30송이 5만원공제', 2730000, '', '289만원', '284만원', 2890000, 0, 2700000, False, '300']),
    ('화장장 이름 (회사 보고 = 정식 이름 · 배차 = 짧은 이름 · 밴드 화장 줄 = 지역 이름만)', 'crem', [
        '화장 : 11월 25일 09시 (부산영락공원 03회차)\n장법 : 화장(부산영락공원)\n장지 : 창원상복공원-부산추모', '화장 : 11월 25일 09시 (부산영락 03회차)', '화장 : 부산영락 (03회차)', '화장 : 11월 25일 09시 (부산 03회차)',
        '화장 : 11월 25일 09시 (김해추모의공원 03회차)\n장법 : 화장(김해추모의공원)\n장지 : 창원상복공원-부산추모', '화장 : 11월 25일 09시 (김해추모 03회차)', '화장 : 김해추모 (03회차)', '화장 : 11월 25일 09시 (김해 03회차)',
        '화장 : 11월 25일 09시 (창원상복공원 03회차)\n장법 : 화장(창원상복공원)\n장지 : 창원상복공원-부산추모', '화장 : 11월 25일 09시 (창원상복 03회차)', '화장 : 창원상복 (03회차)', '화장 : 11월 25일 09시 (창원 03회차)',
        '화장 : 11월 25일 09시 (마산화장장 03회차)\n장법 : 화장(마산화장장)\n장지 : 창원상복공원-부산추모', '화장 : 11월 25일 09시 (마산화장 03회차)', '화장 : 마산화장 (03회차)', '화장 : 11월 25일 09시 (마산 03회차)',
        '부산,마산,함안,진주,울산,서울추모,진주,신어추모,']),
    ('장법 괄호 (밴드 · 현진시닝 회사 보고(짧은 이름) · 다른 업체 회사 보고 · 정산 카톡에는 없음 · 자차 늘 있음)', 'bmark', ['부산영락-부산추모(봉안)', '장지 : 부산영락-부산추모(봉안)\n2차 : 부산추모(봉안)', '장    지 : 부산영락-부산추모(봉안)', '창원상복-부산추모(벽식,자차)', '장지 : 창원상복-부산추모(벽식,자차)', '안동선영(산골,자차)', '장지 : 안동선영(산골,자차)', '장지 : 안동선영',
        '장지 : 부산영락-부산추모(평장,자차)\n1차 : 부산영락\n2차 : 부산추모(평장,자차)\n장법 : 화장(부산영락)', '장지 : 부산영락공원-부산추모', '봉안,평장,자차']),
    ('변경 안내 (2차장지 확정 · 현진시닝 FSMS / 화장장 및 발인 변경 · 보낸 뒤 입관만 → 장의차량 줄 없음 · 장의차량 미사용 / 미정 → 확정 + 변경 한 통 · 날짜가 바뀌면 날짜도)', 'chg', ['',
        '부산한중 401호(신한은행)\n2차장지 신어추모(봉안)으로 확정되었습니다.\n\n- 밴드 수정완료.\n- 장의차량 재배차 완료.\n- FSMS 수정완료.',
        '양산농협 VIP1호(고려라이프)\n화장장 및 발인시간 변경 되었습니다.\n\n화장 : 23일 진주 04회차 -> 13일 경주 04회차\n발인 : 23일 10시 -> 23일 07시 30분\n\n- 밴드 수정완료.\n- 장의차량 재배차 완료.',
        False, 2,
        '양산농협 VIP1호(고려라이프)\n입관시간 변경 되었습니다.\n\n입관 : 22일 11시 -> 22일 13시\n\n- 밴드 수정완료.', True,
        '양산농협 VIP1호(고려라이프)\n입관시간 및 발인시간 변경 되었습니다.\n\n입관 : 22일 11시 -> 22일 13시\n발인 : 23일 07시 30분 -> 23일 08시\n\n- 밴드 수정완료.',
        0,
        '부산한중 401호(신한은행)\n2차장지 신어추모(봉안)으로 확정되었습니다.\n화장장 및 발인시간 변경 되었습니다.\n\n화장 : 함안 03회차 12시 -> 부산 05회차 10시 20분\n발인 : 15일 10시 -> 15일 08시 30분\n\n- 밴드 수정완료.\n- 장의차량 재배차 완료.',
        '화장장 및 발인시간 변경 되었습니다. /  / 화장 : 15일 함안 03회차 12시 -> 16일 부산 05회차 10시 20분']),
    ('도우미 배치 양식 (모든 업체 · 날짜 · 시간순 · 빈 자리 줄 빠짐 · 현진시닝은 업체 양식 그대로)', 'help', [
        '회사명 : 고이장례연구소\n부산메리놀 특2호\n23일 : 12시 30분-22시 1명\n24일 : 09시-22시 2명\n관리사 배치완료.\n행사번호 5번', True, False, '회사명 : 고려라이프\n양산농협 VIP1호\n관리사 배치완료.', True]),
    ('현진시닝 수의대체 공제 (체크 안 하면 안 뺌 · 체크하면 수금액 · 보내는금액 · 영수증에서 뺌 · 제단공제와 같이 · 글 안 금액 · 다른 업체는 그대로)', 'hjShroud', [
        3000000, '수의대체 : 10만원 공제', '수금액 : 300만원',
        2900000, '수금액 : 290만원', 2900000, 2900000,
        2700000, '수금액 : 270만원',
        2650000, '수의대체 : 개인수의 사용 15만원 공제',
        2800000,
        3000000, '10']),
    ('도우미 시작 시간 → 끝 시간 = 시작 + 10시간 (직접 고른 끝은 그대로 · 23시를 넘으면 23시 · 23시 시작은 그대로)', 'mgEnd', ['22:00','22:30','20:00','23:00','23:00','23:00','09:00']),
    ('발인 날 5시간 미만 = (발인) · 발인도우미 체크 · 발인 날 끝 = 발인 시간', 'mgBal', ['14일 : 12시-22시 2명 / 15일 : 06시-08시 (발인) 2명','15일 : 06시-13시 2명','15일 : 06시-13시 (발인) 2명','15일 : 06시-08시 2명',
      '[{"d":15,"sh":"06","sm":"00","eh":"08","em":"00","n":"2","bal":true},{"d":14,"sh":"12","sm":"00","eh":"22","em":"00","n":"2"}]']),
    ('밴드 장지 = 화장장 짧은 이름 · 제공내역 화장 = 두 글자 · 회사 보고 = 정식 이름 · 화장장명이 비면 1차장지 (2026.12.13)', 'bandCrem', [
      '부산영락-부산추모(봉안) / 부산 03회차 / 부산영락공원|12월 15일 09시 (부산영락공원 03회차)',
      '함안하늘-부산추모(봉안) / 함안 03회차 / 함안하늘공원|12월 15일 09시 (함안하늘공원 03회차)',
      '고성화장-부산추모(봉안) / 고성 03회차 / 고성군공설화장장|12월 15일 09시 (고성군공설화장장 03회차)',
      '경주하늘-부산추모(봉안) / 경주 03회차 / 경주하늘마루|12월 15일 09시 (경주하늘마루 03회차)',
      '울산하늘-부산추모(봉안) / 울산 03회차 / 울산하늘공원|12월 15일 09시 (울산하늘공원 03회차)',
      '사천화장-부산추모(봉안) / 사천 03회차 / 사천시누리원|12월 15일 09시 (사천시누리원 03회차)',
      '남해화장-부산추모(봉안) / 남해 03회차 / 남해추모누리 영화원|12월 15일 09시 (남해추모누리 영화원 03회차)',
      '부산추모-부산추모(봉안) / 03회차 / 부산추모|12월 15일 09시 (03회차)']),
    ('퇴근 = 지금 시간 5분 단위 (18시 14분 → 15분 · 정각이면 「19시」) · 담당 이름 직급 · 출근은 그대로 · 발인 날은 없음', 'off', ['27일 : 18시 15분 퇴근', '28일 : 08시 30분 출근', '27일 : 19시 퇴근', '27일 : 18시 10분 퇴근', '27일 : 23시 55분 퇴근', '서영우 파트장', '이기현 과장', '김철수', '부산한중 401호/담당 : 서영우 파트장/27일 : 18시 15분 퇴근', True]),
    ('현진시닝 본사 일괄 카드결제 (수금 · 유골함 · 추가 = 본사송금 · 보내는금액 = 제단 24 − 유골함 우리 몫 33 · 「아니요」면 현금으로 · 다른 업체는 질문 없음)', 'hqAll', [
        '수금 : 2,575,000원(본사송금) / 유골함 : 32만원(65만원)수금(90만원)할인(5만원)봉분골드천향(본사송금) / 기타추가 : 남상복 6세트 추가 30만원(본사송금) / 여상복 4벌 추가 12만원(본사송금) / 이승구실장 : -33만원 / 보내는금액 : -9만원',
        '-9만원', '0', False, True, '현금,현금,현금,카드', '3,685,000원', '남상복 6세트 추가|300000|본사송금', False]),
    ('현진시닝 모두 카드 → 카톡 (카드) · 카드결제 양식 389.5 · 보내는금액 -9만원 / 모두 현금 → 현금영수증 · 보내는금액 380.5 / 본사송금 → 영수증 없음 / 따로 → 원래 결제로', 'hqCard', [
        '수금 : 2,575,000원(카드) / 유골함 : 32만원(65만원)수금(90만원)할인(5만원)봉분골드천향(카드) / 기타추가 : 남상복 6세트 추가 30만원(카드) / 여상복 4벌 추가 12만원(카드) / 이승구실장 : -33만원 / 보내는금액 : -9만원',
        '카드결제 3,895,000원', False, True, '카드',
        '수금 : 2,575,000원(현금) / 유골함 : 32만원(65만원)수금(90만원)할인(5만원)봉분골드천향(현금) / 기타추가 : 남상복 6세트 추가 30만원(현금) / 여상복 4벌 추가 12만원(현금) / 보내는금액 : 3,805,000원',
        '현금영수증 3,895,000원', '', '현금,현금,현금,카드', '카드결제 120,000원 / 현금영수증 3,775,000원']),
    ('유골함 제공 (카톡 「유골함 : 봉분골드천향(제공)」 · 「유골함원가 : 25만원」, 보내는금액 · 영수증 · 수당은 유골함 없이 · 받은 카톡도 제공으로 읽음)', 'urnGive', [
        '3,385,000원', '유골함 : 봉분골드천향(제공) / 유골함원가 : 25만원', '2,815,000원', 2575000, '유골함 :', 'give|봉분골드천향|250000|', '2,815,000원', False, True, True]),
    ('넘겨받은 행사 업체 맞추기 (같은 이름 → 내 업체 · 없으면 기타 업체 + 업체명 · 이름이 없으면 그대로)', 'coFix', ['true|현진시닝|false', 'true|없는상조|true', 'false|기타 업체|false']),
    ('기타 업체 = 회사 보고 양식 없음 (고이 양식만 빠지고 직접 만든 양식은 남음, 고이는 그대로)', 'etc', [0, True, '내 양식', False]),
    ('고이 수금액 = 잔액 − 공제 + 추가 (이행완료확인서 한 번만: 붙여넣기 · 붙여넣은 뒤 있음 · 직접 적은 줄)', 'goiBal', ['2,771,100원', None, '2781100', 2771100, '2,771,100원', '2,771,100원', '2,781,100원', '2,621,100원', '잔액 2,781,100원에서 제단공제 20만원 빼고 · 공제 · 추가 +4만원 → 2,621,100원']),
    ('금액 고치면 바로 (고이 붙여넣은 잔액 → 상품금액 기준, 할인 · 상품금액 고치면 수금액 · 지난 마이너스 따라감)', 'live', [True, '289', '', '2,771,100원', '2,741,100원', 2741100, '2,851,100원', '10월3번행사 -18만원 / 보내는금액 : 306만원', '10월3번행사 -8만원 / 보내는금액 : 316만원', '헌화 : / 보내는금액 : 324만원', True]),
    ('현진시닝 유골함 본사송금 (카드처럼 실장 몫 줄 · 카톡 끝 (본사송금) · 현금영수증에 안 넣음 · 받은 카톡에서 읽음)', 'urnHq', ['유골함 : 32만원(65만원)수금(90만원)할인(5만원)봉분골드천향(본사송금)', '이승구실장 : -33만원', 2485000, 2575000, '본사송금', '봉분골드천향']),
    ('직접 넣은 영수증 금액 → 금액이 바뀌면 자동 (고이 장례 종료 보고 결제 금액 · 예전 값 · 종결 · 자동 0원)', 'rcLive', ['-결제 금액 : 2,771,100원', True, '', '2662200', '-결제 금액 : 2,700,000원', '-결제 금액 : 2,751,100원', '-결제 금액 : 2,500,000원', 50000]),
    ('현진시닝 「상품금액에서 공제」 (새 행사 · 예전 행사 모두 체크 안 하면 안 뺌 · 밴드 「제단공제 : 20만원 공제」 그대로 · 체크하면 뺌 · 업체를 현진시닝으로 바꾸면 꺼짐)', 'hjAltar', [
        False, 3000000, '제단공제 : 20만원 공제', '수금액 : 300만원', 3000000, 2800000, '수금액 : 280만원', 2800000, 3000000, 3000000, '20만원 공제', 2800000, False, 3000000]),
    ('장례 시작일 (임종 25일 23:30 → 26일부터 3일장: 밴드 기간 · 장례기간 · 장례 일정 · 일정표 기간, 임종 줄 그대로, 붙여넣기 · 발인이 앞이면 안 씀 · 달 넘김)', 'span', [
        '기   간 : 25일-28일 4일', '11월25일 ~11월28일 (4일장)', '11월 25일~11월 28일', '2026.11.25 ~28',
        '기   간 : 26일-28일 3일', '11월26일 ~11월28일 (3일장)', '11월 26일~11월 28일', '2026.11.26 ~28', '임종 : 25일 23시 30분',
        True, '2026-11-25T23:30', '2026-11-25T23:30', '', '기간 : 01일-03일 3일', '12월01일 ~12월03일 (3일장)']),
    ('예시1 보내는금액', 'ex1', 3955000),
    ('예시1 상품 수금 본사송금 → 보내는금액 · 현금영수증에서 빠짐', 'hq', [1380000, '수금 : 2,575,000원(본사송금)', 1620000]),
    ('예시2 보내는금액', 'ex2', -180000),
    ('예시2 마이너스 이름', 'tag2', '10월3번행사'),
    ('예시3 빼기 전', 'ex3before', 3240000),
    ('예시3 빼고 난 뒤', 'ex3', 3060000),
    ('예시4 본부장 봉투', 'part', 1660000),
    ('예시4 실장 봉투', 'mgr', 2820000),
    ('해양장 장지 (본부장 · 실장)', 'seaBur', [1500000, 1500000]),
    ('수당 총계 (수목장 실장 몫 포함, 2026.11.09)', 'comm', '총계 : 282만원'),
    ('장지 종류 → 수당 줄 (수목장 · 해양장=바다장 · 납골당=납골 · 예전 일반 · 예전 해양장)', 'bt', {'tree': ['수목장 : 148만원(300)', '총계 : 282만원'], 'sea': ['바다장 : 150만원(300)', '총계 : 284만원'], 'oss': ['납골 : 148만원(300)', '총계 : 282만원'], 'oldNo': ['수목장 :', '바다장 :', '납골 :', '총계 : 134만원'], 'oldYes': ['바다장 : 150만원(300)', '총계 : 284만원']}),
]


def main():
    bad = []
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}, service_workers='block')
        ctx.route('https://**/*', lambda r: r.abort())
        p = ctx.new_page()
        p.on('pageerror', lambda e: errs.append(str(e)))
        p.goto(BASE + 'forms/funeral.html')
        p.wait_for_function("typeof settleCalc==='function' && typeof db==='object'", timeout=15000)
        r = p.evaluate(SETUP)
        for name, key, want in EXPECT:
            got = r[key]
            ok = got == want
            print(('  OK  ' if ok else '  틀림 ') + f'{name}: {got}' + ('' if ok else f'  (나와야 할 값: {want})'))
            if not ok:
                bad.append(name)
        ok = '4,195,000원' in r['rc']
        print(('  OK  ' if ok else '  틀림 ') + '영수증 발행금액 4,195,000원')
        if not ok:
            bad.append('영수증')
        ok = r['t1'].rstrip().endswith('보내는금액 : 3,955,000원')
        print(('  OK  ' if ok else '  틀림 ') + '정산 카톡 마지막 줄 「보내는금액 : 3,955,000원」')
        if not ok:
            bad.append('정산 카톡')
        b.close()
    if errs:
        print('페이지 오류:', errs)
    if bad or errs:
        print('돈 계산 검산 실패:', ', '.join(bad) or '페이지 오류')
        sys.exit(1)
    print('돈 계산 검산 통과')


if __name__ == '__main__':
    main()
