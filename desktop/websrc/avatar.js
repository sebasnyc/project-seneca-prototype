import * as THREE from 'three';
const clamp=THREE.MathUtils.clamp,lerp=THREE.MathUtils.lerp;
const ease=t=>{t=clamp(t,0,1);return t*t*(3-2*t)};
const duration={hop:1.6,dance:3.5,glow:2.6};
const fields={bodyX:0,bodyY:-.045,bodyZ:0,yaw:0,headYaw:0,headPitch:0,roll:0,sit:0,jump:0,liftL:0,liftR:0,glow:0,gazeX:0,gazeY:0};
function keyed(t,points){for(let i=1;i<points.length;i++)if(t<=points[i][0])return lerp(points[i-1][1],points[i][1],ease((t-points[i-1][0])/(points[i][0]-points[i-1][0])));return points.at(-1)[1]}
const vec=(x,y,z)=>new THREE.Vector3(x,y,z);

// A cap follows the optical surface; blinking never scales the shell or eyes.
function lidGeometry(){
 const geometry=new THREE.BufferGeometry();const positions=new Float32Array(17*25*3),index=[];
 for(let j=0;j<16;j++)for(let i=0;i<24;i++){const a=j*25+i;index.push(a,a+1,a+26,a,a+26,a+25)}
 geometry.setAttribute('position',new THREE.BufferAttribute(positions,3));geometry.setIndex(index);return geometry;
}
function shapeLid(geometry,amount){
 const a=geometry.attributes.position;const theta=Math.max(.001,amount)*Math.PI;
 for(let j=0;j<=16;j++)for(let i=0;i<=24;i++){
  const t=theta*j/16,p=Math.PI*i/24;
  a.setXYZ(j*25+i,.511*Math.sin(t)*Math.cos(p),.535*Math.cos(t),.193*Math.sin(t)*Math.sin(p));
 }
 a.needsUpdate=true;geometry.computeVertexNormals();geometry.computeBoundingSphere();
}
export class SenecaAvatar extends EventTarget {
 constructor(model,style){
  super();this.model=model;this.style=style;this.current={...fields};this.velocity=Object.fromEntries(Object.keys(fields).map(k=>[k,0]));
  this.action='idle';this.elapsed=0;this.time=0;this.paused=matchMedia('(prefers-reduced-motion: reduce)').matches;this.gaze={x:0,y:0};this.sound=false;this.audio=null;this.notes=new Set();this.pending=null;this.disposed=false;
  this.nodes={};this.base={};model.traverse(o=>{if(!o.userData.ink){this.nodes[o.name]=o;this.base[o.name]={position:o.position.clone(),quaternion:o.quaternion.clone()}}});
  this.body=this.nodes.Body_Pivot;this.head=this.nodes.Head_Pivot;this.parent=this.body.parent;this.parent.updateMatrixWorld(true);
  this.legs={};
  for(const side of ['L','R']){
   const hip=this.nodes['Hip_'+side],knee=this.nodes['Knee_'+side],ankle=this.nodes['Ankle_'+side];
   this.legs[side]={hip,knee,ankle,upper:knee.position.clone(),lower:ankle.position.clone(),restFoot:this.parent.worldToLocal(ankle.getWorldPosition(new THREE.Vector3()))};
  }
  this.lids=[];const lidMat=new THREE.MeshStandardMaterial({name:'Warm ivory ceramic',color:0xebdbb7,roughness:.85,side:THREE.DoubleSide});
  for(const side of ['L','R']){
   const lens=this.nodes['Optic_'+side+'_Amber_Lens'];const lid=new THREE.Mesh(lidGeometry(),lidMat);lid.position.copy(lens.position);lid.name='Eyelid_'+side;this.head.add(lid);style.add(lid);this.lids.push(lid);
  }
  this.blink=0;this.nextBlink=2.8;this.blinkStart=-10;this.metrics={maxFootError:0,maxLinkError:0};this.update(0);
 }
 emit(type,detail={}){this.dispatchEvent(new CustomEvent(type,{detail}))}
 activate(name){
  if(this.disposed)throw Error('Avatar is disposed');
  if(this.pending){this.pending({status:'cancelled',action:this.action});this.pending=null;this.emit('cancel',{action:this.action})}
  this.action=name;this.elapsed=0;this.emit('action',{action:name});this.chirp(name);
 }
 setPose(pose){if(!['idle','left','right','sit'].includes(pose))throw new RangeError('Unknown pose');this.activate(pose)}
 play(action){if(!duration[action])throw new RangeError('Unknown action');this.activate(action);return new Promise(resolve=>{this.pending=resolve})}
 setGaze(x,y){if(!Number.isFinite(x)||!Number.isFinite(y))throw new RangeError('Gaze coordinates must be finite');this.gaze={x:clamp(x,-1,1),y:clamp(y,-1,1)}}
 setPaused(value){this.paused=Boolean(value);if(this.paused)this.stopNotes();this.emit('pause',{paused:this.paused})}
 setSoundEnabled(value){this.sound=Boolean(value);if(!this.sound)this.stopNotes();else this.chirp('idle');this.emit('sound',{sound:this.sound})}
 stopNotes(){for(const note of this.notes){try{note.osc.stop()}catch{}note.osc.disconnect();note.gain.disconnect()}this.notes.clear()}
 chirp(type){
  if(!this.sound||this.paused)return;
  try{
   this.audio??=new (window.AudioContext||window.webkitAudioContext)();this.audio.resume();
   const notes=type==='dance'?[660,830,740,990]:type==='hop'?[620,940]:type==='sit'?[740,530]:[760,920];
   for(const [i,f] of notes.entries()){
    const osc=this.audio.createOscillator(),gain=this.audio.createGain(),t=this.audio.currentTime+i*.12;
    osc.type='sine';osc.frequency.setValueAtTime(f,t);osc.frequency.exponentialRampToValueAtTime(f*1.10,t+.13);
    gain.gain.setValueAtTime(0,t);gain.gain.linearRampToValueAtTime(.025,t+.015);gain.gain.exponentialRampToValueAtTime(.0001,t+.15);
    osc.connect(gain).connect(this.audio.destination);const note={osc,gain};this.notes.add(note);osc.onended=()=>{osc.disconnect();gain.disconnect();this.notes.delete(note)};osc.start(t);osc.stop(t+.17);
   }
  }catch{this.sound=false;this.emit('sound',{sound:false})}
 }
 targets(){
  const t=this.time,a=this.elapsed,name=this.action;const o={...fields};
  o.headPitch=Math.sin(t*.65)*.009;o.headYaw=this.gaze.x*.14;o.gazeX=this.gaze.x;o.gazeY=this.gaze.y;
  o.headPitch-=this.gaze.y*.08;
  if(name==='left'||name==='right'){const sign=name==='left'?-1:1;o.yaw=sign*.24;o.headYaw=sign*.30;o.gazeX=sign*.55}
  if(name==='sit'){o.sit=1;o.bodyY=-.53;o.headPitch=.025}
  if(name==='hop'){
   o.bodyY=keyed(a,[[0,-.045],[.22,-.18],[.4,-.035],[.9,-.035],[1.1,-.16],[1.5,-.045]]);
   o.jump=keyed(a,[[0,0],[.25,0],[.5,.43],[.65,.56],[.88,.32],[1.06,0],[1.5,0]]);o.glow=.22;
  }
  if(name==='dance'){
   const envelope=ease(a/.35)*(1-ease((a-2.9)/.6)),beat=a*Math.PI*2;
   o.bodyX=Math.sin(beat)*.065*envelope;o.roll=-Math.sin(beat)*.035*envelope;
   o.bodyY=-.06-Math.sin(beat*2)*.025*envelope;o.headYaw=-Math.sin(beat)*.11*envelope;
   o.liftL=Math.max(0,Math.sin(beat))*.15*envelope;o.liftR=Math.max(0,-Math.sin(beat))*.15*envelope;o.glow=.25;
  }
  if(name==='glow'){o.glow=.8;o.headPitch=-.065;o.headYaw=.07*Math.sin(a*1.8)}
  return o;
 }
 update(dt){
  if(this.disposed)return;
  if(!this.paused){
   this.time+=dt;this.elapsed+=dt;
   if(duration[this.action]&&this.elapsed>=duration[this.action]){
    const action=this.action;this.action='idle';if(this.pending){this.pending({status:'completed',action});this.pending=null}this.emit('complete',{action});this.emit('action',{action:'idle'});
   }
   const target=this.targets(),steps=Math.max(1,Math.ceil(dt/.012)),h=dt/steps;
   for(let i=0;i<steps;i++)for(const k in this.current){const stiffness=k.startsWith('gaze')?130:k==='jump'?420:190,damping=2*Math.sqrt(stiffness)*(['sit','jump','liftL','liftR'].includes(k)?.96:k.startsWith('gaze')?.85:.76);this.velocity[k]+=(stiffness*(target[k]-this.current[k])-damping*this.velocity[k])*h;this.current[k]+=this.velocity[k]*h}
   if(this.time>this.nextBlink){this.blinkStart=this.time;this.nextBlink=this.time+3.4+Math.random()*2}
   const age=this.time-this.blinkStart;this.blink=age<.08?ease(age/.08):age<.13?1:age<.29?1-ease((age-.13)/.16):0;
  }
  this.applyPose();
 }
 applyPose(){
  const p=this.current,b=this.base.Body_Pivot;
  this.body.position.copy(b.position).add(vec(p.bodyX,p.bodyY+p.jump,p.bodyZ));this.body.quaternion.copy(b.quaternion).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(0,p.yaw,p.roll,'YXZ')));
  this.head.quaternion.copy(this.base.Head_Pivot.quaternion).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(p.headPitch,p.headYaw,-p.roll*.7,'YXZ')));
  const targets={};
  for(const [side,leg] of Object.entries(this.legs)){
   targets[side]=leg.restFoot.clone();targets[side].y+=p.jump+(side==='L'?p.liftL:p.liftR)+p.sit*(.22+Math.sin(this.time*1.6+(side==='L'?0:1.7))*.015);targets[side].z+=p.sit*.68;
  }
  // Shared reachable support height leaves both foot targets untouched.
  let high=Infinity,low=-Infinity;const rotation=this.body.quaternion;
  for(const [side,leg] of Object.entries(this.legs)){
   const offset=this.base[leg.hip.name].position.clone().applyQuaternion(rotation);
   const x=this.body.position.x+offset.x,z=this.body.position.z+offset.z,foot=targets[side];
   const max=leg.upper.length()+leg.lower.length()-.002;
   const reachY=Math.sqrt(Math.max(.001,max*max-(foot.x-x)**2-(foot.z-z)**2));
   high=Math.min(high,foot.y+reachY-offset.y);low=Math.max(low,foot.y+.02-offset.y);
  }
  this.body.position.y=clamp(this.body.position.y,low,high);this.model.updateMatrixWorld(true);
  let maxFootError=0,maxLinkError=0;
  for(const [side,leg] of Object.entries(this.legs)){
   const foot=this.parent.localToWorld(targets[side].clone()),hip=leg.hip.getWorldPosition(new THREE.Vector3());
   const delta=foot.clone().sub(hip),distance=delta.length(),axis=delta.normalize(),a=leg.upper.length(),b=leg.lower.length();
   const along=(a*a-b*b+distance*distance)/(2*distance),height=Math.sqrt(Math.max(0,a*a-along*along));
   const bend=vec(0,0,1).applyQuaternion(this.body.getWorldQuaternion(new THREE.Quaternion()));bend.addScaledVector(axis,-bend.dot(axis)).normalize();
   const knee=hip.clone().addScaledVector(axis,along).addScaledVector(bend,height);
   const parentQ=leg.hip.parent.getWorldQuaternion(new THREE.Quaternion());
   const upperDirection=knee.clone().sub(hip).normalize().applyQuaternion(parentQ.invert());
   leg.hip.quaternion.setFromUnitVectors(leg.upper.clone().normalize(),upperDirection);leg.hip.updateWorldMatrix(true,true);
   const hipQ=leg.hip.getWorldQuaternion(new THREE.Quaternion());
   const lowerDirection=foot.clone().sub(knee).normalize().applyQuaternion(hipQ.invert());
   leg.knee.quaternion.setFromUnitVectors(leg.lower.clone().normalize(),lowerDirection);leg.knee.updateWorldMatrix(true,true);
   leg.ankle.quaternion.copy(leg.knee.getWorldQuaternion(new THREE.Quaternion()).invert());leg.ankle.updateWorldMatrix(true,true);
   const actualKnee=leg.knee.getWorldPosition(new THREE.Vector3()),actualFoot=leg.ankle.getWorldPosition(new THREE.Vector3());
   maxFootError=Math.max(maxFootError,actualFoot.distanceTo(foot));maxLinkError=Math.max(maxLinkError,Math.abs(hip.distanceTo(actualKnee)-a),Math.abs(actualKnee.distanceTo(actualFoot)-b));
  }
  this.metrics={maxFootError,maxLinkError};
  for(const side of ['L','R']){
   const pupil=this.nodes['Optic_'+side+'_Pupil'],light=this.nodes['Optic_'+side+'_Catchlight'];
   pupil.position.copy(this.base[pupil.name].position).add(vec(p.gazeX*.045,p.gazeY*.028,0));light.position.copy(this.base[light.name].position).add(vec(p.gazeX*.02,p.gazeY*.014,0));
   const lens=this.nodes['Optic_'+side+'_Amber_Lens'];const mats=[lens.material].flat();for(const m of mats){m.emissive?.set(this.lensGlow??0xe0a035);m.emissiveIntensity=.04+p.glow*.35}
  }
  for(const lid of this.lids){lid.visible=this.blink>.002;if(lid.visible)shapeLid(lid.geometry,this.blink)}
 }
 snapshot(){return{action:this.action,paused:this.paused,sound:this.sound,audioState:this.audio?.state||'off',activeNotes:this.notes.size,time:this.time,elapsed:this.elapsed,pose:{...this.current},blink:this.blink,...this.metrics}}
 dispose(){if(this.pending)this.pending({status:'cancelled',action:this.action});this.pending=null;this.stopNotes();this.audio?.close();this.disposed=true;for(const lid of this.lids)lid.geometry.dispose()}
}
