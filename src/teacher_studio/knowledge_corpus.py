import json,hashlib
from functools import lru_cache
from .catalog import ROOT
@lru_cache(maxsize=1)
def corpus():
 p=ROOT/'data/knowledge/records.json'
 records=json.loads(p.read_text(encoding='utf-8'))
 db=ROOT/'data/textbooks/textbook.sqlite'
 sources=[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'kind':'runtime_knowledge'}]
 if db.exists():sources.append({'path':str(db),'sha256':hashlib.sha256(db.read_bytes()).hexdigest(),'kind':'textbook'})
 return {'records':records,'sources':sources,'textbooks':[db] if db.exists() else [],'review_manifests':[],'conflicts':{},'errors':[],'exclusions':['Document notes and historical project references are not distributed']}
