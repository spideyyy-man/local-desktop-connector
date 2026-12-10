"""Send genuine MCP HTTP requests to the fixed local synthetic demo only."""
import argparse, http.client, json

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--port',type=int,default=8767); port=p.parse_args().port
    seq=0
    def rpc(method,params=None,notify=False):
        nonlocal seq
        seq+=1; body={'jsonrpc':'2.0','method':method,'params':params or {}}
        if not notify: body['id']=seq
        c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
        try:
            c.request('POST','/mcp',json.dumps(body),{'Content-Type':'application/json','Accept':'application/json, text/event-stream'})
            r=c.getresponse(); raw=r.read()
            if notify:
                if r.status!=202: raise RuntimeError(f'Notification failed: {r.status}')
                return
            if r.status!=200: raise RuntimeError(f'HTTP {r.status}')
            v=json.loads(raw)
            if v.get('id')!=seq or 'error' in v: raise RuntimeError('MCP error or mismatched response')
            return v['result']
        finally: c.close()
    init=rpc('initialize',{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'LDC verifier','version':'0.7.0'}})
    if init['serverInfo']['name']!='LocalDesktopConnection-demo': raise RuntimeError('Unexpected server')
    rpc('notifications/initialized',notify=True)
    tools=rpc('tools/list')['tools']; assert {t['name'] for t in tools}=={'demo_list','demo_read'}
    result=rpc('tools/call',{'name':'demo_list','arguments':{}}); assert not result['isError']; print(result['content'][0]['text'])
    result=rpc('tools/call',{'name':'demo_read','arguments':{'id':'demo-001'}}); assert not result['isError']; print(result['content'][0]['text'])
    print('PASS: local MCP HTTP demo. Native ChatGPT connection NOT tested.')
if __name__=='__main__': main()
