// Analytic, scene-local helpers. No DOM, playback state, external libraries or textures.
import {ease} from './motion.mjs';

export function cameraAt(t, keys) {
  if (!keys.length || keys.some((k,i)=>!Number.isFinite(k.t+k.x+k.y+(k.zoom??1)) ||
      (k.zoom??1)<=0 || (i>0 && k.t<=keys[i-1].t))) throw RangeError('ordered camera keys required');
  const i=keys.findIndex(k=>k.t>=t);
  const b=i<0?keys.at(-1):keys[i], a=i<=0?b:keys[i-1];
  const u=a===b?1:ease((t-a.t)/(b.t-a.t));
  const mix=(x,y)=>x+(y-x)*u;
  return {x:mix(a.x,b.x),y:mix(a.y,b.y),zoom:mix(a.zoom??1,b.zoom??1)};
}

// Single frictionless disk impact. Normal points from a to b. Supply velocities at impact.
export function collide(a,b,normal,restitution=.8) {
  const len=Math.hypot(normal.x,normal.y);
  if (!(len>0&&a.mass>0&&b.mass>0&&restitution>=0&&restitution<=1)) throw RangeError('invalid collision');
  const x=normal.x/len,y=normal.y/len;
  const approaching=Math.max(0,(a.vx-b.vx)*x+(a.vy-b.vy)*y);
  const j=(1+restitution)*approaching/(1/a.mass+1/b.mass);
  const kick=(body,impulse)=>({...body,vx:body.vx+x*impulse/body.mass,vy:body.vy+y*impulse/body.mass});
  return [kick(a,-j),kick(b,j)];
}

export function particles(t,count,seed=1,gravity=0) {
  let n=seed>>>0;
  const next=()=>((n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296);
  const age=Math.max(0,t);
  return Array.from({length:count},()=>{
    const a=next()*Math.PI*2,v=40+next()*160;
    return {x:age*Math.cos(a)*v,y:age*Math.sin(a)*v+gravity*age*age/2,r:1+next()*3};
  });
}

// Soft contact shadow on the ground. Caller decides palette, layer order and footprint.
export function contactShadow(ctx,x,y,r,lift=0,color='rgba(0,0,0,.32)'){
  if(!(r>0))throw RangeError('positive radius required');
  ctx.save();
  ctx.translate(x,y);ctx.scale(1,.22);
  ctx.globalAlpha*=1/(1+Math.max(0,lift)/r);
  const g=ctx.createRadialGradient(0,0,0,0,0,r);
  g.addColorStop(0,color);g.addColorStop(1,'transparent');
  ctx.fillStyle=g;ctx.fillRect(-r,-r,2*r,2*r);
  ctx.restore();
}

// Stable monochrome grain: generate once on a small offscreen canvas and tile.
export function paperGrain(ctx,size=128,seed=1){
  if(!Number.isInteger(size)||size<2||size>1024)throw RangeError('invalid tile size');
  const tile=ctx.createImageData(size,size);
  let n=seed>>>0;
  const rand=()=>((n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296);
  for(let i=0;i<tile.data.length;i+=4){
    const v=127.5*(rand()+rand());
    tile.data[i]=tile.data[i+1]=tile.data[i+2]=v;
    tile.data[i+3]=255;
  }
  ctx.putImageData(tile,0,0);
}

