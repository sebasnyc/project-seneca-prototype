import {SenecaAvatar} from './avatar.js';
import {Expressions} from './expressions.js';
import {CyberpunkDetails} from './cyber_details.js';
import {Teleport} from './teleport.js';
// Expressions blend into the approved rig; they never replace its support pose.
export class StudentAvatar extends SenecaAvatar {
 constructor(model,style){super(model,style);this.expressions=new Expressions();this.teleport=new Teleport();this.headRestScale=this.head.scale.clone();this.cyberDetails=new CyberpunkDetails(this)}
 startTeleport(value){this.teleport.start(value,this.time)}
 setActivity(value){
  if(!['idle','thinking','success','error','listening','speaking'].includes(value))throw new RangeError('Unknown student activity');
  this.expressions.setActivity(value,this.time);
 }
 setAutomatic(value){this.expressions.enabled=Boolean(value);this.expressions.input(this.time)}
 setFocused(value){this.expressions.focus=Boolean(value);this.expressions.input(this.time)}
 setGaze(x,y){super.setGaze(x,y);if(!this.paused)this.expressions?.input(this.time)}
 targets(){
  const pose=super.targets(),e=this.expressions;
  if(!e)return pose; // Base constructor evaluates the pose before subclass setup.
  const state=e.sample(this.time);
  if(this.action==='idle'&&!e.focus&&state!=='resting'){pose.bodyY-=Math.sin(this.time*2.2)*.018;pose.roll=Math.sin(this.time*1.1)*.014}
  if(!['idle','sit'].includes(this.action))return pose; // Explicit previews win.
  if(state==='focused'){
   pose.headPitch=.025;pose.headYaw=this.gaze.x*.20;pose.gazeX=this.gaze.x;pose.gazeY=-.07;
  }else if(state==='thinking'){
   pose.glow=.13+Math.sin(this.time*1.8)*.035;pose.headYaw=Math.sin(this.time*.7)*.055;
   pose.headPitch=.025;pose.gazeX=Math.sin(this.time*.7)*.18;pose.gazeY=.10;
  }else if(state==='listening'){pose.headPitch=-.025;pose.headYaw=this.gaze.x*.1;pose.glow=.24;pose.gazeY=.12}
  else if(state==='speaking'){pose.headPitch=Math.sin(this.time*3)*.025;pose.glow=.18+Math.sin(this.time*4)*.035}
  else if(state==='success'||state==='welcome'){pose.glow=state==='success'?.65:.25;pose.headPitch=-.045}
  else if(state==='error'){pose.headPitch=.055;pose.glow=.04}
  else if(state==='resting'){pose.headPitch=.015;pose.gazeX=0;pose.gazeY=0}
  else if(state==='sleepy'){pose.headPitch=.065;pose.gazeY=-.16;pose.glow=.045}
  else if(state==='nudge'){pose.headYaw=-.18;pose.gazeX=-.42;pose.headPitch=-.025;pose.glow=.26;pose.roll=.045}
  else if(state==='glance'){pose.headYaw=e.direction*.19;pose.gazeX=e.direction*.5;pose.gazeY=.06;pose.roll=-e.direction*.025}
  return pose;
 }
 applyPose(){
  // Idle means quiet company, not sustained closed eyes. The base rig owns
  // normal short blinks and still freezes them correctly when motion is paused.
  this.restLid=0;super.applyPose();
  if(this.headRestScale){
   const squash=Math.max(-.075,Math.min(.075,-this.velocity.bodyY*.055-this.velocity.jump*.03));
   this.head.scale.set(this.headRestScale.x*(1+squash),this.headRestScale.y*(1-squash),this.headRestScale.z);
   // Small delayed head tilt gives the rigid droid a drawn follow-through.
   this.head.rotation.z+=Math.max(-.045,Math.min(.045,-this.velocity.roll*.06));
  }
 }
 dispose(){this.cyberDetails?.dispose();super.dispose()}
 snapshot(){return {...super.snapshot(),expression:this.expressions?.state||'attentive',automatic:this.expressions?.enabled??true,teleport:this.teleport?.sample(this.time).phase||'none'}}
}
