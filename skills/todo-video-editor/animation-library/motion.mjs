// All inputs in seconds. No playback state, random numbers or frame counters.
const unit=x=>Math.min(1,Math.max(0,x));
export const ease=x=>unit(x)**2*(3-2*unit(x));
export function spring(t,decay=7,frequency=12) {
  if (!(decay>0 && frequency>0)) throw RangeError('positive decay and frequency required');
  if(t<=0)return 0;
  return 1-Math.exp(-decay*t)*(Math.cos(frequency*t)+decay/frequency*Math.sin(frequency*t));
}
// Sample a driving curve in its recent past for drag, flutter and inertia.
export function follow(sample,t,lag=.1) {
  return [.5,.3,.15,.05].reduce((v,w,i)=>v+w*sample(Math.max(0,t-i*lag)),0);
}
// Pinned chain for ribbons/capes. Constant segment length; supply the angle curve.
export function trail(pin,angle,t,count=8,length=10,lag=.04) {
  if(!Number.isInteger(count)||count<1||count>512||!(length>0))throw RangeError('invalid chain');
  const points=[pin];
  for(let i=0;i<count;i++){
    const a=follow(angle,Math.max(0,t-i*lag),lag), p=points[i];
    points.push({x:p.x+length*Math.cos(a),y:p.y+length*Math.sin(a)});
  }
  return points;
}
// 1D ballistic drop onto a plane. Down is positive. Bounces shrink geometrically.
export function drop(t,height,gravity=980,restitution=.42) {
  if(!(height>=0&&gravity>0&&restitution>=0&&restitution<1))throw RangeError('invalid drop');
  const first=Math.sqrt(2*height/gravity);
  if(t<=first)return .5*gravity*Math.max(0,t)**2;
  let left=t-first,up=first*restitution;
  while(up>1e-5 && left>2*up){left-=2*up;up*=restitution;}
  return up<=1e-5 ? height : height+gravity*left*(left*.5-up);
}
// Project a scene point relative to camera and screen centre. depth=1 for foreground.
export function project(p,camera,center,depth=1) {
  const k=1+((camera.zoom??1)-1)*depth;
  return {x:center.x+(p.x-camera.x*depth)*k,y:center.y+(p.y-camera.y*depth)*k};
}

