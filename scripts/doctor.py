"""Read-only local readiness checks; never prints credentials or calls a model."""
from pathlib import Path
import argparse,hashlib,importlib.metadata,json,os,shutil,sqlite3,subprocess,sys

ROOT=Path(__file__).resolve().parents[1]
def inspect(ui_only=False):
 checks=[]
 def add(name,status,detail):checks.append({'name':name,'status':status,'detail':detail})
 add('python','PASS' if sys.version_info>=(3,11) else 'FAIL',sys.version.split()[0]+'; recommended 3.13')
 for line in (ROOT/'requirements.txt').read_text(encoding='utf-8').splitlines():
  if not line or line.startswith('#'):continue
  name,expected=line.split('==')
  try:
   actual=importlib.metadata.version(name)
   add(name,'PASS' if actual==expected else 'WARN',f'installed={actual}; expected={expected}')
  except importlib.metadata.PackageNotFoundError:add(name,'FAIL','Run setup.ps1 or pip install -r requirements.txt')
 node=os.environ.get('SHIJIE_NODE') or shutil.which('node')
 add('node','PASS' if node else 'FAIL','Found' if node else 'Install Node.js 24 and reopen terminal')
 if node:
  channel=os.environ.get('SHIJIE_BROWSER_CHANNEL')
  script="const {chromium}=require('playwright');const fs=require('fs');console.log(JSON.stringify({browser:fs.existsSync(chromium.executablePath())}));"
  try:
   result=subprocess.run([node,'-e',script],cwd=ROOT,capture_output=True,text=True,timeout=20)
   if result.returncode:add('playwright','FAIL','Run npm ci')
   else:
    installed=json.loads(result.stdout)['browser']
    add('browser','PASS' if installed else 'WARN' if channel else 'FAIL','Chromium installed' if installed else 'External channel configured; launch not verified' if channel else 'Run npx playwright install chromium')
  except (OSError,ValueError,subprocess.TimeoutExpired):add('playwright','FAIL','Unable to check local browser dependencies')
 codex=shutil.which('codex')
 add('codex_cli','PASS' if codex else 'WARN' if ui_only else 'FAIL','Executable found; authentication and quota require a real generation check' if codex else 'Install and authenticate Codex CLI; required by current generation and screenshot review')
 source=ROOT/'data/knowledge/records.json'
 try:
  rows=json.loads(source.read_text(encoding='utf-8'));assert rows
  add('runtime_knowledge','PASS',f'{len(rows)} records; candidate review boundaries retained')
 except (OSError,ValueError,AssertionError):add('runtime_knowledge','FAIL','Missing or invalid data/knowledge/records.json')
 db=ROOT/'data/textbooks/textbook.sqlite'
 if not db.exists():add('textbook_search','FAIL','Bundled database missing: restore data/textbooks/textbook.sqlite from the repository')
 else:
  try:
   with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as connection:
    pages=connection.execute('SELECT count(*) FROM pages').fetchone()[0]
    connection.execute('SELECT source,age,term,page,normalized FROM pages LIMIT 1').fetchall()
    connection.execute('SELECT rowid FROM page_terms LIMIT 1').fetchall()
   expected=json.loads((ROOT/'data/textbooks/manifest.json').read_text(encoding='utf-8'))
   matching=hashlib.sha256(db.read_bytes()).hexdigest()==expected['sha256']
   add('textbook_search','PASS' if matching else 'FAIL',f'{pages} OCR pages; bundled SHA256 verified; PDFs not required' if matching else 'Database hash differs from the repository manifest')
  except (sqlite3.Error,OSError,ValueError,KeyError):add('textbook_search','FAIL','Invalid textbook database or manifest; restore the matching repository files')
 add('vector_search','PASS' if (ROOT/'runtime/vector-index/manifest.json').exists() else 'WARN','Index exists; model compatibility not verified' if (ROOT/'runtime/vector-index/manifest.json').exists() else 'Optional ONNX index absent; explicit lexical fallback will be used')
 return checks

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--ui-only',action='store_true');args=parser.parse_args()
 checks=inspect(args.ui_only)
 for c in checks:print(f"[{c['status']}] {c['name']}: {c['detail']}")
 print('No model requests made. PASS does not verify account authentication, quota, or game generation.')
 sys.exit(1 if any(c['status']=='FAIL' for c in checks) else 0)
