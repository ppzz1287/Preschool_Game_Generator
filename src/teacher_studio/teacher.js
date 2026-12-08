(()=>{'use strict';const $=id=>document.getElementById(id);let proposals=[],jobs=[],active=null,classics=[],libraryFilter="all";const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
function view(name){$('create-view').hidden=name!=='create';$('games-view').hidden=name!=='games';$('nav-create').setAttribute('aria-selected',String(name==='create'));$('nav-games').setAttribute('aria-selected',String(name==='games'));}
$('nav-create').onclick=()=>view('create');$('nav-games').onclick=()=>{view('games');refresh();};$('new-game').onclick=()=>{view('create');$('goal').focus();};
function rememberDraft(){try{sessionStorage.setItem('teacher-draft',JSON.stringify({request:$('goal').value,age_range:$('age').value}));}catch{}}
$('goal').addEventListener('input',rememberDraft);$('age').addEventListener('change',rememberDraft);
try{const draft=JSON.parse(sessionStorage.getItem('teacher-draft')||'null');if(draft&&typeof draft.request==='string')$('goal').value=draft.request;if(draft&&['3-4','4-5','5-6'].includes(draft.age_range))$('age').value=draft.age_range;}catch{}
const examples={shape:'让孩子辨认圆形和正方形，把积木放到对应的轮廓中，放错后可以重新尝试。',sharing:'让孩子在小动物野餐中给每位伙伴分一份食物，发现漏分或多分时能自己调整。',direction:'让孩子帮小熊送玩具，根据上、下、左、右的位置提示找到正确的地方，走错后能重新尝试。'};document.querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>{$('goal').value=examples[b.dataset.example];rememberDraft();$('goal').focus();});
async function get(url){const r=await fetch(url,{signal:AbortSignal.timeout(20000)});if(!r.ok){const error=Error('unavailable');error.status=r.status;throw error;}return r.json();}async function post(url,data){const r=await fetch(url,{method:'POST',signal:AbortSignal.timeout(20000),headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const body=await r.json();if(!r.ok){const error=Error(body.error||'服务暂不可用');error.status=r.status;throw error;}return body;}
function setActive(id){active=id;try{sessionStorage.setItem('teacher-active-game',id);}catch{}}
function gameLink(job,label='打开试玩 ↗'){const a=el('a',label);a.href=job.play_url;a.target='_blank';a.rel='noopener';a.className='play';return a;}
async function savedPlans(){proposals=await get('/api/semantic/proposals');const selected=$('saved').value;$('saved').replaceChildren(new Option('选择之前的方案',''));for(const v of proposals)$('saved').append(new Option(v.age_range+'岁 · '+(v.session?.levels?.[0]?.title||v.learning_goal||v.teacher_request).slice(0,35),v.id));$('saved').value=selected;}
async function render(v){const out=$('proposal');out.hidden=false;out.replaceChildren();out.append(el('span',v.age_range+'岁 · '+(v.session?.levels?.length||1)+'关'),el('h2','看看这份游戏方案'));out.firstChild.className='badge';out.append(el('p',v.learning_goal));const ul=el('ul');ul.className='goals';for(const o of v.teaching_plan?.objectives||[])ul.append(el('li',o.knowledge));out.append(ul);
for(const [i,l] of (v.session?.levels||[]).entries()){const row=el('div');row.className='level';const n=el('span',String(i+1).padStart(2,'0'));n.className='number';const body=el('div');body.append(el('h3',l.title),el('p',l.action));row.append(n,body);out.append(row);}
if(v.session?.level_count_reason){const d=el('details');d.append(el('summary','为什么这样安排关卡？'),el('p',v.session.level_count_reason));out.append(d);}
const sources=el('details');sources.append(el('summary','查看教学依据'));const sourceBody=el('div');sourceBody.append(el('p','正在读取资料…'));sources.append(sourceBody);out.append(sources);get('/api/semantic/proposals/'+v.id+'/sources').then(rows=>{sourceBody.replaceChildren();for(const o of rows){const c=el('div');c.className='source';c.append(el('strong',o.knowledge));for(const q of o.quotes)c.append(el('p',q.title),el('p','“'+q.text+'”'));sourceBody.append(c);}sourceBody.append(el('p','资料摘录请结合原文与教学经验核看。'));}).catch(()=>sourceBody.replaceChildren(el('p','教学依据暂时无法读取，请稍后再打开方案。')));
const note=el('p');note.className='status';note.setAttribute('role','status');out.append(note);
const actions=el('div');actions.className='actions';const edit=el('button','修改需求');edit.type='button';edit.onclick=()=>{$('goal').focus();$('teacher-form').scrollIntoView({behavior:'smooth'});};
if(v.existing_task_id){setActive(v.existing_task_id);const show=el('button','查看游戏进度');show.type='button';show.className='primary';show.onclick=()=>{setActive(v.existing_task_id);refresh();$('progress').scrollIntoView({behavior:'smooth'});};actions.append(show,edit);out.append(actions);refresh();return;}
if(!v.open_available&&!v.spatial_available){note.textContent='这份需求暂时无法制作，请调整后再试。';actions.append(edit);out.append(actions);return;}
const label=el('label');label.className='inline-check';const check=document.createElement('input');check.type='checkbox';check.id='teacher-confirm';label.append(check,document.createTextNode('教学内容和玩法符合本次需求'));out.append(label);const generate=el('button','确认方案，制作游戏');generate.type='button';generate.id='make-game';generate.className='primary';generate.disabled=true;check.onchange=()=>generate.disabled=!check.checked;generate.onclick=async()=>{generate.disabled=true;note.textContent='正在准备制作…';try{const job=await post('/api/semantic/confirm',{proposal_id:v.id,confirmed:true});setActive(job.id);note.textContent='已开始制作，您可以在下方查看进度。';refresh();savedPlans().catch(()=>{});}catch{note.textContent='暂时未能开始制作，请稍后重试。';generate.disabled=false;}};actions.append(generate,edit);out.append(actions);}
let designTask=null,designTimer=null,resumedDesign=false;
function rememberDesign(id){designTask=id;try{if(id)localStorage.setItem('teacher-design-task',id);else localStorage.removeItem('teacher-design-task');}catch{}}
function designing(busy){$('goal').disabled=busy;$('age').disabled=busy;$('design').disabled=busy;$('design').textContent=busy?'正在设计…':'生成教学方案 →';}
async function pollDesign(){
 if(!designTask)return;const id=designTask;
 try{
  const task=await get('/api/teacher/design/'+id);if(id!==designTask)return;
  if(task.state==='ready'){
   rememberDesign(null);designing(false);$('form-status').className='status';$('form-status').textContent=task.message;
   await render(task.proposal);savedPlans().catch(()=>{});$('proposal').scrollIntoView({behavior:'smooth',block:'start'});return;
  }
  if(['failed','interrupted'].includes(task.state)){
   rememberDesign(null);designing(false);$('form-status').className='status error';$('form-status').textContent=task.message;return;
  }
  if(task.request){$('goal').value=task.request.request;$('age').value=task.request.age_range;rememberDraft();}
  const minutes=Math.max(0,Math.floor((Date.now()-new Date(task.started_at))/60000));
  $('form-status').className='status';$('form-status').textContent=task.message+(minutes?' 已用 '+minutes+' 分钟。':'')+' 需求已保存，刷新页面不会重新开始。';designing(true);
 }catch(error){if(id!==designTask)return;if(error.status===404){rememberDesign(null);designing(false);$('form-status').textContent='未找到这次后台任务。需求仍保留，可重新设计或打开已保存的方案。';return;}$('form-status').textContent='暂时无法更新方案进度，正在尝试恢复连接。请勿重复提交；需求和后台任务已保存。';}
 if(id===designTask)designTimer=setTimeout(pollDesign,3000);
}
$('teacher-form').onsubmit=async e=>{
 e.preventDefault();if(designTask)return;rememberDraft();designing(true);$('proposal').hidden=true;$('form-status').className='status';$('form-status').textContent='正在保存需求、准备设计…';
 try{const task=await post('/api/teacher/design',{request:$('goal').value,age_range:$('age').value});rememberDesign(task.id);pollDesign();}
 catch(error){designing(false);$('form-status').className='status error';$('form-status').textContent=[400,409].includes(error.status)?error.message:'暂时未能连接方案服务。需求仍然保留，重新提交时会优先查找同一需求的进行中任务。';}
};
try{const pending=localStorage.getItem('teacher-design-task');if(pending){resumedDesign=true;rememberDesign(pending);designing(true);pollDesign();}}catch{}
$('restore').onclick=()=>{const v=proposals.find(x=>x.id===$('saved').value);if(!v)return;$('goal').value=v.teacher_request;$('age').value=v.age_range;render(v);$('proposal').scrollIntoView({behavior:'smooth'});};
function progress(){const out=$('progress');let j=jobs.find(x=>x.id===active);for(let i=0;j?.retry_id&&i<20;i++){const next=jobs.find(x=>x.id===j.retry_id);if(!next)break;j=next;setActive(j.id);}if(!j){out.hidden=true;return;}out.hidden=false;out.replaceChildren();if(j.play_url){out.append(el('h2','游戏准备好了'),el('p','请先试玩，再结合孩子的情况确认是否合适。'),gameLink(j));return;}const continuing=j.auto_recovery==='starting';const failed=!continuing&&(['failed','interrupted','unsupported'].includes(j.state)||j.recoverable);out.append(el('h2',failed?'这次游戏还未完成':'正在为孩子制作游戏'),el('p',failed?(j.failure_summary||'制作没有完成，需求和方案已保存。'):continuing?'正在自动继续完善游戏，已有方案会保留，无需重新填写。':j.recovery_attempt>0?(j.message||'正在自动继续完善游戏，已有方案会保留，无需重新填写。'):j.state==='checking'?(j.message||'正在检查游戏内容和操作，完成后就可以试玩。'):'制作可能需要几分钟。您可以先试玩已有游戏，再回来查看进度。'));if(!failed){const stamp=/^run_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})_/.exec(j.id);if(stamp){const began=new Date(+stamp[1],+stamp[2]-1,+stamp[3],+stamp[4],+stamp[5],+stamp[6]);const minutes=Math.max(0,Math.floor((Date.now()-began)/60000));out.append(el('p',minutes?'当前制作轮次已用 '+minutes+' 分钟。':'当前制作轮次刚开始。'));if(minutes>=10)out.append(el('p','本次制作耗时较长。请保留当前任务，避免重复提交；完成或未通过检查的结果都会保存到“我的游戏”。'));}}if(failed&&j.recovery_attempt>=2)out.append(el('p','系统已自动继续处理两次，本次仍未完成。您可以保留方案，稍后再试。'));if(failed)for(const reason of j.failure_details||[])out.append(el('p',reason));if(failed&&['TEST_PLAN_REQUIRES_REVIEW','PLAN_CONTRACT_CONFLICT','SIGNAL_SUBJECT_MISMATCH'].includes(j.failure_code)){const review=el('button','重新核对方案');review.onclick=()=>{const v=proposals.find(v=>v.id===j.proposal_id)||{teacher_request:j.request,age_range:j.age_range};if(v.teacher_request){$('goal').value=v.teacher_request;$('age').value=v.age_range||'4-5';view('create');$('teacher-form').requestSubmit();}};out.append(review);}else if(failed&&j.recoverable){const retry=el('button','按原方案重新制作');retry.onclick=async()=>{retry.disabled=true;try{const next=await post('/api/semantic/retry',{id:j.id,confirmed:true});setActive(next.id);refresh();}catch{retry.disabled=false;}};out.append(retry);}}
document.querySelectorAll('[data-library]').forEach(b=>b.onclick=()=>{libraryFilter=b.dataset.library;document.querySelectorAll('[data-library]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));signature='';refresh();});
function showRecord(job){setActive(job.id);view('create');progress();$('progress').scrollIntoView({behavior:'smooth',block:'start'});}
function recordCard(j){
 const card=el('article');card.className='card';card.dataset.game=j.id;
 const badge=el('span',[j.age_range?j.age_range+'岁':'',j.level_count?j.level_count+'关':''].filter(Boolean).join(' · ')||'教学小游戏');badge.className='badge';
 const status=el('span',j.record_status==='ready'?'可试玩':j.record_status==='working'?'制作中 · 已保存':'未完成 · 已保存');status.className='record-status '+j.record_status;
 card.append(badge,status,el('h2',j.title||'教学小游戏'),el('p',j.request||j.learning_goal));
 if(j.created_at){const time=el('p',j.created_at);time.className='small record-time';card.append(time);}
 if(j.record_status==='unfinished')card.append(el('p',j.failure_summary||'需求、方案和已有制作内容已保留。'));
 const a=el('div');a.className='actions';
 if(j.play_url){a.append(gameLink(j));const save=el('a','保存到电脑');save.href=j.play_url.replace(/draft\.html$/,'game.html');save.download=(j.title||'教学小游戏')+'.html';a.append(save);}
 const inspect=el('button',j.retry_id?'查看后续版本':j.record_status==='working'?'查看制作进度':'查看制作记录');inspect.type='button';inspect.onclick=()=>showRecord(j);a.append(inspect);card.append(a);return card;
}
let signature='',refreshing=false,libraryLoaded=false;
async function refresh(){
 if(refreshing)return;refreshing=true;
 try{
  const results=await Promise.allSettled([get('/api/teacher/games'),libraryLoaded?Promise.resolve(classics):get('/api/teacher/library')]);
  if(results[0].status==='fulfilled'){jobs=results[0].value;progress();}
  if(results[1].status==='fulfilled'){classics=results[1].value;libraryLoaded=true;}
  if(results.every(r=>r.status==='rejected'))throw Error('unavailable');
  const sig=JSON.stringify([jobs,classics,libraryFilter]);if(sig===signature)return;signature=sig;
  const out=$('games');out.replaceChildren();
  if(libraryFilter!=='classic')for(const j of jobs)out.append(recordCard(j));
  if(libraryFilter!=='new')for(const j of classics){
   if(libraryFilter==='all'&&jobs.some(owned=>owned.id===j.job_id))continue;
   const card=el('article');card.className='card';card.dataset.classic=j.id;
   const badge=el('span',j.age);badge.className='badge';const origin=el('span','历史精选 · '+j.origin);origin.className='origin';
   card.append(badge,origin,el('h2',j.title),el('p',j.description));
   const details=el('details');details.append(el('summary','玩法与示例说明'),el('p',j.controls),el('p',j.scope));card.append(details);
   const a=el('div');a.className='actions';a.append(gameLink(j));card.append(a);out.append(card);
  }
  if(!out.children.length){const empty=el('div');empty.className='empty';empty.append(el('h2','这里还没有游戏记录'),el('p','开始制作后，需求、进度和结果都会保留在这里。'));out.append(empty);}
 }catch{if(!$('games').children.length)$('games').replaceChildren(el('p','暂时无法读取游戏，请稍后刷新页面。'));}
 finally{refreshing=false;}
}
if(new URLSearchParams(location.search).get('view')==='games')view('games');
try{active=sessionStorage.getItem('teacher-active-game');}catch{}savedPlans().then(async()=>{await refresh();const id=new URLSearchParams(location.search).get('proposal');const v=proposals.find(x=>x.id===id);if(v&&!designTask&&!resumedDesign){view('create');$('goal').value=v.teacher_request;$('age').value=v.age_range;await render(v);$('proposal').scrollIntoView({block:'start'});}}).catch(refresh);setInterval(refresh,5000);
})();
