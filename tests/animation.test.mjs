import test from 'node:test';
import assert from 'node:assert/strict';
import {twoBone,walkCycle,runCycle,expression} from '../skills/todo-video-editor/animation-library/pose.mjs';
import {spring,drop,trail,project} from '../skills/todo-video-editor/animation-library/motion.mjs';
import {particles,collide,cameraAt,paperGrain} from '../skills/todo-video-editor/animation-library/scene.mjs';
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-7,a+' vs '+b);
const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
test('texture is reproducible across seeks',()=>{
  const draw=seed=>{
    let data;
    paperGrain({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
      putImageData:tile=>{data=tile.data}},16,seed);
    return data;
  };
  assert.notDeepEqual(draw(3),draw(8));
  assert.deepEqual(draw(3),draw(3));
});
test('IK handles coincident targets and reach limits',()=>{
  for(const x of [0,1,4,10,90])for(const sign of [-1,1]){
    const p={x:0,y:0},q=twoBone(p,{x,y:0},4,6,sign);
    near(dist(p,q.joint),4);near(dist(q.joint,q.end),6);
    assert.equal(q.reachable,x>=2&&x<=10);
  }
});
for(const fn of [walkCycle,runCycle])test(fn.name+' fixed contact, stable bones and seek',()=>{
  let prev,flight=0;
  for(let i=-100;i<500;i++){
    const distance=i*.8;
    const p=fn({distance});
    if(!p.left.contact&&!p.right.contact)flight++;
    for(const side of ['left','right']){
      const s=p[side];
      near(dist(p.hip,s.knee),50);near(dist(s.foot,s.knee),50);
      near(dist(p.shoulder,s.elbow),38);near(dist(s.hand,s.elbow),36);
      if(s.contact){
        near(s.foot.y,0);
        if(prev?.[side].contact)near(s.foot.x,prev[side].foot.x);
      }
    }
    prev=p;
  }
  assert.equal(flight>0,fn===runCycle);
  const p=fn({distance:47});fn({distance:900});
  assert.deepEqual(fn({distance:47}),p);
});
test('secondary motion and timed facial cues',()=>{
  const p=trail({x:0,y:0},Math.sin,2);
  for(let i=1;i<p.length;i++)near(dist(p[i-1],p[i]),10);
  near(spring(0),0);near(spring(10),1);near(expression(1,{blinks:[1]}).eyeOpen,0);
});
test('impacts, gravity and reproducible particles',()=>{
  const [a,b]=collide({mass:1,vx:5,vy:2},{mass:1,vx:0,vy:0},{x:1,y:0},1);
  near(a.vx,0);near(b.vx,5);near(a.vy,2);
  near(drop(1,5,10),5);near(drop(3,5,10),5);
  assert.deepEqual(particles(3,10,5),particles(3,10,5));
});
test('camera keys and parallax',()=>{
  const camera=cameraAt(1,[{t:0,x:0,y:0},{t:2,x:8,y:4}]);
  assert.deepEqual(project({x:4,y:2},camera,{x:10,y:20}),{x:10,y:20});
  assert.throws(()=>cameraAt(1,[]));
});


import {reach} from '../skills/todo-video-editor/animation-library/pose.mjs';
test('offer: anticipation, curved wrist, stable hold and seekable joints',()=>{
  const opts={shoulder:{x:100,y:100},from:{x:130,y:180},to:{x:228,y:128},
    upper:64,lower:60,lean:{x:18,y:4},start:.4,lead:.15,duration:1,arc:-12};
  const sample=t=>reach(t,opts);
  const end=sample(2);
  assert.deepEqual(sample(0).wrist,opts.from);
  assert.ok(sample(.35).shoulder.x>100);
  near(dist(sample(.35).wrist,opts.from),0);
  near(sample(.9).wrist.y,142);
  near(dist(end.wrist,opts.to),0);
  for(let i=0;i<=120;i++){
    const p=sample(i/60);
    assert.ok(p.reachable);
    near(dist(p.shoulder,p.elbow),64);
    near(dist(p.elbow,p.wrist),60);
    near(dist(p.wrist,p.target),0);
  }
  assert.deepEqual(sample(1.6),end);
  const far=reach(2,{...opts,to:{x:500,y:130}});
  assert.equal(far.reachable,false);
  near(dist(far.shoulder,far.wrist),124);
  assert.throws(()=>reach(1,{...opts,duration:0}),RangeError);
});
