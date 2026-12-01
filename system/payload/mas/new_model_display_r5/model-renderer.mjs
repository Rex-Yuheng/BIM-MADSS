import * as THREE from './vendor/three/three.module.js';
import {OrbitControls} from './vendor/three/OrbitControls.js';
import {boundTriangles,colour,modelIdentity} from './assessment-view.mjs';

// Both sections share an orthographic camera. Layer depth is in millimetres;
// the cut face is illustrative and is never used to calculate an area.
export function mountLayerSections(views, {onSelect=()=>{}, exploded=false, opacity=.65, selectedSlot=null}={}) {
 const camera = new THREE.OrthographicCamera(-1,1,1,-1,0.1,100000);
 const panes = [];
 const controls = [];
 const maxDepth = Math.max(...views.map(v=>v.depths.reduce((a,b)=>a+b,0)));
 const face = Math.max(100,maxDepth * 1.5);
 const gap=face*.16;
 const state={exploded,opacity,selectedSlot};
 const layout=()=>{
  for(const pane of panes){
   let z=-(pane.depths.reduce((a,b)=>a+b,0)+(state.exploded?(pane.depths.length-1)*gap:0))/2;
   pane.meshes.forEach((mesh,i)=>{
    const active=state.exploded&&state.selectedSlot===pane.slotIds[i];
    mesh.position.z=z+pane.depths[i]/2;z+=pane.depths[i]+(state.exploded?gap:0);
    mesh.material.color.set(state.exploded?(pane.layerColors[i]||'#8a8a8a'):pane.color);
    mesh.material.opacity=state.opacity;
    mesh.material.depthWrite=state.opacity===1;
    mesh.children[0].material.color.set(active?'#b27d22':'#354841');
    mesh.children[0].material.opacity=active?1:.65;
   });
  }
 };
 camera.position.set(face*2,face,face*3);
 camera.lookAt(0,0,0);
 const draw = () => {
  for (const {renderer,scene,host} of panes) {
   const w=host.clientWidth,h=host.clientHeight;
   if (!w || !h) continue;
   const depth=maxDepth+(state.exploded?Math.max(...views.map(v=>v.depths.length-1))*gap:0);
   const span=Math.hypot(face,face*.8,depth)*.56*Math.max(1,h/w);
   camera.top=span;camera.bottom=-span;camera.right=span*w/h;camera.left=-camera.right;
   camera.updateProjectionMatrix();
   renderer.setSize(w,h,false);renderer.render(scene,camera);
  }
 };
 const observer=new ResizeObserver(draw);
 const dispose=()=>{
  observer.disconnect();
  for(const control of controls) control.dispose();
  for(const {scene,renderer} of panes){
   scene.traverse(obj=>{obj.geometry?.dispose();obj.material?.dispose();});
   renderer.dispose();renderer.forceContextLoss();renderer.domElement.remove();
  }
 };
 try {
  for(const {host,depths,color,title,slotIds=[],layerColors=[]} of views){
   const scene=new THREE.Scene(),renderer=new THREE.WebGLRenderer({antialias:true,alpha:true});
   const pane={host,scene,renderer,depths,color,slotIds,layerColors,meshes:[]};panes.push(pane);
   renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.NoToneMapping;
   renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
   const canvas=renderer.domElement;canvas.tabIndex=0;canvas.setAttribute('aria-label',title+' · drag to rotate, scroll to zoom, or use arrow and plus/minus keys');
   host.append(canvas);
   let pressed=null;
   canvas.addEventListener('pointerdown',e=>{pressed=[e.clientX,e.clientY];});
   canvas.addEventListener('pointerup',e=>{
    if(!state.exploded||!pressed||Math.hypot(e.clientX-pressed[0],e.clientY-pressed[1])>4)return;
    const box=canvas.getBoundingClientRect(),ray=new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2((e.clientX-box.left)/box.width*2-1,-(e.clientY-box.top)/box.height*2+1),camera);
    const hit=ray.intersectObjects(pane.meshes,false)[0];
    if(hit)onSelect(hit.object.userData.slotId);
   });
   const control=new OrbitControls(camera,canvas);controls.push(control);
   control.enablePan=false;control.minZoom=.4;control.maxZoom=8;
   control.addEventListener('change',draw);
   canvas.onkeydown=e=>{
    const step=Math.PI/12;
    if(e.key==='+'||e.key==='='||e.key==='-'){
     camera.zoom=THREE.MathUtils.clamp(camera.zoom*(e.key==='-'?.85:1/.85),.4,8);
    }else if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){
     const spherical=new THREE.Spherical().setFromVector3(camera.position);
     if(e.key==='ArrowLeft'||e.key==='ArrowRight')spherical.theta+=(e.key==='ArrowLeft'?-step:step);
     else spherical.phi=THREE.MathUtils.clamp(spherical.phi+(e.key==='ArrowUp'?-step:step),.05,Math.PI-.05);
     camera.position.setFromSpherical(spherical);
    }else return;
    e.preventDefault();control.update();draw();
   };
   let z=-depths.reduce((a,b)=>a+b,0)/2;
   for(const [index,depth] of depths.entries()){
    const geometry=new THREE.BoxGeometry(face,face*.8,depth);
    const mesh=new THREE.Mesh(geometry,new THREE.MeshBasicMaterial({color,toneMapped:false,transparent:true,opacity:state.opacity,depthWrite:false}));
    mesh.userData.slotId=slotIds[index];pane.meshes.push(mesh);
    mesh.position.z=z+depth/2;z+=depth;scene.add(mesh);
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry),new THREE.LineBasicMaterial({color:0x354841,transparent:true,opacity:.65})));
   }
   observer.observe(host);
  }
  dispose.update=next=>{Object.assign(state,next);layout();draw();};
  layout();draw();return dispose;
 }catch(error){dispose();throw error;}
}

export function modelObjects(view,instances){
 return instances.map(row=>({row,triangles:boundTriangles(row,view.snapshot_id),color:colour(row.metrics?.ENV)})).filter(item=>item.triangles.length);
}

export function fitCameraToBounds(camera,box,padding=1.12){
 if(box.isEmpty())return null;
 const center=box.getCenter(new THREE.Vector3()),direction=new THREE.Vector3(1,-1,.75).normalize(),right=new THREE.Vector3().crossVectors(camera.up,direction).normalize(),up=new THREE.Vector3().crossVectors(direction,right);
 const tanV=Math.tan(THREE.MathUtils.degToRad(camera.getEffectiveFOV())/2),tanH=tanV*camera.aspect;
 let distance=.01;
 // Every visible bound corner must fit both actual frustum dimensions.
 for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z]){const point=new THREE.Vector3(x,y,z).sub(center);distance=Math.max(distance,point.dot(direction)+padding*Math.max(Math.abs(point.dot(right))/tanH,Math.abs(point.dot(up))/tanV));}
 distance+=Math.max(box.getSize(new THREE.Vector3()).length()*.001,.00001);
 camera.position.copy(center).addScaledVector(direction,distance);camera.near=Math.max(distance/10000,.00001);camera.far=distance*100;camera.lookAt(center);camera.updateProjectionMatrix();camera.updateMatrixWorld();
 return center;
}

export function createModelRenderer(container,{onSelect,onStatus}){
 let renderer;
 try{renderer=new THREE.WebGLRenderer({antialias:true,alpha:false});}catch(error){const empty=document.createElement('div');empty.className='model-empty';empty.textContent='3D view unavailable. Use the accessible object list and numeric results below.';container.replaceChildren(empty);onStatus('WebGL is unavailable. Use the accessible object list and numeric results.');return null;}
 renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
 renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.setClearColor('#ffffff');renderer.toneMapping=THREE.NoToneMapping;
 const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(40,1,.01,1000000);
 camera.up.set(0,0,1);
 const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=false;controls.autoRotate=false;
 const group=new THREE.Group();scene.add(group);
 const meshes=new Map(),raycaster=new THREE.Raycaster(),pointer=new THREE.Vector2();
 let selected=null,emphasis=null,drawQueued=false,snapshotKey=null,isolated=false,opacity=.65,disposed=false,lastVisibility=null,fitPending=false,fitted=false,finalFit=false,userViewport=false;
 const visibility=()=>{if(!meshes.size)return;const shown=[...meshes.values()].filter(mesh=>mesh.visible).length,details={visible:shown,total:meshes.size,isolated,selected:Boolean(selected)},key=JSON.stringify(details);if(key===lastVisibility)return;lastVisibility=key;onStatus(`${shown} of ${meshes.size} snapshot-bound objects visible${isolated?' · isolated':''}.`,details);};
 const draw=()=>{if(drawQueued||disposed)return;drawQueued=true;requestAnimationFrame(()=>{drawQueued=false;if(!disposed)renderer.render(scene,camera);});};
 const resize=()=>{const {width,height}=container.getBoundingClientRect();if(!width||!height)return;renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();if(fitPending){fitPending=false;fit();}else draw();};
 const observer=new ResizeObserver(resize);observer.observe(container);
 controls.addEventListener('change',draw);
 controls.addEventListener('start',()=>{userViewport=true;});
 renderer.domElement.setAttribute('aria-label','Snapshot model. Drag to rotate, right-drag to pan, wheel to zoom. The model toolbar provides keyboard alternatives.');
 renderer.domElement.setAttribute('role','img');
 const fit=()=>{const box=new THREE.Box3();for(const mesh of meshes.values())if(mesh.visible)box.expandByObject(mesh);const center=fitCameraToBounds(camera,box);if(!center)return;controls.target.copy(center);controls.update();controls.saveState();draw();};
 let pointerStart=null;
 renderer.domElement.addEventListener('pointerdown',event=>{pointerStart={x:event.clientX,y:event.clientY};});
 renderer.domElement.addEventListener('pointerup',event=>{if(!pointerStart||Math.hypot(pointerStart.x-event.clientX,pointerStart.y-event.clientY)>5)return;const rect=renderer.domElement.getBoundingClientRect();pointer.set((event.clientX-rect.left)/rect.width*2-1,-(event.clientY-rect.top)/rect.height*2+1);raycaster.setFromCamera(pointer,camera);const hit=raycaster.intersectObjects([...meshes.values()].filter(mesh=>mesh.visible),false)[0];if(hit)onSelect(hit.object.userData.instanceId);});
 const paint=()=>{for(const mesh of meshes.values()){
  mesh.material.color.set(colour(mesh.userData.row.metrics?.ENV));if(mesh.userData.instanceId===selected)mesh.material.color.lerp(new THREE.Color('#009682'),.35);
  if(isolated)mesh.visible=mesh.userData.instanceId===selected;
  // A picked component stands out; otherwise a chosen category (emphasis) stands out and the rest fades.
  const inGroup=!selected&&emphasis?emphasis.has(mesh.userData.instanceId):null;
  const effectiveOpacity=selected?(mesh.userData.instanceId===selected?1:.15):inGroup===null?opacity:inGroup?1:.12;
  const transparent=effectiveOpacity<1;if(mesh.material.transparent!==transparent){mesh.material.transparent=transparent;mesh.material.needsUpdate=true;}
  mesh.material.opacity=effectiveOpacity;mesh.material.depthWrite=!transparent;mesh.material.depthTest=true;
  const selectedEdge=mesh.userData.instanceId===selected;mesh.userData.edges.material.color.set(selectedEdge?'#00695c':'#64717a');mesh.userData.edges.material.opacity=selectedEdge?1:selected?0.08:inGroup===false?0.06:0.28;
 }visibility();draw();};
 const disposeMesh=mesh=>{mesh.userData.edges.geometry.dispose();mesh.userData.edges.material.dispose();mesh.geometry.dispose();mesh.material.dispose();};
 return {
  setOpacity(value){if(!Number.isFinite(value)||value<=0||value>1)return;opacity=value;paint();},
  update(view,instances,selection,{complete=true,emphasize=null}={}){
   emphasis=emphasize?new Set(emphasize):null;
   const key=modelIdentity(view);
   if(key!==snapshotKey){
    for(const mesh of meshes.values()){group.remove(mesh);disposeMesh(mesh);}
    meshes.clear();snapshotKey=key;fitted=false;fitPending=false;finalFit=false;userViewport=false;isolated=false;lastVisibility=null;
   }
   const previousSelection=selected;
   selected=instances.some(row=>row.instance_id===selection)?selection:null;
   if(isolated&&!selected){isolated=false;for(const mesh of meshes.values())mesh.visible=true;}
   const displayed=new Set();
   for(const row of instances){
    const hash=row.geometry?.sha256??row.geometry?.geometry_sha256;
    if(!hash)continue;
    const meshKey=JSON.stringify([hash,row.identity_binding]),existing=meshes.get(row.instance_id);
    if(existing?.userData.meshKey===meshKey){existing.userData.row=row;displayed.add(row.instance_id);continue;}
    if(existing){group.remove(existing);disposeMesh(existing);meshes.delete(row.instance_id);}
    const triangles=boundTriangles(row,view.snapshot_id);
    if(!triangles.length)continue;
    const geometry=new THREE.BufferGeometry();
    geometry.setAttribute('position',new THREE.Float32BufferAttribute(triangles.flat(2),3));geometry.computeBoundingSphere();
    const mesh=new THREE.Mesh(geometry,new THREE.MeshBasicMaterial({color:colour(row.metrics?.ENV),side:THREE.DoubleSide,toneMapped:false,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}));
    const edges=new THREE.LineSegments(new THREE.EdgesGeometry(geometry,30),new THREE.LineBasicMaterial({color:'#64717a',transparent:true,opacity:.28,depthTest:true,depthWrite:false,toneMapped:false}));
    edges.renderOrder=1;mesh.add(edges);mesh.userData={instanceId:row.instance_id,row,edges,meshKey};
    group.add(mesh);meshes.set(row.instance_id,mesh);displayed.add(row.instance_id);
   }
   for(const [id,mesh] of meshes)if(!displayed.has(id)){group.remove(mesh);disposeMesh(mesh);meshes.delete(id);}
   if(meshes.size){
    const attach=container.firstChild!==renderer.domElement;
    if(attach)container.replaceChildren(renderer.domElement);
    if(!fitted){fitPending=true;fitted=true;}
    if(complete&&!finalFit){finalFit=true;if(!userViewport)fitPending=true;}
    if(attach||fitPending)resize();
   }else if(!meshes.size&&!container.firstChild?.classList?.contains('model-empty')){
    const empty=document.createElement('div');empty.className='model-empty';empty.textContent='No geometry is bound to this snapshot. Use the object list and numeric results.';
    container.replaceChildren(empty);onStatus(empty.textContent);lastVisibility=null;
   }
   paint();if(isolated&&selected!==previousSelection)fit();return meshes.size;
  },
  command(command){
   if(!meshes.size)return;
   userViewport=true;
   const offset=camera.position.clone().sub(controls.target),distance=offset.length();
   if(command==='fit')fit();
   if(command==='reset'){isolated=false;for(const mesh of meshes.values())mesh.visible=true;fit();}
   if(command==='isolate'&&selected){isolated=true;for(const mesh of meshes.values())mesh.visible=mesh.userData.instanceId===selected;fit();}
   if(command==='hide'&&selected){isolated=false;const mesh=meshes.get(selected);if(mesh)mesh.visible=false;}
   if(command==='restore'){isolated=false;for(const mesh of meshes.values())mesh.visible=true;}
   if(command==='rotate-left'||command==='rotate-right'){offset.applyAxisAngle(camera.up,command==='rotate-left'?.15:-.15);camera.position.copy(controls.target).add(offset);}
   if(command==='zoom-in'||command==='zoom-out')camera.position.copy(controls.target).add(offset.multiplyScalar(command==='zoom-in'?.85:1.15));
   if(command.startsWith('pan-')){const right=new THREE.Vector3().setFromMatrixColumn(camera.matrix,0),up=new THREE.Vector3().setFromMatrixColumn(camera.matrix,1),delta=(command==='pan-left'||command==='pan-right'?right:up).multiplyScalar(distance*.08*(command==='pan-left'||command==='pan-down'?-1:1));camera.position.add(delta);controls.target.add(delta);}
   controls.update();visibility();draw();
  },
  dispose(){disposed=true;observer.disconnect();controls.dispose();for(const mesh of meshes.values())disposeMesh(mesh);renderer.dispose();}
 };
}
