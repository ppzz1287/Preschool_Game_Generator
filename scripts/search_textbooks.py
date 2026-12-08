"""Search the bundled textbook database using only the Python standard library."""
from pathlib import Path
import argparse,json,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from curriculum.textbooks.search import DATABASE,retrieve

def main():
 parser=argparse.ArgumentParser(description='本地教材检索，无需API、Codex或向量模型')
 parser.add_argument('query',help='检索词，可用空格分隔')
 parser.add_argument('--age',choices=('3-4','4-5','5-6'))
 parser.add_argument('--term',choices=('上','下'))
 parser.add_argument('--limit',type=int,default=5)
 parser.add_argument('--json',action='store_true',help='输出结构化JSON')
 args=parser.parse_args()
 if not 1<=args.limit<=50:parser.error('--limit需要在1至50之间')
 if not DATABASE.is_file():parser.error('缺少随仓库提供的data/textbooks/textbook.sqlite，请重新获取完整仓库')
 rows=retrieve(args.query,args.age,args.term,args.limit)
 if args.json:print(json.dumps(rows,ensure_ascii=False,indent=2))
 elif not rows:print('没有找到匹配的教材内容，请换词或调整年龄范围。')
 else:
  for i,row in enumerate(rows,1):
   print(f"{i}. {row['source']} | {row['age']}岁 | {row['term']}学期 | PDF第{row['page']}页")
   print(row['excerpt']+'\n')
  print('以上为OCR摘录，使用前请核看；检索匹配不等于教学适用性已经确认。')

if __name__=='__main__':main()
