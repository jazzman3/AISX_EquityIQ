"""EquityIQ: bounded, auditable portfolio-company automation."""
import os, sqlite3, json, hashlib, secrets, re, time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

app=FastAPI(title='AISX EquityIQ',version='1.0.0')
def now(): return datetime.now(timezone.utc).isoformat()
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def fail(status,msg): raise HTTPException(status,msg)
def encode(x): return json.dumps(x,sort_keys=True,separators=(',',':'))
@contextmanager
def db():
    path=os.getenv('EQUITYIQ_DB','data/equityiq.db'); Path(path).parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=15); c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, token TEXT UNIQUE, role TEXT, company TEXT, active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS companies(id TEXT PRIMARY KEY,name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,company TEXT REFERENCES companies(id),kind TEXT,body TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS actions(id TEXT PRIMARY KEY,company TEXT REFERENCES companies(id),creator TEXT,approver TEXT,status TEXT,body TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT,actor TEXT,company TEXT,event TEXT,body TEXT,created TEXT,prev TEXT,hash TEXT);
        CREATE INDEX IF NOT EXISTS records_scope ON records(company,kind);''')
        token=os.getenv('EQUITYIQ_ADMIN_TOKEN','')
        if len(token)>=32:
            c.execute('INSERT OR IGNORE INTO users(id,token,role,company) VALUES (?,?,?,?)',('bootstrap',digest(token),'admin','*'))
        c.commit(); yield c; c.commit()
    except: c.rollback(); raise
    finally: c.close()
def audit(c,u,company,event,body):
    prev=c.execute('SELECT hash FROM audit ORDER BY seq DESC LIMIT 1').fetchone(); prev=prev[0] if prev else '0'*64
    stamp=now(); payload=encode(body); h=digest(encode([u['id'],company,event,payload,stamp,prev])); c.execute('INSERT INTO audit(actor,company,event,body,created,prev,hash) VALUES (?,?,?,?,?,?,?)',(u['id'],company,event,payload,stamp,prev,h))
def auth(authorization:str=Header(default='')):
    if not authorization.startswith('Bearer '): fail(401,'Bearer token required')
    with db() as c: u=c.execute('SELECT id,role,company FROM users WHERE token=? AND active=1',(digest(authorization[7:]),)).fetchone()
    if not u: fail(401,'Invalid token')
    return dict(u)
def role(u,*roles):
    if u['role'] not in roles: fail(403,'Role denied')
def scope(c,u,company):
    if u['company'] not in ('*',company): fail(403,'Company denied')
    if not c.execute('SELECT 1 FROM companies WHERE id=?',(company,)).fetchone(): fail(404,'Company not found')
def uid(): return secrets.token_hex(12)
def put(c,u,co,kind,body):
    i=uid(); c.execute('INSERT INTO records VALUES (?,?,?,?,?)',(i,co,kind,encode(body),now())); audit(c,u,co,kind+'.created',{'id':i}); return {'id':i,'kind':kind,**body}
def rows(c,co,kind):
    return [{'id':r['id'],**json.loads(r['body'])} for r in c.execute('SELECT * FROM records WHERE company=? AND kind=? ORDER BY rowid',(co,kind))]
class Strict(BaseModel): model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class Company(Strict): name:str=Field(min_length=1,max_length=120)
class User(Strict): role:Literal['analyst','approver','viewer']; company:str
class Assessment(Strict): data:int=Field(ge=0,le=5); architecture:int=Field(ge=0,le=5); security:int=Field(ge=0,le=5); people:int=Field(ge=0,le=5); governance:int=Field(ge=0,le=5); evidence:str=Field(min_length=1,max_length=4000)
class Architecture(Strict): system:str=Field(min_length=1,max_length=120); legacy:bool; monitored:bool; automated_tests:bool; access_controls:bool; evidence:str=Field(min_length=1,max_length=4000)
class Opportunity(Strict): title:str=Field(min_length=1,max_length=200); annual_benefit_cents:int=Field(ge=0,le=10**12); annual_operating_cents:int=Field(ge=0,le=10**12); implementation_cents:int=Field(gt=0,le=10**12); complexity:int=Field(ge=1,le=5); risk:int=Field(ge=1,le=5); evidence:str=Field(min_length=1,max_length=4000)
class Document(Strict): title:str=Field(min_length=1,max_length=200); text:str=Field(min_length=1,max_length=30000)
class Query(Strict): question:str=Field(min_length=1,max_length=1000)
class Action(Strict): opportunity_id:str; title:str=Field(min_length=1,max_length=200); owner:str=Field(min_length=1,max_length=120)
class Evaluation(Strict): action_id:str; passed:bool; expected:str=Field(min_length=1,max_length=2000); actual:str=Field(min_length=1,max_length=2000)
class Value(Strict): opportunity_id:str; period:str=Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$'); savings_cents:int=Field(ge=0,le=10**12); incremental_cost_cents:int=Field(ge=0,le=10**12); evidence:str=Field(min_length=1,max_length=4000)
class Handoff(Strict): opportunity_id:str; owner:str=Field(min_length=1,max_length=120); runbook:str=Field(min_length=1,max_length=4000); tests_passed:bool; security_reviewed:bool; rollback_tested:bool; training_completed:bool
@app.get('/health')
def health(): return {'status':'ok'}
@app.get('/ready')
def ready():
    with db() as c:
        if not c.execute('SELECT 1 FROM users WHERE role=\'admin\' AND active=1').fetchone(): fail(503,'Admin not configured')
    return {'status':'ready'}
@app.post('/api/companies',status_code=201)
def company(x:Company,u=Depends(auth)):
    role(u,'admin'); i=uid()
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); c.execute('INSERT INTO companies VALUES (?,?)',(i,x.name)); audit(c,u,i,'company.created',{'name':x.name})
    return {'id':i,'name':x.name}
@app.get('/api/companies')
def companies(u=Depends(auth)):
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM companies WHERE ?=\'*\' OR id=?',(u['company'],u['company']))]
@app.post('/api/users',status_code=201)
def user(x:User,u=Depends(auth)):
    role(u,'admin'); token=secrets.token_urlsafe(32); i=uid()
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,x.company); c.execute('INSERT INTO users(id,token,role,company) VALUES (?,?,?,?)',(i,digest(token),x.role,x.company)); audit(c,u,x.company,'user.created',{'id':i,'role':x.role})
    return {'id':i,'token':token}
@app.delete('/api/users/{i}')
def revoke(i:str,u=Depends(auth)):
    role(u,'admin')
    if i=='bootstrap': fail(400,'Bootstrap cannot be revoked here')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); r=c.execute('SELECT company FROM users WHERE id=?',(i,)).fetchone()
        if not r: fail(404,'User not found')
        c.execute('UPDATE users SET active=0 WHERE id=?',(i,)); audit(c,u,r[0],'user.revoked',{'id':i})
    return {'revoked':i}
def save(co,kind,body,u):
    role(u,'admin','analyst')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co); return put(c,u,co,kind,body)
@app.post('/api/{co}/assessments')
def assessment(co:str,x:Assessment,u=Depends(auth)):
    d=x.model_dump(); score=4*sum(d[k] for k in ('data','architecture','security','people','governance')); return save(co,'assessment',{**d,'readiness':score,'due_diligence':'high risk' if min(x.security,x.governance)<3 else 'review required'},u)
@app.post('/api/{co}/architecture')
def architecture(co:str,x:Architecture,u=Depends(auth)):
    recommendations=[v for k,v in [('legacy','Assess incremental modernization'),('monitored','Add observability'),('automated_tests','Add regression tests'),('access_controls','Implement least privilege')] if (x.legacy if k=='legacy' else not getattr(x,k))]; return save(co,'architecture',{**x.model_dump(),'recommendations':recommendations},u)
@app.post('/api/{co}/opportunities')
def opportunity(co:str,x:Opportunity,u=Depends(auth)):
    net=x.annual_benefit_cents-x.annual_operating_cents; roi=round((net-x.implementation_cents)/x.implementation_cents*100,2); return save(co,'opportunity',{**x.model_dump(),'annual_net_cents':net,'year_one_roi_pct':roi,'payback_months':round(12*x.implementation_cents/net,2) if net>0 else None,'priority':round(max(0,net)/(x.complexity*x.risk),2)},u)
@app.post('/api/{co}/documents')
def document(co:str,x:Document,u=Depends(auth)): return save(co,'document',x.model_dump(),u)
@app.post('/api/{co}/search')
def search(co:str,x:Query,u=Depends(auth)):
    tokens=set(re.findall(r'\w+',x.question.lower()))-{'the','a','is','of','and','to','in','what','how'}
    with db() as c:
        scope(c,u,co); hits=[]
        for d in rows(c,co,'document'):
            for start in range(0,len(d['text']),700):
                chunk=d['text'][start:start+900]; score=len(tokens&set(re.findall(r'\w+',chunk.lower())))
                if score: hits.append({'document_id':d['id'],'title':d['title'],'offset':start,'excerpt':chunk,'score':score})
        hits.sort(key=lambda h:h['score'],reverse=True); return {'evidence':hits[:5],'answer': 'Review cited excerpts; no generated factual claims.' if hits else 'Insufficient evidence.'}
def require_record(c,co,kind,i):
    if not c.execute('SELECT 1 FROM records WHERE company=? AND kind=? AND id=?',(co,kind,i)).fetchone(): fail(404,'Referenced record not found')
@app.post('/api/{co}/actions')
def action(co:str,x:Action,u=Depends(auth)):
    role(u,'admin','analyst'); i=uid()
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co); require_record(c,co,'opportunity',x.opportunity_id); c.execute('INSERT INTO actions VALUES (?,?,?,?,?,?,?)',(i,co,u['id'],None,'pending',encode(x.model_dump()),now())); audit(c,u,co,'action.proposed',{'id':i})
    return {'id':i,'status':'pending'}
@app.post('/api/{co}/actions/{i}/{decision}')
def decision(co:str,i:str,decision:Literal['approve','reject','execute'],u=Depends(auth)):
    role(u,'approver' if decision!='execute' else 'analyst','admin')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co); r=c.execute('SELECT * FROM actions WHERE company=? AND id=?',(co,i)).fetchone()
        if not r: fail(404,'Action not found')
        if decision in ('approve','reject'):
            if r['creator']==u['id']: fail(403,'Independent approver required')
            if r['status']!='pending': fail(409,'Action not pending')
            status='approved' if decision=='approve' else 'rejected'; c.execute('UPDATE actions SET status=?,approver=? WHERE id=?',(status,u['id'],i))
        else:
            if r['status']!='approved': fail(409,'Action must be approved and unexecuted')
            status='executed'; put(c,u,co,'work_item',{**json.loads(r['body']),'action_id':i,'status':'open'}); c.execute('UPDATE actions SET status=? WHERE id=?',(status,i))
        audit(c,u,co,'action.'+status,{'id':i}); return {'id':i,'status':status}
@app.post('/api/{co}/evaluations')
def evaluate(co:str,x:Evaluation,u=Depends(auth)):
    role(u,'admin','analyst','approver')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co)
        if not c.execute('SELECT 1 FROM actions WHERE company=? AND id=? AND status=\'executed\'',(co,x.action_id)).fetchone(): fail(404,'Executed action not found')
        return put(c,u,co,'evaluation',x.model_dump())
@app.post('/api/{co}/values')
def value(co:str,x:Value,u=Depends(auth)):
    role(u,'admin','analyst')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co); require_record(c,co,'opportunity',x.opportunity_id)
        if any(r['opportunity_id']==x.opportunity_id and r['period']==x.period for r in rows(c,co,'value')): fail(409,'Duplicate period')
        return put(c,u,co,'value',{**x.model_dump(),'net_cents':x.savings_cents-x.incremental_cost_cents,'status':'reported_unverified'})
@app.post('/api/{co}/values/{i}/verify')
def verify_value(co:str,i:str,u=Depends(auth)):
    role(u,'approver')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co); r=c.execute('SELECT body FROM records WHERE company=? AND kind=\'value\' AND id=?',(co,i)).fetchone()
        if not r: fail(404,'Value not found')
        creator=c.execute('SELECT actor FROM audit WHERE company=? AND event=\'value.created\' AND body=?',(co,encode({'id':i}))).fetchone()
        if not creator or creator[0]==u['id']: fail(403,'Independent verification required')
        d=json.loads(r[0]);
        if d['status']!='reported_unverified': fail(409,'Already verified')
        d['status']='reviewer_verified'; c.execute('UPDATE records SET body=? WHERE id=?',(encode(d),i)); audit(c,u,co,'value.verified',{'id':i}); return {'id':i,**d}
@app.post('/api/{co}/handoffs')
def handoff(co:str,x:Handoff,u=Depends(auth)):
    role(u,'admin','analyst')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co); require_record(c,co,'opportunity',x.opportunity_id); return put(c,u,co,'handoff',{**x.model_dump(),'ready':all([x.tests_passed,x.security_reviewed,x.rollback_tested,x.training_completed])})
@app.get('/api/{co}/records/{kind}')
def records(co:str,kind:Literal['assessment','architecture','opportunity','document','work_item','evaluation','value','handoff'],u=Depends(auth)):
    with db() as c: scope(c,u,co); return rows(c,co,kind)
@app.get('/api/{co}/actions')
def actions(co:str,u=Depends(auth)):
    with db() as c: scope(c,u,co); return [{**dict(r),'body':json.loads(r['body'])} for r in c.execute('SELECT * FROM actions WHERE company=?',(co,))]
def summary(c,co):
    a=rows(c,co,'assessment'); o=rows(c,co,'opportunity'); v=rows(c,co,'value'); e=rows(c,co,'evaluation'); h=rows(c,co,'handoff'); arch=rows(c,co,'architecture'); return {'company':co,'readiness':a[-1]['readiness'] if a else None,'opportunities':len(o),'projected_annual_net_cents':sum(r['annual_net_cents'] for r in o),'reviewer_verified_net_cents':sum(r['net_cents'] for r in v if r['status']=='reviewer_verified'),'reported_unverified_net_cents':sum(r['net_cents'] for r in v if r['status']=='reported_unverified'),'evaluation_pass_rate':sum(r['passed'] for r in e)/len(e) if e else None,'evaluations':len(e),'handoffs_ready':sum(r['ready'] for r in h),'architecture_findings':sum(len(r['recommendations']) for r in arch),'pending_actions':c.execute('SELECT COUNT(*) FROM actions WHERE company=? AND status=\'pending\'',(co,)).fetchone()[0]}
@app.get('/api/portfolio/dashboard')
def dashboard(u=Depends(auth)):
    with db() as c: return [{'name':r['name'],**summary(c,r['id'])} for r in c.execute('SELECT * FROM companies WHERE ?=\'*\' OR id=?',(u['company'],u['company']))]
@app.post('/api/{co}/orchestrate')
def orchestrate(co:str,u=Depends(auth)):
    role(u,'admin','analyst')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); scope(c,u,co); s=summary(c,co); o=sorted(rows(c,co,'opportunity'),key=lambda r:r['priority'],reverse=True); a=rows(c,co,'assessment'); arch=rows(c,co,'architecture'); steps=[{'agent':'diligence','result':a[-1] if a else None},{'agent':'architecture','result':arch},{'agent':'opportunity','result':[{'id':r['id'],'title':r['title'],'priority':r['priority']} for r in o]},{'agent':'value','result':s}]; recommendation='Collect readiness evidence first.' if not a else 'Resolve security/governance gaps before deployment.' if a[-1]['due_diligence']=='high risk' else 'Review highest ranked opportunity and propose an approval-gated work item.' if o else 'Register opportunities and supporting evidence.'; return put(c,u,co,'briefing',{'steps':steps,'recommendation':recommendation,'source_ids':[r['id'] for r in a+arch+o]})
@app.get('/api/audit/verify')
def verify_audit(u=Depends(auth)):
    role(u,'admin'); prev='0'*64; count=0
    with db() as c:
        for r in c.execute('SELECT * FROM audit ORDER BY seq'):
            h=digest(encode([r['actor'],r['company'],r['event'],r['body'],r['created'],prev]));
            if r['prev']!=prev or r['hash']!=h: return {'valid':False,'sequence':r['seq']}
            prev=h; count+=1
    return {'valid':True,'events':count,'head':prev}
@app.get('/',response_class=HTMLResponse)
def home(): return Path(__file__).with_name('dashboard.html').read_text()
