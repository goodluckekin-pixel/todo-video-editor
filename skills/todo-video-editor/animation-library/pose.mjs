// Pure, seekable 2D poses. Coordinates in scene pixels, +x forward, +y down.
const tau = Math.PI * 2;
const clamp = (x,a,b) => Math.min(b,Math.max(a,x));
const smooth = x => x*x*(3-2*x);
const positive = n => Number.isFinite(n) && n > 0;
const point = (x,y) => ({x,y});

export function twoBone(root, target, a, b, side=1) {
  if (![a,b].every(positive) || ![root.x,root.y,target.x,target.y].every(Number.isFinite))
    throw RangeError('finite points and positive limb lengths required');
  const x=target.x-root.x, y=target.y-root.y, r=Math.hypot(x,y);
  const u=r ? x/r : 0, v=r ? y/r : 1;
  const d=clamp(r,Math.abs(a-b),a+b);
  const along=d ? (a*a-b*b+d*d)/(2*d) : 0;
  const across=(side<0?-1:1)*Math.sqrt(Math.max(0,a*a-along*along));
  return {joint:point(root.x+along*u-across*v,root.y+along*v+across*u),
          end:point(root.x+d*u,root.y+d*v),reachable:d===r};
}

// Distance travelled drives BOTH the root and step phase, including ramps/stops.
// One stride = two steps. A fixed contact remains in world space during stance.
export function gait({distance, origin=0, ground=0, leg=100, mode='walk',
                      stride=leg*(mode==='run'?1.85:1.18), phase=0}) {
  if (![leg,stride].every(positive) || ![origin,ground,distance,phase].every(Number.isFinite)
      || !['walk','run'].includes(mode)) throw RangeError('invalid gait');
  const running=mode==='run', duty=running ? .32 : .61, cycle=distance/stride+phase;
  const x=origin+distance;
  const half=duty*stride/2;
  if (half>=leg*.8) throw RangeError('shorten stride or lengthen legs');
  const base=Math.sqrt(leg*leg-half*half)-leg*(running ? .075 : .04);
  const bob=leg*(running ? .068 : .035)*Math.cos(2*tau*(cycle-duty/2));
  const hip=point(x,ground-base+bob);
  const shoulder=point(x+leg*(running?.21:.06),hip.y-leg*.62);
  const head=point(shoulder.x+leg*.06,shoulder.y-leg*.31+.18*bob);
  function limb(offset) {
    const p=cycle+offset-Math.floor(cycle+offset);
    const contact=p<duty, u=clamp((p-duty)/(1-duty),0,1);
    const lift=Math.sin(Math.PI*u);
    const dx=stride*(duty/2-p+smooth(u));
    const clearance=hip.y+Math.sqrt(Math.max(0,leg*leg-dx*dx));
    const foot=point(x+dx,Math.min(clearance,ground-leg*(running ? .41 : .18)*lift*lift));
    const knee=twoBone(hip,foot,leg*.5,leg*.5,-1);
    const swing=-(foot.x-x)*.86, length=leg*.67;
    const hand=point(shoulder.x+swing+leg*(running?.17:.06),
                     shoulder.y+length-leg*(running?.34:.09)-Math.abs(swing)*.38);
    const arm=twoBone(shoulder,hand,leg*.38,leg*.36,1);
    return {contact,knee:knee.joint,foot:knee.end,footAngle:lift*(running?.72:.33),
            elbow:arm.joint,hand:arm.end,reachable:knee.reachable};
  }
  return {hip,shoulder,head,left:limb(0),right:limb(.5)};
}

export const walkCycle = opts => gait({...opts,mode:'walk'});
export const runCycle = opts => gait({...opts,mode:'run'});

// Event-driven facial cues. Choose timing and asymmetry to suit the performance.
export function expression(t,{blinks=[],look=0,smile=0,brow=0}={}) {
  const closed=blinks.reduce((m,b)=>Math.max(m,Math.exp(-(((t-b)/.055)**2))),0);
  return {eyeOpen:1-closed,look:clamp(look,-1,1),smile:clamp(smile,-1,1),brow:clamp(brow,-1,1)};
}


// Reach with a moving shoulder and an independent wrist path. All points are
// in one coordinate space. Arc is a signed vertical offset at mid-reach.
export function reach(t,{shoulder,from,to,upper,lower,side=1,start=0,
                         duration=1,lean={x:0,y:0},lead=0,arc=0}) {
  if (!positive(duration) || ![t,start,lead,arc,side,lean.x,lean.y].every(Number.isFinite))
    throw RangeError('invalid reach timing or offsets');
  const progress=smooth(clamp((t-start)/duration,0,1));
  const shift=smooth(clamp((t-start+lead)/duration,0,1));
  const root=point(shoulder.x+lean.x*shift,shoulder.y+lean.y*shift);
  const target=point(from.x+(to.x-from.x)*progress,
    from.y+(to.y-from.y)*progress+4*arc*progress*(1-progress));
  const arm=twoBone(root,target,upper,lower,side);
  return {shoulder:root,elbow:arm.joint,wrist:arm.end,target,
          reachable:arm.reachable,progress};
}
