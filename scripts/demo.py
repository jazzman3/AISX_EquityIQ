"""Create synthetic demo records on a disposable instance. Run once per demo."""
import os, json, urllib.request
base=os.getenv('EQUITYIQ_API_URL','http://127.0.0.1:8000'); admin=os.environ['EQUITYIQ_ADMIN_TOKEN']
def call(path,body=None,token=admin,method='POST'):
    req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,method=method,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)
for name in ('Demo Healthcare','Demo Industrial'):
    co=call('/api/companies',{'name':name})['id']; p='/api/'+co
    analyst=call('/api/users',{'role':'analyst','company':co})['token']; approver=call('/api/users',{'role':'approver','company':co})['token']
    call(p+'/assessments',dict(data=4,architecture=3,security=4,people=3,governance=4,evidence='Synthetic workshop evidence'),analyst)
    call(p+'/architecture',dict(system='Invoice system',legacy=True,monitored=False,automated_tests=True,access_controls=True,evidence='Synthetic inventory'),analyst)
    o=call(p+'/opportunities',dict(title='Invoice intake automation',annual_benefit_cents=15000000,annual_operating_cents=3000000,implementation_cents=6000000,complexity=2,risk=2,evidence='Synthetic estimates'),analyst)['id']
    call(p+'/documents',dict(title='Demo policy',text='Invoice intake requires a finance reviewer. Production deployment requires security review and rollback testing.'),analyst)
    i=call(p+'/actions',dict(opportunity_id=o,title='Implement invoice pilot',owner='Demo delivery team'),analyst)['id']
    call(p+'/actions/'+i+'/approve',token=approver); call(p+'/actions/'+i+'/execute',token=analyst)
    call(p+'/evaluations',dict(action_id=i,passed=True,expected='One work item',actual='One work item'),analyst)
    v=call(p+'/values',dict(opportunity_id=o,period='2026-12',savings_cents=1000000,incremental_cost_cents=250000,evidence='Synthetic monthly ledger'),analyst)['id'];call(p+'/values/'+v+'/verify',token=approver)
    call(p+'/handoffs',dict(opportunity_id=o,owner='Demo operations',runbook='Synthetic runbook; review before use',tests_passed=True,security_reviewed=True,rollback_tested=False,training_completed=True),analyst)
    call(p+'/orchestrate',token=analyst)
print(json.dumps(call('/api/portfolio/dashboard',method='GET'),indent=2))
