"""Install a separately shared, compatible OCR SQLite database."""
from pathlib import Path
import argparse,hashlib,json,shutil,sqlite3

ROOT=Path(__file__).resolve().parents[1]
def install(source,replace=False):
 source=Path(source).resolve()
 if not source.is_file():raise ValueError('Database file does not exist')
 with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as db:
  db.execute('SELECT source,age,term,page,normalized FROM pages LIMIT 1').fetchall()
  db.execute('SELECT rowid FROM page_terms LIMIT 1').fetchall()
  count=db.execute('SELECT count(*) FROM pages').fetchone()[0]
 expected=json.loads((ROOT/'data/textbooks/manifest.json').read_text(encoding='utf-8'))
 digest=hashlib.sha256(source.read_bytes()).hexdigest()
 if digest!=expected['sha256']:raise ValueError('Database differs from the shared baseline manifest; use the matching resource or deliberately update the baseline manifest')
 target=ROOT/'data/textbooks/textbook.sqlite'
 if target.exists():
  if hashlib.sha256(target.read_bytes()).hexdigest()==digest:return {'status':'ALREADY_INSTALLED','pages':count}
  if not replace:raise ValueError('A different local database exists; back it up first, then use --replace')
 target.parent.mkdir(parents=True,exist_ok=True)
 temporary=target.with_suffix('.sqlite.tmp')
 try:
  shutil.copyfile(source,temporary)
  if hashlib.sha256(temporary.read_bytes()).hexdigest()!=digest:raise ValueError('Copy verification failed')
  temporary.replace(target)
 finally:temporary.unlink(missing_ok=True)
 return {'status':'INSTALLED','pages':count}

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('database',type=Path);p.add_argument('--replace',action='store_true');a=p.parse_args()
 print(json.dumps(install(a.database,a.replace),ensure_ascii=False))
