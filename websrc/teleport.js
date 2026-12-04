// Animation-time warp; native placement changes only after the invisible midpoint.
export class Teleport {
 constructor(){this.phase='none';this.started=0}
 start(phase,now){if(!['out','in','cancel'].includes(phase))throw new RangeError('Unknown teleport');this.phase=phase==='cancel'?'none':phase;this.started=now}
 sample(now){
  const out=this.phase.startsWith('out'),inside=this.phase.startsWith('in');
  if(!out&&!inside)return {phase:'none',opacity:1,x:1,y:1};
  const t=Math.min(1,Math.max(0,(now-this.started)/(out?.24:.40))),ease=t*t*(3-2*t);
  if(t===1)this.phase=out?'out-done':'in-done';
  if(out)return {phase:this.phase,opacity:1-ease,x:1-ease*.12,y:1+Math.sin(t*Math.PI)*.06};
  const bounce=Math.sin(t*Math.PI*2)*Math.exp(-t*4);
  return {phase:this.phase,opacity:ease,x:.88+.12*ease+bounce*.025,y:1+bounce*.035};
 }
}
