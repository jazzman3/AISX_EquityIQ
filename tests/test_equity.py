import pytest,sqlite3
from fastapi.testclient import TestClient
from app.main import app
@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('EQUITYIQ_DB',str(tmp_path/'test.db')); monkeypatch.setenv('EQUITYIQ_ADMIN_TOKEN','a'*40)
    c=TestClient(app); a={'Authorization':'Bearer '+'a'*40}
    def post(path,body,h=a):
        r=c.post(path,json=body,headers=h); assert r.status_code<300,r.text; return r.json()
    co=post('/api/companies',{'name':'Alpha'})['id']; other=post('/api/companies',{'name':'Beta'})['id']
    def user(role,company=co): return {'Authorization':'Bearer '+post('/api/users',{'role':role,'company':company})['token']}
    analyst=user('analyst'); approver=user('approver'); viewer=user('viewer')
    return c,a,co,other,analyst,approver,viewer,post

def opp(s):
    c,a,co,other,an,ap,v,p=s
    return p(f'/api/{co}/opportunities',dict(title='Invoice review',annual_benefit_cents=12000000,annual_operating_cents=2000000,implementation_cents=5000000,complexity=2,risk=2,evidence='Synthetic baseline'),an)
def act(s):
    c,a,co,other,an,ap,v,p=s
    return p(f'/api/{co}/actions',dict(opportunity_id=opp(s)['id'],title='Create pilot',owner='Engineering'),an)['id']
def test_health(setup):
    c=setup[0]; assert c.get('/health').status_code==200; assert c.get('/ready').status_code==200

def test_auth(setup): assert setup[0].get('/api/companies').status_code==401

def test_company_scope(setup):
    c,a,co,other,an,ap,v,p=setup; assert c.get(f'/api/{other}/records/document',headers=an).status_code==403; assert len(c.get('/api/companies',headers=an).json())==1

def test_viewer_denied(setup):
    c,a,co,other,an,ap,v,p=setup; assert c.post(f'/api/{co}/documents',json={'title':'x','text':'y'},headers=v).status_code==403

def test_assessment(setup):
    c,a,co,other,an,ap,v,p=setup; r=p(f'/api/{co}/assessments',dict(data=5,architecture=4,security=1,people=4,governance=4,evidence='test'),an); assert r['readiness']==72 and r['due_diligence']=='high risk'

def test_architecture(setup):
    c,a,co,other,an,ap,v,p=setup; r=p(f'/api/{co}/architecture',dict(system='ERP',legacy=True,monitored=False,automated_tests=False,access_controls=True,evidence='test'),an); assert len(r['recommendations'])==3

def test_roi(setup):
    r=opp(setup); assert r['year_one_roi_pct']==100 and r['payback_months']==6

def test_search(setup):
    c,a,co,other,an,ap,v,p=setup; d=p(f'/api/{co}/documents',{'title':'policy','text':'Invoice approval requires finance review.'},an); p(f'/api/{other}/documents',{'title':'secret','text':'Invoice confidential'},a); r=p(f'/api/{co}/search',{'question':'invoice approval'},v); assert r['evidence'][0]['document_id']==d['id'] and len(r['evidence'])==1

def test_no_evidence(setup):
    c,a,co,other,an,ap,v,p=setup; assert p(f'/api/{co}/search',{'question':'unicorn'},v)['evidence']==[]

def test_action_requires_approval(setup):
    c,a,co,other,an,ap,v,p=setup; i=act(setup); assert c.post(f'/api/{co}/actions/{i}/execute',headers=an).status_code==409; assert c.post(f'/api/{co}/actions/{i}/approve',headers=an).status_code==403

def test_action_exactly_once(setup):
    c,a,co,other,an,ap,v,p=setup; i=act(setup); p(f'/api/{co}/actions/{i}/approve',None,ap); p(f'/api/{co}/actions/{i}/execute',None,an); assert c.post(f'/api/{co}/actions/{i}/execute',headers=an).status_code==409; assert len(c.get(f'/api/{co}/records/work_item',headers=v).json())==1

def test_reject(setup):
    c,a,co,other,an,ap,v,p=setup; i=act(setup); p(f'/api/{co}/actions/{i}/reject',None,ap); assert c.post(f'/api/{co}/actions/{i}/execute',headers=an).status_code==409

def test_cross_reference(setup):
    c,a,co,other,an,ap,v,p=setup; i=opp(setup)['id']; assert c.post(f'/api/{other}/actions',json={'opportunity_id':i,'title':'x','owner':'y'},headers=a).status_code==404

def test_finance(setup):
    c,a,co,other,an,ap,v,p=setup; body=dict(opportunity_id=opp(setup)['id'],period='2026-12',savings_cents=10000,incremental_cost_cents=2000,evidence='synthetic ledger'); r=p(f'/api/{co}/values',body,an); assert r['net_cents']==8000; assert c.post(f'/api/{co}/values',json=body,headers=an).status_code==409; p(f'/api/{co}/values/{r["id"]}/verify',None,ap); assert c.get('/api/portfolio/dashboard',headers=v).json()[0]['reviewer_verified_net_cents']==8000

def test_handoff(setup):
    c,a,co,other,an,ap,v,p=setup; r=p(f'/api/{co}/handoffs',dict(opportunity_id=opp(setup)['id'],owner='team',runbook='steps',tests_passed=True,security_reviewed=True,rollback_tested=False,training_completed=True),an); assert not r['ready']

def test_orchestration(setup):
    c,a,co,other,an,ap,v,p=setup; r=p(f'/api/{co}/orchestrate',None,an); assert len(r['steps'])==4 and r['recommendation']=='Collect readiness evidence first.'

def test_evaluation(setup):
    c,a,co,other,an,ap,v,p=setup; i=act(setup); p(f'/api/{co}/actions/{i}/approve',None,ap); p(f'/api/{co}/actions/{i}/execute',None,an); p(f'/api/{co}/evaluations',dict(action_id=i,passed=True,expected='one',actual='one'),an); assert c.get('/api/portfolio/dashboard',headers=v).json()[0]['evaluation_pass_rate']==1

def test_audit(setup,monkeypatch):
    import os
    c,a,co,other,an,ap,v,p=setup; assert c.get('/api/audit/verify',headers=a).json()['valid']; db=sqlite3.connect(os.environ['EQUITYIQ_DB']); db.execute("UPDATE audit SET event='tampered' WHERE seq=1"); db.commit(); db.close(); assert not c.get('/api/audit/verify',headers=a).json()['valid']

def test_revoke(setup):
    c,a,co,other,an,ap,v,p=setup; r=p('/api/users',{'role':'viewer','company':co}); c.delete('/api/users/'+r['id'],headers=a); assert c.get('/api/companies',headers={'Authorization':'Bearer '+r['token']}).status_code==401

def test_validation(setup):
    c,a,co,other,an,ap,v,p=setup; assert c.post(f'/api/{co}/opportunities',json={'title':'invalid'},headers=an).status_code==422
