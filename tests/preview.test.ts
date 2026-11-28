import {describe,it,expect} from 'vitest';
import {supported} from '../src/Preview';
const model={id:1,name:'part',format:'stl',available:true,size_bytes:100,modified_at:null};
describe('preview eligibility',()=>{it('accepts indexed STL and OBJ',()=>{expect(supported(model)).toBe(true);expect(supported({...model,format:'obj'})).toBe(true)});it('rejects unavailable, oversized and unsupported models',()=>{expect(supported({...model,available:false})).toBe(false);expect(supported({...model,size_bytes:65*1024*1024})).toBe(false);expect(supported({...model,format:'blend'})).toBe(false)})});
