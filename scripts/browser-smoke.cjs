const {chromium}=require('playwright');
const fs=require('node:fs');
(async()=>{
  const browser=await chromium.launch({headless:true,...(process.env.SHIJIE_BROWSER_CHANNEL?{channel:process.env.SHIJIE_BROWSER_CHANNEL}:{})});
  try{
    const page=await browser.newPage({viewport:{width:1280,height:900}});
    const errors=[];page.on('pageerror',e=>errors.push(e.message));
    await page.goto(process.argv[2]+'/teacher');
    await page.locator('#goal').fill('让孩子认识交通规则');
    await page.locator('#age').selectOption('4-5');
    await page.locator('#nav-games').click();
    await page.locator('#games-view').waitFor({state:'visible'});
    await page.locator('#nav-create').click();
    if(await page.locator('#goal').inputValue()!=='让孩子认识交通规则')throw Error('Draft was lost');
    if(errors.length)throw Error(errors.join('\n'));
    fs.mkdirSync('test-results',{recursive:true});
    await page.screenshot({path:'test-results/teacher-baseline.png'});
    console.log(JSON.stringify({status:'PASS',checks:['teacher page','age selection','navigation','draft retention','no script error'],modelCalls:0}));
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
