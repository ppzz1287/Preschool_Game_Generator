from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
PACK=ROOT/'curriculum/reference-pack.json'
AGES=('3-4','4-5','5-6')
DOMAINS=('health','language','society','science','art')
def load_pack():return json.loads(PACK.read_text(encoding='utf-8'))
