// Offline maintainer tool. Requires playwright-core, sharp and upstream 4.0.0 files.
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const {chromium}=require('playwright-core'), sharp=require('sharp');
const root=path.resolve(__dirname,'../skills/todo-video-editor/visual-cases');
const upstream=path.resolve(process.argv[2]), dir=path.join(root,'previews');
const {cases}=require(path.join(root,'INDEX.json'));
const only=process.argv.slice(3);
const queue=cases.filter(c=>!only.length||only.includes(c.id)).sort((a,b)=>
  Number(a.dependencies.includes('explainer-runtime:physical-world.js'))-Number(b.dependencies.includes('explainer-runtime:physical-world.js')));
const file=(id,ext)=>path.join(dir,id+'.'+ext);
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const read=p=>fs.readFileSync(p,'utf8').replace(/\r\n/g,'\n');
fs.mkdirSync(dir,{recursive:true});
const at={'rise-fall-map-essay':.57,'nation-animated-chronicle':1.1,'fern-3d-crime-room':11.7};
async function render(browser,c){
  if(!only.length&&fs.existsSync(file(c.id,'json')))return;
  const id=c.id, src=read(path.join(root,'cases',id,'demo/index.html'));
  if(src!==read(path.join(upstream,'styles',id,'demo/index.html')))throw Error('source differs');
  const card=path.join(upstream,'docs/cards',id+'.webp');
  const meta={id,sha256:hash(src),source:'explainer-video 4.0.0',frames:[]};
  // External assets require separate redistribution review.
  if(!c.thirdPartyAssets){
    await sharp(card).resize(512,288,{fit:'contain'}).webp({quality:77}).toFile(file(id,'webp'));
    meta.cover=true;
  }
  const context=await browser.newContext({viewport:{width:1920,height:1080},deviceScaleFactor:.2,serviceWorkers:'block'});
  const page=await context.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message.slice(0,110)));
  page.setDefaultTimeout(120000);
  await page.route('**/*',async route=>{
    const url=new URL(route.request().url()), p=url.pathname;
    if(url.origin!=='http://demo.local')return route.abort();
    if(p==='/index.html')return route.fulfill({body:src,contentType:'text/html'});
    const key=p.replace(/^\/node_modules\/three\/build\//,'/docs/vendor/')
      .replace(/^\/node_modules\/three\/examples\/jsm\//,'/docs/vendor/jsm/');
    if(!/^\/(core\/runtime|docs\/vendor)\/[A-Za-z0-9_./-]+\.js$/.test(key)||key.includes('..'))return route.abort();
    const f=path.join(upstream,key);
    if(!fs.existsSync(f)){errors.push(key);return route.abort()}
    return route.fulfill({path:f,contentType:'text/javascript'});
  });
  try{
    await page.goto('http://demo.local/index.html?capture=1&hud=0',{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.READY&&typeof window.seekTo==='function',null,{timeout:45000});
    const duration=await page.evaluate(()=>window.DUR);
    if(!(duration>0))throw Error('invalid duration');
    const t=at[id]??duration*.28;
    const times=[.13,.39,.63,.86].map(x=>duration*x).concat([0,.18,.36,.54].map(x=>t+x));
    const layers=[];
    for(const [i,time] of times.entries()){
      const stamp=+Math.min(duration-.01,time).toFixed(3);
      const canvas=await page.evaluate(async s=>{
        await document.fonts.ready;window.seekTo(s);
        const st=window.STAGE;
        if(!st?.canvas||st.glContainer?.childElementCount||st.domLayer?.childElementCount||document.querySelectorAll('canvas').length!==1)return null;
        const dst=document.createElement('canvas');dst.width=320;dst.height=180;
        dst.getContext('2d').drawImage(st.canvas,0,0,320,180);
        return dst.toDataURL().split(',')[1];
      },stamp);
      if(errors.length)throw Error(errors[0]);
      if(c.thirdPartyAssets)break;
      const buf=canvas?Buffer.from(canvas,'base64'):await page.screenshot({timeout:18000});
      layers.push({input:await sharp(buf).resize(320,180).png().toBuffer(),left:i%4*322,top:i<4?0:182});
      meta.frames.push(stamp);
    }
    if(layers.length){
      if(new Set(layers.map(l=>hash(l.input))).size<2)throw Error('identical frames');
      await sharp({create:{width:1286,height:362,channels:3,background:'#242424'}})
        .composite(layers).webp({quality:75}).toFile(file(id,'sheet.webp'));
    }
    meta.status=c.thirdPartyAssets?'local-only':'sampled';
  }catch(e){
    meta.status='unavailable';meta.frames=[];meta.reason=errors[0]||e.message.split('\n')[0];
  }finally{await context.close()}
  fs.writeFileSync(file(id,'json'),JSON.stringify(meta));
  console.log(id,meta.status,meta.reason||'');
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_BIN,headless:true,args:['--enable-unsafe-swiftshader']});
  try{await Promise.all(Array.from({length:Number(process.env.JOBS||2)},async()=>{
    while(queue.length)await render(browser,queue.shift());
  }))}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

