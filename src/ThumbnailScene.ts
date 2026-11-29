import * as THREE from 'three';
export function sceneFor(obj:THREE.Object3D,w:number,h:number,format:string){
 const scene=new THREE.Scene();scene.background=new THREE.Color(0x202633);
 const box=new THREE.Box3().setFromObject(obj);const size=box.getSize(new THREE.Vector3());const center=box.getCenter(new THREE.Vector3());
 const extent=Math.max(size.x,size.y,size.z);
 if(!Number.isFinite(extent)||extent<=0||!center.toArray().every(Number.isFinite))throw new Error('Invalid or empty geometry');
 obj.position.sub(center);const pivot=new THREE.Group();pivot.add(obj);if(['stl','3mf','amf','step','stp','iges','igs'].includes(format))pivot.rotation.x=-Math.PI/2;scene.add(pivot);scene.add(new THREE.HemisphereLight(0xffffff,0x49556b,2));
 const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(2,4,3);scene.add(light);
 const camera=new THREE.PerspectiveCamera(40,w/h,extent/1000,extent*100);const distance=size.length()/2/Math.sin(Math.min(THREE.MathUtils.degToRad(20),Math.atan(Math.tan(THREE.MathUtils.degToRad(20))*w/h)));camera.position.set(1,.65,1).normalize().multiplyScalar(distance*1.08);camera.lookAt(0,0,0);
 let triangles=0;obj.traverse(o=>{if(o instanceof THREE.Mesh){const g=o.geometry;triangles+=(g.index?.count??g.attributes.position?.count??0)/3}});
 return {scene,camera,size,triangles:Math.floor(triangles)};
}
