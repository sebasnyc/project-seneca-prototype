import * as THREE from 'three';

// Shared lighting bands and object-space grain keep the illustration attached
// to the surface while the camera or character moves.
export class IllustrationStyle {
 constructor(renderer){
  this.enabled=true;this.wireframe=false;this.renderer=renderer;this.meshes=[];
  const levels=[200,200,255,255],rgba=new Uint8Array(16);for(let i=0;i<4;i++)rgba.set([levels[i],levels[i],levels[i],255],i*4);
  this.gradient=new THREE.DataTexture(rgba,4,1);this.gradient.minFilter=THREE.NearestFilter;this.gradient.magFilter=THREE.NearestFilter;this.gradient.needsUpdate=true;
  this.resolution=new THREE.Vector2(1,1);
  this.ink=new THREE.MeshBasicMaterial({color:0x383930,side:THREE.BackSide});
  this.ink.onBeforeCompile=shader=>{
   shader.uniforms.inkResolution={value:this.resolution};
   shader.vertexShader='uniform vec2 inkResolution;\n'+shader.vertexShader;
   shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`#include <project_vertex>
    vec3 inkNormal=normalize(normalMatrix*normal);
    vec2 inkDirection=(projectionMatrix*vec4(inkNormal,0.)).xy;
    inkDirection/=max(length(inkDirection),.0001);
    // A weighted ink contour stays attached to the model through movement.
    float stroke=.83+.16*inkNormal.y+.10*sin(dot(position,vec3(7.0,5.0,9.0)));
    gl_Position.xy+=inkDirection*(2.0/inkResolution)*gl_Position.w*stroke;`);
  };
 }
 palette(name){
  const c=this.colors;
  if(/ivory|ceramic/i.test(name))return c?.shell??0xf9f2e2;
  if(/gold/i.test(name))return c?.trim??0xd4b16b;
  if(/graphite/i.test(name))return c?.dark??0x343e3c;
  if(/barrel/i.test(name))return c?.barrel??0x242c2c;
  if(/centres/i.test(name))return 0x402f20;
  if(/amber.*glass/i.test(name))return c?.lens??0xd7a249;
  if(/reflection/i.test(name))return 0xfff1d1;
  if(/seams/i.test(name))return c?.seams??0x697168;
  return c?.trim??0xd4c49e;
 }
 // Theme recolor: same meshes, shaders and silhouette; only material colors change.
 setPalette(colors){
  this.colors=colors;this.ink.color.set(colors?.ink??0x383930);
  for(const x of this.meshes)for(const m of [x.illustrated].flat())m.color.set(this.palette(m.name.replace(' — illustrated','')));
 }
 material(source){
  const m=new THREE.MeshToonMaterial({color:this.palette(source.name),gradientMap:this.gradient});m.name=source.name+' — illustrated';
  if(/reflection/i.test(source.name)){m.emissive.setHex(0xe3c793);m.emissiveIntensity=.2}
  m.onBeforeCompile=shader=>{
   const ceramic=/ivory|ceramic/i.test(source.name);
   if(ceramic){
    shader.vertexShader='varying vec3 vPaperPoint;\n'+shader.vertexShader;
    shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n vPaperPoint=position;');
    shader.fragmentShader='varying vec3 vPaperPoint;\n'+shader.fragmentShader;
   }
   // Keep the existing flat painterly tones and add dry pigment to ivory panels.
   shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
    float softLight=smoothstep(-.35,.8,dot(normal,normalize(vec3(-.35,.65,.8))));
    float pearl=pow(1.0-abs(normal.z),3.0);
    outgoingLight=diffuseColor.rgb*mix(.76,1.04,softLight)+vec3(.10,.13,.12)*pearl+totalEmissiveRadiance;
    ${ceramic ? `
    vec3 p=vPaperPoint;
    float wave=dot(p,vec3(31.,35.,19.))+.40*sin(dot(p,vec3(7.,9.,5.)));
    float stroke=1.0-smoothstep(.14,.52,abs(sin(wave)));
    float shadow=(1.0-softLight)*(1.0-softLight);
    outgoingLight=mix(outgoingLight,vec3(.31,.25,.15),.10*shadow*stroke);
    ` : ''}
    #include <opaque_fragment>`);
  };
  // Ceramic shares the same palette workflow but uses a different shader.
  m.customProgramCacheKey=()=>/ivory|ceramic/i.test(source.name)?'seneca-ink-ceramic':'seneca-ink';
  return m;
 }
 add(mesh){
  const smooth=mesh.material;
  const illustrated=Array.isArray(smooth)?smooth.map(m=>this.material(m)):this.material(smooth);
  if(/^Sun_Ray_/.test(mesh.name))for(const material of [illustrated].flat())material.side=THREE.DoubleSide;
  const outline=new THREE.Mesh(mesh.geometry,this.ink);outline.name='Ink_'+mesh.name;outline.renderOrder=-1;outline.userData.ink=true;mesh.add(outline);
  const outlined=!/^Sun_Ray_/.test(mesh.name);
  this.meshes.push({mesh,smooth,illustrated,outline,outlined});mesh.material=this.enabled?illustrated:smooth;outline.visible=outlined&&this.enabled&&!this.wireframe;
 }
 setEnabled(enabled){this.enabled=enabled;for(const x of this.meshes){x.mesh.material=enabled?x.illustrated:x.smooth;x.outline.visible=x.outlined&&enabled&&!this.wireframe}}
 setWireframe(on){this.wireframe=on;for(const x of this.meshes){for(const material of [x.smooth,x.illustrated].flat())material.wireframe=on;x.outline.visible=x.outlined&&this.enabled&&!on}}
 resize(w,h){this.resolution.set(w,h)}
 dispose(){this.ink.dispose();this.gradient.dispose();for(const x of this.meshes)for(const m of [x.illustrated].flat())m.dispose()}
}
