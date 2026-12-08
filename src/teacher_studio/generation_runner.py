import argparse,json,sys
from pathlib import Path
def main():
 from .speech_policy import install_model_policy
 install_model_policy()
 p=argparse.ArgumentParser();p.add_argument('--family',required=True,choices=['open','spatial3d']);p.add_argument('--request',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 request=json.loads(a.request.read_text(encoding='utf-8'))
 presentation=request.get('presentation')
 engine='phaser' if a.family=='open' else 'threejs'
 dimension='2d' if a.family=='open' else '3d'
 if presentation and (presentation.get('engine')!=engine or presentation.get('status')!='selected' or presentation.get('family')!=a.family or presentation.get('selected_dimension')!=dimension):
  from model_gateway.flow import save
  a.output.mkdir(parents=True,exist_ok=True)
  save(a.output/'status.json',{'status':'FAILED','reason':'PRESENTATION_DISPATCH_MISMATCH','formal_release':False})
  sys.exit(1)
 if a.family=='open':
  from .phaser_delivery import run
  final=run(a.request,a.output,resume_from=Path(request['resume_authored_from']) if request.get('resume_authored_from') else None)
 else:
  from .spatial_delivery import run
  final=run(a.request,a.output)
 sys.exit(0 if final['status'] in ('CHECKED_CASES_PASSED','TEACHER_REVIEW_REQUIRED') else 1)
if __name__=='__main__':main()
