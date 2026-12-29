import {describe, expect, it, vi} from 'vitest';
import {renderToStaticMarkup} from 'react-dom/server';
import {BatchComparison, LODOutputs, WorkflowStepArtifacts, workflowIntermediateArtifacts, WorkflowStepReruns, workflowRerunnableSteps, StudioWorkspace, validStudioTransform, validPhotoReliefSettings, validPhotoOrnamentSettings, validPhotoGenerationSettings, validLineArtSettings, validPlaqueSettings, validStampSettings, validEditableSvgSource, lineArtCompositionSupportsBridges, moveSvgContour, moveSvgContourPoint, editableSvgSourceFromContours, filterPrintTemplates, blenderEngineParameters, svgTemplateSettings, silhouetteErrorSummary, segmentationSummary, workflowSourceMatches, segmentationSourceSupported, baseGeometrySummary, glbGeometryOptimizationSummary, glbGeometrySimplificationSummary, diceTraySummary, spacerFitSummary, spacerProfileHelp, validGenerationStyleProfile, composeTextStyleProfile, styleProfileIdentifier} from './StudioWorkspace';
import {tokenSummary, validTokenSettings} from './StudioWorkspace';

vi.mock('./Printing',()=>({Printing:()=>null}));
vi.mock('./BackgroundActivity',()=>({BackgroundActivity:()=>null}));

describe('Studio workspace',()=>{
 it('filters print presets by name, ID and favorites',()=>{
  const presets=[{id:'X02',name:'Keychain',version:1,editor:'keychain',description:'Offset hole'},
   {id:'X03',name:'Nameplate',version:1,editor:'nameplate',description:'Embossed text'},
   {id:'X05',name:'Coaster',version:1,editor:'coaster',description:'Raised rim'},
   {id:'X06',name:'Lightbox diffuser panel',version:1,editor:'lightbox',description:'Grayscale backlit diffuser'},
   {id:'X07',name:'Layered filament relief',version:1,editor:'layered_relief',description:'Multicolor 3MF relief'},
   {id:'X12',name:'Stencil',version:1,editor:'stencil',description:'Closed SVG outline to STL or 3MF'},
   {id:'T54',name:'3D line-art maker',version:1,editor:'line_art',description:'Line drawing to checked 3D stencil'},
   {id:'X11',name:'Gridfinity organizer',version:1,editor:'gridfinity',description:'Grid compatible organizer'},
   {id:'X13',name:'Multicolor logo',version:1,editor:'multicolor_logo',description:'Palette-separated logo plaque'},
   {id:'T55',name:'Grayscale photo relief',version:1,editor:'photo_relief',description:'Deterministic 2.5D height field'},
   {id:'P15',name:'Relief wall art',version:1,editor:'wall_art',description:'Bounded grayscale relief plaque'},
   {id:'P16',name:'Holiday photo ornament',version:1,editor:'ornament',description:'Photo relief with integrated hanger loop'},
   {id:'P22',name:'D&D Token Maker',version:1,editor:'token',description:'Image relief or licensed inscription on a round token'}];
  expect(filterPrintTemplates(presets,' x02 ',[],false)).toEqual([presets[0]]);
  expect(filterPrintTemplates(presets,'TEXT',[],false)).toEqual([presets[1]]);
  expect(filterPrintTemplates(presets,' x05 ',[],false)).toEqual([presets[2]]);
  expect(filterPrintTemplates(presets,' lightbox ',[],false)).toEqual([presets[3]]);
  expect(filterPrintTemplates(presets,'filament',[],false)).toEqual([presets[4]]);
  expect(filterPrintTemplates(presets,'x12',[],false)).toEqual([presets[5]]);
  expect(filterPrintTemplates(presets,'t54',[],false)).toEqual([presets[6]]);
  expect(filterPrintTemplates(presets,'x11',[],false)).toEqual([presets[7]]);
  expect(filterPrintTemplates(presets,'x13',[],false)).toEqual([presets[8]]);
  expect(filterPrintTemplates(presets,'t55',[],false)).toEqual([presets[9]]);
  expect(filterPrintTemplates(presets,'relief wall art',[],false)).toEqual([presets[10]]);
  expect(filterPrintTemplates(presets,'p16',[],false)).toEqual([presets[11]]);
  expect(filterPrintTemplates(presets,'p22',[],false)).toEqual([presets[12]]);
  expect(filterPrintTemplates(presets,'',['print:X03'],true)).toEqual([presets[1]]);
 });
 it('starts disconnected and communicates unavailable generation',()=>{
  const html=renderToStaticMarkup(<StudioWorkspace/>);
  expect(html).toContain('Connect local processing service');
  expect(html).toContain('No generation provider');
  expect(html).toContain('Processing Center');
  expect(html).not.toContain('Local CPU worker connected');
 });
 it('compares mixed-format batch outcomes and retained simplification outputs',()=>{
  const jobs=[
   {id:'ok',status:'completed',progress:1,request:{operation:'workflow',sha256:'a'.repeat(64),source_format:'obj'},
    result:{sha256:'b'.repeat(64),steps:[{operation:'simplify_stl',result:{sha256:'b'.repeat(64),target_triangles:100,triangles:87}}]},error:null,events:[]},
   {id:'bad',status:'failed',progress:1,request:{operation:'workflow',sha256:'c'.repeat(64),source_format:'ply'},
    result:null,error:'Invalid PLY input',events:[]},
  ] as unknown as Parameters<typeof BatchComparison>[0]['jobs'];
  const html=renderToStaticMarkup(<BatchComparison batchId="batch-123456789" jobs={jobs}/>);
  expect(html).toContain('OBJ');expect(html).toContain('PLY');expect(html).toContain('100 / 87');
  expect(html).toContain('Invalid PLY input');expect(html).toContain('Batch comparison');
 });
 it('lists and exports each retained LOD artifact independently',()=>{
  const result={steps:[{operation:'generate_lods',result:{lods:[
   {sha256:'a'.repeat(64),target_triangles:10,triangles:8,silhouette_error:{status:'sampled',max_error:0.075,mean_error:0.04,resolution:96,views:[{axis:'x',error:0.075}]}},
   {sha256:'b'.repeat(64),target_triangles:8,triangles:4},
  ]}}]} as unknown as NonNullable<Parameters<typeof LODOutputs>[0]['result']>;
  const html=renderToStaticMarkup(<LODOutputs jobId="job-1" result={result} onExport={()=>{}}/>);
  expect(html).toContain('Level of detail outputs');expect(html).toContain('10');expect(html).toContain('8');
  expect(html).toContain('7.5% max');expect(html).toContain('Save STL copy');expect(html).toContain('Save and import');
 });
 it('labels sampled silhouette summaries as raster estimates',()=>{
  const summary=silhouetteErrorSummary({status:'sampled',method:'three_axis_orthographic_raster_iou',max_error:0.2,mean_error:0.1,resolution:96,views:[{axis:'x',error:0.2},{axis:'y',error:0.1}]});
  expect(summary).toContain('max 20.0%');expect(summary).toContain('2 valid views');expect(summary).toContain('not a continuous boundary bound');
 });
 it('separates geometric crease regions from semantic segmentation claims',()=>{
  expect(segmentationSummary({parts:3,segmentation_mode:'crease_angle_regions',segmentation_angle_degrees:30})).toContain('no semantic labels');
  expect(segmentationSummary({parts:2,segmentation_mode:'shared_exact_edge'})).toContain('Edge-connected segmentation');
 });
 it('allows only the selected workflow source format and preserves STL-only templates',()=>{
  expect(workflowSourceMatches(true,'OBJ','obj')).toBe(true);
  expect(workflowSourceMatches(true,'PLY','ply')).toBe(true);
  expect(workflowSourceMatches(true,'stl','obj')).toBe(false);
  expect(workflowSourceMatches(false,'stl')).toBe(true);
  expect(workflowSourceMatches(false,'obj')).toBe(false);
 });
 it('limits segmentation to the validated STL, OBJ and PLY source formats',()=>{
  expect(segmentationSourceSupported('STL')).toBe(true);
  expect(segmentationSourceSupported('obj')).toBe(true);
  expect(segmentationSourceSupported('Ply')).toBe(true);
  expect(segmentationSourceSupported('glb')).toBe(false);
  expect(segmentationSourceSupported(undefined)).toBe(false);
 });
 it('reports the actual circular base envelope separately from the model footprint',()=>{
  expect(baseGeometrySummary({shape:'circular',units:'source coordinates',margin:2,thickness:3,
   model_footprint:[10,10],footprint:[19.8,19.8],radius:9.9,solid_volume:123.45,boolean_triangles:160}))
   .toContain('19.80 × 19.80 source coordinates footprint · model 10.00 × 10.00');
  expect(baseGeometrySummary(undefined)).toBeNull();
 });
 it('reports exact GLB vertex deduplication without claiming a visual approximation',()=>{
  expect(glbGeometryOptimizationSummary({optimize_geometry:true,geometry_optimized_files:2,
   geometry_vertices_removed:12,geometry_bytes_saved:96}))
   .toContain('12 duplicate vertices removed · 96 geometry bytes saved · vertex values unchanged (visual error 0).');
  expect(glbGeometryOptimizationSummary({optimize_geometry:false})).toBeNull();
 });
 it('reports lossy GLB reduction and its engine-provided surface movement bound',()=>{
  expect(glbGeometrySimplificationSummary({simplify_geometry:true,geometry_simplified_files:1,
   geometry_triangles_removed:24,geometry_simplification_bytes_saved:512,max_surface_deviation:0.25}))
   .toContain('24 triangles removed · 512 GLB bytes saved · Manifold3D surface movement bound 0.25 mesh-local scene units.');
  expect(glbGeometrySimplificationSummary({simplify_geometry:false})).toBeNull();
 });
 it('lists only unique earlier STL outputs for safe workflow step export',()=>{
  const first='a'.repeat(64),final='f'.repeat(64),obj='b'.repeat(64),lod='c'.repeat(64);
  const result={sha256:final,steps:[
   {id:'repair',operation:'repair_stl',result:{sha256:first,format:'stl'}},
   {id:'duplicate',operation:'transform_stl',result:{sha256:first,format:'stl'}},
   {id:'uv',operation:'blender_mesh',result:{sha256:obj,format:'obj'}},
   {id:'skipped',operation:'repair_stl',result:{sha256:'d'.repeat(64),format:'stl',skipped:true}},
   {id:'lods',operation:'generate_lods',result:{sha256:lod,format:'stl',lods:[{sha256:lod}]}},
   {id:'final_step',operation:'add_base',result:{sha256:final,format:'stl'}},
  ]};
  expect(workflowIntermediateArtifacts(result)).toEqual([
   {id:'repair',operation:'repair_stl',sha256:first,format:'stl'},
  ]);
  const markup=renderToStaticMarkup(WorkflowStepArtifacts({jobId:'job',result:result as never,onExport:()=>{}}));
  expect(markup).toContain('Intermediate STL outputs');
  expect(markup).toContain('Save STL copy');
  expect(markup).toContain('Save and import');
  expect(markup).not.toContain('blender_mesh');
 });
 it('offers reruns for completed workflow steps, including two-input Boolean steps',()=>{
  const result={steps:[
   {id:'analyze',operation:'analyze_stl',result:{triangles:24}},
   {id:'simplify',operation:'simplify_stl',result:{sha256:'a'.repeat(64)}},
   {id:'skip',operation:'repair_stl',result:{skipped:true}},
   {id:'join',operation:'boolean_stl',result:{sha256:'b'.repeat(64)}},
   {id:'missing',operation:'repair_stl'},
   {id:'malformed-id!',operation:'repair_stl',result:{sha256:'c'.repeat(64)}},
   {id:'unwrap',operation:'blender_mesh',result:{sha256:'d'.repeat(64)}},
   {id:'outside',operation:'delete_source',result:{sha256:'e'.repeat(64)}},
  ]};
  expect(workflowRerunnableSteps(result)).toEqual([
   {id:'analyze',operation:'analyze_stl'},
   {id:'simplify',operation:'simplify_stl'},
   {id:'join',operation:'boolean_stl'},
   {id:'unwrap',operation:'blender_mesh'},
  ]);
  const markup=renderToStaticMarkup(WorkflowStepReruns({jobId:'workflow-1',result:result as never,onRerun:()=>{}}));
  expect(markup).toContain('Completed workflow steps available to rerun');
  expect(markup).toContain('Conditional gates are bypassed');
  expect(markup).toContain('Rerun step');
  expect(markup).toContain('Boolean reruns also reuse the recorded second input');
  const disabled=renderToStaticMarkup(WorkflowStepReruns({jobId:'workflow-1',result:result as never,onRerun:()=>{},disabled:true}));
  expect(disabled).toContain('disabled=""');
 });
 it('composes and bounds reusable local generation style profiles',()=>{
  const profile={id:'style_product_photo',name:'Product photo',
   promptSuffix:'isolated product, softbox light',negativeSuffix:'text, watermark'};
  expect(validGenerationStyleProfile(profile)).toBe(true);
  expect(composeTextStyleProfile('small blue cup','blurry',{promptSuffix:profile.promptSuffix,negativeSuffix:profile.negativeSuffix}))
   .toEqual({prompt:'small blue cup, isolated product, softbox light',negative:'blurry, text, watermark'});
  expect(composeTextStyleProfile('small blue cup','',null)).toEqual({prompt:'small blue cup',negative:''});
  expect(validGenerationStyleProfile({...profile,promptSuffix:'x'.repeat(513)})).toBe(false);
  expect(validGenerationStyleProfile({...profile,name:'  '})).toBe(false);
  expect(validGenerationStyleProfile({...profile,promptSuffix:'safe\runsafe'})).toBe(false);
  expect(styleProfileIdentifier('Product photo',[profile])).toBe(profile.id);
  expect(styleProfileIdentifier('Product photo 2',[profile])).toBe('style_product_photo_2');
  expect(styleProfileIdentifier('Product-photo',[profile])).toBe('style_product_photo_2');
 });
 it('reports P21 tray wells, measured dimensions and optional font provenance',()=>{
  expect(diceTraySummary({compartments_x:2,compartments_y:2,cell_width_mm:57,cell_depth_mm:42,
   wall_thickness_mm:2,floor_thickness_mm:2,volume_mm3:12000,theme_style:'rune',theme_label:'A7',
   font_id:'ibm_plex_sans_medium',font_license:'SIL Open Font License 1.1'}))
   .toContain('Dice tray · 2 × 2 wells · 57.0 × 42.0 mm each · 2.0 mm walls · 2.0 mm floor · 12000.0 mm³ · rune exterior · label “A7” · ibm_plex_sans_medium (SIL Open Font License 1.1).');
  expect(diceTraySummary({compartments_x:1,compartments_y:1,cell_width_mm:96,cell_depth_mm:76,
   wall_thickness_mm:2,floor_thickness_mm:2,volume_mm3:10000,theme_style:'scales',
   theme_prompt:'dragon scales'})).toContain('· scales exterior · prompt “dragon scales”.');
  expect(diceTraySummary(undefined)).toBeNull();
 });
 it('explains the X10 one-to-four-bore SVG profile bounds and flange constraint',()=>{
  const optional=spacerProfileHelp(false);
  expect(optional).toContain('one to four circular bores');
  expect(optional).toContain('at least 0.8 mm radial wall');
  expect(optional).toContain('cannot be combined with a flange');
  const selected=spacerProfileHelp(true);
  expect(selected).toContain('scaled to the selected width');
  expect(selected).toContain('one to four circular bores');
  const step=spacerProfileHelp(false,true);
  expect(step).toContain('across five Z sections');
  expect(step).toContain('bore fit remains unchecked');
  expect(step).toContain('One to four circular through-bores');
  expect(spacerFitSummary({profile_step_sha256:'a'.repeat(64),overall_envelope_mm:[12,12,8]}))
   .toContain('bore fit not checked from tessellation');
  expect(spacerFitSummary({profile_step_sha256:'b'.repeat(64),overall_envelope_mm:[80,80,100],
   bore_check:'measured_from_tessellation_at_five_sections',bore_diameter_mm:20.96,
   radial_wall_mm:9.44,bore_section_count:5})).toContain('tessellated estimate; use a test print');
  expect(spacerFitSummary({profile_step_sha256:'c'.repeat(64),overall_envelope_mm:[80,80,100],
   bore_check:'measured_from_tessellation_at_five_sections',bore_count:2,bore_diameter_mm:10.48,
   radial_wall_mm:8.2,bore_section_count:5})).toContain('2 bores about 10.48 mm each');
 });
 it('bounds transform parameters',()=>{
  expect(validStudioTransform(2,[0,-10,4])).toBe(true);
  expect(validStudioTransform(0,[0,0,0])).toBe(false);
  expect(validStudioTransform(Infinity,[0,0,0])).toBe(false);
  expect(validStudioTransform(1,[NaN,0,0])).toBe(false);
  expect(validStudioTransform(1,[0,0])).toBe(false);
  expect(validStudioTransform(1,[1_000_001,0,0])).toBe(false);
 });
 it('requires a bounded width only for line-art SVG jobs',()=>{
  expect(svgTemplateSettings('X12',Number.NaN)).toEqual({templateId:'X12',minimumFeatureWidthMm:null});
  expect(svgTemplateSettings('T54',0.8)).toEqual({templateId:'T54',minimumFeatureWidthMm:0.8});
  expect(()=>svgTemplateSettings('T54',0.1)).toThrow();
  expect(()=>svgTemplateSettings('T54',10.1)).toThrow();
 });
 it('bounds P15 and T55 grayscale relief dimensions and sampling',()=>{
  expect(validPhotoReliefSettings(120,2,3,64)).toBe(true);
  expect(validPhotoReliefSettings(20,1,0.4,32)).toBe(true);
  expect(validPhotoReliefSettings(300,10,20,96)).toBe(true);
  expect(validPhotoReliefSettings(19,2,3,64)).toBe(false);
  expect(validPhotoReliefSettings(120,0.9,3,64)).toBe(false);
  expect(validPhotoReliefSettings(120,2,20.1,64)).toBe(false);
  expect(validPhotoReliefSettings(120,2,3,31)).toBe(false);
 });
 it('bounds P16 photo ornament relief dimensions and sampling',()=>{
  expect(validPhotoOrnamentSettings(80,2,3,64)).toBe(true);
  expect(validPhotoOrnamentSettings(30,1,0.4,32)).toBe(true);
  expect(validPhotoOrnamentSettings(200,10,20,96)).toBe(true);
  expect(validPhotoOrnamentSettings(29.9,2,3,64)).toBe(false);
  expect(validPhotoOrnamentSettings(80,10.1,3,64)).toBe(false);
  expect(validPhotoOrnamentSettings(80,2,20.1,64)).toBe(false);
  expect(validPhotoOrnamentSettings(80,2,3,31)).toBe(false);
 });
 it('bounds optional X08 and P22 TripoSR print generation',()=>{
  expect(validPhotoGenerationSettings(60,72,4,0)).toBe(true);
  expect(validPhotoGenerationSettings(100,105,10,2147483647)).toBe(true);
  expect(validPhotoGenerationSettings(60,72,4,0,100)).toBe(true);
  expect(validPhotoGenerationSettings(60,101,4,0,100)).toBe(false);
  expect(validPhotoGenerationSettings(100,104.9,4,0,100)).toBe(false);
  expect(validPhotoGenerationSettings(29.9,40,4,0)).toBe(false);
  expect(validPhotoGenerationSettings(60,72,4,-1)).toBe(false);
  expect(validPhotoGenerationSettings(60,72,4,2147483648)).toBe(false);
 });
 it('bounds P22 round token geometry and requires exactly one design input',()=>{
  expect(validTokenSettings(50,3,0.6,1.5,true,'')).toBe(true);
  expect(validTokenSettings(50,3,0.6,1.5,false,'Goblin')).toBe(true);
  expect(validTokenSettings(50,3,0.6,1.5,false,'')).toBe(false);
  expect(validTokenSettings(50,3,0.6,1.5,true,'Goblin')).toBe(false);
  expect(validTokenSettings(19.9,3,0.6,1.5,true,'')).toBe(false);
  expect(validTokenSettings(50,6,2,1.5,true,'')).toBe(true);
  expect(validTokenSettings(50,6.1,2,1.5,true,'')).toBe(false);
  expect(validTokenSettings(50,3,0.2,1.5,true,'')).toBe(false);
  expect(validTokenSettings(50,3,0.6,0.79,true,'')).toBe(false);
  expect(validTokenSettings(50,3,0.6,1.5,false,'☠')).toBe(false);
  expect(tokenSummary({diameter_mm:50,body_thickness_mm:3,design_kind:'image_relief'}))
   .toContain('bounded grayscale image relief');
  expect(tokenSummary({diameter_mm:45,body_thickness_mm:3,design_kind:'licensed_font_inscription',
   font_id:'ibm_plex_sans_medium',font_license:'SIL Open Font License 1.1'}))
   .toContain('ibm_plex_sans_medium (SIL Open Font License 1.1)');
  expect(tokenSummary({diameter_mm:45,design_kind:'unknown'})).toBeNull();
 });
 it('bounds T54 keychain composition width and line-art settings',()=>{
  expect(validLineArtSettings(1,0.2,'stencil')).toBe(true);
  expect(validLineArtSettings(1,0.8,'plaque')).toBe(true);
  expect(validLineArtSettings(500,10,'plaque')).toBe(true);
  expect(validLineArtSettings(12.99,0.8,'keychain')).toBe(false);
  expect(validLineArtSettings(13,0.8,'keychain')).toBe(true);
  expect(validLineArtSettings(500,10,'keychain')).toBe(true);
  expect(validLineArtSettings(Number.NaN,0.8,'keychain')).toBe(false);
  expect(validLineArtSettings(30,0.1,'keychain')).toBe(false);
  expect(validLineArtSettings(30,10.1,'keychain')).toBe(false);
 });
 it('bounds edited T54 SVG source by UTF-8 bytes',()=>{
  expect(validEditableSvgSource('<svg/>')).toBe(true);
  expect(validEditableSvgSource('')).toBe(false);
  expect(validEditableSvgSource('x'.repeat(256*1024))).toBe(true);
  expect(validEditableSvgSource('x'.repeat(256*1024+1))).toBe(false);
  expect(validEditableSvgSource('é'.repeat(131_073))).toBe(false);
 });
 it('bounds T54 plaque base and raised artwork heights',()=>{
  expect(validPlaqueSettings(1.6,0.8)).toBe(true);
  expect(validPlaqueSettings(5,5)).toBe(true);
  expect(validPlaqueSettings(0.79,1)).toBe(false);
  expect(validPlaqueSettings(5.01,1)).toBe(false);
  expect(validPlaqueSettings(1.6,0.19)).toBe(false);
  expect(validPlaqueSettings(5,5.01)).toBe(false);
  expect(validPlaqueSettings(5,5)).toBe(true);
  expect(validPlaqueSettings(Number.NaN,1)).toBe(false);
 });
 it('bounds mirrored T54 stamp relief, head, handle and footprint',()=>{
  expect(validLineArtSettings(40,0.4,'stamp')).toBe(true);
  expect(validLineArtSettings(9.9,0.4,'stamp')).toBe(false);
  expect(validStampSettings(40,0.8,4,18)).toBe(true);
  expect(validStampSettings(10,0.2,3,8)).toBe(true);
  expect(validStampSettings(150,2,10,40)).toBe(true);
  expect(validStampSettings(40,2.1,4,18)).toBe(false);
  expect(validStampSettings(40,0.8,2.9,18)).toBe(false);
  expect(validStampSettings(40,0.8,4,40.1)).toBe(false);
 });
 it('allows island bridges only for stencil and keychain compositions',()=>{
  expect(lineArtCompositionSupportsBridges('stencil')).toBe(true);
  expect(lineArtCompositionSupportsBridges('keychain')).toBe(true);
  expect(lineArtCompositionSupportsBridges('plaque')).toBe(false);
  expect(lineArtCompositionSupportsBridges('stamp')).toBe(false);
 });
 it('moves selected T54 contours and points into a safe editable SVG copy',()=>{
  const contours=[
   {points:[[0,0],[20,0],[20,10],[0,10]] as [number,number][],depth:0,parent:null},
   {points:[[5,2],[15,2],[15,8],[5,8]] as [number,number][],depth:1,parent:0},
  ];
  const moved=moveSvgContour(contours,1,1.5,-0.5);
  expect(moved[0]).toEqual(contours[0]);
  expect(moved[1].points[0]).toEqual([6.5,1.5]);
  const reshaped=moveSvgContourPoint(moved,1,0,6.25,1.75);
  expect(reshaped[1].points[0]).toEqual([6.25,1.75]);
  const source=editableSvgSourceFromContours(reshaped);
  expect(source).toContain('fill-rule="evenodd"');
  expect((source.match(/<polygon /g)||[]).length).toBe(2);
  expect(validEditableSvgSource(source)).toBe(true);
  expect(()=>moveSvgContour(contours,2,1,0)).toThrow();
  expect(()=>moveSvgContourPoint(contours,0,0,Infinity,0)).toThrow();
 });
 it('builds bounded settings for optional Blender mesh operations',()=>{
  expect(blenderEngineParameters('quad_remesh',{targetFaces:240})).toEqual({target_faces:240});
  expect(blenderEngineParameters('decimate',{ratio:0.4})).toEqual({ratio:0.4});
  expect(blenderEngineParameters('smooth',{factor:0.25,iterations:4})).toEqual({factor:0.25,iterations:4});
  expect(blenderEngineParameters('transform',{scale:2,translation:[1,2,3]})).toEqual({translation:[1,2,3],rotation_radians:[0,0,0],scale:[2,2,2]});
  expect(blenderEngineParameters('uv_unwrap',{})).toEqual({island_margin:0.02});
  expect(blenderEngineParameters('cleanup',{mergeDistance:0.001})).toEqual({merge_distance:0.001});
  expect(()=>blenderEngineParameters('quad_remesh',{targetFaces:3})).toThrow();
  expect(()=>blenderEngineParameters('decimate',{ratio:0})).toThrow();
  expect(()=>blenderEngineParameters('smooth',{factor:2,iterations:1})).toThrow();
  expect(()=>blenderEngineParameters('transform',{scale:0,translation:[0,0,0]})).toThrow();
  expect(()=>blenderEngineParameters('cleanup',{mergeDistance:51})).toThrow();
 });
});
