// Inspect only our disposable frozen app over a loopback-only Qt debug socket.
import {spawn} from 'node:child_process';
import {writeFileSync,mkdirSync} from 'node:fs';
import {resolve,join} from 'node:path';
const [appPath,outputPath]=process.argv.slice(2), out=resolve(outputPath), port=9223;
mkdirSync(out,{recursive:true});
const child=spawn(resolve(appPath,'Contents/MacOS/Seneca'),['--soak-smoke',join(out,'soak.json'),'--soak-seconds','30','--software-rendering'],{env:{...process.env,QTWEBENGINE_REMOTE_DEBUGGING:`127.0.0.1:${port}`,QTWEBENGINE_CHROMIUM_FLAGS:'--remote-allow-origins=*'},stdio:['ignore','pipe','pipe']});
let logs='';child.stderr.on('data',b=>{logs=(logs+b).slice(-10000)});
const pause=ms=>new Promise(r=>setTimeout(r,ms));
let socket;
try{
 let page;
 for(let i=0;i<120;i++){
  try{page=(await(await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(p=>p.type==='page'&&p.url.startsWith('seneca:'));if(page)break}catch{}
  await pause(250);
 }
 if(!page)throw Error('No app-local renderer debug target. '+logs);
 socket=new WebSocket(page.webSocketDebuggerUrl);
 await new Promise((ok,fail)=>{socket.addEventListener('open',ok,{once:true});socket.addEventListener('error',fail,{once:true})});
 let next=1;const pending=new Map();
 socket.addEventListener('message',event=>{const m=JSON.parse(String(event.data));if(pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(JSON.stringify(m.error))):p.resolve(m.result)}});
 function call(method,params={}){return new Promise((resolve,reject)=>{const id=next++;pending.set(id,{resolve,reject});socket.send(JSON.stringify({id,method,params}));setTimeout(()=>{if(pending.delete(id))reject(Error('Debug request timeout: '+method))},15000).unref()})}
 let ready=false;
 for(let i=0;i<120;i++){ready=(await call('Runtime.evaluate',{expression:'Boolean(window.desktopAvatar?.ready)',returnByValue:true})).result?.value;if(ready)break;await pause(250)}
 if(!ready)throw Error('Packaged avatar did not become ready. '+logs);
 let pixels;
 for(let i=0;i<12;i++){
  const result=await call('Runtime.evaluate',{awaitPromise:true,returnByValue:true,expression:`new Promise(resolve=>requestAnimationFrame(()=>{const c=document.querySelector('canvas'),gl=c.getContext('webgl2'),p=new Uint8Array(c.width*c.height*4);gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,p);let visible=0;for(let n=3;n<p.length;n+=4)if(p[n]>0)visible++;resolve({visible,width:c.width,height:c.height,render:window.desktopAvatar.renderInfo(),png:c.toDataURL('image/png')})}))`});
  pixels=result.result?.value;if(pixels?.visible>100)break;await pause(150);
 }
 if(!pixels||pixels.visible<=100)throw Error('Avatar has no visible framebuffer pixels: '+JSON.stringify(pixels));
 writeFileSync(join(out,'canvas.png'),Buffer.from(pixels.png.split(',')[1],'base64'));
 const screenshot=await call('Page.captureScreenshot',{format:'png',fromSurface:true});writeFileSync(join(out,'compositor.png'),Buffer.from(screenshot.data,'base64'));
 delete pixels.png;writeFileSync(join(out,'renderer.json'),JSON.stringify({status:'passed',scope:'Own frozen avatar; loopback debug enabled only for disposable QA; no real profile, provider or audio',...pixels},null,2)+'\n');
}catch(error){writeFileSync(join(out,'renderer.json'),JSON.stringify({status:'failed',error:String(error),stderr:logs},null,2));throw error}
finally{socket?.close();if(child.exitCode===null)await Promise.race([new Promise(r=>child.once('exit',r)),pause(40000)]);if(child.exitCode===null)child.kill('SIGTERM')}
