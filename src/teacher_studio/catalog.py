from pathlib import Path
import os,shutil
HERE=Path(__file__).resolve().parent
PROTOTYPE=HERE.parent
ROOT=PROTOTYPE.parent
DATA=ROOT/'runtime/data'
JOBS=ROOT/'runtime/jobs'
NODE=Path(os.environ.get('SHIJIE_NODE') or shutil.which('node') or 'node')
NODE_MODULES=Path(os.environ.get('SHIJIE_NODE_MODULES',str(ROOT/'node_modules')))
FAMILIES={'open':'按教学目标设计游戏','spatial3d':'三维场景生成'}
