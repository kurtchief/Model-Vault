import {describe,it,expect} from 'vitest';
import {recommendKeeper,type KeeperModel} from './KeeperRecommendation';
const base:KeeperModel={id:1,location_id:1,name:'a',available:true,hash:'abc',format:'stl',favorite:false,description:'',notes:'',tags:0,collections:0,projects:0,prints:0,companions:0,print_settings:false,custom_thumbnail:false,versions:0};
describe('keeper recommendations',()=>{
 it('prefers the asset with project and print history for exact indexed matches',()=>expect(recommendKeeper(base,{...base,id:2,location_id:2,projects:1,prints:1}).preferred).toBe(2));
 it('does not choose a keeper for different hashes',()=>expect(recommendKeeper(base,{...base,id:2,location_id:2,hash:'def',favorite:true}).preferred).toBeNull());
 it('leaves equal metadata to manual choice',()=>expect(recommendKeeper(base,{...base,id:2,location_id:2}).preferred).toBeNull());
 it('flags packages and linked metadata',()=>expect(recommendKeeper({...base,format:'3mf',print_settings:true},{...base,id:2,location_id:2,format:'3mf'}).cautions.length).toBeGreaterThanOrEqual(2));
});
