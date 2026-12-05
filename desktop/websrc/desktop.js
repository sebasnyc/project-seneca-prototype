import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {StudentAvatar} from './student_avatar.js';
import {IllustrationStyle} from './illustration.js';
import {RenderPolicy} from './render_policy.js';
const canvas=document.querySelector('#avatar'),status=document.querySelector('#status'),halo=document.querySelector('#warp');
const policy=new RenderPolicy();let perched=false;
let host=null,avatar=null,renderer=null,style=null,hidden=false,last=performance.now(),frames=0,dirty=true;
function fail(error){const message=String(error?.message||error).slice(0,200);status.hidden=false;status.textContent='Seneca could not start. Use the menu to retry or quit.';host?.failed(message);console.error(message)}
function report(){if(avatar&&!avatar.disposed)host?.status(JSON.stringify({...avatar.snapshot(),runtime:{frames,batterySaver:policy.battery}}))}
function command(raw){
 try{
  const c=typeof raw==='string'?JSON.parse(raw):raw;if(!c||!avatar||avatar.disposed)return;
  if(c.type==='pose'&&['idle','left','right','sit'].includes(c.value))avatar.setPose(c.value);
  else if(c.type==='play'&&['hop','dance','glow'].includes(c.value))avatar.play(c.value);
  else if(c.type==='teleport'&&['out','in','cancel'].includes(c.value))avatar.startTeleport(c.value);
  else if(c.type==='battery'&&typeof c.value==='boolean')policy.battery=c.value;
  else if(c.type==='perched'&&typeof c.value==='boolean')perched=c.value;
  else if(c.type==='pause'&&typeof c.value==='boolean')avatar.setPaused(c.value);
  else if(c.type==='accent'&&['Solar gold','Moon cyan','Pearl'].includes(c.value))avatar.cyberDetails.materials.cyan.color.setHex({'Solar gold':0xcfa451,'Moon cyan':0x77d7cc,'Pearl':0xe9dfc2}[c.value]);
  else if(c.type==='theme'&&c.colors&&['accent','circuit','shell','trim','dark','barrel','seams','lens','glow','ink'].every(k=>/^#[0-9a-fA-F]{6}$/.test(c.colors[k]))){const t=c.colors;avatar.cyberDetails.materials.cyan.color.set(t.accent);avatar.cyberDetails.materials.gold.color.set(t.circuit);avatar.style.setPalette(t);avatar.lensGlow=t.glow}
  else if(c.type==='sound'&&typeof c.value==='boolean')avatar.setSoundEnabled(c.value);
  else if(c.type==='gaze'&&Number.isFinite(c.x)&&Number.isFinite(c.y))avatar.setGaze(c.x,c.y);
  else if(c.type==='student_activity'&&['idle','thinking','success','error','listening','speaking'].includes(c.value))avatar.setActivity(c.value);
  else if(c.type==='ambient_expression'&&['idle','sleepy','nudge'].includes(c.value))avatar.expressions.ambient=c.value;
  else if(c.type==='attention'){if(!avatar.paused)avatar.expressions.input(avatar.time)}
  else if(c.type==='automatic'&&typeof c.value==='boolean')avatar.setAutomatic(c.value);
  else if(c.type==='focused'&&typeof c.value==='boolean')avatar.setFocused(c.value);
  else if(c.type==='visible'&&typeof c.value==='boolean')hidden=!c.value;
  else if(c.type==='dispose'){avatar.dispose();style.dispose();renderer.dispose();return}
  if(c.type!=='gaze')dirty=true;
  report();
 }catch(error){fail(error)}
}
function connect(){
 if(typeof qt!=='undefined'&&window.QWebChannel){new QWebChannel(qt.webChannelTransport,channel=>{host=channel.objects.nativeHost;host.command.connect(command);if(avatar){host.ready(JSON.stringify(avatar.snapshot()));report()}})}
}
try{
 renderer=new THREE.WebGLRenderer({canvas,alpha:true,antialias:true});renderer.setClearColor(0x000000,0);renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05;
 const scene=new THREE.Scene(),camera=new THREE.OrthographicCamera(-3,3,3.05,-3.05,.1,50);camera.position.set(.45,2.55,12);camera.lookAt(0,2.18,0);
 style=new IllustrationStyle(renderer);scene.add(new THREE.HemisphereLight(0xfff5d8,0x938871,.8));
 for(const [position,color,power] of [[[-3,7,5],0xfff2d9,1.7],[[4,4,1],0xfff8e7,.35],[[0,5,-4],0xffe7bd,.5]]){const light=new THREE.DirectionalLight(color,power);light.position.set(...position);scene.add(light)}
 // Transparent renderer: no studio floor or simulated desktop surface.
 new GLTFLoader().load('models/seneca.glb',gltf=>{
  const model=gltf.scene,meshes=[];scene.add(model);model.traverse(o=>{if(o.isMesh)meshes.push(o)});for(const mesh of meshes)style.add(mesh);
  avatar=new StudentAvatar(model,style);
  const baseSnapshot=avatar.snapshot.bind(avatar);
  avatar.snapshot=()=>{let footX=0,footY=0;for(const side of ['L','R']){const mesh=avatar.nodes['Foot_'+side+'_Sole'];if(!mesh.geometry.boundingBox)mesh.geometry.computeBoundingBox();const b=mesh.geometry.boundingBox;for(const x of [b.min.x,b.max.x])for(const y of [b.min.y,b.max.y])for(const z of [b.min.z,b.max.z]){const q=mesh.localToWorld(new THREE.Vector3(x,y,z)).project(camera);footX+=(q.x+1)*innerWidth/32;footY=Math.max(footY,(1-q.y)*innerHeight/2)}}const p=avatar.nodes.Hip_L.getWorldPosition(new THREE.Vector3()).add(avatar.nodes.Hip_R.getWorldPosition(new THREE.Vector3())).multiplyScalar(.5);p.y-=.08;p.project(camera);return {...baseSnapshot(),support:{x:(p.x+1)*innerWidth/2,y:(1-p.y)*innerHeight/2,width:innerWidth,height:innerHeight},feet:{x:footX,y:footY+2,width:innerWidth,height:innerHeight}}};for(const type of ['action','complete','pause','sound'])avatar.addEventListener(type,report);
  status.hidden=true;window.desktopAvatar={get ready(){return !avatar.disposed},snapshot:()=>avatar.snapshot(),command,renderInfo:()=>({frames,calls:renderer.info.render.calls,transparent:renderer.getClearAlpha()===0})};
  host?.ready(JSON.stringify(avatar.snapshot()));report();
 },undefined,fail);
 function resize(){dirty=true;const w=innerWidth,h=innerHeight,halfH=3.05;renderer.setSize(w,h,false);camera.left=-halfH*w/h;camera.right=halfH*w/h;camera.top=halfH;camera.bottom=-halfH;camera.updateProjectionMatrix();const size=renderer.getDrawingBufferSize(new THREE.Vector2());style.resize(size.x,size.y)}
 addEventListener('resize',resize);resize();
 function render(now){requestAnimationFrame(render);const dt=Math.min((now-last)/1000,.1);last=now;
  const step=policy.step(dt,{hidden,paused:avatar?.paused??false,dirty});
  if(step!==null&&avatar&&!avatar.disposed){avatar.update(step);renderer.render(scene,camera);const warp=avatar.teleport.sample(avatar.time);canvas.style.opacity=String(warp.opacity);canvas.style.transform=`scale(${warp.x},${warp.y})`;const gleam=Math.sqrt(Math.max(0,1-warp.opacity));halo.style.opacity=String(gleam*.85);halo.style.transform=`scale(${.75+gleam*.3}) rotate(${avatar.time*15}deg)`;frames++;dirty=false}
 }
 requestAnimationFrame(render);connect();
 function statusTick(){report();const warp=avatar?.teleport.phase||'none';setTimeout(statusTick,hidden||avatar?.paused?1000:perched||['out','in'].includes(warp)?50:250)}
 setTimeout(statusTick,250);
 let down=null,moving=false,clickTimer=null;
 canvas.addEventListener('pointerdown',event=>{if(event.button===0){clearTimeout(clickTimer);down={x:event.clientX,y:event.clientY};moving=false}});
 canvas.addEventListener('pointermove',event=>{
  if(down&&event.buttons===1&&Math.hypot(event.clientX-down.x,event.clientY-down.y)>4&&!moving){moving=true;host?.startDrag()}
  else if(!host&&avatar)avatar.setGaze(event.clientX/innerWidth*2-1,1-event.clientY/innerHeight*2);
 });
 canvas.addEventListener('pointerup',()=>{if(down&&!moving){clearTimeout(clickTimer);clickTimer=setTimeout(()=>host?.avatarClicked(),260)}down=null;moving=false});canvas.addEventListener('pointercancel',()=>{clearTimeout(clickTimer);down=null;moving=false});
 canvas.style.transformOrigin='50% 80%';
 canvas.addEventListener('dblclick',()=>{clearTimeout(clickTimer);host?.openSettings()});
 addEventListener('contextmenu',event=>{event.preventDefault();host?.openSettings()});
}catch(error){fail(error)}
