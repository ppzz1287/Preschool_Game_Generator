"""Subprocess bridge keeps ONNX dependencies separate from the model-call venv."""
import json,subprocess,tempfile,os,sys
from pathlib import Path
from .catalog import PROTOTYPE,ROOT

RUNTIME=Path(os.environ.get('SHIJIE_VECTOR_PYTHON',sys.executable))
CACHE=ROOT/'runtime/vector-index'
def search(queries,age,domain=None):
 if not (CACHE/'manifest.json').exists():return {'status':'UNAVAILABLE_EXPLICIT_LEXICAL_FALLBACK','reason':'VECTOR_INDEX_NOT_BUILT','hits':[]}
 with tempfile.TemporaryDirectory(prefix='shijie-vector-') as tmp:
  request=Path(tmp)/'request.json';output=Path(tmp)/'response.json'
  request.write_text(json.dumps({'queries':queries,'age_range':age,'domain':domain},ensure_ascii=False),encoding='utf-8')
  result=subprocess.run([str(RUNTIME),'-m','teacher_studio.vector_worker','search',str(request),str(output)],cwd=PROTOTYPE,capture_output=True,text=True,encoding='utf-8',timeout=90)
  if result.returncode: return {'status':'FAILED_EXPLICIT_LEXICAL_FALLBACK','reason':result.stderr[-1200:],'hits':[]}
  return json.loads(output.read_text(encoding='utf-8'))
