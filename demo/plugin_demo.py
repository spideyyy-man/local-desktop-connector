"""Loopback-only, stateless MCP HTTP protocol demo. No private data or host operations."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26')
RECORDS = {
    'demo-001': {'title': 'Sample project', 'text': 'Synthetic project status: ready for review.'},
    'demo-002': {'title': 'Sample integration', 'text': 'Synthetic integration status: local demo only.'},
}
ANNOTATIONS = {'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False}
TOOLS = [
    {'name': 'demo_list', 'description': 'List the fixed synthetic demo records. No private files.',
     'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}, 'annotations': ANNOTATIONS},
    {'name': 'demo_read', 'description': 'Read a synthetic demo record by ID returned by demo_list.',
     'inputSchema': {'type': 'object', 'properties': {'id': {'type': 'string', 'enum': list(RECORDS)}}, 'required': ['id'], 'additionalProperties': False}, 'annotations': ANNOTATIONS},
]

def dispatch(message):
    def error(code, text):
        return {'jsonrpc': '2.0', 'id': message.get('id') if isinstance(message, dict) else None, 'error': {'code': code, 'message': text}}
    if not isinstance(message, dict) or message.get('jsonrpc') != '2.0' or not isinstance(message.get('method'), str):
        return error(-32600, 'Invalid request')
    method = message['method']; params = message.get('params', {})
    if 'id' not in message:
        return None
    if not isinstance(message['id'], (int,str)) or isinstance(message['id'],bool):
        return error(-32600, 'Invalid request ID')
    if not isinstance(params, dict): return error(-32602, 'Invalid parameters')
    if method == 'initialize':
        if not isinstance(params.get('protocolVersion'), str) or not isinstance(params.get('capabilities'),dict) or not isinstance(params.get('clientInfo'),dict):
            return error(-32602,'Invalid initialization')
        requested = params['protocolVersion']
        result = {'protocolVersion': requested if requested in VERSIONS else VERSIONS[0], 'capabilities': {'tools': {'listChanged': False}}, 'serverInfo': {'name': 'LocalDesktopConnection-demo', 'version': '0.7.0'}}
    elif method == 'ping': result = {}
    elif method == 'tools/list':
        if params: return error(-32602, 'No pagination required for demo')
        result = {'tools': TOOLS}
    elif method == 'tools/call':
        name = params.get('name'); args = params.get('arguments', {})
        if name not in ('demo_list','demo_read'): return error(-32602,'Unknown demo tool')
        if name == 'demo_list' and args == {}:
            value = [{'id': k, 'title': v['title']} for k,v in RECORDS.items()]
        elif name == 'demo_read' and isinstance(args,dict) and set(args)=={'id'} and isinstance(args['id'],str) and args['id'] in RECORDS:
            value = {'id': args['id'], **RECORDS[args['id']]}
        else:
            result = {'content': [{'type':'text','text':'Invalid demo arguments'}], 'isError': True}
            return {'jsonrpc':'2.0','id':message['id'],'result':result}
        result = {'content': [{'type':'text','text':json.dumps(value)}], 'isError':False}
    else: return error(-32601, 'Method not found')
    return {'jsonrpc': '2.0', 'id': message['id'], 'result': result}

class DemoHandler(BaseHTTPRequestHandler):
    server_version = 'LDC-Demo/0.7'
    def setup(self):
        super().setup(); self.connection.settimeout(5)
    def log_message(self, *args): pass  # No request payloads or headers retained.
    def reply(self, status, body=None):
        data = json.dumps(body).encode() if body is not None else b''
        self.send_response(status)
        if data: self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        if status==405: self.send_header('Allow','POST')
        self.end_headers(); self.wfile.write(data)
    def validate(self):
        if self.path != '/mcp': self.reply(404); return False
        if self.headers.get_all('Host') not in ([f'127.0.0.1:{self.server.server_port}'], [f'localhost:{self.server.server_port}']):
            self.reply(403); return False
        # Native clients do not need an Origin. Deny browser cross-origin access.
        if self.headers.get_all('Origin') is not None: self.reply(403); return False
        version=self.headers.get('MCP-Protocol-Version')
        if version is not None and version not in VERSIONS: self.reply(400); return False
        return True
    def do_GET(self):
        if self.validate(): self.reply(405)
    def do_DELETE(self):
        if self.validate(): self.reply(405)
    def do_POST(self):
        if not self.validate(): return
        if self.headers.get('Transfer-Encoding') is not None: self.reply(400); return
        if self.headers.get_content_type() != 'application/json': self.reply(415); return
        accept=self.headers.get('Accept','').lower()
        if 'application/json' not in accept or 'text/event-stream' not in accept: self.reply(406); return
        try:
            lengths=self.headers.get_all('Content-Length')
            if not lengths or len(lengths)!=1: raise ValueError('Invalid length')
            length=int(lengths[0])
            if not 0 < length <= 16384: raise ValueError('Invalid length')
        except ValueError: self.reply(400); return
        try: message=json.loads(self.rfile.read(length))
        except (ValueError, UnicodeError, TimeoutError, RecursionError):
            self.reply(400, {'jsonrpc':'2.0','id':None,'error':{'code':-32700,'message':'Parse error'}}); return
        response=dispatch(message)
        self.reply(202 if response is None else 200,response)

def make_server(port=8767): return HTTPServer(('127.0.0.1',port),DemoHandler)

def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--port',type=int,default=8767); args=parser.parse_args()
    with make_server(args.port) as server:
        print(f'Synthetic MCP demo: http://127.0.0.1:{server.server_port}/mcp',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass

if __name__=='__main__': main()
