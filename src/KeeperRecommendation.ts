export type KeeperModel={id:number;location_id:number;name:string;available:boolean;hash:string|null;format:string;favorite:boolean;description:string;notes:string;tags:number;collections:number;projects:number;prints:number;companions:number;print_settings:boolean;custom_thumbnail:boolean;versions:number};
export function keeperFactors(m:KeeperModel){
 const factors:[string,number][]=[];
 if(m.favorite)factors.push(['Favorite',4]);
 if(m.description.trim())factors.push(['Description',2]);
 if(m.notes.trim())factors.push(['Notes',3]);
 if(m.tags)factors.push([m.tags+' tags',Math.min(m.tags,5)]);
 if(m.collections)factors.push([m.collections+' collections',4*Math.min(m.collections,5)]);
 if(m.projects)factors.push([m.projects+' projects',6*Math.min(m.projects,5)]);
 if(m.prints)factors.push([m.prints+' print history entries',6*Math.min(m.prints,5)]);
 if(m.companions)factors.push([m.companions+' companion files',5*Math.min(m.companions,5)]);
 if(m.print_settings)factors.push(['Saved print settings',6]);
 if(m.custom_thumbnail)factors.push(['Custom thumbnail',3]);
 if(m.versions)factors.push([m.versions+' version links',5*Math.min(m.versions,5)]);
 return {score:factors.reduce((n,f)=>n+f[1],0),reasons:factors.map(f=>f[0])};
}
export function recommendKeeper(a:KeeperModel,b:KeeperModel){
 const left=keeperFactors(a),right=keeperFactors(b);
 const cautions:string[]=[];
 if(!a.available||!b.available)cautions.push('At least one indexed location is unavailable.');
 if(!a.hash||a.hash!==b.hash)cautions.push('Exact file identity is not established. Geometry similarity does not establish equivalent printable projects.');
 if(a.id===b.id)cautions.push('Both locations share the same catalog asset.');
 if(a.format!==b.format)cautions.push('Different formats may preserve different model or slicer information.');
 if([a,b].some(m=>['3mf','gltf','obj','fbx','zip','7z','rar'].includes(m.format)))cautions.push('Package settings, external resources or companion files may differ even when indexed bytes match.');
 if([a,b].some(m=>m.companions||m.print_settings||m.projects||m.prints||m.versions||m.custom_thumbnail))cautions.push('Review linked information before any cleanup; it may not be interchangeable.');
 if(a.description.trim()&&b.description.trim()&&a.description!==b.description||a.notes.trim()&&b.notes.trim()&&a.notes!==b.notes)cautions.push('Both copies contain differing text metadata.');
 const preferred=!a.available||!b.available||!a.hash||a.hash!==b.hash||a.id===b.id||a.format!==b.format||left.score===right.score?null:left.score>right.score?a.location_id:b.location_id;
 return {preferred,left,right,cautions};
}
