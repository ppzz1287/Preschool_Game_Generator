"""Isolated ONNX runtime. Uses the exact encoder/pooling from the Nov 19 pilot."""
import sys,os,json,hashlib,sqlite3,importlib.util,time
from pathlib import Path
from .catalog import ROOT
from .knowledge_corpus import corpus

MODEL=Path(os.environ.get('SHIJIE_VECTOR_MODEL',str(ROOT/'local-models/bge-small-zh-v1.5-onnx')))
sys.path.append(str(MODEL/'packages'))
import numpy as np

CACHE=ROOT/'runtime/vector-index'
PILOT=Path(__file__).with_name('vector_encoder.py')
spec=importlib.util.spec_from_file_location('original_embedding_pilot',PILOT);pilot=importlib.util.module_from_spec(spec);spec.loader.exec_module(pilot)
def fingerprint(c):
 return hashlib.sha256(json.dumps({'sources':[(s['path'],s.get('sha256')) for s in c['sources']],'encoder':hashlib.sha256(PILOT.read_bytes()).hexdigest(),'model':hashlib.sha256((MODEL/'model_quantized.onnx').read_bytes()).hexdigest(),'tokenizer':hashlib.sha256((MODEL/'tokenizer.json').read_bytes()).hexdigest(),'passage_chars':256,'overlap':48},sort_keys=True).encode()).hexdigest()
def build():
 CACHE.mkdir(parents=True,exist_ok=True);c=corpus();fp=fingerprint(c)
 if (CACHE/'manifest.json').exists() and json.loads((CACHE/'manifest.json').read_text())['fingerprint']==fp:
  print('INDEX_ALREADY_CURRENT',flush=True);return
 docs=list(c['records'])
 for db_path in c['textbooks']:
  with sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True) as db:
   for source,age,term,page,text in db.execute("SELECT source,age,term,page,normalized FROM pages WHERE normalized!='' ORDER BY source,page"):
    key=hashlib.sha256((source+'|'+str(page)).encode()).hexdigest()
    docs.append({'id':'TEXTBOOK_'+key[:16],'record_key':key,'kind':'textbook','title':f'{source} · PDF第{page}页','text':text,'age_range':[age],'domain':['all'],'origins':[{'path':str(db_path),'locator':{'source':source,'pdf_page':page,'term':term}}],'review_status':'OCR_UNVERIFIED'})
 segments=sorted([{'doc':i,'text':part} for i,d in enumerate(docs) for part in pilot.passages(d['text']) if part.strip()],key=lambda p:len(p['text']))
 encoder=pilot.Encoder(MODEL);blocks=[];start=time.monotonic()
 for i in range(0,len(segments),24):
  blocks.append(encoder.encode([p['text'] for p in segments[i:i+24]]))
  if i%960==0:print(json.dumps({'encoded':i,'total':len(segments),'seconds':round(time.monotonic()-start,1)}),flush=True)
 np.save(CACHE/'vectors.tmp.npy',np.concatenate(blocks));(CACHE/'vectors.tmp.npy').replace(CACHE/'vectors.npy')
 (CACHE/'metadata.json').write_text(json.dumps({'documents':docs,'segments':segments},ensure_ascii=False),encoding='utf-8')
 manifest={'fingerprint':fp,'documents':len(docs),'segments':len(segments),'model':'Xenova/bge-small-zh-v1.5 quantized ONNX','model_revision':pilot.MODEL_REVISION,'encoder_file_sha256':hashlib.sha256(PILOT.read_bytes()).hexdigest(),'seconds':time.monotonic()-start,'passage_chars':256,'overlap':48,'vectors_file_sha256':hashlib.sha256((CACHE/'vectors.npy').read_bytes()).hexdigest()}
 (CACHE/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print(json.dumps(manifest),flush=True)
def search(request):
 c=corpus();manifest=json.loads((CACHE/'manifest.json').read_text())
 if manifest['fingerprint']!=fingerprint(c):raise ValueError('VECTOR_INDEX_STALE')
 metadata=json.loads((CACHE/'metadata.json').read_text(encoding='utf-8'));vectors=np.load(CACHE/'vectors.npy',mmap_mode='r');encoder=pilot.Encoder(MODEL)
 result=[]
 for query in request['queries']:
  q=encoder.encode([pilot.QUERY_PREFIX+query])[0];scores=vectors@q;best={}
  for i in np.argsort(-scores,kind='stable'):
   segment=metadata['segments'][int(i)];d=metadata['documents'][segment['doc']];ages=d.get('age_range',[]);domains=d.get('domain',[])
   if ages and 'all' not in ages and request['age_range'] not in ages:continue
   if d['kind']=='curriculum' and request.get('domain') and domains and 'all' not in domains and request['domain'] not in domains:continue
   key=d['record_key']
   if key not in best:best[key]={**d,'text':segment['text'] if d['kind']=='textbook' else d['text'],'matched_passage':segment['text'],'vector_score':float(scores[i]),'matched_query':query,'document_text_sha256':hashlib.sha256(d['text'].encode()).hexdigest()}
  # Per-purpose windows ensure textbook pages are not displaced by policy passages.
  for kind in sorted({d['kind'] for d in metadata['documents']}):result.extend([d for d in best.values() if d['kind']==kind][:20])
 return {'hits':result,'manifest':manifest,'query_prefix':pilot.QUERY_PREFIX,'status':'APPLIED'}
if __name__=='__main__':
 if sys.argv[1]=='build':build()
 else:
  request=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'));Path(sys.argv[3]).write_text(json.dumps(search(request),ensure_ascii=False),encoding='utf-8')
