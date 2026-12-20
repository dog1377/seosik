"""테스트용 가짜 수파베이스 서버 — tools/supabase-part.sql 의 함수와 같은 규칙 (실제 서버에 연결하지 않음).
tools/test/smoke.py 가 씀. 서버 함수를 바꾸면 여기도 같이 바꾼다."""
import copy, itertools, datetime, uuid
CNT=itertools.count()
def case_month(d):
    """행사 달 = 접수한 달 (2026.10.31, 앱 caseMonth · 서버 dw_member_records 와 같은 계산)"""
    import re
    f=d.get('f') or {}; rv=str(f.get('recv') or '')[:7]
    if re.match(r'^\d{4}-(0[1-9]|1[0-2])$',rv): return rv
    cr=d.get('created'); dep=str(f.get('depart') or '')[:10]
    if isinstance(cr,(int,float)) and 1e12<=cr<1e13:
        cd=(datetime.datetime.utcfromtimestamp(cr/1000)+datetime.timedelta(hours=9)).strftime('%Y-%m-%d')
        if not re.match(r'^\d{4}-\d{2}-\d{2}$',dep) or cd<=dep: return cd[:7]
    return next((str(f.get(x)) for x in ['depart','cremDate','hagwanDate','death'] if f.get(x)),'')[:7]
def now_iso(): return (datetime.datetime(2026,10,23,9)+datetime.timedelta(seconds=next(CNT))).isoformat()+'+00:00'
class Srv:
    def __init__(s):
        s.USERS={}; s.ROWS={}; s.PROF={}; s.PARTS={}; s.MEM=[]; s.POSTS={}; s.CMTS={}; s.STOCK={}; s.OBJ={}; s.DOCS={}; s.MADE={}; s.UNMIX=[]; s.HOLOG=[]; s.LEFT={}; s.noserver=False; s.calls=[]; s.CEO=set(); s.SKIP=set(); s.KEYS=[]; s.EVLOG=[]
        for i in range(1,5): s.PARTS['part-%d'%i]={'name':'%d파트'%i,'leader_id':None,'created':i}   # 회사 공통 1~4파트 (2026.11.25)
    def add_user(s,login,pw,leader=False,name='',chief=False,admin=False):
        email=login if '@' in login else login+'@dwfuneral.com'; lid=login.split('@')[0] if email.endswith('@dwfuneral.com') else email
        am={'dw_role':'leader'} if leader else {'dw_role':'chief'} if chief else {}
        if admin: am['dw_admin']=True
        uid='uid-'+login.split('@')[0]; s.USERS[email]=[pw,uid,am,{'name':name} if name else {}]
        s.PROF[uid]={'login_id':lid,'name':name}; s.MADE[uid]=1792710000000+len(s.MADE)*86400000; return uid
    # auth
    def auth(s,src,email,pw):
        u=s.USERS.get(email)
        if not u or u[0]!=pw: return {'error':'bad'}
        if u[1] in s.LEFT: return {'error':'banned','msg':'User is banned','code':'user_banned'}
        return {'user':{'id':u[1],'email':email,'app_metadata':dict(u[2]),'user_metadata':dict(u[3])}}
    def signup(s,src,email,pw,meta):
        if email in s.USERS: return {'error':'User already registered'}
        uid='uid-'+email.split('@')[0]; s.USERS[email]=[pw,uid,{},meta]; s.MADE[uid]=1792710000000+len(s.MADE)*86400000; s.PROF[uid]={'login_id':email.split('@')[0] if email.endswith('@dwfuneral.com') else email,'name':meta.get('name','')}
        return {'user':{'id':uid,'email':email,'app_metadata':{},'user_metadata':meta}}
    def getuser(s,src,uid):
        for e,u in s.USERS.items():
            if u[1]==uid: return {'user':{'id':uid,'email':e,'app_metadata':dict(u[2]),'user_metadata':dict(u[3])}}
        return {'error':{'message':'User not found','status':403}}
    def select(s,src,uid,app,since,a,b):
        rs=sorted([r for (u,ap,k,i),r in s.ROWS.items() if u==uid and ap==app and (not since or r['server_at']>since)],key=lambda r:r['server_at']); return copy.deepcopy(rs[a:b+1])
    def upsert(s,src,uid,rows):
        for r in rows:
            if r.get('user_id')!=uid: return {'error':{'message':'rls'}}
            k=(r['user_id'],r['app'],r['kind'],r['id']); old=s.ROWS.get(k)
            if old and r['updated_at']<old['updated_at']: continue
            n=dict(old or {}); n.update(r)
            if old and r.get('data') is None: n['data']=old['data']
            n['server_at']=now_iso(); s.ROWS[k]=n
        return {'ok':True}
    # helpers
    def leader(s,uid): return any(u[1]==uid and u[2].get('dw_role')=='leader' for u in s.USERS.values())
    def admin(s,uid): return any(u[1]==uid and u[2].get('dw_admin') is True for u in s.USERS.values())
    def chief(s,uid): return any(u[1]==uid and u[2].get('dw_role')=='chief' for u in s.USERS.values())
    def f_dw_people(s,me):
        if not s.admin(me): return s.no('notadmin')
        out=[]
        for uid,p in s.PROF.items():
            part=next((s.PARTS[a]['name'] for a,b,_ in s.MEM if b==uid and a in s.PARTS),None)
            out.append(dict(user_id=uid,login_id=p['login_id'],name=p['name'],leader=s.leader(uid),chief=s.chief(uid),admin=s.admin(uid),me=uid==me,part=part,leads=sum(1 for t in s.PARTS.values() if t['leader_id']==uid)))
        out.sort(key=lambda x:(0 if x['chief'] else 1 if x['leader'] else 2,x['name'] or x['login_id']))
        return s.ok(people=out)
    def f_dw_set_role(s,me,p_user,p_leader):
        if not s.admin(me): return s.no('notadmin')
        if p_user==me: return s.no('self')
        u=next((u for u in s.USERS.values() if u[1]==p_user),None)
        if not u: return s.no('nouser')
        if p_leader: u[2]['dw_role']='leader'; s.MEM=[m for m in s.MEM if m[1]!=p_user]
        else: u[2].pop('dw_role',None); u[2].pop('dw_admin',None)
        return s.ok()
    def f_dw_set_role_to(s,me,p_user,p_role):
        if not s.admin(me): return s.no('notadmin')
        if p_user==me: return s.no('self')
        r=str(p_role or '').strip().lower()
        if r not in ('leader','chief','member'): return s.no('role')
        u=next((u for u in s.USERS.values() if u[1]==p_user),None)
        if not u: return s.no('nouser')
        if r=='member': u[2].pop('dw_role',None); u[2].pop('dw_admin',None)
        else:
            if r=='chief': u[2].pop('dw_admin',None)
            u[2]['dw_role']=r; s.MEM=[m for m in s.MEM if m[1]!=p_user]
        return s.ok()
    def f_dw_chief_leaders(s,me):
        if not s.chief(me): return s.no('notchief')
        out=[dict(user_id=uid,login_id=p['login_id'],name=p['name'],parts=[t['name'] for t in sorted(s.PARTS.values(),key=lambda t:t['created']) if t['leader_id']==uid]) for uid,p in s.PROF.items() if s.leader(uid)]
        return s.ok(leaders=sorted(out,key=lambda x:x['name'] or x['login_id']))
    def f_dw_chief_records(s,me,p_kind,p_from=None,p_to=None):
        if not s.chief(me) or p_kind not in ('weekly','minute','review','ship'): return []
        lo=p_from or '0000'; hi=p_to or '9999'; out=[]
        for (u,ap,k,i),r in sorted(s.ROWS.items()):
            if ap!='forms' or r.get('deleted') or r.get('data') is None or not s.leader(u): continue
            d=r['data']
            if k=='state' and i in ('settings','reviewTitle'): pass
            elif k==p_kind:
                key=str(d.get('weekStart') or '') if k=='weekly' else i if k=='review' else str(d.get('date') or '')
                if not (lo<=key<=hi): continue
            else: continue
            out.append(dict(owner=u,rkind=k,rid=i,rdata=d,rupdated=r['updated_at']))
        return out
    def leads(s,p,uid): return p in s.PARTS and s.leader(uid)   # 파트장 = 모든 파트 (2026.11.25)
    def inpart(s,p,uid): return p in s.PARTS and (s.leader(uid) or ((p,uid) in [(a,b) for a,b,_ in s.MEM] and not s.leader(uid) and not s.chief(uid)))
    def fixed(s,p): import re; return p in s.PARTS and bool(re.fullmatch(r'[1-4]파트',s.PARTS[p]['name']))
    def name(s,uid): p=s.PROF.get(uid); return (p['name'] or p['login_id']) if p else '나간 직원'
    def lname(s,uid): return '' if uid is None else s.name(uid)
    def rpc(s,src,fn,uid,args,rng):
        s.calls.append(fn)
        if fn=='dw_delete_me':
            for e in [e for e,u in s.USERS.items() if u[1]==uid]: del s.USERS[e]
            return {'data':None}
        if s.noserver: return {'error':{'message':'Could not find the function public.'+fn,'code':'PGRST202'}}
        f=getattr(s,'f_'+fn,None)
        if not f: return {'error':{'message':'Could not find the function','code':'PGRST202'}}
        d=f(uid,**args)
        if rng is not None and isinstance(d,list): d=d[rng[0]:rng[1]+1]
        return {'data':copy.deepcopy(d)}
    def ok(s,**k): k['ok']=True; return k
    def no(s,why): return {'ok':False,'why':why}
    def f_dw_me(s,me):
        if me in s.LEFT: return s.no('left')
        p=s.PROF[me]; parts=[]
        for pid,t in sorted(s.PARTS.items(),key=lambda x:(x[1]['name'],x[1]['created'])):
            if s.inpart(pid,me): parts.append({'id':pid,'name':t['name'],'leader_id':t['leader_id'],'leader_name':s.lname(t['leader_id']),'mine':s.leader(me),'fixed':s.fixed(pid),'members':sum(1 for a,b,_ in s.MEM if a==pid)})
        u=s.user_of(me)
        return s.ok(user_id=me,login_id=p['login_id'],name=p['name'],leader=s.leader(me),admin=s.admin(me),chief=s.chief(me),parts=parts,
                    phone=p.get('phone',''),rank=p.get('rank',''),info_at=p.get('info_at',0),pw_reset=bool(u and u[2].get('dw_pw_reset')))
    def f_dw_set_name(s,me,p_name): s.PROF[me]['name']=p_name.strip()[:20]; s.PROF[me]['info_at']=s.now_ms(); return s.ok(name=s.PROF[me]['name'])
    # 내 정보 · 비밀번호 초기화 (2026.10.29)
    def now_ms(s): import time; return int(time.time()*1000)
    def user_of(s,uid): return next((u for u in s.USERS.values() if u[1]==uid),None)
    def f_dw_set_me(s,me,p):
        if not isinstance(p,dict): return s.no('bad')
        r=s.PROF[me]; t=int(p['at']) if str(p.get('at','')).isdigit() and len(str(p['at']))<=15 else 0; now=s.now_ms()
        if t<=0 or t>now+86400000: t=now
        if t>=r.get('info_at',0):
            for k in ('name','phone','rank'):
                if k in p: r[k]=str(p.get(k) or '').strip()[:20]
            r['info_at']=t; return s.ok(name=r['name'],phone=r.get('phone',''),rank=r.get('rank',''),info_at=t)
        return s.ok(stale=True,name=r['name'],phone=r.get('phone',''),rank=r.get('rank',''),info_at=r.get('info_at',0))
    def f_dw_reset_pw(s,me,p_user):
        if not p_user or p_user==me: return s.no('self')
        u=s.user_of(p_user)
        if not u: return s.no('nouser')
        ok=s.admin(me) or (s.leader(me) and not s.leader(p_user) and not s.chief(p_user) and not s.admin(p_user))
        if not ok: return s.no('deny')
        u[0]='12345678a'; u[2]['dw_pw_reset']=True
        return s.ok(name=s.name(p_user),pw='12345678a')
    def f_dw_pw_reset_done(s,me):
        u=s.user_of(me)
        if u[0]=='12345678a': return s.no('same')
        u[2].pop('dw_pw_reset',None); return s.ok()
    def updatepw(s,src,uid,pw):
        u=s.user_of(uid)
        if not u: return {'error':{'message':'User not found','status':403}}
        if len(pw)<6: return {'error':{'message':'Password should be at least 6 characters.','code':'weak_password','status':422}}
        if pw==u[0]: return {'error':{'message':'New password should be different from the old password.','code':'same_password','status':422}}
        u[0]=pw; return s.getuser(src,uid)
    def f_dw_part_create(s,me,p_name):
        if not s.leader(me): return s.no('notleader')
        n=p_name.strip()[:30]
        if not n: return s.no('name')
        s.MEM=[m for m in s.MEM if m[1]!=me]
        pid=str(uuid.uuid4()); s.PARTS[pid]={'name':n,'leader_id':me,'created':next(CNT)}; return s.ok(id=pid)
    def f_dw_part_rename(s,me,p_part,p_name):
        if not s.leads(p_part,me): return s.no('notleader')
        if s.fixed(p_part): return s.no('fixed')
        if not p_name.strip(): return s.no('name')
        s.PARTS[p_part]['name']=p_name.strip()[:30]; return s.ok()
    def f_dw_part_delete(s,me,p_part):
        if not s.leads(p_part,me): return s.no('notleader')
        if s.fixed(p_part): return s.no('fixed')
        del s.PARTS[p_part]; s.MEM=[m for m in s.MEM if m[0]!=p_part]
        for k in [k for k,q in s.POSTS.items() if q['part_id']==p_part]:
            del s.POSTS[k]
            for c in [c for c,v in s.CMTS.items() if v['post_id']==k]: del s.CMTS[c]
        return s.ok()
    def f_dw_part_add(s,me,p_part,p_login):
        if not s.leads(p_part,me): return s.no('notleader')
        l=p_login.strip().lower()
        if l.endswith('@dwfuneral.com'): l=l.split('@')[0]
        v=next((u for u,p in s.PROF.items() if p['login_id']==l),None)
        if not v: return s.no('nouser')
        if v==me: return s.no('self')
        if s.leader(v) or any(t['leader_id']==v for t in s.PARTS.values()): return s.no('leader')
        if s.chief(v): return s.no('chief')
        if v in s.LEFT: return s.no('left')
        if any(b==v and a!=p_part for a,b,_ in s.MEM): return s.no('otherpart')
        if any(a==p_part and b==v for a,b,_ in s.MEM): return s.no('already')
        s.MEM.append((p_part,v,now_iso())); return s.ok(user_id=v,name=s.name(v))
    def f_dw_part_remove(s,me,p_part,p_user):
        if not s.leads(p_part,me): return s.no('notleader')
        s.MEM=[m for m in s.MEM if not (m[0]==p_part and m[1]==p_user)]; return s.ok()
    def f_dw_part_people(s,me,p_part):
        if not s.inpart(p_part,me): return s.no('notmember')
        L=s.PARTS[p_part]['leader_id']; out=[dict(user_id=L,login_id=s.PROF[L]['login_id'],name=s.PROF[L]['name'],leader=True,me=L==me)] if L in s.PROF else []
        mem=[dict(user_id=b,login_id=s.PROF[b]['login_id'],name=s.PROF[b]['name'],leader=False,me=b==me,added_at=t) for a,b,t in s.MEM if a==p_part]
        return s.ok(people=out+sorted(mem,key=lambda x:x['name'] or x['login_id']))
    def post_json(s,q,me,lead,full=False):
        d=dict(id=q['id'],notice=q['notice'],title=q['title'],body=q['body'] if full else q['body'][:300],created_at=q['created_at'],updated_at=q['updated_at'],author=s.name(q['author_id']),mine=q['author_id']==me,can_delete=q['author_id']==me or lead)
        if full:
            d['part_id']=q['part_id']
            d['comments']=[dict(id=c['id'],body=c['body'],created_at=c['created_at'],author=s.name(c['author_id']),mine=c['author_id']==me,can_delete=c['author_id']==me or lead) for c in sorted(s.CMTS.values(),key=lambda c:c['created_at']) if c['post_id']==q['id']]
        else: d['comments']=sum(1 for c in s.CMTS.values() if c['post_id']==q['id'])
        return d
    def f_dw_posts_list(s,me,p_part,p_limit=100):
        if not s.inpart(p_part,me): return s.no('notmember')
        lead=s.leads(p_part,me); qs=sorted([q for q in s.POSTS.values() if q['part_id']==p_part],key=lambda q:(not q['notice'],[-ord(ch) for ch in q['created_at']]))
        return s.ok(posts=[s.post_json(q,me,lead) for q in qs[:p_limit]])
    def f_dw_post_get(s,me,p_id):
        q=s.POSTS.get(p_id)
        if not q: return s.no('gone')
        if not s.inpart(q['part_id'],me): return s.no('notmember')
        return s.ok(post=s.post_json(q,me,s.leads(q['part_id'],me),True))
    def f_dw_post_save(s,me,p_part,p_id,p_title,p_body,p_notice):
        if not s.inpart(p_part,me): return s.no('notmember')
        t=p_title.strip()[:100]; b=p_body[:5000]
        if not t and not b.strip(): return s.no('empty')
        if p_notice and not s.leads(p_part,me): return s.no('notleader')
        if p_id is None:
            i=str(uuid.uuid4()); ts=now_iso(); s.POSTS[i]=dict(id=i,part_id=p_part,author_id=me,notice=bool(p_notice),title=t,body=b,created_at=ts,updated_at=ts); return s.ok(id=i)
        q=s.POSTS.get(p_id)
        if not q or q['author_id']!=me or q['part_id']!=p_part: return s.no('denied')
        q.update(title=t,body=b,notice=bool(p_notice),updated_at=now_iso()); return s.ok(id=p_id)
    def f_dw_post_delete(s,me,p_id):
        q=s.POSTS.get(p_id)
        if not q: return s.ok()
        if not (q['author_id']==me or s.leads(q['part_id'],me)): return s.no('denied')
        del s.POSTS[p_id]
        for c in [c for c,v in s.CMTS.items() if v['post_id']==p_id]: del s.CMTS[c]
        return s.ok()
    def f_dw_comment_add(s,me,p_post,p_body):
        q=s.POSTS.get(p_post)
        if not q: return s.no('gone')
        if not s.inpart(q['part_id'],me): return s.no('notmember')
        b=p_body.strip()[:1000]
        if not b: return s.no('empty')
        i=str(uuid.uuid4()); s.CMTS[i]=dict(id=i,post_id=p_post,author_id=me,body=b,created_at=now_iso()); return s.ok(id=i)
    def f_dw_comment_delete(s,me,p_id):
        c=s.CMTS.get(p_id)
        if not c: return s.ok()
        q=s.POSTS[c['post_id']]
        if not (c['author_id']==me or s.leads(q['part_id'],me)): return s.no('denied')
        del s.CMTS[p_id]; return s.ok()
    def f_dw_notices(s,me,p_limit=3):
        qs=sorted([q for q in s.POSTS.values() if q['notice'] and s.inpart(q['part_id'],me)],key=lambda q:q['created_at'],reverse=True)[:p_limit]
        return s.ok(posts=[dict(id=q['id'],part_id=q['part_id'],part_name=s.PARTS[q['part_id']]['name'],title=q['title'],body=q['body'][:120],created_at=q['created_at'],author=s.name(q['author_id'])) for q in qs])
    def f_dw_member_records(s,me,p_part,p_user=None,p_month=None):
        import re
        if not s.leads(p_part,me): return []
        mem={b for a,b,_ in s.MEM if a==p_part}; out=[]
        for (u,ap,k,i),r in sorted(s.ROWS.items()):
            if u not in mem or ap!='funeral' or r.get('deleted') or r.get('data') is None: continue
            if p_user and u!=p_user: continue
            if not (k in ('case','env') or (k=='state' and i=='settings')): continue
            d=r['data']
            if k=='case':
                f=d.get('f') or {}; mon=case_month(d)
            elif k=='env':
                mon=str((d.get('edits') or {}).get('month')) if 'month' in (d.get('edits') or {}) else str((d.get('auto') or {}).get('month') or '')
            else: mon=''
            if p_month and k!='state' and mon!=p_month and re.match(r'^\d{4}-(0[1-9]|1[0-2])$',mon): continue
            out.append(dict(owner=u,rkind=k,rid=i,rdata=d,rupdated=r['updated_at']))
        return out
    # 물품 수령 · 불출 장부 (2026.10.27) — 파트장끼리 같이 씀, 고치기 · 지우기는 넣은 사람 또는 관리자
    def stock_json(s,r,me):
        return dict(id=r['id'],kind=r['kind'],loc=r['loc'],item=r['item'],qty=r['qty'],day=r['day'],party=r['party'],memo=r['memo'],deleted=r['deleted'],
                    created_at=r['created_at'],updated_at=r['updated_at'],server_at=r['server_at'],
                    author=s.name(r['author_id']) if r['author_id'] else '나간 직원',editor=s.name(r['editor_id']) if r['editor_id'] and r['editor_id']!=r['author_id'] else '',
                    mine=r['author_id']==me,can_edit=r['author_id']==me or s.admin(me))
    def f_dw_stock_list(s,me,p_since=None):
        if not s.leader(me): return s.no('notleader')
        since=None
        try: since=datetime.datetime.fromisoformat(p_since)-datetime.timedelta(minutes=2) if p_since else None
        except Exception: since=None
        rows=[r for r in sorted(s.STOCK.values(),key=lambda r:r['server_at']) if (since is None and not r['deleted']) or (since is not None and datetime.datetime.fromisoformat(r['server_at'])>since)]
        return s.ok(full=since is None,rows=[s.stock_json(r,me) for r in rows])
    def f_dw_stock_save(s,me,p):
        import re
        if not s.leader(me): return s.no('notleader')
        i=str(p.get('id') or '').strip()
        if not i or len(i)>40 or not re.match(r'^[A-Za-z0-9_-]+$',i): return s.no('bad')
        k=p.get('kind'); l=str(p.get('loc') or '').strip()[:20]; it=re.sub(r'\s+',' ',str(p.get('item') or '')).strip()[:60]
        if k not in ('in','out') or not l or not it: return s.no('empty')
        try:
            q=int(p.get('qty')); d=str(p.get('day')); datetime.date.fromisoformat(d); up=int(p.get('updated_at') or 0); dl=bool(p.get('deleted') or False)
        except Exception: return s.no('bad')
        if q<1 or q>1000000: return s.no('bad')
        old=s.STOCK.get(i); row=dict(kind=k,loc=l,item=it,qty=q,day=d,party=str(p.get('party') or '').strip()[:60],memo=str(p.get('memo') or '')[:500],deleted=dl,updated_at=up,server_at=now_iso(),editor_id=me)
        if not old:
            row.update(id=i,author_id=me,created_at=now_iso()); s.STOCK[i]=row; return s.ok(id=i)
        if not (old['author_id']==me or s.admin(me)): return s.no('denied')
        if up<old['updated_at']: return s.ok(id=i,stale=True)
        old.update(row); return s.ok(id=i)
    # 자료실 (2026.10.28) — 보기: 파트원 · 파트장 · 총괄실장 · 관리자, 올리기: 파트장 · 총괄실장 · 관리자, 고치기 · 지우기: 올린 사람 또는 관리자
    def doc_view(s,uid): return s.leader(uid) or s.chief(uid) or s.admin(uid) or any(b==uid for a,b,_ in s.MEM)
    def doc_up(s,uid): return s.leader(uid) or s.chief(uid) or s.admin(uid)
    def storage(s,src,op,uid,bucket,path,size):
        import json
        if s.noserver or bucket!='dw-docs': return {'error':'Bucket not found','status':404}
        if op=='upload':
            if not s.doc_up(uid) or path.split('/')[0]!=uid: return {'error':'new row violates row-level security policy','status':403}
            if size>50*1024*1024: return {'error':'The object exceeded the maximum allowed size','status':413}
            if path in s.OBJ: return {'error':'The resource already exists','status':409}
            s.OBJ[path]={'owner':uid,'size':size}; return {'ok':True}
        if op=='read':
            if not s.doc_view(uid) or path not in s.OBJ: return {'error':'Object not found','status':400}
            return {'ok':True}
        if op=='remove':
            out=[]
            for p in json.loads(path):
                if p in s.OBJ and ((s.doc_up(uid) and p.split('/')[0]==uid) or s.admin(uid)): del s.OBJ[p]; out.append(p)
            return {'removed':out}
        return {'error':'bad'}
    def f_dw_docs_list(s,me):
        if not s.doc_view(me): return s.no('notstaff')
        up=s.doc_up(me); ds=sorted([d for d in s.DOCS.values() if not d['deleted']],key=lambda d:d['created_at'],reverse=True)
        return s.ok(can_upload=up,used=sum(int(f.get('size') or 0) for d in ds for f in d['files']),
                    docs=[dict(id=d['id'],title=d['title'],body=d['body'],files=d['files'],created_at=d['created_at'],updated_at=d['updated_at'],
                               author=s.name(d['author_id']) if d['author_id'] else '나간 직원',mine=d['author_id']==me,can_edit=(d['author_id']==me and up) or s.admin(me)) for d in ds])
    def f_dw_doc_save(s,me,p):
        import re
        if not s.doc_up(me): return s.no('notup')
        t=re.sub(r'\s+',' ',str(p.get('title') or '')).strip()[:100]; b=str(p.get('body') or '')[:3000]
        if not t: return s.no('title')
        if not isinstance(p.get('files'),list): return s.no('bad')
        isnew=not str(p.get('id') or '').strip(); did=str(p.get('new_id') if isnew else p.get('id') or '')
        if not re.match(r'^[0-9a-f-]{36}$',did): return s.no('bad')
        old=s.DOCS.get(did)
        if isnew and old: return s.no('bad')
        if not isnew:
            if not old or old['deleted']: return s.no('gone')
            if not (old['author_id']==me or s.admin(me)): return s.no('denied')
        oldp={f['path']:f for f in (old['files'] if old else [])}; fs=[]
        for f in p['files']:
            pth=str(f.get('path') or '')
            if len(fs)>=10: return s.no('many')
            if pth in oldp: sz=oldp[pth]['size']
            else:
                if not re.match('^'+re.escape(me)+'/'+did+r'/[A-Za-z0-9._-]{1,80}$',pth): return s.no('bad')
                sz=s.OBJ[pth]['size'] if pth in s.OBJ else int(f.get('size') or 0)
            if any(x['path']==pth for x in fs): return s.no('bad')
            fs.append(dict(path=pth,name=(str(f.get('name') or '').strip() or '파일')[:150],size=sz,type=str(f.get('type') or '')[:100]))
        if not fs: return s.no('nofiles')
        others=sum(int(f['size'] or 0) for d in s.DOCS.values() if not d['deleted'] and d['id']!=did for f in d['files'])
        newsz=sum(int(f['size'] or 0) for f in fs); oldsz=sum(int(f['size'] or 0) for f in (old['files'] if old else []))
        if others+newsz>838860800 and newsz>oldsz: return s.no('full')   # 자료실 800MB (supabase-part.sql 과 같음)
        ts=now_iso()
        if isnew: s.DOCS[did]=dict(id=did,title=t,body=b,files=fs,author_id=me,deleted=False,created_at=ts,updated_at=ts); return s.ok(id=did,removed=[])
        removed=[x for x in oldp if not any(y['path']==x for y in fs)]
        old.update(title=t,body=b,files=fs,updated_at=ts); return s.ok(id=did,removed=removed)
    def f_dw_doc_delete(s,me,p_id):
        d=s.DOCS.get(p_id)
        if not d or d['deleted']: return s.ok(paths=[])
        if not ((d['author_id']==me and s.doc_up(me)) or s.admin(me)): return s.no('denied')
        d['deleted']=True; return s.ok(paths=[f['path'] for f in d['files']])
    # ---- 섞인 기록 정리 (supabase-part.sql dw_unmix_plan · dw_unmix_states · dw_admin_* 와 같은 규칙) ----
    def unmix_plan(s):
        import hashlib, json as _j
        live=[]
        for (u,ap,k,i),r in s.ROWS.items():
            d=r.get('data')
            if r.get('deleted') or k=='state' or d is None: continue
            if k=='review' and not str((d or {}).get('text') or '').strip(): continue
            dk=hashlib.md5(_j.dumps(d,sort_keys=True).encode()).hexdigest() if k in ('review','gnote') else ''
            live.append(dict(u=u,app=ap,kind=k,id=i,dk=dk,dev=r.get('device'),data=d))
        from collections import defaultdict
        g=defaultdict(list)
        for x in live: g[(x['app'],x['kind'],x['id'],x['dk'])].append(x)
        dup={k for k,v in g.items() if len({x['u'] for x in v})>1}
        uniq=defaultdict(set)
        for x in live:
            if x['dev'] and (x['app'],x['kind'],x['id'],x['dk']) not in dup: uniq[x['u']].add(x['dev'])
        devs=defaultdict(set)
        for x in live:
            if x['dev']: (devs[x['u']].update(uniq[x['u']]) if uniq[x['u']] else devs[x['u']].add(x['dev']))
        out=[]
        for k in dup:
            rows=[]
            for x in g[k]:
                d=x['data'] or {}; born=None
                for f in ('created','createdAt'):
                    v=str(d.get(f,'')) if isinstance(d,dict) else ''
                    if v.isdigit() and 12<=len(v)<=14 and born is None: born=int(v)
                made=s.MADE.get(x['u'],0); could=True if born is None else made<=born+3600000
                rows.append((not could, not (x['dev'] in devs[x['u']]), made, x['u'], x))
            rows.sort(key=lambda t:t[:4]); owner=rows[0][4]['u']
            for t in rows[1:]: out.append(dict(copy=t[4]['u'],owner=owner,app=t[4]['app'],kind=t[4]['kind'],id=t[4]['id']))
        return out
    def unmix_states(s):
        import hashlib
        st=[]
        for (u,ap,k,i),r in s.ROWS.items():
            d=r.get('data')
            if r.get('deleted') or k!='state' or not isinstance(d,dict): continue
            if ap=='funeral' and i=='settings': w,key='me',str((d.get('me') or {}).get('name') or '').strip()
            elif ap=='forms' and i=='settings': w,key='author',str(d.get('author') or '').strip()
            elif ap=='forms' and i=='signature':
                if not d.get('data'): continue
                w,key='sig',hashlib.md5(str(d.get('data')).encode()).hexdigest()
            else: continue
            if not key: continue
            st.append(dict(u=u,app=ap,kind=k,id=i,what=w,k=key,data=d,pn=str((s.PROF.get(u) or {}).get('name') or '').strip(),made=s.MADE.get(u,0)))
        from collections import defaultdict
        g=defaultdict(list)
        for x in st: g[(x['what'],x['k'])].append(x)
        out=[]
        for key,v in g.items():
            if len({x['u'] for x in v})<2: continue
            v=sorted(v,key=lambda x:(not (x['what']!='sig' and x['pn'] and x['pn']==x['k']), x['made'], x['u'])); o=v[0]
            for x in v[1:]:
                if x['what']!='sig' and x['pn'] and x['pn']==x['k']: continue
                if x['what']=='me':
                    m=dict(x['data'].get('me') or {}); om=o['data'].get('me') or {}
                    m['name']=x['pn']; m['phone']='' if str(m.get('phone') or '')==str(om.get('phone') or '') else m.get('phone',''); m['rank']='' if str(m.get('rank') or '')==str(om.get('rank') or '') else m.get('rank','')
                    fix=dict(x['data']); fix['me']=m
                elif x['what']=='author': fix=dict(x['data']); fix['author']=x['pn']
                else: fix={'none':True}
                out.append(dict(user=x['u'],what=x['what'],owner=o['u'],app=x['app'],kind=x['kind'],id=x['id'],fix=fix))
        return out
    def f_dw_admin_mixed(s,me):
        if not s.admin(me): return s.no('denied')
        from collections import defaultdict
        pr=defaultdict(list)
        for x in s.unmix_plan(): pr[(x['copy'],x['owner'])].append(x)
        pairs=[dict(copy=c,owner=o,n=len(v),funeral=sum(1 for x in v if x['app']=='funeral'),forms=sum(1 for x in v if x['app']=='forms'),company=sum(1 for x in v if x['app']=='company'),
                    copy_name=s.name(c),owner_name=s.name(o),samples=[x['kind']+' '+x['id'] for x in v][:4]) for (c,o),v in pr.items()]
        pairs.sort(key=lambda x:-x['n'])
        states=[dict(user=x['user'],what=x['what'],owner=x['owner'],user_name=s.name(x['user']),owner_name=s.name(x['owner'])) for x in s.unmix_states()]
        bs=[dict(batch=b['batch'],at=b['at'],n=len(b['rows'])) for b in reversed(s.UNMIX)][:5]
        return s.ok(pairs=pairs,states=states,batches=bs)
    def f_dw_admin_unmix(s,me,p):
        if not s.admin(me): return s.no('denied')
        import uuid as _u, time
        t=int(time.time()*1000); prs={tuple(x) for x in (p.get('pairs') or [])}; sts={tuple(x) for x in (p.get('states') or [])}
        rows=[]; n=ns=0
        for x in s.unmix_plan():
            if (x['copy'],x['owner']) in prs:
                r=s.ROWS[(x['copy'],x['app'],x['kind'],x['id'])]; rows.append(dict(key=(x['copy'],x['app'],x['kind'],x['id']),what='copy',prev=None))
                r.update(deleted=True,updated_at=max(r['updated_at']+1,t),device='unmix',server_at=now_iso()); n+=1
        for x in s.unmix_states():
            if (x['user'],x['what']) in sts:
                r=s.ROWS[(x['user'],x['app'],x['kind'],x['id'])]; rows.append(dict(key=(x['user'],x['app'],x['kind'],x['id']),what=x['what'],prev=copy.deepcopy(r['data'])))
                r.update(data=x['fix'],updated_at=max(r['updated_at']+1,t),device='unmix',server_at=now_iso()); ns+=1
        if not rows: return s.ok(n=0,states=0)
        b=str(_u.uuid4()); s.UNMIX.append(dict(batch=b,at=now_iso(),rows=rows)); return s.ok(batch=b,n=n,states=ns)
    def f_dw_admin_unmix_undo(s,me,p_batch):
        if not s.admin(me): return s.no('denied')
        import time
        t=int(time.time()*1000); n=ns=0
        for b in [b for b in s.UNMIX if b['batch']==p_batch]:
            for x in b['rows']:
                r=s.ROWS.get(x['key'])
                if not r: continue
                if x['what']=='copy': r.update(deleted=False,updated_at=max(r['updated_at']+1,t),device='unmix',server_at=now_iso()); n+=1
                elif x['prev'] is not None: r.update(data=x['prev'],updated_at=max(r['updated_at']+1,t),device='unmix',server_at=now_iso()); ns+=1
        s.UNMIX=[b for b in s.UNMIX if b['batch']!=p_batch]
        return s.ok(n=n,states=ns)
    # 행사 인수인계 (2026.11.14) — supabase-part.sql dw_handover_people · dw_case_handover · dw_case_handover_undo 와 같은 규칙
    def f_dw_handover_people(s,me):
        if not s.leader(me): return s.no('denied')
        mine=lambda uid:any(b==uid and a in s.PARTS for a,b,_ in s.MEM)
        out=[]
        for uid,p in s.PROF.items():
            if uid==me or s.chief(uid) or uid in s.LEFT: continue
            part=next((s.PARTS[a]['name'] for a,b,_ in s.MEM if b==uid and a in s.PARTS),None)
            out.append(dict(user_id=uid,login_id=p['login_id'],name=p['name'],rank=p.get('rank',''),leader=s.leader(uid),mine=mine(uid),part=part))
        out.sort(key=lambda x:(not x['mine'],(x['name'] or '').strip() or x['login_id'],x['login_id']))
        return s.ok(people=out)
    def ho_put(s,uid,r,data,t):
        k=(uid,r['app'],r['kind'],r['id']); old=s.ROWS.get(k)
        up=max(t,old['updated_at']+1) if old else t
        s.ROWS[k]=dict(user_id=uid,app=r['app'],kind=r['kind'],id=r['id'],data=data,deleted=False,updated_at=up,device='handover',server_at=now_iso())
    def f_dw_case_handover(s,me,p):
        import time
        if not s.leader(me): return s.no('denied')
        cid=str(p.get('case_id') or '').strip(); tgt=str(p.get('to') or '').strip()
        if not cid: return s.no('nocase')
        if not tgt or tgt not in s.PROF or tgt in s.LEFT: return s.no('noone')
        if tgt==me: return s.no('self')
        if s.chief(tgt): return s.no('chief')
        src=s.ROWS.get((me,'funeral','case',cid))
        if not src or src.get('deleted') or src.get('data') is None: return s.no('nocase')
        t=int(time.time()*1000)
        envs=sorted(i for (u,ap,k,i),r in s.ROWS.items() if u==me and ap=='funeral' and k=='env' and not r.get('deleted') and r.get('data') is not None and str(r['data'].get('sourceCaseId'))==cid)
        meta=dict(at=t,envSkip=str(p.get('env_skip')).lower()=='true',**{'from':me,'fromName':s.name(me),'to':tgt,'toName':s.name(tgt)})
        for i in envs:
            r=s.ROWS[(me,'funeral','env',i)]; s.ho_put(tgt,r,dict(copy.deepcopy(r['data']),updated=t),t)
        s.ho_put(tgt,src,dict(copy.deepcopy(src['data']),handover=meta,updated=t),t)
        for k in [('case',cid)]+[('env',i) for i in envs]:
            r=s.ROWS[(me,'funeral')+k]; r.update(deleted=True,updated_at=max(r['updated_at']+1,t),device='handover',server_at=now_iso())
        s.HOLOG.append(dict(case_id=cid,from_id=me,to_id=tgt,env_ids=envs,at=t,undone=False))
        return s.ok(at=t,envs=len(envs),env_ids=envs,to_name=s.name(tgt))
    def f_dw_case_handover_undo(s,me,p):
        import time
        cid=str(p.get('case_id') or '').strip(); t=int(time.time()*1000)
        lg=next((l for l in s.HOLOG if l['from_id']==me and l['case_id']==cid and l['at']==p.get('at') and not l['undone']),None)
        if not lg: return s.no('nolog')
        if t-lg['at']>600000: return s.no('late')
        tc=s.ROWS.get((lg['to_id'],'funeral','case',cid))
        if not tc or tc.get('deleted') or tc.get('data') is None: return s.no('gone')
        rows=[r for (u,ap,k,i),r in s.ROWS.items() if u==lg['to_id'] and ap=='funeral' and not r.get('deleted') and r.get('data') is not None
              and ((k=='env' and (i in lg['env_ids'] or str(r['data'].get('sourceCaseId'))==cid)) or (k=='case' and i==cid))]
        rows.sort(key=lambda r:r['kind']=='case'); n=0
        for r in rows:
            up=max(t,r['updated_at']+1); d=copy.deepcopy(r['data']); d.pop('handover',None); d['updated']=up
            s.ho_put(me,r,d,up); n+=1
        for r in rows: r.update(deleted=True,updated_at=max(r['updated_at']+1,t),device='handover',server_at=now_iso())
        lg['undone']=True
        return s.ok(n=n)
    # 장례일정표 문의 담당 고르기 (2026.11.14) — supabase-part.sql dw_staff_contacts 와 같은 규칙
    def f_dw_staff_contacts(s,me):
        if s.chief(me): return s.no('denied')
        lead=s.leader(me)
        def mine(uid):
            for a,b,_ in s.MEM:
                if a not in s.PARTS: continue
                t=s.PARTS[a]
                if s.leader(me) and b==uid: return True
                if b==me and (s.leader(uid) or any(a2==a and b2==uid for a2,b2,_ in s.MEM)): return True
            return False
        out=[]
        for uid,p in s.PROF.items():
            if s.chief(uid) or uid in s.LEFT: continue
            mn=mine(uid)
            if not (lead or uid==me or mn): continue
            out.append(dict(user_id=uid,login_id=p['login_id'],name=p['name'],rank=p.get('rank',''),phone=p.get('phone',''),leader=s.leader(uid),me=uid==me,mine=mn))
        out.sort(key=lambda x:(not x['me'],not x['mine'],(x['name'] or '').strip() or x['login_id'],x['login_id']))
        return s.ok(people=out)
    # 직원 명단 (2026.11.14) — supabase-part.sql dw_staff_list · dw_staff_set · dw_staff_kick · dw_staff_restore 와 같은 규칙
    def staff_can(s,me,u):
        if not me or not u or me==u: return False
        if s.admin(me): return True
        return s.leader(me) and not s.leader(u) and not s.chief(u) and not s.admin(u)   # 파트장 = 직원 모두 (2026.11.25)
    def part_of(s,u):
        ps=sorted([a for a,b,_ in s.MEM if b==u and a in s.PARTS],key=lambda a:s.PARTS[a]['created'])
        return ps[0] if ps else None
    def f_dw_staff_list(s,me):
        adm=s.admin(me); lead=s.leader(me)
        if not adm and not lead: return s.no('denied')
        out=[]
        for uid,p in s.PROF.items():
            mine=lead and any(b==uid and a in s.PARTS for a,b,_ in s.MEM); gone=uid in s.LEFT
            if not (adm or uid==me or (lead and not gone)): continue
            pid=s.part_of(uid); lp=s.LEFT.get(uid,{}).get('part')
            out.append(dict(user_id=uid,login_id=p['login_id'],name=p['name'],rank=p.get('rank',''),phone=p.get('phone',''),joined=s.MADE.get(uid,0),
                leader=s.leader(uid),chief=s.chief(uid),admin=s.admin(uid),me=uid==me,mine=mine,part_id=pid,part=s.PARTS[pid]['name'] if pid else None,
                leads=sum(1 for t in s.PARTS.values() if t['leader_id']==uid),left=gone,left_at=s.LEFT.get(uid,{}).get('at'),left_part=s.PARTS[lp]['name'] if lp in s.PARTS else None,
                can_edit=s.staff_can(me,uid) and not gone,can_pw=s.staff_can(me,uid) and not gone,
                can_role=adm and uid!=me and not s.admin(uid) and not gone,can_part=(adm or lead) and uid!=me and not s.leader(uid) and not s.chief(uid) and not gone,
                can_kick=adm and uid!=me and not s.admin(uid)))
        rk=lambda x:0 if x['chief'] else 1 if x['leader'] else 2
        out.sort(key=lambda x:(x['left'],not x['me'],rk(x),(x['name'] or '').strip() or x['login_id'],x['login_id']))
        parts=[dict(id=k,name=t['name'],leader_id=t['leader_id'],leader_name=s.lname(t['leader_id'])) for k,t in sorted(s.PARTS.items(),key=lambda x:(x[1]['name'],x[1]['created']))]
        return s.ok(admin=adm,parts=parts,people=out)
    def f_dw_staff_set(s,me,p):
        if not isinstance(p,dict): return s.no('bad')
        u=str(p.get('user') or '')
        if u not in s.PROF: return s.no('nouser')
        if u==me: return s.no('self')
        if not s.staff_can(me,u): return s.no('deny')
        if u in s.LEFT: return s.no('left')
        r=s.PROF[u]
        if any(k in p for k in ('name','rank','phone')):
            for k in ('name','rank','phone'):
                if k in p: r[k]=str(p.get(k) or '').strip()[:20]
            r['info_at']=max(r.get('info_at',0)+1,s.now_ms())
        if 'part' in p:
            if not s.admin(me) and not s.leader(me): return s.no('deny')
            if s.leader(u) or s.chief(u): return s.no('leader')
            pid=str(p.get('part') or '').strip() or None
            if pid and pid not in s.PARTS: return s.no('nopart')
            s.MEM=[m for m in s.MEM if not (m[1]==u and m[0]!=pid)]
            if pid and not any(a==pid and b==u for a,b,_ in s.MEM): s.MEM.append((pid,u,now_iso()))
        pid=s.part_of(u)
        return s.ok(name=r['name'],rank=r.get('rank',''),phone=r.get('phone',''),part=s.PARTS[pid]['name'] if pid else None)
    def f_dw_staff_kick(s,me,p_user):
        if not s.admin(me): return s.no('notadmin')
        if not p_user or p_user==me: return s.no('self')
        if not s.user_of(p_user): return s.no('nouser')
        if s.admin(p_user): return s.no('admin')
        if p_user in s.LEFT: return s.ok(already=True,name=s.name(p_user))
        s.LEFT[p_user]={'at':s.now_ms(),'part':s.part_of(p_user)}
        s.MEM=[m for m in s.MEM if m[1]!=p_user]
        return s.ok(name=s.name(p_user))
    def f_dw_staff_restore(s,me,p_user):
        if not s.admin(me): return s.no('notadmin')
        if p_user not in s.PROF: return s.no('nouser')
        lp=s.LEFT.pop(p_user,{}).get('part'); back=None
        if lp in s.PARTS and not s.leader(p_user) and not s.chief(p_user) and not any(b==p_user for a,b,_ in s.MEM):
            s.MEM.append((lp,p_user,now_iso())); back=s.PARTS[lp]['name']
        return s.ok(name=s.name(p_user),part=back)
    # ---------- 대표자 행사관리 (2026.12.20, tools/supabase-ceo.sql 과 같은 규칙) ----------
    def ceo(s,uid): return uid in s.CEO and uid not in s.LEFT
    @staticmethod
    def ev_name(v):
        import re
        v=str(v or '').strip(); x=re.sub(r'\s*(총괄실장|본부장|파트장|팀장|실장|과장|차장|부장|대리|주임|사원|대표|이사|소장|원장|지도사|님)$','',v).strip()
        return x if len(x)>=2 else v
    @staticmethod
    def ev_d(v):
        import re
        v=str(v or ''); return v[:10] if re.match(r'^\d{4}-\d{2}-\d{2}',v) else None
    def ev_company(s,uid,d):
        if d.get('quick') is True and d.get('coPicked') is not True: return ''
        cid=str(d.get('companyId') or '')
        if cid=='etc': return str((d.get('f') or {}).get('coName') or '').strip()
        st=s.ROWS.get((uid,'funeral','state','settings'))
        for c in ((st or {}).get('data') or {}).get('companies') or []:
            if c.get('id')==cid and str(c.get('name') or '').strip(): return str(c['name']).strip()
        if str(d.get('coNm') or '').strip(): return str(d['coNm']).strip()
        return {'daehan':'대한선진(국향)','sjsanlim':'산림조합라이프'}.get(cid,'')
    def ev_rows(s):
        import re
        kst=lambda ms:(datetime.datetime.utcfromtimestamp(ms/1000)+datetime.timedelta(hours=9)).strftime('%Y-%m-%d')
        today=(datetime.datetime.utcnow()+datetime.timedelta(hours=9)).strftime('%Y-%m-%d')
        by={}
        for (u,ap,k,i),r in s.ROWS.items():
            if ap=='funeral' and k=='case' and r.get('data') is not None: by.setdefault(i,[]).append(r)
        out=[]
        for cid,rs in by.items():
            live=[r for r in rs if not r.get('deleted')]
            r=sorted(rs,key=lambda x:(1 if x.get('deleted') else 0,-int(x.get('updated_at') or 0)))[0]
            d=r['data']; f=d.get('f') or {}; sv=d.get('s') or {}; uid=r['user_id']; pr=s.PROF.get(uid) or {}
            staff=s.ev_name(f.get('staff')) or s.ev_name(pr.get('name') or pr.get('login_id'))
            co=s.ev_company(uid,d); grp='현진시닝' if '현진시닝' in re.sub(r'\s','',co) else '미확인' if not co else '그 외 타상조'
            cr=d.get('created') if isinstance(d.get('created'),(int,float)) and 1e11<d['created']<1e13 else None
            up=max(int(r.get('updated_at') or 0),int(d.get('updated') or 0) if isinstance(d.get('updated'),(int,float)) else 0)
            dep=s.ev_d(f.get('depart')); recv=s.ev_d(f.get('recv'))
            if not recv and cr:
                recv=kst(cr)
                if dep and recv>dep: recv=None
            if not recv: recv=next((s.ev_d(f.get(x)) for x in ['depart','cremDate','hagwanDate','death'] if s.ev_d(f.get(x))),None)
            if not recv and up: recv=kst(up)
            steps=d.get('steps') or {}; conf,cby=False,''
            if isinstance(steps.get('out'),(int,float)): conf,cby=True,'copy'
            elif sv.get('sentAt'): conf,cby=True,'sent'
            elif d.get('closed'): conf,cby=True,'closed'
            elif (cr or up) and (cr or up)<1793286000000 and dep and dep<today and co and (str(f.get('place') or '').strip() or str(f.get('name') or '').strip()): conf,cby=True,'legacy'
            out.append(dict(id=cid,no=re.sub(r'\s*번$','',str(f.get('eventNo') or '').strip()),staff=staff,co=co,client=str(f.get('company') or '').strip() if grp=='현진시닝' else '',grp=grp,
                urn=str(sv.get('urnType') or '').strip(),um=str(sv.get('urnAsk') or ''),recv=recv,dep=dep,conf=conf,cby=cby,sent=sv.get('sentAt') or None,
                closed=d.get('closed') or None,**{'del':not live},skip=cid in s.SKIP,copies=len(live),cr=cr,up=up or None,owner=uid,oname=pr.get('name') or pr.get('login_id') or '',
                place=str(f.get('place') or '').strip()[:80],prod=str(f.get('product') or '').strip()[:80],
                meth='매장' if str(f.get('method') or '').strip()=='매장' else '화장' if (str(f.get('method') or '').strip()=='화장' or str(f.get('cremName') or '').strip() or str(f.get('cremDate') or '').strip()) else ''))
        return out
    def f_dw_ceo_me(s,me):
        if not s.ceo(me): return s.ok(ceo=False)
        R=s.ev_rows(); u=s.user_of(me)
        email=next((e for e,x in s.USERS.items() if x[1]==me),'')
        return s.ok(ceo=True,email=email,name=(s.PROF.get(me) or {}).get('name',''),errors=0,backup=len(s.ROWS),
            stats=dict(total=len(R),confirmed=sum(1 for r in R if r['conf'] and not r['del'] and not r['skip']),draft=sum(1 for r in R if not r['conf'] and not r['del']),
                       deleted=sum(1 for r in R if r['del']),skip=sum(1 for r in R if r['skip'] and not r['del']),copies=sum(1 for r in R if r['copies']>1 and not r['del']),
                       legacy=sum(1 for r in R if r['cby']=='legacy' and not r['del']),last=now_iso()))
    def f_dw_ceo_events(s,me,p_from,p_to):
        if not s.ceo(me): return s.no('denied')
        a,b=s.ev_d(p_from),s.ev_d(p_to)
        if not a or not b or b<a: return s.no('range')
        rows=[r for r in s.ev_rows() if (r['recv'] and a<=r['recv']<=b) or (r['dep'] and a<=r['dep']<=b)]
        rows.sort(key=lambda r:(r['recv'] or ''),reverse=True)
        return s.ok(today=(datetime.datetime.utcnow()+datetime.timedelta(hours=9)).strftime('%Y-%m-%d'),rows=rows)
    def f_dw_ceo_case_log(s,me,p_case):
        if not s.ceo(me): return s.no('denied')
        return s.ok(log=[l for l in s.EVLOG if l['case']==p_case][::-1])
    def f_dw_ceo_skip(s,me,p_case,p_on):
        if not s.ceo(me): return s.no('denied')
        (s.SKIP.add if p_on else s.SKIP.discard)(p_case); s.EVLOG.append(dict(case=p_case,at=now_iso(),action='skip' if p_on else 'unskip',by=s.name(me),before={},after={'skip':bool(p_on)})); return s.ok()
    def f_dw_ceo_restore(s,me,p_case):
        if not s.ceo(me): return s.no('denied')
        rs=[(k,r) for k,r in s.ROWS.items() if k[1]=='funeral' and k[2]=='case' and k[3]==p_case and r.get('data') is not None]
        if any(not r.get('deleted') for k,r in rs): return s.no('live')
        if not rs: return s.no('nocase')
        k,r=max(rs,key=lambda x:x[1].get('updated_at') or 0); r['deleted']=False; r['updated_at']=s.now_ms(); r['device']='restore'; r['server_at']=now_iso()
        s.EVLOG.append(dict(case=p_case,at=now_iso(),action='restore_req',by=s.name(me),before={},after={})); return s.ok(owner_name=s.name(k[0]))
    def f_dw_ceo_rebuild(s,me):
        if not s.ceo(me): return s.no('denied')
        return s.ok(cases=len(s.ev_rows()))
    def f_dw_ceo_api_keys(s,me):
        if not s.ceo(me): return s.no('denied')
        return s.ok(keys=[dict(k) for k in s.KEYS])
    def f_dw_ceo_api_key_new(s,me,p_name):
        if not s.ceo(me): return s.no('denied')
        k='dwk_'+uuid.uuid4().hex+'abcd1234'[:8]; s.KEYS.append(dict(id=str(uuid.uuid4()),name=p_name or 'ChatGPT 행사수첩',tail=k[-4:],created_at=now_iso(),last_used_at=None,revoked_at=None,calls=0)); return s.ok(key=k,id=s.KEYS[-1]['id'])
    def f_dw_ceo_api_key_off(s,me,p_id):
        if not s.ceo(me): return s.no('denied')
        for k in s.KEYS:
            if k['id']==p_id: k['revoked_at']=now_iso()
        return s.ok()
def wire(ctx,srv,mockjs):
    ctx.route('**/vendor/supabase.js', lambda r: r.fulfill(status=200,content_type='application/javascript',body=mockjs))
    for n,f in [('mockUpdatePw',srv.updatepw),('mockAuth',srv.auth),('mockSignUp',srv.signup),('mockGetUser',srv.getuser),('mockRpc',srv.rpc),('mockSelect',srv.select),('mockUpsert',srv.upsert),('mockStorage',srv.storage)]: ctx.expose_binding(n,f)
