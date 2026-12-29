import os,threading,json
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"]="True"
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from litellm import Router
hits=[]
class Local(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['content-length'])))
        hits.append(body["model"])
        ok=hits[-1]=='backup'
        data=dict(id='chatcmpl-1',created=1,object='chat.completion',model='backup',choices=[dict(index=0,message=dict(role='assistant',content='ok'),finish_reason='stop')]) if ok else dict(error=dict(message='fixture',type='server_error',code='503'))
        self.send_response(200 if ok else 503)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Local)
threading.Thread(target=server.serve_forever,daemon=True).start()
for retries in [0,1,2]:
    hits.clear()
    models=[dict(model_name=n,litellm_params=dict(model='openai/'+n,api_key='fixture',api_base=f'http://127.0.0.1:{server.server_port}/v1',max_retries=0)) for n in ['primary','backup']]
    router=Router(model_list=models,num_retries=retries,fallbacks=[{'primary':['backup']}],disable_cooldowns=True)
    out=router.completion(model='primary',messages=[dict(role='user',content='test')])
    assert out.choices[0].message.content=='ok'
    print(json.dumps(dict(retries=retries,hits=hits)),flush=True)
server.shutdown()
