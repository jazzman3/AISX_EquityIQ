"""Optional official MCP SDK stdio server; forwards only explicitly allowed operations.
Run in trusted local MCP host; API token inherited from environment, never tool input.
"""
import os, json, urllib.request, urllib.error
from mcp.server.fastmcp import FastMCP
mcp=FastMCP('EquityIQ')
def call(path,body=None):
    base=os.environ.get('EQUITYIQ_API_URL','http://127.0.0.1:8000').rstrip('/')
    req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Authorization':'Bearer '+os.environ['EQUITYIQ_API_TOKEN'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=15) as r: return json.load(r)
def company_id(v):
    if len(v)!=24 or any(c not in '0123456789abcdef' for c in v): raise ValueError('Invalid company id')
    return v
@mcp.tool()
def portfolio_dashboard()->list: return call('/api/portfolio/dashboard')
@mcp.tool()
def search_evidence(company:str,question:str)->dict: return call('/api/'+company_id(company)+'/search',{'question':question})
@mcp.tool()
def propose_work_item(company:str,opportunity_id:str,title:str,owner:str)->dict: return call('/api/'+company_id(company)+'/actions',{'opportunity_id':opportunity_id,'title':title,'owner':owner})
if __name__=='__main__': mcp.run(transport='stdio')
