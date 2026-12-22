// Visual QA for the optional pose module. Run with sharp and a target PNG path.
const sharp=require('sharp');
(async()=>{
  const {runCycle}=await import('../skills/todo-video-editor/animation-library/pose.mjs');
  const {trail}=await import('../skills/todo-video-editor/animation-library/motion.mjs');
  const frames=[];
  for(let i=0;i<8;i++){
    const d=i*148/8;
    const p=runCycle({distance:d,origin:80,ground:201,leg:80});
    const {hip:h,shoulder:s,head}=p;
    let g='<rect width="320" height="240" fill="#fcf2db"/>';
    const line=(a,b,w,c)=>g+='<line x1="'+a.x+'" y1="'+a.y+'" x2="'+b.x+'" y2="'+b.y+'" stroke="'+c+'" stroke-width="'+w+'" stroke-linecap="round"/>';
    const point=(a,r,c)=>g+='<circle cx="'+a.x+'" cy="'+a.y+'" r="'+r+'" fill="'+c+'"/>';
    const seg=(a,b,c,w,co)=>{line(a,b,w,co);line(b,c,w*.86,co)};
    line({x:0,y:207},{x:320,y:207},2,'#af8960');
    for(let x=6;x<320;x+=37)line({x,y:207},{x,y:214},2,'#af8960');
    g+='<ellipse cx="'+h.x+'" cy="207" rx="39" ry="4" fill="#d6bd9e"/>';
    const leg=(q,ink)=>{
      seg(h,q.knee,q.foot,13,ink);
      const a=q.foot;
      line(a,{x:a.x+13*Math.cos(q.footAngle),y:a.y-13*Math.sin(q.footAngle)},9,ink);
      if(q.contact)point({x:a.x,y:208},3,'#e65130');
    };
    const arm=(q,c)=>seg(s,q.elbow,q.hand,10,c);
    arm(p.right,'#527277');leg(p.right,'#527277');leg(p.left,'#153943');
    line(h,s,29,'#198d85');
    line(s,head,14,'#bf6036');point(head,18,'#d17c45');
    point({x:head.x+11,y:head.y-1},2,'#16383f');
    g+='<path d="M '+(head.x-18)+' '+head.y+' a 18 18 0 0 1 36 0 l 8 0" fill="#153943" stroke="#153943" stroke-width="4"/>';
    const strip=trail(s,t=>Math.PI+.17*Math.sin(t*13),2+i/10,8,8,.041);
    for(let j=1;j<strip.length;j++)line(strip[j-1],strip[j],9,'#ec582a');
    arm(p.left,'#153943');
    point(p.left.hand,6,'#d17c45');
    g+='<text x="14" y="27" font-family="Arial" font-size="14" fill="#153943">0'+(i+1)+'</text>';
    frames.push({input:Buffer.from('<svg width="320" height="240" xmlns="http://www.w3.org/2000/svg">'+g+'</svg>'),left:i%4*324,top:i<4?0:244});
  }
  await sharp({create:{width:1292,height:484,channels:3,background:'#fff'}}).composite(frames).png().toFile(process.argv[2]);
})().catch(e=>{console.error(e);process.exitCode=1});

