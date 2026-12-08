"""Teacher-facing presentation of the checked game; keeps checked artifacts intact."""
import hashlib
import html
from .storage import save

STYLE='''
<style>
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#eef3ea}
body{font-family:"Microsoft YaHei",system-ui,sans-serif}
body>header{display:none!important}
#game{display:flow-root;width:100%;height:calc(100vh - 52px);height:calc(100dvh - 52px)}
#game canvas{display:block;touch-action:none}
#message{position:absolute!important;top:0;left:0;margin:0;width:1px;height:1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.player-tools{height:52px;box-sizing:border-box;display:flex;align-items:center;justify-content:flex-end;gap:10px;padding:5px 20px;background:#eef3ea}
.player-tools button{display:inline-flex;align-items:center;gap:7px;border:1px solid #d3dfd2;border-radius:12px;padding:8px 15px;background:#fafcf7;color:#315b51;font:600 14px/1.2 "Microsoft YaHei",system-ui,sans-serif;cursor:pointer;transition:background .15s,transform .15s}
.player-tools button:hover{background:#e0ecdc}
.player-tools button:active{transform:translateY(1px)}
.player-tools button:focus-visible{outline:3px solid #e6b44d;outline-offset:2px}
.player-tools button:disabled{opacity:.5;cursor:wait}
.player-tools [hidden]{display:none!important}
@media(max-height:500px){#game{height:calc(100dvh - 42px)}.player-tools{height:42px;padding:3px 12px}.player-tools button{padding:6px 12px}}
</style>
'''
CONTROLS='''
<nav class="player-tools" aria-label="游戏工具">
 <button type="button" id="player-restart"><span aria-hidden="true">↻</span>重新玩</button>
 <button type="button" id="player-fullscreen"><span aria-hidden="true">⛶</span><span id="fullscreen-label">全屏</span></button>
</nav>
<script>
(()=>{
 const restart=document.getElementById('player-restart'),fullscreen=document.getElementById('player-fullscreen');
 const start=document.getElementById('start'),reset=document.getElementById('restart');
 document.getElementById('message').setAttribute('aria-live','polite');
 const begin=()=>{start.click();};
 restart.onclick=()=>{
  restart.disabled=true;reset.click();
  requestAnimationFrame(()=>requestAnimationFrame(()=>{try{begin();}finally{restart.disabled=false;}}));
 };
 fullscreen.hidden=!document.fullscreenEnabled;
 fullscreen.onclick=async()=>{
  try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}
  catch{document.getElementById('message').textContent='可使用浏览器的全屏功能。';}
 };
 document.addEventListener('fullscreenchange',()=>{document.getElementById('fullscreen-label').textContent=document.fullscreenElement?'退出全屏':'全屏';});
 begin();
})();
</script>
'''


def build(folder,title):
    source=folder/'game.html'
    raw=source.read_text(encoding='utf-8')
    body=raw.replace('</head>',STYLE+'</head>',1)
    before,end,after=body.rpartition('</body>')
    if not end:raise ValueError('PLAYER_DOCUMENT_BODY_MISSING')
    body=before+CONTROLS+end+after
    title=html.escape(title,quote=True)
    page=('<!doctype html><html lang="zh"><head><meta charset="utf-8">'
          '<meta name="viewport" content="width=device-width,initial-scale=1">'
          '<title>'+title+'</title><style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#eef3ea}'
          'iframe{display:block;width:100%;height:100%;border:0}</style></head>'
          '<body><iframe sandbox="allow-scripts" allow="fullscreen" allowfullscreen title="'+title+'" srcdoc="'+html.escape(body,quote=True)+'"></iframe></body></html>')
    (folder/'play.html').write_text(page,encoding='utf-8')
    save(folder/'player-manifest.json',{'version':'immersive_player_v1','checked_game_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'player_sha256':hashlib.sha256(page.encode('utf-8')).hexdigest(),'changes':['presentation CSS','automatic start','restart and fullscreen controls'],'game_rules_changed':False})
