import * as THREE from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

// Surface-mounted details belong to the approved pivots. Nothing is attached to
// world space, and no limb, collision or support geometry is replaced.
export class CyberpunkDetails {
 constructor(avatar){
  this.meshes=[];this.materials={
   gold:new THREE.MeshBasicMaterial({color:0xcfa451}),
   cyan:new THREE.MeshBasicMaterial({color:0x77d7cc}),
  };
  const buckets=new Map(),ray=new THREE.Raycaster(),v=new THREE.Vector3();
  avatar.model.updateMatrixWorld(true);
  const surface=(owner,shell,x,y)=>{
   const origin=owner.localToWorld(new THREE.Vector3(x,y,2.5));
   const direction=new THREE.Vector3(0,0,-1).transformDirection(owner.matrixWorld);
   ray.set(origin,direction);
   const hit=ray.intersectObject(shell,false)[0];
   if(!hit)return null;
   return owner.worldToLocal(hit.point.clone()).add(new THREE.Vector3(0,0,.012));
  };
  const collect=(owner,color,geometry)=>{
   if(!buckets.has(owner))buckets.set(owner,{gold:[],cyan:[]});
   buckets.get(owner)[color].push(geometry);
  };
  const stroke=(owner,shell,points,color='gold',radius=.009)=>{
   const projected=[];
   for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i],n=Math.max(2,Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/.035));
    for(let j=i===1?0:1;j<=n;j++){
     const p=surface(owner,shell,THREE.MathUtils.lerp(a[0],b[0],j/n),THREE.MathUtils.lerp(a[1],b[1],j/n));
     if(p)projected.push(p);
    }
   }
   for(let i=1;i<projected.length;i++){
    const a=projected[i-1],b=projected[i],delta=b.clone().sub(a);
    if(delta.length()>.09)continue;
    const g=new THREE.CylinderGeometry(radius,radius,delta.length(),5,1);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(v.set(0,1,0),delta.clone().normalize()));
    g.translate(...a.clone().add(b).multiplyScalar(.5).toArray());collect(owner,color,g);
   }
  };
  const head=avatar.head,body=avatar.body;
  for(const sign of [-1,1]){
   stroke(head,avatar.nodes.Head_Shell,[[sign*1.17,1.24],[sign*1.36,1.08],[sign*1.36,.83]],'gold',.010);
   stroke(head,avatar.nodes.Head_Shell,[[sign*1.36,.83],[sign*1.36,.69]],'cyan',.012);
   // Small illuminated arcs stay inside the original antique-gold optic rings.
   for(const angle of [.35,3.50]){
    const arc=new THREE.RingGeometry(.558,.578,16,1,angle,.52);
    arc.translate(sign*.75,.790,.716);collect(head,'cyan',arc);
   }
   stroke(body,avatar.nodes.Torso_Shell,[[sign*.38,.96],[sign*.57,.96],[sign*.67,.84],[sign*.67,.40],[sign*.54,.27]],'gold',.008);
   stroke(body,avatar.nodes.Torso_Shell,[[sign*.39,.22],[sign*.56,.22]],'cyan',.012);
   const side=sign<0?'L':'R',knee=avatar.nodes['Knee_'+side],shin=avatar.nodes['Shin_'+side+'_Armor'];
   stroke(knee,shin,[[sign*.055,-.18],[sign*.055,-.38],[sign*.09,-.43]],'gold',.008);
   stroke(knee,shin,[[sign*.055,-.19],[sign*.055,-.28]],'cyan',.010);
  }
  stroke(head,avatar.nodes.Head_Shell,[[0,1.50],[0,1.27]],'gold',.011);
  for(const [owner,colors] of buckets)for(const [color,geometries] of Object.entries(colors)){
   if(!geometries.length)continue;
   const geometry=mergeGeometries(geometries);for(const g of geometries)g.dispose();
   const mesh=new THREE.Mesh(geometry,this.materials[color]);mesh.name='Seneca_Circuit_'+owner.name+'_'+color;
   mesh.userData.cyberpunk=true;owner.add(mesh);this.meshes.push(mesh);
  }
 }
 dispose(){for(const mesh of this.meshes){mesh.removeFromParent();mesh.geometry.dispose()}for(const material of Object.values(this.materials))material.dispose();this.meshes=[]}
}
