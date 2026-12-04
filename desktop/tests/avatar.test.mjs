import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {StudentAvatar} from '../websrc/student_avatar.js';
globalThis.matchMedia=()=>({matches:false});
async function avatar(){const file=fs.readFileSync(new URL('../seneca_desktop/web/models/seneca.glb',import.meta.url));const gltf=await new GLTFLoader().parseAsync(file.buffer.slice(file.byteOffset,file.byteOffset+file.byteLength),'');return new StudentAvatar(gltf.scene,{add(){}})}
function advance(a,seconds){for(let t=0;t<seconds;t+=1/60)a.update(1/60)}
test('3D joints preserve rigid link lengths and ankle targets through all actions and interruptions',async()=>{
 const a=await avatar();let samples=0,footError=0,linkError=0;
 const actions=['sit','hop','left','dance','right','glow','idle'];
 for(let i=0;i<48;i++){
  const action=actions[i%actions.length];if(['hop','dance','glow'].includes(action))a.play(action);else a.setPose(action);
  for(let j=0;j<17+i%31;j++){
   a.setGaze(Math.sin(i+j),Math.cos(i-j));a.update(1/60);const s=a.snapshot();samples++;footError=Math.max(footError,s.maxFootError);linkError=Math.max(linkError,s.maxLinkError);
   assert.ok(Object.values(s.pose).every(Number.isFinite));assert.ok(s.pose.sit>=-.001&&s.pose.sit<=1.001);
  }
 }
 assert.ok(samples>1000);assert.ok(footError<1e-7,`foot target drift ${footError}`);assert.ok(linkError<1e-7,`link stretch ${linkError}`);
 console.log({samples,maxFootError:footError,maxLinkError:linkError});a.dispose();
});
test('action promises report cancellation and completion once; transitions preserve current state',async()=>{
 const a=await avatar();const cancelled=[],completed=[];a.addEventListener('cancel',e=>cancelled.push(e.detail.action));a.addEventListener('complete',e=>completed.push(e.detail.action));
 const hop=a.play('hop');advance(a,.5);const before=a.snapshot().pose;a.setPose('sit');assert.deepEqual(a.snapshot().pose,before);assert.deepEqual(await hop,{status:'cancelled',action:'hop'});
 const dance=a.play('dance');advance(a,4);assert.deepEqual(await dance,{status:'completed',action:'dance'});assert.deepEqual(cancelled,['hop']);assert.deepEqual(completed,['dance']);a.dispose();
});
test('pause freezes action clock, gaze and blink; resume continues; manual turn wins over gaze',async()=>{
 const a=await avatar();a.play('hop');advance(a,.5);a.setPaused(true);const before=a.snapshot();a.setGaze(1,1);advance(a,1);assert.deepEqual(a.snapshot(),before);
 a.setPaused(false);advance(a,.3);assert.ok(a.snapshot().time>before.time);a.setPose('left');a.setGaze(1,0);advance(a,1);assert.ok(a.snapshot().pose.headYaw<-.29);assert.ok(a.snapshot().pose.gazeX<-.54);a.dispose();
});
test('blink closes and reopens without scaling the optics; invalid API input fails explicitly',async()=>{
 const a=await avatar(),lens=a.nodes.Optic_L_Amber_Lens,scale=lens.scale.clone();let closed=false,opened=false;
 for(let i=0;i<210;i++){a.update(1/60);if(a.blink>.99)closed=true;if(closed&&a.blink<.01)opened=true}
 assert.ok(closed&&opened);assert.ok(lens.scale.equals(scale));assert.throws(()=>a.setGaze(NaN,0),/finite/);assert.throws(()=>a.setPose('walk'),/Unknown/);assert.throws(()=>a.play('wave'),/Unknown/);
 const playing=a.play('hop');a.dispose();assert.deepEqual(await playing,{status:'cancelled',action:'hop'});
});

test('student thinking/success/error activity preserves the rig and respects explicit pose/pause',async()=>{
 const a=await avatar();a.setActivity('thinking');advance(a,1);assert.ok(a.snapshot().pose.glow>.07);assert.ok(a.snapshot().maxFootError<1e-7);
 a.setPose('left');advance(a,1);assert.ok(a.snapshot().pose.headYaw<-.29);
 a.setPaused(true);const frozen=a.snapshot().pose;a.setActivity('success');advance(a,1);assert.deepEqual(a.snapshot().pose,frozen);
 a.setPaused(false);advance(a,3);a.setActivity('error');advance(a,.6);assert.ok(Object.values(a.snapshot().pose).every(Number.isFinite));a.dispose();
});

test('automatic policy is deterministic, quiet during focus and tasks, and wakes after inactivity',async()=>{
 const {Expressions}=await import('../websrc/expressions.js');const e=new Expressions(()=>.25);
 assert.equal(e.sample(0),'attentive');assert.equal(e.sample(9),'glance');assert.equal(e.direction,-1);
 assert.equal(e.sample(12),'attentive');assert.equal(e.sample(76),'resting');
 e.input(77);assert.equal(e.sample(77),'welcome');assert.equal(e.sample(79),'glance');
 e.focus=true;assert.equal(e.sample(200),'focused');e.setActivity('thinking',200);assert.equal(e.sample(500),'thinking');
 e.setActivity('success',501);assert.equal(e.sample(502),'success');assert.equal(e.sample(504),'focused');
 e.enabled=false;assert.equal(e.sample(505),'off');
});
test('automatic expressions need no pose selection and preserve seated support, pause and wake',async()=>{
 const a=await avatar();a.expressions.random=()=>.25;a.setPose('sit');advance(a,80);
 assert.equal(a.snapshot().expression,'resting');assert.equal(a.restLid,0);assert.equal(a.action,'sit');
 assert.ok(a.snapshot().maxFootError<1e-7);assert.ok(a.snapshot().maxLinkError<1e-7);
 a.setPaused(true);const frozen=a.snapshot();advance(a,30);assert.deepEqual(a.snapshot(),frozen);
 a.setPaused(false);a.setGaze(.3,.2);advance(a,1);assert.equal(a.snapshot().expression,'welcome');
 a.setFocused(true);advance(a,100);assert.equal(a.snapshot().expression,'focused');assert.ok(a.restLid<.01,'resting lids clear during focus; normal blinks remain allowed');
 a.setActivity('success');advance(a,1);assert.equal(a.action,'sit');assert.ok(a.snapshot().pose.glow>.4);
 a.setAutomatic(false);advance(a,1);assert.equal(a.snapshot().expression,'off');a.dispose();
});

test('teleport has an invisible midpoint, settles at normal proportions, and obeys pause/cancel',async()=>{
 const {Teleport}=await import('../websrc/teleport.js');const t=new Teleport();t.start('out',0);
 assert.equal(t.sample(0).opacity,1);assert.ok(t.sample(.12).x<1);
 assert.deepEqual(t.sample(.25),{phase:'out-done',opacity:0,x:.88,y:1});
 t.start('in',1);assert.equal(t.sample(1).opacity,0);assert.equal(t.sample(1.5).opacity,1);assert.equal(t.sample(1.5).x,1);
 const a=await avatar();a.startTeleport('out');advance(a,.1);a.setPaused(true);const before=a.teleport.sample(a.time);advance(a,2);assert.deepEqual(a.teleport.sample(a.time),before);
 a.startTeleport('cancel');assert.equal(a.teleport.sample(a.time).opacity,1);a.dispose();
});

test('listening and speaking are restrained activity states that preserve sitting and pause',async()=>{
 const a=await avatar();a.setPose('sit');advance(a,1);
 for(const state of ['listening','speaking']){a.setActivity(state);advance(a,1);assert.equal(a.snapshot().expression,state);assert.equal(a.action,'sit');assert.ok(a.snapshot().maxFootError<1e-7)}
 a.setPaused(true);const frozen=a.snapshot();advance(a,4);assert.deepEqual(a.snapshot(),frozen);a.dispose();
});

test('render budget reduces cadence without accumulating hidden or paused avatar time',async()=>{
 const {RenderPolicy}=await import('../websrc/render_policy.js');
 for(const [battery,expected] of [[false,60],[true,30]]){
  const p=new RenderPolicy();p.battery=battery;let frames=0,total=0;
  for(let i=0;i<600;i++){const dt=p.step(1/60);if(dt!==null){frames++;total+=dt}}
  assert.ok(Math.abs(frames-expected*10)<2);assert.ok(Math.abs(total-10)<.02);
  assert.equal(p.step(.1,{hidden:true}),null);assert.equal(p.step(.1,{paused:true}),null);
  assert.equal(p.step(.1,{paused:true,dirty:true}),0);
  assert.ok((p.step(1/60,{dirty:true})||0)<.02);
 }
});

test('cyberpunk surface details follow the original pivots, stay bounded and release on disposal',async()=>{
 const a=await avatar(),details=[...a.cyberDetails.meshes];
 assert.ok(details.length>=6&&details.length<=8,'batched surface accents have a bounded draw-call cost');
 assert.ok(details.every(m=>['Head_Pivot','Body_Pivot','Knee_L','Knee_R'].includes(m.parent.name)));
 assert.ok(details.reduce((n,m)=>n+m.geometry.attributes.position.count,0)<12000,'no high-density effect geometry');
 const headDetail=details.find(m=>m.parent===a.head);
 const local=headDetail.geometry.attributes.position.array.slice();
 a.model.updateMatrixWorld(true);const before=headDetail.matrixWorld.clone();
 a.setPose('left');advance(a,1);a.model.updateMatrixWorld(true);
 assert.ok(!headDetail.matrixWorld.equals(before),'head circuits move with the head');
 assert.deepEqual(headDetail.geometry.attributes.position.array,local,'pose changes do not stretch the detail geometry');
 a.setPose('sit');advance(a,2);
 assert.ok(a.snapshot().maxFootError<1e-7&&a.snapshot().maxLinkError<1e-7);
 assert.ok(details.every(m=>Array.from(m.geometry.attributes.position.array).every(Number.isFinite)));
 a.dispose();assert.ok(details.every(m=>m.parent===null));
});

test('prolonged cursor inactivity keeps eyes open between brief normal blinks',async()=>{
 const a=await avatar();a.expressions.random=()=>.25;
 advance(a,80);let closed=0,open=0,longest=0,run=0;
 for(let i=0;i<60*120;i++){
  a.update(1/60);assert.equal(a.restLid,0);
  if(a.blink>.5){closed++;run++;longest=Math.max(longest,run)}else{open++;run=0}
 }
 assert.equal(a.snapshot().expression,'resting');
 assert.ok(closed>0,'natural blinking remains active');
 assert.ok(open/(open+closed)>.90,'eyes stay open for most idle frames');
 assert.ok(longest<20,'no sustained idle closure');
 assert.ok(Math.abs(a.snapshot().pose.gazeY)<.01);
 a.dispose();
});

test('reduced-motion startup stays paused until an explicit resume',async()=>{
 const original=globalThis.matchMedia;let a;
 try{
  globalThis.matchMedia=()=>({matches:true});a=await avatar();
  assert.equal(a.paused,true);a.setFocused(true);const before=a.snapshot();advance(a,1);
  assert.deepEqual(a.snapshot(),before);
  a.setPaused(false);advance(a,1);assert.equal(a.snapshot().expression,'focused');
 }finally{globalThis.matchMedia=original;a?.dispose()}
});

test('focus companion holds a quiet gaze and reduced motion freezes the pose', async () => {
 const a = await avatar();
 a.setGaze(.32, -.07);
 a.setFocused(true);
 advance(a, 3);
 const before = a.snapshot();
 assert.equal(before.expression, 'focused');
 assert.ok(before.pose.gazeX > .30);
 advance(a, 2);
 const after = a.snapshot();
 for (const field of ['bodyY', 'headPitch', 'headYaw', 'gazeX', 'gazeY']) {
  assert.ok(Math.abs(before.pose[field] - after.pose[field]) < .001);
 }
 a.setPaused(true);
 const paused = a.snapshot();
 advance(a, 2);
 assert.deepEqual(a.snapshot(), paused);
 a.dispose();
});
