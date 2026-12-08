"""Bundled read-only examples, independent of the user's generated tasks."""
import json
from .catalog import ROOT

LIBRARY=ROOT/'static/library'

def cards():
 rows=json.loads((LIBRARY/'index.json').read_text(encoding='utf-8'))
 return [{k:v for k,v in row.items() if k not in ('slug','entry')} for row in rows
         if (LIBRARY/row['slug']/row['entry']).is_file()]

def asset(slug,relative):
 from .server import safe_file
 rows=json.loads((LIBRARY/'index.json').read_text(encoding='utf-8'))
 if slug not in {row['slug'] for row in rows}:return None
 return safe_file(LIBRARY/slug,relative)
