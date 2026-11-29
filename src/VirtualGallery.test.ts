import {describe,it,expect} from 'vitest';
import {visibleRows} from './VirtualGallery';
describe('gallery window',()=>{it('bounds overscan at top',()=>expect(visibleRows(200,4,400,0,800)).toEqual([0,4]));it('bounds end',()=>expect(visibleRows(21,4,400,2000,800)).toEqual([3,6]));it('handles empty results',()=>expect(visibleRows(0,4,400,800,800)).toEqual([0,0]));});
