const {chromium}=require('playwright');
const fs=require('node:fs');
const assert=require('node:assert/strict');

(async()=>{
 const base=process.argv[2];
 const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader'],...(process.env.SHIJIE_BROWSER_CHANNEL?{channel:process.env.SHIJIE_BROWSER_CHANNEL}:{})});
 const results=[];
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  const page=await context.newPage();
  const library=await (await context.request.get(base+'/api/teacher/library')).json();
  assert.equal(library.length,10);
  assert.deepEqual(await (await context.request.get(base+'/api/teacher/games')).json(),[],'Own creations must start empty');
  await page.goto(base+'/teacher?view=games');
  await page.locator('[data-classic]').first().waitFor();
  await page.locator('[data-library=classic]').click();
  assert.equal(await page.locator('[data-classic]').count(),10);
  await page.screenshot({path:'test-results/library-classics.png',fullPage:true});
  await page.locator('[data-library=new]').click();
  await page.getByRole('heading',{name:'这里还没有游戏记录'}).waitFor();
  assert.equal(await page.locator('[data-classic]').count(),0);
  await page.locator('[data-library=all]').click();
  await page.locator('[data-classic]').first().waitFor();
  assert.equal(await page.locator('[data-classic]').count(),10);
  await page.reload();await page.locator('[data-classic]').first().waitFor();
  assert.equal(await page.locator('[data-classic]').count(),10);
  for(const item of library){
   const game=await context.newPage();const errors=[],failed=[],external=[];
   game.on('pageerror',e=>errors.push(e.message));
   game.on('requestfailed',r=>failed.push(r.url()));
   game.on('response',r=>{if(r.status()>=400)failed.push(r.url()+' '+r.status())});
   await game.route('**/*',route=>{
    const url=route.request().url();
    if(url.startsWith('http')&&!url.startsWith(base+'/')){external.push(url);return route.abort();}
    return route.continue();
   });
   await game.goto(base+item.play_url,{waitUntil:'networkidle'});
   for(const frame of game.frames()){
    const start=frame.getByRole('button',{name:/^(开始游戏|开始试玩|开始挑战|开始整理|开始)$/});
    if(await start.count()&&await start.first().isVisible())await start.first().click();
   }
   await game.waitForLoadState('networkidle');
   assert.deepEqual(external,[],item.title+' must load without external assets');
   assert.deepEqual(failed,[],item.title+' failed resources');
   assert.deepEqual(errors,[],item.title+' script errors');
   await game.screenshot({path:'test-results/library-'+item.id+'.png',fullPage:true});
   results.push({title:item.title,loaded:true,errors:0,failedResources:0,externalRequests:0});
   await game.close();
  }
  const report={status:'PASS',classics:10,ownCreations:0,checks:['filters','refresh','all entries load','no script errors','no missing resources','no external assets'],games:results,scope:'Load/start checks, not replaying all historical completion tests'};
  fs.writeFileSync('test-results/library-check.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
