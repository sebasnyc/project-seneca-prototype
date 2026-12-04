// Keep frame budgeting separate from avatar time. Hidden/paused time never catches up.
export class RenderPolicy {
 constructor(){this.battery=false;this.elapsed=0}
 step(dt,{hidden=false,paused=false,dirty=false}={}){
  if(hidden){this.elapsed=0;return null}
  if(paused){this.elapsed=0;return dirty?0:null}
  this.elapsed+=Math.max(0,Math.min(.1,dt));
  if(!dirty&&this.elapsed<(this.battery?1/30:1/60)-.001)return null;
  const time=Math.min(.1,this.elapsed);this.elapsed=0;return time;
 }
}
