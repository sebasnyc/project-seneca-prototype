// Original Seneca expression policy. Uses animation time, never wall-clock catch-up.
export class Expressions {
 constructor(random=Math.random){this.random=random;this.enabled=true;this.focus=false;this.lastInput=0;this.nextGlance=9;this.glanceUntil=0;this.direction=1;this.activity='idle';this.activityUntil=0;this.wakeUntil=0;this.state='attentive';this.ambient='idle'}
 input(now){if(now-this.lastInput>45)this.wakeUntil=now+1.6;this.lastInput=now}
 setActivity(value,now){this.activity=value;this.activityUntil=now+(value==='success'?2.6:value==='error'?1.8:0);this.input(now)}
 sample(now){
  if(!this.enabled)return this.state='off';
  if(['thinking','listening','speaking'].includes(this.activity))return this.state=this.activity;
  if(now<this.activityUntil)return this.state=this.activity;
  if(this.focus)return this.state='focused';
  if(this.ambient==='nudge')return this.state='nudge';
  if(this.ambient==='sleepy')return this.state='sleepy';
  if(now<this.wakeUntil)return this.state='welcome';
  if(now-this.lastInput>75)return this.state='resting';
  if(now>=this.nextGlance){this.direction=this.random()<.5?-1:1;this.glanceUntil=now+1.8;this.nextGlance=now+14+this.random()*15}
  return this.state=now<this.glanceUntil?'glance':'attentive';
 }
}
