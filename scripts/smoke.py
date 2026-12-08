from pathlib import Path
import importlib,json,hashlib,os,sys,threading,subprocess,shutil,urllib.request,tempfile
from http.server import ThreadingHTTPServer

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('SHIJIE_MODEL_PROVIDER','codex')
checks=[]
for f in (ROOT/'src').rglob('*.py'):compile(f.read_text(encoding='utf-8'),str(f),'exec')
checks.append('source_compile')
for name in ['server','semantic_intake','semantic_pipeline','semantic_open','phaser_delivery','semantic_spatial','spatial_delivery','design_tasks','design_worker','teacher_games','workflow_recovery']:
 importlib.import_module('teacher_studio.'+name)
checks.append('core_imports')
from teacher_studio.knowledge_corpus import corpus
c=corpus();assert c['records'] and all(r['kind'] not in ['design_reference','examples'] for r in c['records'])
checks.append('runtime_knowledge')
vendor=ROOT/'src/teacher_studio/phaser_vendor';assert hashlib.sha256((vendor/'phaser.min.js').read_bytes()).hexdigest()==json.loads((vendor/'manifest.json').read_text())['sha256']
checks.append('phaser_hash')
from teacher_studio.server import Studio,make_handler
server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(Studio()))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
 for path in ['/teacher','/teacher.js','/api/health','/api/teacher/games','/api/teacher/library','/api/semantic/proposals','/examples/traffic.html']:
  with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}'+path,timeout=15) as response:
   assert response.status==200
   body=response.read()
   if path.startswith('/api/'):json.loads(body)
  checks.append('GET '+path)
 # Verify the relocated worker module can start and parse CLI args without a model call.
 subprocess.run([sys.executable,'-m','teacher_studio.generation_runner','--help'],cwd=ROOT/'src',check=True,stdout=subprocess.DEVNULL)
 checks.append('subprocess_module_entry')
 if '--browser' in sys.argv:
  subprocess.run([shutil.which('node') or 'node',str(ROOT/'scripts/browser-smoke.cjs'),f'http://127.0.0.1:{server.server_port}'],cwd=ROOT,check=True)
  checks.append('browser_navigation')
 if '--library' in sys.argv:
  (ROOT/'test-results').mkdir(exist_ok=True)
  subprocess.run([shutil.which('node') or 'node',str(ROOT/'scripts/check-library.cjs'),f'http://127.0.0.1:{server.server_port}'],cwd=ROOT,check=True)
  checks.append('bundled_classics_library')
finally:server.shutdown();server.server_close();thread.join()
print(json.dumps({'status':'PASS','checks':checks,'knowledge_records':len(c['records']),'model_calls':0},ensure_ascii=False,indent=2))
