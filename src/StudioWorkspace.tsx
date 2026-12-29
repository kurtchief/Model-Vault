import {useEffect, useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {open,save} from '@tauri-apps/plugin-dialog';
import {Printing} from './Printing';
import {BackgroundActivity} from './BackgroundActivity';
import {WorkflowEditor,parseWorkflowSteps,parseRecipeDocument} from './WorkflowEditor';

type Health={api_version:number;worker_ready:boolean;devices:{id:string;kind:string}[];operations:string[];generation_available:boolean;step_import_available?:boolean;step_import_engine?:string;step_import_reason?:string;mesh_engines?:{id:string;name?:string;status:'available'|'disabled';version?:string;capabilities?:string[]}[];background_removal_available?:boolean;text_image_available?:boolean;text_image_checkpoint?:string;text_image_checkpoints?:string[];generation_devices?:{id:string;kind:string;name?:string}[]};
type SilhouetteErrorReport={status:string;reason?:string;method?:string;max_error?:number|null;mean_error?:number|null;resolution?:number;views?:{axis:string;error:number}[]};
type WorkflowRequestStep={id:string;operation:string;input?:string;condition?:unknown};
type Job={id:string;batch_id?:string|null;status:string;progress:number;request:{operation:string;sha256:string;source_format?:string;steps?:WorkflowRequestStep[]};result:{sha256?:string;steps?:{id?:string;operation:string;result?:{sha256?:string;format?:string;skipped?:boolean;triangles?:number;target_triangles?:number;silhouette_error?:SilhouetteErrorReport;lods?:{sha256:string;target_triangles:number;triangles:number;silhouette_error?:SilhouetteErrorReport}[];base?:BaseGeometryReport}}[];template?:string;engine_id?:string;engine_version?:string;engine?:string;generation_triangles?:number;body_width_mm?:number;body_depth_mm?:number;body_height_mm?:number;base_width_mm?:number;base_height_mm?:number;color_texture_preserved?:boolean;intermediate_image_sha256?:string;source_sha256?:string;source_format?:string;source_conversion?:{source_format:string;input_sha256:string;output_sha256:string;triangles:number;input_bytes:number;output_bytes:number}|null;format?:string;triangles?:number;parts?:number;segmentation_mode?:string;segmentation_angle_degrees?:number|null;target_triangles?:number;source_triangles?:number;vertices?:number;input_files?:number;successful_files?:number;failed_files?:number;compression_level?:number;compact_json?:boolean;optimize_geometry?:boolean;geometry_optimized_files?:number;geometry_vertices_removed?:number;geometry_bytes_saved?:number;simplify_geometry?:boolean;max_surface_deviation?:number;geometry_simplified_files?:number;geometry_triangles_removed?:number;geometry_simplification_bytes_saved?:number;glb_json_compacted_files?:number;glb_json_bytes_saved?:number;losses?:string[];feature_width_check?:{minimum_feature_width_mm:number;maximum_sampled_boundary_deviation_mm:number;components:number;contours:number;samples_per_contour_edge:number};relief_report?:{method:string;width_mm:number;depth_mm:number;base_thickness_mm:number;relief_amplitude_mm:number;minimum_surface_height_mm:number;maximum_height_mm:number;configured_maximum_height_mm:number;grid_cells:number[];sample_pitch_mm:number[];invert:boolean};ornament_report?:{loop_outer_diameter_mm:number;loop_hole_diameter_mm:number;connector_width_mm:number;body_overlap_mm:number;loop_center_mm:number[];closed_manifold:boolean};files?:{name:string;status:string;error?:string;input_bytes?:number;archive_member_bytes?:number;archive_member_bytes_saved?:number;archive_member_ratio?:number;geometry_optimization?:{method:string;optimized:boolean;source_vertices:number;output_vertices:number;vertices_removed:number;source_index_bytes:number;output_index_bytes:number;geometry_bytes_saved:number;visual_error:number};geometry_simplification?:{method:string;optimized:boolean;source_vertices:number;output_vertices:number;source_triangles:number;output_triangles:number;vertices_removed:number;geometry_bytes_saved:number;max_surface_deviation:number}}[];validation?:{quad_faces?:number;target_quads?:number;quad_count_delta?:number;quality_gate?:{status:string;maximum?:number;sampled_maximum?:number};surface_deviation?:{status:string;reason?:string;sample_count?:number;max_distance?:number|null;rms_distance?:number|null;units?:string}};fit_report?:{fit_check?:string;device_width_mm?:number;device_thickness_mm?:number;stand_width_mm?:number;slot_width_mm?:number;fit_clearance_per_side_mm?:number;width_clearance_per_side_mm?:number;slot_clearance_per_side_mm?:number;cable_channel?:{side:string;width_mm:number;opening_height_mm:number;opens_to_slot:boolean}|null;light_strip_channel?:{orientation:string;strip_width_mm:number;strip_thickness_mm:number;channel_width_mm:number;channel_depth_mm:number;channel_length_mm:number;remaining_floor_mm:number}|null;service_access?:{side:string;width_mm:number;height_mm:number;cover_included:boolean}|null};degenerate_triangles?:number;unfilled_holes?:number;reoriented_faces?:number;closed_components?:number;max_vertex_displacement?:number;rms_vertex_displacement?:number;silhouette_error?:SilhouetteErrorReport;input_bytes?:number;archive_bytes?:number;archive_bytes_saved?:number;archive_ratio?:number;output_bytes?:number;lossless?:boolean;dimensions_mm?:number[];boundary_edges?:number;nonmanifold_edges?:number;inconsistent_winding_edges?:number;closed_consistent_edges?:boolean;manifold_valid?:boolean;manifold_volume_mm3?:number;manifold_components?:number;manifold_error?:string;limitations?:string[];keychain_attachment?:{hole_diameter_mm:number;outer_diameter_mm:number;minimum_ring_wall_mm:number;connector_width_mm:number;center_mm:number[]};plaque_report?:{base_footprint_mm:number[];base_thickness_mm:number;relief_height_mm:number;border_margin_mm:number;total_height_mm:number};stamp_report?:{face_footprint_mm:number[];head_thickness_mm:number;relief_height_mm:number;mirrored_x:boolean;mirror_axis_x_mm:number;handle_diameter_mm:number;handle_height_mm:number;total_height_mm:number};};error:string|null;events:{message:string;at:number}[]};
type Model={id:number;name:string;format:string;available:boolean};
type BatchJob=Omit<Job,'request'|'result'>&{request:Job['request']&{source_format?:string};result:NonNullable<Job['result']>&{
 source_conversion?:{source_format:string};steps?:{operation:string;result?:{sha256?:string;triangles?:number;target_triangles?:number;silhouette_error?:SilhouetteErrorReport;lods?:{sha256:string;target_triangles:number;triangles:number;silhouette_error?:SilhouetteErrorReport}[]}}[]}};
export function silhouetteErrorSummary(report?:SilhouetteErrorReport){
 if(!report)return null;
 if(report.status!=='sampled'||typeof report.max_error!=='number'||typeof report.mean_error!=='number')return `Silhouette comparison unavailable (${report.reason??'not computed'}).`;
 return `Three-axis sampled silhouette mismatch · max ${(report.max_error*100).toFixed(1)}% · mean ${(report.mean_error*100).toFixed(1)}% · ${report.views?.length??0} valid views at ${report.resolution??96}×${report.resolution??96}. Raster IoU estimate; not a continuous boundary bound.`;
}
export function segmentationSummary(result?:{parts?:number;segmentation_mode?:string;segmentation_angle_degrees?:number|null}){
 if(result?.parts===undefined)return null;
 if(result.segmentation_mode==='crease_angle_regions')return `Geometric crease regions · ${result.parts} region(s) · joined across angles up to ${result.segmentation_angle_degrees?.toFixed(1)??'—'}° · no semantic labels.`;
 return `Edge-connected segmentation · ${result.parts} part(s).`;
}
export function workflowSourceMatches(custom:boolean,selectedFormat?:string,expectedFormat:'stl'|'obj'|'ply'='stl'){
 const format=selectedFormat?.toLowerCase();
 return custom?format===expectedFormat:format==='stl';
}
export type GenerationStyleProfile={id:string;name:string;promptSuffix:string;negativeSuffix:string};
export function validGenerationStyleProfile(value:unknown):value is GenerationStyleProfile{
 if(!value||typeof value!=='object'||Array.isArray(value))return false;
 const profile=value as Record<string,unknown>;
 const text=(item:unknown,max:number)=>typeof item==='string'&&Array.from(item).length<=max&&![...item].some(c=>/[\u0000-\u0008\u000B\u000C\u000D\u000E-\u001F\u007F]/.test(c));
 return typeof profile.id==='string'&&/^[a-z][a-z0-9_]{0,31}$/.test(profile.id)&&
  text(profile.name,48)&&typeof profile.name==='string'&&!!profile.name.trim()&&
  text(profile.promptSuffix,512)&&text(profile.negativeSuffix,512)&&
  (!!String(profile.promptSuffix).trim()||!!String(profile.negativeSuffix).trim());
}
export function composeTextStyleProfile(prompt:string,negative:string,profile?:Pick<GenerationStyleProfile,'promptSuffix'|'negativeSuffix'>|null){
 const append=(base:string,suffix:string)=>[base.trim(),suffix.trim()].filter(Boolean).join(', ');
 return {prompt:append(prompt,profile?.promptSuffix??''),negative:append(negative,profile?.negativeSuffix??'')};
}
export function styleProfileIdentifier(name:string,profiles:GenerationStyleProfile[]=[]){
 const normalized=name.trim().toLowerCase();
 const existing=profiles.find(profile=>profile.name.trim().toLowerCase()===normalized);
 if(existing)return existing.id;
 const slug=name.normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_+|_+$/g,'')||'custom';
 const stem=`style_${slug}`.slice(0,32);
 if(!profiles.some(profile=>profile.id===stem))return stem;
 for(let suffix=2;suffix<1000;suffix++){
  const candidate=`${stem.slice(0,31-String(suffix).length)}_${suffix}`;
  if(!profiles.some(profile=>profile.id===candidate))return candidate;
 }
 throw Error('Too many similarly named style profiles');
}
export function segmentationSourceSupported(format?:string){
 return ['stl','obj','ply'].includes(format?.toLowerCase()??'');
}
type BaseGeometryReport={shape:'rectangular'|'circular';units:string;margin:number;thickness:number;model_footprint:number[];footprint:number[];radius?:number;solid_volume:number;boolean_triangles:number};
export function baseGeometrySummary(base?:BaseGeometryReport){
 if(!base||!['rectangular','circular'].includes(base.shape)||!Array.isArray(base.footprint)||!Array.isArray(base.model_footprint)||
  base.footprint.length!==2||base.model_footprint.length!==2||typeof base.units!=='string'||
  ![...base.footprint,...base.model_footprint,base.margin,base.thickness,base.solid_volume].every(Number.isFinite))return null;
 const dimensions=(value:number[])=>value.map(item=>item.toFixed(2)).join(' × ');
 return `${base.shape==='circular'?'Circular':'Rectangular'} base · ${dimensions(base.footprint)} ${base.units} footprint · model ${dimensions(base.model_footprint)} · ${base.margin.toFixed(2)} margin · ${base.thickness.toFixed(2)} thick · joined volume ${base.solid_volume.toFixed(2)} ${base.units}³`;
}
export function glbGeometryOptimizationSummary(result?:{optimize_geometry?:boolean;geometry_optimized_files?:number;geometry_vertices_removed?:number;geometry_bytes_saved?:number}){
 if(!result?.optimize_geometry)return null;
 return `Exact vertex deduplication · ${result.geometry_optimized_files??0} GLB file(s) optimized · ${result.geometry_vertices_removed??0} duplicate vertices removed · ${result.geometry_bytes_saved?.toLocaleString()??0} geometry bytes saved · vertex values unchanged (visual error 0).`;
}
export function glbGeometrySimplificationSummary(result?:{simplify_geometry?:boolean;geometry_simplified_files?:number;geometry_triangles_removed?:number;geometry_simplification_bytes_saved?:number;max_surface_deviation?:number}){
 if(!result?.simplify_geometry)return null;
 return `Lossy GLB simplification · ${result.geometry_simplified_files??0} file(s) reduced · ${result.geometry_triangles_removed??0} triangles removed · ${result.geometry_simplification_bytes_saved?.toLocaleString()??0} GLB bytes saved · Manifold3D surface movement bound ${result.max_surface_deviation} mesh-local scene units.`;
}
export function diceTraySummary(input?:unknown){
 if(!input||typeof input!=='object')return null;
 const report=input as {compartments_x?:number;compartments_y?:number;cell_width_mm?:number;cell_depth_mm?:number;floor_thickness_mm?:number;wall_thickness_mm?:number;volume_mm3?:number;theme_style?:string;theme_prompt?:string|null;theme_label?:string|null;font_id?:string|null;font_license?:string|null};
 if(report.compartments_x===undefined||report.compartments_y===undefined)return null;
 const theme=report.theme_style&&report.theme_style!=='plain'?` · ${report.theme_style} exterior`:'';
 const prompt=report.theme_prompt?` · prompt “${report.theme_prompt}”`:'';
 const label=report.theme_label?` · label “${report.theme_label}”${report.font_id?` · ${report.font_id} (${report.font_license??'license not reported'})`:''}`:'';
 return `Dice tray · ${report.compartments_x} × ${report.compartments_y} wells · ${report.cell_width_mm?.toFixed(1)} × ${report.cell_depth_mm?.toFixed(1)} mm each · ${report.wall_thickness_mm?.toFixed(1)} mm walls · ${report.floor_thickness_mm?.toFixed(1)} mm floor · ${report.volume_mm3?.toFixed(1)} mm³${theme}${prompt}${label}.`;
}
export function BatchComparison({batchId,jobs}:{batchId:string;jobs:Job[]}){
 const items=jobs as BatchJob[];
 const completed=items.filter(job=>job.status==='completed').length;
 const failed=items.filter(job=>job.status==='failed'||job.status==='cancelled').length;
 return <section className="panel batch-comparison" aria-label={'Batch comparison '+batchId}>
  <h4>Batch comparison · {batchId.slice(0,8)}</h4>
  <p>{completed} completed · {failed} failed or cancelled · {items.length-completed-failed} active or interrupted. Compare the visible items below; load more jobs to include older batch items.</p>
   <div style={{overflowX:'auto'}}><table><caption>Visible batch item results</caption><thead><tr><th scope="col">Item</th><th scope="col">Source format</th><th scope="col">Status</th><th scope="col">Target / output triangles</th><th scope="col">Silhouette mismatch</th><th scope="col">Output SHA-256</th><th scope="col">Failure</th></tr></thead>
   <tbody>{items.map((job,index)=>{const simplified=job.result?.steps?.find(step=>step.operation==='simplify_stl')?.result;
    const sourceFormat=job.request.source_format??job.result?.source_conversion?.source_format??'stl';
    const outputHash=simplified?.sha256??job.result?.sha256;
    return <tr key={job.id}><th scope="row">{index+1}</th><td>{sourceFormat.toUpperCase()}</td><td>{job.status}</td>
     <td>{simplified?.target_triangles!==undefined?`${simplified.target_triangles.toLocaleString()} / `:''}{simplified?.triangles?.toLocaleString()??job.result?.triangles?.toLocaleString()??'—'}</td>
     <td>{simplified?.silhouette_error?.status==='sampled'?`${((simplified.silhouette_error.max_error??0)*100).toFixed(1)}% max`:'—'}</td>
     <td>{outputHash?.slice(0,16)??'—'}</td><td>{job.error??'—'}</td></tr>})}</tbody>
  </table></div>
 </section>
}
type LODJobResult=NonNullable<Job['result']>&{steps?:{operation:string;result?:{silhouette_error?:SilhouetteErrorReport;lods?:{sha256:string;target_triangles:number;triangles:number;silhouette_error?:SilhouetteErrorReport}[];base?:BaseGeometryReport}}[]};
export function LODOutputs({jobId,result,onExport}:{jobId:string;result:Job['result'];onExport:(id:string,importToLibrary:boolean,format:string,intermediate?:boolean,artifactSha256?:string)=>void}){
 const steps=(result as LODJobResult|null)?.steps??[];
 const levels=steps.filter(step=>step.operation==='generate_lods').flatMap(step=>step.result?.lods??[]);
 const simplified=steps.filter(step=>step.operation==='simplify_stl'&&step.result?.silhouette_error);
 const bases=steps.filter(step=>step.operation==='add_base'&&step.result?.base);
 if(!levels.length&&!simplified.length&&!bases.length)return null;
 return <section className="panel batch-comparison" aria-label="Mesh quality reports"><h4>Mesh quality reports</h4>
  {simplified.map((step,index)=><p key={index}>Simplification · {silhouetteErrorSummary(step.result?.silhouette_error)}</p>)}
  {bases.length>0&&<><h5>Print base reports</h5>{bases.map((step,index)=><p key={`base-${index}`}>{baseGeometrySummary(step.result?.base)}</p>)}</>}
  {levels.length>0&&<><h5>Level of detail outputs</h5>
  <table className="batch-comparison-table"><caption>Every level was written as an independent STL artifact</caption><thead><tr><th scope="col">Level</th><th scope="col">Target triangles</th><th scope="col">Output triangles</th><th scope="col">Silhouette mismatch</th><th scope="col">SHA-256</th><th scope="col">Actions</th></tr></thead>
   <tbody>{levels.map((level,index)=><tr key={level.sha256}><th scope="row">{index+1}</th><td>{level.target_triangles.toLocaleString()}</td><td>{level.triangles.toLocaleString()}</td><td>{level.silhouette_error?.status==='sampled'?`${((level.silhouette_error.max_error??0)*100).toFixed(1)}% max`:'unavailable'}</td><td>{level.sha256.slice(0,16)}</td><td><div className="view-angles">
    <button onClick={()=>onExport(jobId,false,'stl',false,level.sha256)}>Save STL copy</button>
    <button className="secondary" onClick={()=>onExport(jobId,true,'stl',false,level.sha256)}>Save and import</button>
   </div></td></tr>)}</tbody>
  </table></>}
 </section>
}
type WorkflowArtifact={id:string;operation:string;sha256:string;format:'stl'};
export function workflowIntermediateArtifacts(value:unknown):WorkflowArtifact[]{
 if(!value||typeof value!=='object')return [];
 const report=value as {sha256?:unknown;steps?:unknown};
 if(!Array.isArray(report.steps))return [];
 const finalHash=typeof report.sha256==='string'?report.sha256:null;
 const seen=new Set<string>();
 const outputs:WorkflowArtifact[]=[];
 for(const raw of report.steps){
  if(!raw||typeof raw!=='object'||Array.isArray(raw))continue;
  const step=raw as Record<string,unknown>;
  const result=step.result&&typeof step.result==='object'&&!Array.isArray(step.result)
   ?step.result as Record<string,unknown>:null;
  const digest=result?.sha256;
  const format=result?.format;
  if(typeof step.id!=='string'||typeof step.operation!=='string'||typeof digest!=='string'||
     !/^[0-9a-f]{64}$/.test(digest)||step.operation==='generate_lods'||result?.skipped===true||
     (format!==undefined&&format!=='stl')||digest===finalHash||seen.has(digest))continue;
  seen.add(digest);outputs.push({id:step.id,operation:step.operation,sha256:digest,format:'stl'});
 }
 return outputs;
}
export function WorkflowStepArtifacts({jobId,result,onExport}:{jobId:string;result:Job['result'];onExport:(id:string,importToLibrary:boolean,format:string,intermediate?:boolean,artifactSha256?:string)=>void}){
 const outputs=workflowIntermediateArtifacts(result);
 if(!outputs.length)return null;
 return <section className="panel batch-comparison" aria-label="Intermediate workflow outputs"><h4>Intermediate workflow outputs</h4>
  <p>Checked STL artifacts from earlier steps. Save a copy or import one into the library to inspect it; the workflow source remains unchanged.</p>
  <table className="batch-comparison-table"><caption>Intermediate STL outputs</caption><thead><tr><th scope="col">Step</th><th scope="col">Operation</th><th scope="col">SHA-256</th><th scope="col">Actions</th></tr></thead>
   <tbody>{outputs.map(output=><tr key={output.sha256}><th scope="row">{output.id}</th><td>{output.operation}</td><td>{output.sha256.slice(0,16)}</td><td><div className="view-angles">
    <button onClick={()=>onExport(jobId,false,output.format,false,output.sha256)}>Save STL copy</button>
    <button className="secondary" onClick={()=>onExport(jobId,true,output.format,false,output.sha256)}>Save and import</button>
   </div></td></tr>)}</tbody>
  </table>
 </section>;
}
export type WorkflowRerunnableStep={id:string;operation:string};
const RERUNNABLE_WORKFLOW_OPERATIONS=new Set(['analyze_stl','transform_stl','simplify_stl','generate_lods',
 'repair_stl','add_base','svg_extrude','quad_remesh','blender_mesh']);
export function workflowRerunnableSteps(value:unknown):WorkflowRerunnableStep[]{
 if(!value||typeof value!=='object')return [];
 const report=value as {steps?:unknown};
 if(!Array.isArray(report.steps))return [];
 return report.steps.flatMap((raw):WorkflowRerunnableStep[]=>{
  if(!raw||typeof raw!=='object'||Array.isArray(raw))return [];
  const step=raw as Record<string,unknown>;
  const result=step.result&&typeof step.result==='object'&&!Array.isArray(step.result)
   ?step.result as Record<string,unknown>:null;
  if(typeof step.id!=='string'||!/^[a-z][a-z0-9_]{0,31}$/.test(step.id)||
   typeof step.operation!=='string'||!RERUNNABLE_WORKFLOW_OPERATIONS.has(step.operation)||
   !result||result.skipped===true)return [];
  return [{id:step.id,operation:step.operation}];
 });
}
export function WorkflowStepReruns({jobId,result,onRerun,disabled=false}:{jobId:string;result:Job['result'];onRerun:(jobId:string,stepId:string)=>void;disabled?:boolean}){
 const steps=workflowRerunnableSteps(result);
 if(!steps.length)return null;
 return <section className="panel batch-comparison" aria-label="Rerun workflow steps"><h4>Rerun a workflow step</h4>
  <p>Start a new job from the selected step’s recorded input artifact, using its saved settings. Conditional gates are bypassed for the rerun. Boolean steps need a two-input editor and are not available here.</p>
  <table className="batch-comparison-table"><caption>Completed workflow steps available to rerun</caption><thead><tr><th scope="col">Step</th><th scope="col">Operation</th><th scope="col">Action</th></tr></thead>
   <tbody>{steps.map(step=><tr key={step.id}><th scope="row">{step.id}</th><td>{step.operation}</td><td><button disabled={disabled} onClick={()=>onRerun(jobId,step.id)}>Rerun step</button></td></tr>)}</tbody>
  </table>
 </section>;
}
type Template={id:string;name:string;version:number;transform:boolean};
type PrintTemplate={id:string;name:string;version:number;editor:string;description:string};
type SpacerFitReport={outer_diameter_mm?:number;profile_width_mm?:number;profile_depth_mm?:number;nominal_bore_mm?:number;bore_diameter_mm?:number|null;target_bore_diameter_mm?:number;radial_wall_mm?:number|null;diametral_clearance_mm?:number;flange_diameter_mm?:number|null;flange_height_mm?:number;overall_envelope_mm?:number[];overall_height_mm?:number;profile_svg_sha256?:string;profile_step_sha256?:string;bore_check?:string;bore_section_count?:number;bore_end_openings_checked?:number;bore_diameter_spread_mm?:number;bore_axis_shift_mm?:number;bore_center_mm?:number[];bore_count?:number;bore_diameters_mm?:number[];bore_centers_mm?:number[][]};
export function spacerProfileHelp(profileSelected:boolean,stepSelected=false){
 const fit='Clearance is added to the nominal bore diameter. Check the fit with a test print.';
 if(stepSelected)return fit+' STEP/STP input must be a closed solid. The imported mesh is tessellated locally, scaled to the requested profile width and height, and checked for closed geometry. One to four circular through-bores that open at both ends and stay aligned across five Z sections are measured approximately from tessellation; each must match the requested bore. If bore geometry is ambiguous or changes between sections, bore fit remains unchecked; compare the source and use a test print. STEP profiles cannot be combined with an SVG profile or flange.';
 const profile=profileSelected
  ?' The SVG profile is scaled to the selected width and must have one closed outer contour and one to four circular bores matching nominal bore plus clearance, with at least 0.8 mm radial wall. SVG profiles cannot be combined with a flange.'
  :' Optional SVG profiles can have one closed outer contour and one to four circular bores matching nominal bore plus clearance, with at least 0.8 mm radial wall. An SVG profile cannot be combined with a flange.';
 return fit+profile;
}
export function tokenSummary(input?:unknown):string|null{
 if(!input||typeof input!=='object')return null;
 const report=input as Record<string,unknown>;
 if(typeof report.diameter_mm!=='number'||typeof report.body_thickness_mm!=='number'||
    typeof report.design_kind!=='string')return null;
 const design=report.design_kind==='image_relief'?'bounded grayscale image relief':
  report.design_kind==='licensed_font_inscription'?'licensed-font inscription':null;
 if(!design)return null;
 const font=typeof report.font_id==='string'&&typeof report.font_license==='string'
  ?` · ${report.font_id} (${report.font_license})`:'';
 return `P22 character token · ${report.diameter_mm.toFixed(1)} mm diameter · ${report.body_thickness_mm.toFixed(1)} mm body · ${design}${font}. Full character depth is not inferred.`;
}
export function spacerFitSummary(value:unknown){
 const report=value as Partial<SpacerFitReport>|null|undefined;
 if(report?.profile_step_sha256&&report.overall_envelope_mm?.length===3){
  if(report.bore_check==='measured_from_tessellation_at_five_sections'&&typeof report.bore_diameter_mm==='number'&&typeof report.radial_wall_mm==='number'){
   const boreCount=report.bore_count??1;
   const boreLabel=boreCount>1?`${boreCount} bores about ${report.bore_diameter_mm.toFixed(2)} mm each`:`bore ${report.bore_diameter_mm.toFixed(2)} mm`;
   return `STEP profile · ${report.overall_envelope_mm.map(value=>value.toFixed(2)).join(' × ')} mm · ${boreLabel} · sampled wall ${report.radial_wall_mm.toFixed(2)} mm · ${report.bore_section_count??5} Z sections and ${report.bore_end_openings_checked??2} end checks · tessellated estimate; use a test print · source ${report.profile_step_sha256.slice(0,16)}.`;
  }
  return `STEP profile · ${report.overall_envelope_mm.map(value=>value.toFixed(2)).join(' × ')} mm · source ${report.profile_step_sha256.slice(0,16)} · bore fit not checked from tessellation; compare the bore and use a test print.`;
 }
 if(!report||typeof report.bore_diameter_mm!=='number'||typeof report.nominal_bore_mm!=='number'||typeof report.radial_wall_mm!=='number'||typeof report.diametral_clearance_mm!=='number'||!report.overall_envelope_mm)return null;
 const bores=report.bore_count?`${report.bore_count} bores (${report.bore_centers_mm?.map(center=>center.map(value=>value.toFixed(1)).join(', ')).join('; ')} mm centers)`:`${report.bore_count??1} bore`;
 const profile=typeof report.profile_width_mm==='number'&&typeof report.profile_depth_mm==='number';
 const flange=typeof report.flange_diameter_mm==='number'?`${report.flange_diameter_mm.toFixed(1)} mm flange · ${report.flange_height_mm?.toFixed(1)} mm tall`:'no flange';
 const body=profile?`SVG profile ${report.profile_width_mm!.toFixed(1)} × ${report.profile_depth_mm!.toFixed(1)} mm`:`${report.outer_diameter_mm?.toFixed(1)} mm outer diameter`;
 return <p>Replacement spacer fit report · {body} · {bores} · {report.nominal_bore_mm.toFixed(2)} mm nominal bore → {report.bore_diameter_mm.toFixed(2)} mm measured bore (target {report.target_bore_diameter_mm?.toFixed(2)??(report.nominal_bore_mm+report.diametral_clearance_mm).toFixed(2)} mm) with {report.diametral_clearance_mm>=0?'+':''}{report.diametral_clearance_mm.toFixed(2)} mm diametral clearance · {report.radial_wall_mm.toFixed(2)} mm minimum radial wall · {flange} · overall {report.overall_envelope_mm.map(value=>value.toFixed(2)).join(' × ')} mm. Declared dimensions only; verify mating fit with a test print.</p>;
}
type FontChoice={id:string;name:string;family:string;license:string;source:string;weight:number};
export function validPhotoReliefSettings(widthMm:number,baseMm:number,reliefMm:number,resolution:number):boolean{
 return Number.isFinite(widthMm)&&widthMm>=20&&widthMm<=300&&Number.isFinite(baseMm)&&baseMm>=1&&baseMm<=10&&
  Number.isFinite(reliefMm)&&reliefMm>=0.4&&reliefMm<=20&&Number.isInteger(resolution)&&resolution>=32&&resolution<=96;
}
export function validPhotoOrnamentSettings(widthMm:number,baseMm:number,reliefMm:number,resolution:number):boolean{
 return Number.isFinite(widthMm)&&widthMm>=30&&widthMm<=200&&Number.isFinite(baseMm)&&baseMm>=1&&baseMm<=10&&
  Number.isFinite(reliefMm)&&reliefMm>=0.4&&reliefMm<=20&&Number.isInteger(resolution)&&resolution>=32&&resolution<=96;
}
export function validPhotoGenerationSettings(widthMm:number,baseWidthMm:number,baseHeightMm:number,seed:number,maxBaseWidthMm=130):boolean{
 return Number.isFinite(widthMm)&&widthMm>=30&&widthMm<=100&&Number.isFinite(baseWidthMm)&&baseWidthMm>=40&&
  baseWidthMm<=maxBaseWidthMm&&baseWidthMm>=widthMm*1.05&&Number.isFinite(baseHeightMm)&&baseHeightMm>=2&&
  baseHeightMm<=10&&Number.isInteger(seed)&&seed>=0&&seed<=2147483647;
}
export function validTokenSettings(diameter:number,height:number,rimHeight:number,rimWidth:number,hasImage:boolean,text:string):boolean{
 const label=text.trim();
 return Number.isFinite(diameter)&&diameter>=20&&diameter<=100&&Number.isFinite(height)&&height>=2&&height<=6&&
  Number.isFinite(rimHeight)&&rimHeight>=0.3&&rimHeight<=2&&Number.isFinite(rimWidth)&&rimWidth>=0.8&&rimWidth<=6&&
  height+rimHeight<=8&&((hasImage&&!label)||(!hasImage&&label.length>=1&&label.length<=24&&
   /[\p{L}\p{N}]/u.test(label)&&/^[\p{L}\p{N} ._-]+$/u.test(label)));
}
export function filterPrintTemplates(templates:PrintTemplate[],query:string,favorites:string[],favoritesOnly:boolean){
 const term=query.trim().toLowerCase();
 return templates.filter(t=>(t.id+' '+t.name+' '+t.description).toLowerCase().includes(term)
  &&(!favoritesOnly||favorites.includes('print:'+t.id)));
}
export function svgTemplateSettings(templateId:'X12'|'T27'|'T54',minimumFeatureWidthMm:number){
 if(templateId==='T54'&&(!Number.isFinite(minimumFeatureWidthMm)||minimumFeatureWidthMm<0.2||minimumFeatureWidthMm>10))
  throw Error('Minimum feature width must be between 0.2 and 10 mm');
 return {templateId,minimumFeatureWidthMm:templateId==='T54'?minimumFeatureWidthMm:null};
}
export type LineArtComposition='stencil'|'keychain'|'plaque'|'stamp';
export function lineArtCompositionSupportsBridges(composition:LineArtComposition):boolean{
 return composition==='stencil'||composition==='keychain';
}
export type EditableSvgContour={points:[number,number][];depth:number;parent:number|null};
export type EditableSvgPreview={width_mm:number;height_mm:number;contours:EditableSvgContour[]};
export function validLineArtSettings(widthMm:number,minimumFeatureWidthMm:number,composition:LineArtComposition):boolean{
 if(!Number.isFinite(widthMm)||widthMm<1||widthMm>500||!Number.isFinite(minimumFeatureWidthMm)||
    minimumFeatureWidthMm<0.2||minimumFeatureWidthMm>10)return false;
 if(composition==='stamp'&&(widthMm<10||widthMm>150))return false;
 const connector=Math.max(3,minimumFeatureWidthMm);
 return composition!=='keychain'||widthMm>=2*(2.5+connector)+2;
}
export function validStampSettings(widthMm:number,reliefMm:number,headThicknessMm:number,handleHeightMm:number):boolean{
 return Number.isFinite(widthMm)&&widthMm>=10&&widthMm<=150&&Number.isFinite(reliefMm)&&reliefMm>=0.2&&reliefMm<=2&&
  Number.isFinite(headThicknessMm)&&headThicknessMm>=3&&headThicknessMm<=10&&
  Number.isFinite(handleHeightMm)&&handleHeightMm>=8&&handleHeightMm<=40;
}
export function validEditableSvgSource(source:string):boolean{
 return source.length>0&&new TextEncoder().encode(source).byteLength<=256*1024;
}
export function validPlaqueSettings(baseThicknessMm:number,reliefHeightMm:number):boolean{
 return Number.isFinite(baseThicknessMm)&&baseThicknessMm>=0.8&&baseThicknessMm<=5&&
  Number.isFinite(reliefHeightMm)&&reliefHeightMm>=0.2&&reliefHeightMm<=5&&
  baseThicknessMm+reliefHeightMm<=10;
}
export function moveSvgContour(contours:EditableSvgContour[],index:number,deltaX:number,deltaY:number):EditableSvgContour[]{
 if(!Number.isInteger(index)||index<0||index>=contours.length||!Number.isFinite(deltaX)||!Number.isFinite(deltaY)||Math.abs(deltaX)>500||Math.abs(deltaY)>500)throw Error('Invalid SVG contour movement');
 return contours.map((contour,i)=>i===index?{...contour,points:contour.points.map(([x,y])=>[x+deltaX,y+deltaY] as [number,number])}:contour);
}
export function moveSvgContourPoint(contours:EditableSvgContour[],contourIndex:number,pointIndex:number,x:number,y:number):EditableSvgContour[]{
 if(!Number.isInteger(contourIndex)||contourIndex<0||contourIndex>=contours.length||!Number.isInteger(pointIndex)||pointIndex<0||pointIndex>=contours[contourIndex].points.length||!Number.isFinite(x)||!Number.isFinite(y)||Math.abs(x)>1000||Math.abs(y)>1000)throw Error('Invalid SVG point position');
 return contours.map((contour,i)=>i===contourIndex?{...contour,points:contour.points.map((point,j)=>j===pointIndex?[x,y]:point)}:contour);
}
export function editableSvgSourceFromContours(contours:EditableSvgContour[]):string{
 if(contours.length<1||contours.length>16||contours.some(contour=>contour.points.length<3||contour.points.length>256))throw Error('SVG editor requires 1–16 contours with 3–256 points each');
 const points=contours.flatMap(contour=>contour.points);
 if(points.some(([x,y])=>!Number.isFinite(x)||!Number.isFinite(y)||Math.abs(x)>1000||Math.abs(y)>1000))throw Error('SVG editor coordinates exceed supported bounds');
 const minX=Math.min(...points.map(([x])=>x)),maxX=Math.max(...points.map(([x])=>x));
 const minY=Math.min(...points.map(([,y])=>y)),maxY=Math.max(...points.map(([,y])=>y));
 if(maxX-minX<0.000001||maxY-minY<0.000001)throw Error('SVG contours must have positive width and height');
 const polygonMarkup=contours.map(contour=>`<polygon points="${contour.points.map(([x,y])=>`${x.toFixed(6)},${y.toFixed(6)}`).join(' ')}"/>`).join('');
 return `<svg xmlns="http://www.w3.org/2000/svg" width="${(maxX-minX).toFixed(6)}" height="${(maxY-minY).toFixed(6)}" viewBox="${minX.toFixed(6)} ${minY.toFixed(6)} ${(maxX-minX).toFixed(6)} ${(maxY-minY).toFixed(6)}" fill-rule="evenodd">${polygonMarkup}</svg>`;
}
function editableContourPath(contour:EditableSvgContour):string{
 return contour.points.map(([x,y],index)=>`${index===0?'M':'L'} ${x} ${y}`).join(' ')+' Z';
}
type Schedule={id:string;enabled:boolean;interval_seconds:number;next_run:number};
type SavedRecipe={id:string;name:string;version:number};
type RecipeVersion={id:string;version:number;document:{schema_version:1;name:string;steps:unknown[]}};
const sections=['AI Studio','Image Studio','Model Workshop','Printing Studio','Automation Studio','Processing Center'] as const;
type Section=typeof sections[number];

function PrintFormatChoice({value,onChange}:{value:'stl'|'3mf';onChange:(v:'stl'|'3mf')=>void}){
 return <label>Output format<select value={value} onChange={e=>onChange(e.target.value as typeof value)}>
  <option value="stl">STL</option><option value="3mf">3MF</option></select></label>;
}

function FontChoiceSelect({value,onChange,fonts}:{value:string;onChange:(v:string)=>void;fonts:FontChoice[]}){
 return <label>Licensed font<select value={value} onChange={e=>onChange(e.target.value)}>
  {fonts.map(font=><option key={font.id} value={font.id}>{font.name} · {font.license}</option>)}
 </select><small>IBM Plex Sans supports accented Latin, Greek and Cyrillic glyphs when present. Unsupported glyphs are rejected without substitution.</small></label>;
}

export function validStudioTransform(scale:number,translation:number[]):boolean {
 return Number.isFinite(scale)&&scale>0&&scale<=1_000_000&&translation.length===3&&translation.every(v=>Number.isFinite(v)&&Math.abs(v)<=1_000_000);
}

export type BlenderOperation='quad_remesh'|'decimate'|'smooth'|'transform'|'uv_unwrap'|'cleanup';
export function blenderEngineParameters(operation:BlenderOperation,values:{targetFaces?:number;ratio?:number;factor?:number;iterations?:number;scale?:number;translation?:number[];mergeDistance?:number}):Record<string,number|number[]>{
 if(operation==='quad_remesh'){
  if(!Number.isInteger(values.targetFaces)||values.targetFaces!<4||values.targetFaces!>25_000)throw Error('Target faces must be between 4 and 25000');
  return {target_faces:values.targetFaces!};
 }
 if(operation==='decimate'){
  if(!Number.isFinite(values.ratio)||values.ratio!<0.01||values.ratio!>1)throw Error('Decimation ratio must be between 0.01 and 1');
  return {ratio:values.ratio!};
 }
 if(operation==='smooth'){
  if(!Number.isInteger(values.iterations)||values.iterations!<1||values.iterations!>10||!Number.isFinite(values.factor)||values.factor!< -1||values.factor!>1)throw Error('Smoothing settings are outside supported bounds');
  return {factor:values.factor!,iterations:values.iterations!};
 }
 if(operation==='transform'){
  if(!validStudioTransform(values.scale??NaN,values.translation??[]))throw Error('Transform settings are outside supported bounds');
  return {translation:values.translation!,rotation_radians:[0,0,0],scale:[values.scale!,values.scale!,values.scale!]};
 }
 if(operation==='cleanup'){
  if(!Number.isFinite(values.mergeDistance)||values.mergeDistance!<0||values.mergeDistance!>50)throw Error('Merge distance must be between 0 and 50');
  return {merge_distance:values.mergeDistance!};
 }
 return {island_margin:0.02};
}

export function StudioWorkspace(){
 const [section,setSection]=useState<Section>('AI Studio');
 const [token,setToken]=useState('');
 const [connected,setConnected]=useState(false);
 const [health,setHealth]=useState<Health|null>(null);
 const [jobs,setJobs]=useState<Job[]>([]);
 const [moreJobs,setMoreJobs]=useState(false);
 const [error,setError]=useState('');
 const [notice,setNotice]=useState('');
 const [busy,setBusy]=useState(false);
 const [query,setQuery]=useState('');
 const [formatFilter,setFormatFilter]=useState<'stl'|'obj'|'ply'|'glb'|'zip'>('stl');
 const [workflowSourceFormat,setWorkflowSourceFormat]=useState<'stl'|'obj'|'ply'>('stl');
 const [models,setModels]=useState<Model[]>([]);
 const [selected,setSelected]=useState('');
 const selectedModel=models.find(model=>model.id===Number(selected));
 const batchGroups=new Map<string,Job[]>();
 jobs.forEach(job=>{if(job.batch_id){const items=batchGroups.get(job.batch_id)??[];items.push(job);batchGroups.set(job.batch_id,items)}});
 const selectedIsStl=selectedModel?.format.toLowerCase()==='stl';
 const selectedIsPly=selectedModel?.format.toLowerCase()==='ply';
 const selectedIsObj=selectedModel?.format.toLowerCase()==='obj';
 const selectedIsGlbBatch=selectedModel?.format.toLowerCase()==='glb'||selectedModel?.format.toLowerCase()==='zip';
 const [scale,setScale]=useState(1);
 const [translation,setTranslation]=useState([0,0,0]);
 const [templates,setTemplates]=useState<Template[]>([]);
 const [printTemplates,setPrintTemplates]=useState<PrintTemplate[]>([]);
 const [fontChoices,setFontChoices]=useState<FontChoice[]>([
  {id:'aileron_regular',name:'Aileron Regular',family:'Aileron Regular',license:'CC0 1.0',source:'Pillow bundled subset',weight:400},
  {id:'ibm_plex_sans_regular',name:'IBM Plex Sans Regular',family:'IBM Plex Sans',license:'SIL OFL 1.1',source:'Bundled variable font',weight:400},
  {id:'ibm_plex_sans_medium',name:'IBM Plex Sans Medium',family:'IBM Plex Sans',license:'SIL OFL 1.1',source:'Bundled variable font',weight:500},
  {id:'ibm_plex_sans_semibold',name:'IBM Plex Sans SemiBold',family:'IBM Plex Sans',license:'SIL OFL 1.1',source:'Bundled variable font',weight:600},
  {id:'ibm_plex_sans_bold',name:'IBM Plex Sans Bold',family:'IBM Plex Sans',license:'SIL OFL 1.1',source:'Bundled variable font',weight:700},
 ]);
 const [printQuery,setPrintQuery]=useState('');
 const [favoritesOnly,setFavoritesOnly]=useState(false);
 const [templateQuery,setTemplateQuery]=useState('');
 const [templateId,setTemplateId]=useState('inspect_stl');
 const [favorites,setFavorites]=useState<string[]>(()=>{try{return typeof window==='undefined'?[]:JSON.parse(localStorage.getItem('meshory.templateFavorites')||'[]')}catch{return []}});
 const [custom,setCustom]=useState(false);
 const [visualWorkflow,setVisualWorkflow]=useState(true);
 const [batch,setBatch]=useState(false);
 const [batchModels,setBatchModels]=useState<string[]>([]);
 const [steps,setSteps]=useState('[\n  {"id":"scale", "operation":"transform_stl", "scale":2},\n  {"id":"inspect", "operation":"analyze_stl", "input":"scale"}\n]');
 const svgWorkflow=custom&&(()=>{try{return parseWorkflowSteps(steps)[0]?.operation==='svg_extrude'}catch{return false}})();
 const [imagePath,setImagePath]=useState('');
 const [logoPath,setLogoPath]=useState('');
 const [maskPath,setMaskPath]=useState('');
 const [editPrompt,setEditPrompt]=useState('');
 const [editNegative,setEditNegative]=useState('');
 const [editSeed,setEditSeed]=useState(0);
 const [editSteps,setEditSteps]=useState(20);
 const [styleStrength,setStyleStrength]=useState(0.65);
 const [imageOperation,setImageOperation]=useState<'resize'|'adjust'|'chroma_key'|'relief'|'photo_relief'|'wall_art'|'ornament'|'photo_bust'|'texture'|'lithophane'|'magnet'|'lightbox'|'layered_relief'|'multicolor_logo'|'remove_background'|'upscale'>('resize');
 const [photoBustWidth,setPhotoBustWidth]=useState(60);
 const [photoBustBaseWidth,setPhotoBustBaseWidth]=useState(72);
 const [photoBustBaseHeight,setPhotoBustBaseHeight]=useState(4);
 const [upscaleFactor,setUpscaleFactor]=useState<2|4>(2);
 const [imageWidth,setImageWidth]=useState(512);
 const [brightness,setBrightness]=useState(1);
 const [contrast,setContrast]=useState(1);
 const [saturation,setSaturation]=useState(1);
 const [keyColor,setKeyColor]=useState('#00ff00');
 const [tolerance,setTolerance]=useState(30);
 const [reliefWidth,setReliefWidth]=useState(100);
 const [baseMm,setBaseMm]=useState(2);
 const [reliefMm,setReliefMm]=useState(3);
 const [magnetDiameter,setMagnetDiameter]=useState(6);
 const [magnetDepth,setMagnetDepth]=useState(1.5);
 const [magnetCount,setMagnetCount]=useState(2);
 const [magnetText,setMagnetText]=useState('');
 const [lightboxBorderMm,setLightboxBorderMm]=useState(6);
 const [lightboxMountHoles,setLightboxMountHoles]=useState(false);
 const [lightboxHoleDiameter,setLightboxHoleDiameter]=useState(2.4);
 const [lightboxEnclosureDepth,setLightboxEnclosureDepth]=useState(0);
 const [lightboxEnclosureWall,setLightboxEnclosureWall]=useState(2.4);
 const [lightboxCableWidth,setLightboxCableWidth]=useState(0);
 const [lightboxCableHeight,setLightboxCableHeight]=useState(0);
 const [lightboxStripWidth,setLightboxStripWidth]=useState(0);
 const [lightboxStripThickness,setLightboxStripThickness]=useState(0);
 const [lightboxAccessWidth,setLightboxAccessWidth]=useState(0);
 const [lightboxAccessHeight,setLightboxAccessHeight]=useState(0);
 const [reliefPalette,setReliefPalette]=useState(['#282828','#e65b3d','#f4d35e','#f6f1e8']);
 const [reliefLayerCount,setReliefLayerCount]=useState(3);
 const [reliefBaseColor,setReliefBaseColor]=useState('#303030');
 const [grid,setGrid]=useState(64);
 const [invert,setInvert]=useState(false);
 const [normalStrength,setNormalStrength]=useState(1);
 const [device,setDevice]=useState('cpu');
 const [resolution,setResolution]=useState(128);
 const [seed,setSeed]=useState(0);
 const [prompt,setPrompt]=useState('');
 const [negative,setNegative]=useState('');
 const [styleProfiles,setStyleProfiles]=useState<GenerationStyleProfile[]>([]);
 const [styleProfileId,setStyleProfileId]=useState('');
 const [styleProfileName,setStyleProfileName]=useState('');
 const [stylePromptSuffix,setStylePromptSuffix]=useState('');
 const [styleNegativeSuffix,setStyleNegativeSuffix]=useState('');
 const [styleProfileBusy,setStyleProfileBusy]=useState(false);
 const [textSeed,setTextSeed]=useState(0);
 const [textWidth,setTextWidth]=useState(512);
 const [textHeight,setTextHeight]=useState(512);
 const [textSteps,setTextSteps]=useState(20);
 const [checkpoint,setCheckpoint]=useState('');
 const [printUnits,setPrintUnits]=useState(1);
 const [printFormat,setPrintFormat]=useState<'stl'|'3mf'>('stl');
 const [iterations,setIterations]=useState(1);
 const [strength,setStrength]=useState(0.25);
 const [cellSize,setCellSize]=useState(0.5);
 const [targetTriangles,setTargetTriangles]=useState(1000);
 const [segmentationAngle,setSegmentationAngle]=useState<number|null>(null);
 const [targetQuads,setTargetQuads]=useState(1000);
 const [maxSurfaceDeviation,setMaxSurfaceDeviation]=useState(0);
 const [remesher,setRemesher]=useState<'autoremesher'|'instant_meshes'|'blender'>('autoremesher');
 const selectedMeshEngine=health?.mesh_engines?.find(engine=>engine.id===remesher);
 const [blenderOperation,setBlenderOperation]=useState<BlenderOperation>('quad_remesh');
 const [mergeDistance,setMergeDistance]=useState(0.001);
 const [decimateRatio,setDecimateRatio]=useState(0.5);
 const [compressionLevel,setCompressionLevel]=useState(6);
 const [compactGlbJson,setCompactGlbJson]=useState(false);
 const [optimizeGlbGeometry,setOptimizeGlbGeometry]=useState(false);
 const [simplifyGlbGeometry,setSimplifyGlbGeometry]=useState(false);
 const [glbSurfaceDeviation,setGlbSurfaceDeviation]=useState(0.25);
 const [shape,setShape]=useState<'plate'|'disc'|'coaster'|'token'|'phone_stand'|'nameplate'|'text_3d'|'keychain'|'spacer'|'decorative_insert'|'multicolor_sign'|'gridfinity'|'trophy'|'dice_tray'>('plate');
 const [trophyHandles,setTrophyHandles]=useState(false);
 const [trophyHandleProjection,setTrophyHandleProjection]=useState(14);
 const [trophyHandleTube,setTrophyHandleTube]=useState(4);
 const [trophyInscription,setTrophyInscription]=useState('');
 const [trophyInscriptionStyle,setTrophyInscriptionStyle]=useState<'raised'|'recessed'>('raised');
 const [trophyInscriptionHeight,setTrophyInscriptionHeight]=useState(0.6);
 const [gridCellsX,setGridCellsX]=useState(1);
 const [gridCellsY,setGridCellsY]=useState(1);
 const [gridHeightUnits,setGridHeightUnits]=useState(3);
 const [gridClearance,setGridClearance]=useState(0.25);
 const [gridCompartmentsX,setGridCompartmentsX]=useState(1);
 const [gridCompartmentsY,setGridCompartmentsY]=useState(1);
 const [gridWallMm,setGridWallMm]=useState(1.2);
 const [gridFloorMm,setGridFloorMm]=useState(0.8);
 const [gridStackingLip,setGridStackingLip]=useState(false);
 const [gridScrewHoles,setGridScrewHoles]=useState(false);
 const [diceTrayColumns,setDiceTrayColumns]=useState(2);
 const [diceTrayRows,setDiceTrayRows]=useState(2);
 const [diceTrayTheme,setDiceTrayTheme]=useState<'plain'|'brick'|'rune'|'panel'|'chevron'|'scales'|'wave'|'rivets'|'prompt'>('plain');
 const [diceTrayThemePrompt,setDiceTrayThemePrompt]=useState('');
 const [diceTrayWall,setDiceTrayWall]=useState(2);
 const [diceTrayFloor,setDiceTrayFloor]=useState(2);
 const [diceTrayText,setDiceTrayText]=useState('');
 const [diceTrayTextHeight,setDiceTrayTextHeight]=useState(0.8);
 const [diceTrayTextStyle,setDiceTrayTextStyle]=useState<'raised'|'recessed'>('raised');
 const [width,setWidth]=useState(40);
 const [depth,setDepth]=useState(25);
 const [height,setHeight]=useState(3);
 const [diameter,setDiameter]=useState(30);
 const [hole,setHole]=useState(0);
 const [coasterRimHeight,setCoasterRimHeight]=useState(1.2);
 const [coasterRimWidth,setCoasterRimWidth]=useState(2.5);
 const [coasterArtPath,setCoasterArtPath]=useState('');
 const [coasterArtRelief,setCoasterArtRelief]=useState(1);
 const [tokenArtPath,setTokenArtPath]=useState('');
 const [tokenArtRelief,setTokenArtRelief]=useState(1);
 const [keychainArtPath,setKeychainArtPath]=useState('');
 const [keychainArtRelief,setKeychainArtRelief]=useState(1);
 const [keyHole,setKeyHole]=useState(4);
 const [keyEdge,setKeyEdge]=useState(2);
 const [outerDiameter,setOuterDiameter]=useState(12);
 const [spacerProfileSvgPath,setSpacerProfileSvgPath]=useState('');
 const [spacerProfileStepPath,setSpacerProfileStepPath]=useState('');
 const [spacerProfileStepAxis,setSpacerProfileStepAxis]=useState<'automatic'|'x'|'y'|'z'>('automatic');
 const [spacerFlangeDiameter,setSpacerFlangeDiameter]=useState(0);
 const [spacerFlangeHeight,setSpacerFlangeHeight]=useState(2);
 const [nominalBore,setNominalBore]=useState(6);
 const [clearance,setClearance]=useState(0.2);
 const [insertClearance,setInsertClearance]=useState(0.3);
 const [insertBase,setInsertBase]=useState(2);
 const [insertRelief,setInsertRelief]=useState(1);
 const [insertPattern,setInsertPattern]=useState<'diamond'|'ribs'>('diamond');
 const [insertRepeats,setInsertRepeats]=useState(4);
 const [slot,setSlot]=useState(12);
 const [standBase,setStandBase]=useState(4);
 const [checkStandDevice,setCheckStandDevice]=useState(false);
 const [standDeviceWidth,setStandDeviceWidth]=useState(74);
 const [standDeviceThickness,setStandDeviceThickness]=useState(11);
 const [standFitClearance,setStandFitClearance]=useState(0.4);
 const [standCableChannel,setStandCableChannel]=useState(false);
 const [standCableWidth,setStandCableWidth]=useState(12);
 const [wall,setWall]=useState(4);
 const [lip,setLip]=useState(10);
 const [tilt,setTilt]=useState(15);
 const [plateText,setPlateText]=useState('Name');
 const [primitiveText,setPrimitiveText]=useState('');
 const [printFont,setPrintFont]=useState('aileron_regular');
 const [primitiveTextHeight,setPrimitiveTextHeight]=useState(0.8);
 const [primitiveTextStyle,setPrimitiveTextStyle]=useState<'raised'|'recessed'>('raised');
 const [plateBase,setPlateBase]=useState(2);
 const [plateRelief,setPlateRelief]=useState(1);
 const [signText,setSignText]=useState('MAKE THINGS');
 const [signBase,setSignBase]=useState(2);
 const [signRelief,setSignRelief]=useState(1);
 const [signBaseColor,setSignBaseColor]=useState('#25324a');
 const [signTextColor,setSignTextColor]=useState('#f3c969');
 const [plateRecessed,setPlateRecessed]=useState(false);
 const [svgPath,setSvgPath]=useState('');
 const [svgSource,setSvgSource]=useState('');
 const [svgSourceEdited,setSvgSourceEdited]=useState(false);
 const [svgContourPreview,setSvgContourPreview]=useState<EditableSvgPreview|null>(null);
 const [svgContourPreviewSource,setSvgContourPreviewSource]=useState('');
 const [svgContourPreviewWidth,setSvgContourPreviewWidth]=useState(0);
 const [activeSvgContour,setActiveSvgContour]=useState(0);
 const [activeSvgPoint,setActiveSvgPoint]=useState(0);
 const [svgContourDeltaX,setSvgContourDeltaX]=useState(0);
 const [svgContourDeltaY,setSvgContourDeltaY]=useState(0);
 const [svgPointX,setSvgPointX]=useState(0);
 const [svgPointY,setSvgPointY]=useState(0);
 const [plaqueBaseThickness,setPlaqueBaseThickness]=useState(1.6);
 const [stampHeadThickness,setStampHeadThickness]=useState(4);
 const [stampHandleHeight,setStampHandleHeight]=useState(18);
 const [workflowSvgPath,setWorkflowSvgPath]=useState('');
 const [rasterPath,setRasterPath]=useState('');
 const [rasterThreshold,setRasterThreshold]=useState(128);
 const [rasterMinArea,setRasterMinArea]=useState(4);
 const [rasterSimplify,setRasterSimplify]=useState(1);
 const [rasterBridgeEnabled,setRasterBridgeEnabled]=useState(false);
 const [rasterBridgeWidth,setRasterBridgeWidth]=useState(2);
 const [svgWidth,setSvgWidth]=useState(60);
 const [svgHeight,setSvgHeight]=useState(3);
 const [bridgeEnabled,setBridgeEnabled]=useState(false);
 const [bridgeWidth,setBridgeWidth]=useState(2);
 const [printTemplateId,setPrintTemplateId]=useState<'X12'|'T27'|'T54'>('X12');
 const [minimumFeatureWidth,setMinimumFeatureWidth]=useState(0.8);
 const [lineArtComposition,setLineArtComposition]=useState<LineArtComposition>('stencil');
 const [cutter,setCutter]=useState(false);
 const [cutterWall,setCutterWall]=useState(1.5);
 const [cutterTip,setCutterTip]=useState(0.5);
 const [layered,setLayered]=useState(false);
 const [baseColor,setBaseColor]=useState('#334455');
 const [topColor,setTopColor]=useState('#e0a040');
 const [topHeight,setTopHeight]=useState(1);
 const [schedules,setSchedules]=useState<Schedule[]>([]);
 const [intervalSeconds,setIntervalSeconds]=useState(3600);
 const [recipes,setRecipes]=useState<SavedRecipe[]>([]);
 const [recipeId,setRecipeId]=useState('');
 const [recipeVersion,setRecipeVersion]=useState(1);
 const [recipeName,setRecipeName]=useState('My workflow');
 const [recipeJson,setRecipeJson]=useState('');

 async function refreshRecipes(){
  const result=await invoke<{recipes:SavedRecipe[]}>('studio_recipes',{token,action:'list'});
  setRecipes(result.recipes);
 }
 useEffect(()=>{if(connected&&section==='Automation Studio')void refreshRecipes().catch(e=>setError(String(e)));},
  [connected,section,token]);
 async function loadRecipe(){
  if(!recipeId)return;
  setBusy(true);setError('');try{
   const result=await invoke<RecipeVersion>('studio_recipes',{token,action:'get',recipeId,version:recipeVersion});
   const doc=parseRecipeDocument(JSON.stringify(result.document));
   setRecipeName(doc.name);setSteps(JSON.stringify(doc.steps,null,2));setCustom(true);
   setRecipeJson(JSON.stringify(doc,null,2));setNotice('Workflow version loaded');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 function currentRecipe(){
  return parseRecipeDocument(JSON.stringify({schema_version:1,name:recipeName,steps:parseWorkflowSteps(steps)}));
 }
 async function saveRecipe(newVersion:boolean){
  let document;try{document=currentRecipe()}catch(e){setError(String(e));return}
  setBusy(true);setError('');try{
   const result=await invoke<RecipeVersion>('studio_recipes',{token,action:newVersion?'version':'create',
    recipeId:newVersion?recipeId:null,document});
   setRecipeId(result.id);setRecipeVersion(result.version);setRecipeJson(JSON.stringify(document,null,2));
   await refreshRecipes();setNotice('Workflow recipe saved');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 function importRecipe(){
  try{
   const doc=parseRecipeDocument(recipeJson);setRecipeName(doc.name);setSteps(JSON.stringify(doc.steps,null,2));
   setRecipeId('');setRecipeVersion(1);setCustom(true);setNotice('Recipe JSON loaded into the editor');setError('');
  }catch(e){setError(String(e))}
 }

 async function refreshSchedules(){
  const result=await invoke<{schedules:Schedule[]}>('studio_schedules',{token,action:'list'});
  setSchedules(result.schedules);
 }
 useEffect(()=>{if(connected&&section==='Automation Studio')void refreshSchedules().catch(e=>setError(String(e)));},
  [connected,section,token]);
 async function scheduleWorkflow(){
  if(!connected||!selected||!Number.isInteger(intervalSeconds)||intervalSeconds<60||intervalSeconds>86400)return;
  let parsed;try{parsed=parseWorkflowSteps(steps)}catch(e){setError(String(e));return}
  if(!confirm('Copy this model to the local service and schedule recurring runs while it is active?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_schedules',{token,action:'create',assetId:Number(selected),steps:parsed,intervalSeconds});
   await refreshSchedules();
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function changeSchedule(id:string,action:'pause'|'resume'|'delete'){
  if(action==='delete'&&!confirm('Delete this recurring schedule? Existing jobs will remain.'))return;
  setBusy(true);setError('');try{
   await invoke('studio_schedules',{token,action,scheduleId:id});await refreshSchedules();
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }

 useEffect(()=>{
  let live=true;
  void invoke<GenerationStyleProfile[]>('studio_style_profiles',{action:'list',profile:null})
   .then(profiles=>{if(live)setStyleProfiles(profiles)})
   .catch(e=>{if(live)setError(String(e))});
  return()=>{live=false};
 },[]);
 async function refreshJobs(){
  const result=await invoke<{jobs:Job[]}>('studio_status',{token,listJobs:true});
  setJobs(result.jobs);setMoreJobs(result.jobs.length===25);
 }
 async function loadMoreJobs(){try{
  const result=await invoke<{jobs:Job[]}>('studio_status',{token,listJobs:true,offset:jobs.length});
  setJobs(old=>[...old,...result.jobs.filter(j=>!old.some(v=>v.id===j.id))]);setMoreJobs(result.jobs.length===25);
 }catch(e){setError(String(e))}}
 useEffect(()=>{
  if(!connected)return;
  let live=true,busyPoll=false;
  const poll=async()=>{if(busyPoll)return;busyPoll=true;try{
   const result=await invoke<{jobs:Job[]}>('studio_status',{token,listJobs:true});
   if(live)setJobs(result.jobs);
  }catch(e){if(live)setError(String(e))}finally{busyPoll=false}};
  void poll();const timer=setInterval(()=>void poll(),3000);
  return()=>{live=false;clearInterval(timer)};
 },[connected,token]);
 useEffect(()=>{if(!connected){setTemplates([]);return}let live=true;
  void invoke<{templates:Template[];print_templates:PrintTemplate[];fonts?:FontChoice[]}>('studio_templates',{token}).then(v=>{if(live){setTemplates(v.templates);setPrintTemplates(v.print_templates??[]);if(v.fonts?.length)setFontChoices(v.fonts)}}).catch(e=>{if(live)setError(String(e))});
  return()=>{live=false};
 },[connected,token]);

 async function connect(){setBusy(true);setError('');try{
  const h=await invoke<Health>('studio_status',{token,listJobs:false});
  if(h.api_version!==1||!h.worker_ready)throw Error('Studio worker is not ready');
  setHealth(h);setCheckpoint(h.text_image_checkpoint||h.text_image_checkpoints?.[0]||'');setConnected(true);
 }catch(e){setError(String(e))}finally{setBusy(false)}}
 async function search(){setBusy(true);setError('');try{
  const format=section==='Automation Studio'?(custom?workflowSourceFormat:'stl'):formatFilter;
  const result=await invoke<{models:Model[]}>('search_library',{offset:0,pageSize:200,filters:{query,format,availability:'available',archives:format==='zip'?'all':'hide'}});
  setModels(result.models);setSelected('');if(!(section==='Automation Studio'&&batch))setBatchModels([]);
 }catch(e){setError(String(e))}finally{setBusy(false)}}
 async function submit(operation:'analyze_stl'|'transform_stl'){
  if(!connected||!selected||!selectedIsStl||!validStudioTransform(scale,translation))return;
  if(!confirm('Send a copy of this model to the local Studio service? The original will remain unchanged.'))return;
  setBusy(true);setError('');try{
   await invoke('studio_submit',{token,assetId:Number(selected),operation,scale:operation==='analyze_stl'?1:scale,translation:operation==='analyze_stl'?[0,0,0]:translation});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function runWorkflow(){
  if(!connected||!selected||!workflowSourceMatches(custom,selectedModel?.format,workflowSourceFormat))return;
  let customSteps:unknown;
  try{if(custom)customSteps=parseWorkflowSteps(steps)}catch(e){setError('Invalid workflow JSON: '+String(e));return}
  const selectedTemplate=templates.find(t=>t.id===templateId);
  if(!custom&&!selectedTemplate)return;
  const transform=custom||selectedTemplate?.transform;
  if(!custom&&transform&&!validStudioTransform(scale,translation)){setError('Invalid transform parameters');return}
  if(!confirm('Send a copy of this model to the local Studio service and run the workflow?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_submit',{token,assetId:Number(selected),operation:transform?'transform_stl':'analyze_stl',
    scale:custom||!transform?1:scale,translation:custom||!transform?[0,0,0]:translation,
    templateId:custom?null:templateId,steps:custom?customSteps:null});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function runSvgWorkflow(){
  if(!connected||!workflowSvgPath)return;
  let parsed;
  try{parsed=parseWorkflowSteps(steps);if(parsed[0]?.operation!=='svg_extrude')throw Error('SVG extrusion must be the first workflow step')}catch(e){setError('Invalid SVG workflow: '+String(e));return}
  if(!confirm('Send a copy of this SVG to the local Studio service and run the workflow?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_submit_svg_workflow',{token,svgPath:workflowSvgPath,steps:parsed});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function runBatch(){
  if(!connected||!batchModels.length||batchModels.length>32)return;
  let parsed;try{parsed=parseWorkflowSteps(steps)}catch(e){setError('Invalid workflow: '+String(e));return}
  if(!confirm(`Send copies of ${batchModels.length} models to the local worker as one batch?`))return;
  setBusy(true);setError('');try{
   await invoke('studio_submit_batch',{token,assetIds:batchModels.map(Number),steps:parsed});
   setBatchModels([]);await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function inspectPrint(){
  if(!connected||!selected||!selectedIsStl||!validStudioTransform(printUnits,[0,0,0]))return;
  if(!confirm('Send a copy of this model to the local worker for print checks?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_submit',{token,assetId:Number(selected),operation:'inspect_print',scale:printUnits,translation:[0,0,0]});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function runMeshEngine(){
  if(!connected||!selected||!selectedIsStl||!health?.mesh_engines?.some(e=>e.status==='available'&&e.id===remesher))return;
  if(!Number.isFinite(maxSurfaceDeviation)||maxSurfaceDeviation<0||maxSurfaceDeviation>1_000_000)return;
  if((remesher!=='blender'||blenderOperation==='quad_remesh')&&(!Number.isInteger(targetQuads)||targetQuads<4||targetQuads>25_000))return;
  if(remesher==='blender'&&blenderOperation==='decimate'&&(!Number.isFinite(decimateRatio)||decimateRatio<0.01||decimateRatio>1))return;
  if(!confirm('Send a copy of this model to the selected optional mesh engine? The source remains unchanged.'))return;
  setBusy(true);setError('');try{
   const engineParameters=blenderEngineParameters(blenderOperation,{targetFaces:targetQuads,ratio:decimateRatio,
    factor:strength,iterations,scale,translation,mergeDistance});
   await invoke('studio_submit',{token,assetId:Number(selected),operation:remesher==='blender'?'blender_mesh':'quad_remesh',scale:1,translation:[0,0,0],
    meshOptions:remesher==='blender'?{engine_operation:blenderOperation,engine_parameters:engineParameters,max_surface_deviation:maxSurfaceDeviation||null}:{remesher,target_quads:targetQuads,max_surface_deviation:maxSurfaceDeviation||null}});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function editMesh(operation:'smooth_stl'|'fill_triangle_holes'|'cluster_stl'|'orient_stl'|'compress_stl'|'compress_glb_batch'|'stl_to_obj'|'obj_to_stl'|'stl_to_ply'|'ply_to_stl'|'obj_to_ply'|'ply_to_obj'|'simplify_stl'|'split_stl'){
  const sourceAllowed=operation==='split_stl'?segmentationSourceSupported(selectedModel?.format):
   operation==='compress_glb_batch'?selectedIsGlbBatch:
   operation==='ply_to_stl'||operation==='ply_to_obj'?selectedIsPly:
   operation==='obj_to_stl'||operation==='obj_to_ply'?selectedIsObj:selectedIsStl;
  if(!connected||!selected||!sourceAllowed)return;
  if(operation==='smooth_stl'&&(!Number.isInteger(iterations)||iterations<1||iterations>10||!Number.isFinite(strength)||strength<=0||strength>1))return;
  if(operation==='cluster_stl'&&(!Number.isFinite(cellSize)||cellSize<0.000001||cellSize>1_000_000))return;
  if(operation==='simplify_stl'&&(!Number.isInteger(targetTriangles)||targetTriangles<1||targetTriangles>49_999))return;
  if(operation==='compress_glb_batch'&&simplifyGlbGeometry&&(!Number.isFinite(glbSurfaceDeviation)||glbSurfaceDeviation<0.000001||glbSurfaceDeviation>1000))return;
  if(operation==='split_stl'&&segmentationAngle!==null&&(!Number.isFinite(segmentationAngle)||segmentationAngle<1||segmentationAngle>90))return;
  if(!confirm('Send a copy of this model to the local worker for editing?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_submit',{token,assetId:Number(selected),operation,scale:1,translation:[0,0,0],
    editOptions:operation==='smooth_stl'?{iterations,strength}:operation==='cluster_stl'?{iterations:1,strength:0.25,cell_size:cellSize}:operation==='simplify_stl'?{iterations:1,strength:0.25,target_triangles:targetTriangles}:operation==='compress_glb_batch'?{iterations:1,strength:0.25,compression_level:compressionLevel,compact_glb_json:compactGlbJson,optimize_geometry:optimizeGlbGeometry,simplify_geometry:simplifyGlbGeometry,max_surface_deviation:simplifyGlbGeometry?glbSurfaceDeviation:null}:operation==='split_stl'&&segmentationAngle!==null?{iterations:1,strength:0.25,segmentation_angle_degrees:segmentationAngle}:null});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function createPrint(){
  if(!connected)return;
   const materials=layered?{base_color:baseColor,top_color:topColor,top_height:topHeight}:undefined;
   const recipe=shape==='token'?{shape,diameter,height,rim_height:coasterRimHeight,rim_width:coasterRimWidth,
     art_relief:tokenArtRelief,
     ...(primitiveText.trim()?{text:primitiveText,font:printFont,text_height:primitiveTextHeight,text_style:primitiveTextStyle}:{})}:
    shape==='coaster'?{shape,diameter,height,rim_height:coasterRimHeight,rim_width:coasterRimWidth,
     art_relief:coasterArtRelief,
     ...(primitiveText.trim()?{text:primitiveText,font:printFont,text_height:primitiveTextHeight,text_style:primitiveTextStyle}:{})}:
    shape==='decorative_insert'?{shape,opening_width:width,opening_depth:depth,clearance:insertClearance,base:insertBase,relief:insertRelief,pattern:insertPattern,repeats:insertRepeats}:
    shape==='spacer'?{shape,outer_diameter:outerDiameter,nominal_bore:nominalBore,clearance,height,
     flange_diameter:spacerFlangeDiameter,flange_height:spacerFlangeHeight,
     ...(spacerProfileStepPath?{profile_step_axis:spacerProfileStepAxis}:{})}:
    shape==='gridfinity'?{shape,cells_x:gridCellsX,cells_y:gridCellsY,height_units:gridHeightUnits,
     xy_clearance_mm:gridClearance,compartments_x:gridCompartmentsX,compartments_y:gridCompartmentsY,
     wall_mm:gridWallMm,floor_mm:gridFloorMm,include_stacking_lip:gridStackingLip,
     include_screw_holes:gridScrewHoles}:
    shape==='dice_tray'?{shape,width,depth,height,floor_mm:diceTrayFloor,wall_mm:diceTrayWall,
     compartments_x:diceTrayColumns,compartments_y:diceTrayRows,
     theme:diceTrayTheme==='prompt'?'plain':diceTrayTheme,
     ...(diceTrayTheme==='prompt'?{theme_prompt:diceTrayThemePrompt}:{ }),
     ...(diceTrayText.trim()?{text:diceTrayText,font:printFont,text_height:diceTrayTextHeight,
      text_style:diceTrayTextStyle}:{})}:
    shape==='trophy'?{shape,handles:trophyHandles,handle_projection:trophyHandleProjection,
     handle_tube_diameter:trophyHandleTube,inscription:trophyInscription,
     inscription_style:trophyInscriptionStyle,inscription_height:trophyInscriptionHeight,
     ...(trophyInscription?{inscription_font:printFont}:{})}:
    shape==='keychain'?{shape,width,depth,height,hole_diameter:keyHole,edge:keyEdge,art_relief:keychainArtRelief,
     ...(primitiveText.trim()?{text:primitiveText,font:printFont,text_height:primitiveTextHeight,text_style:primitiveTextStyle}:{})}:
    shape==='multicolor_sign'?{shape,text:signText,width,depth,base:signBase,relief:signRelief,base_color:signBaseColor,text_color:signTextColor,font:printFont}:
    shape==='text_3d'?{shape,text:plateText,width,depth,base:plateBase,relief:plateRelief,font:printFont}:
    shape==='nameplate'?{shape,text:plateText,width,depth,base:plateBase,relief:plateRelief,recessed:plateRecessed,font:printFont}:
    shape==='phone_stand'?{shape,width,depth,height,slot,base:standBase,wall,lip,tilt,
     ...(standCableChannel?{cable_channel_width:standCableWidth}:{}),
     ...(checkStandDevice?{device_width:standDeviceWidth,device_thickness:standDeviceThickness,fit_clearance:standFitClearance}:{})}:
    shape==='plate'?{shape,width,depth,height,materials}:{shape,diameter,height,hole_diameter:hole,materials};
  setBusy(true);setError('');try{
   await invoke('studio_create_print',{token,recipe,outputFormat:shape==='multicolor_sign'?'3mf':(shape==='plate'||shape==='disc')&&layered?'3mf':printFormat,
    imagePath:shape==='token'&&tokenArtPath?tokenArtPath:shape==='coaster'&&coasterArtPath?coasterArtPath:shape==='keychain'&&keychainArtPath?keychainArtPath:null,
    profileSvgPath:shape==='spacer'&&spacerProfileSvgPath?spacerProfileSvgPath:null,
    profileStepPath:shape==='spacer'&&spacerProfileStepPath?spacerProfileStepPath:null});await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function chooseSvg(){
  try{
   const value=await open({multiple:false,filters:[{name:'SVG',extensions:['svg']}]});
   if(typeof value!=='string')return;
   setSvgPath(value);setSvgSourceEdited(false);
   setSvgSource(await invoke<string>('studio_read_svg',{svgPath:value}));setSvgContourPreview(null);setSvgContourPreviewSource('');
  }catch(e){setSvgPath('');setSvgSource('');setSvgSourceEdited(false);setError(String(e))}
 }
 async function previewSvgContours(){
  if(!connected||!svgSource||!validEditableSvgSource(svgSource))return;
  setBusy(true);setError('');try{
   const preview=await invoke<EditableSvgPreview>('studio_preview_svg',{token,svgSource,widthMm:svgWidth});
   setSvgContourPreview(preview);setSvgContourPreviewSource(svgSource);setSvgContourPreviewWidth(svgWidth);
   setActiveSvgContour(0);setActiveSvgPoint(0);setSvgPointX(preview.contours[0]?.points[0]?.[0]??0);setSvgPointY(preview.contours[0]?.points[0]?.[1]??0);
  }catch(e){setSvgContourPreview(null);setError(String(e))}finally{setBusy(false)}
 }
 function applySvgContourEdit(update:EditableSvgContour[]|(()=>EditableSvgContour[])){
  try{
   const next=typeof update==='function'?update():update;
   const source=editableSvgSourceFromContours(next);
   if(!validEditableSvgSource(source))throw Error('Edited SVG source must stay within 256 KiB');
   setSvgSource(source);setSvgSourceEdited(true);setSvgContourPreview(null);setSvgContourPreviewSource('');setError('');
  }catch(e){setError(String(e))}
 }
 async function extrudeSvg(){
  const bridgeAllowed=!cutter&&(printTemplateId!=='T54'||lineArtCompositionSupportsBridges(lineArtComposition));
  if(!connected||!svgPath||!Number.isFinite(svgWidth)||svgWidth<1||svgWidth>500||!Number.isFinite(svgHeight)||svgHeight<0.1||svgHeight>100||
   (bridgeAllowed&&bridgeEnabled&&(!Number.isFinite(bridgeWidth)||bridgeWidth<0.6||bridgeWidth>10))||
   (printTemplateId==='T54'&&(!validLineArtSettings(svgWidth,minimumFeatureWidth,lineArtComposition)||
    (bridgeAllowed&&bridgeEnabled&&bridgeWidth<minimumFeatureWidth)||(svgSourceEdited&&!validEditableSvgSource(svgSource))||
    (lineArtComposition==='plaque'&&!validPlaqueSettings(plaqueBaseThickness,svgHeight))||
    (lineArtComposition==='stamp'&&!validStampSettings(svgWidth,svgHeight,stampHeadThickness,stampHandleHeight)))))return;
  if(cutter&&(svgWidth>490||svgHeight<3||svgHeight>50||!Number.isFinite(cutterWall)||cutterWall<0.6||cutterWall>5||!Number.isFinite(cutterTip)||cutterTip<0.2||cutterTip>cutterWall))return;
  if(!confirm(lineArtComposition==='stamp'?'Create the mirrored stamp face and integrated handle? Inspect the completed mesh before printing.':svgSourceEdited?'Send the edited SVG source to the local worker for extrusion?':'Send a copy of this SVG to the local worker for extrusion?'))return;
  setBusy(true);setError('');try{
   const feature=svgTemplateSettings(cutter?'X12':printTemplateId,minimumFeatureWidth);
   await invoke('studio_extrude_svg',{token,svgPath,widthMm:svgWidth,heightMm:svgHeight,bridgeWidthMm:bridgeAllowed&&bridgeEnabled?bridgeWidth:0,
    templateId:feature.templateId,minimumFeatureWidthMm:feature.minimumFeatureWidthMm,
    composition:feature.templateId==='T54'?lineArtComposition:'stencil',
    svgSource:feature.templateId==='T54'&&svgSource?svgSource:null,
    plaqueBaseThicknessMm:feature.templateId==='T54'&&lineArtComposition==='plaque'?plaqueBaseThickness:1.6,
    stampHeadThicknessMm:feature.templateId==='T54'&&lineArtComposition==='stamp'?stampHeadThickness:4,
    stampHandleHeightMm:feature.templateId==='T54'&&lineArtComposition==='stamp'?stampHandleHeight:18,
    cutter:cutter?{wall_mm:cutterWall,tip_mm:cutterTip}:null,outputFormat:printFormat});await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function vectorizeRaster(){
  if(!connected||!rasterPath||!Number.isInteger(rasterThreshold)||rasterThreshold<1||rasterThreshold>254||
   !Number.isInteger(rasterMinArea)||rasterMinArea<1||rasterMinArea>10000||
   !Number.isFinite(rasterSimplify)||rasterSimplify<0||rasterSimplify>5)return;
  if(!confirm('Send a copy of this image to the local worker for vectorization?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_raster_vectorize',{token,imagePath:rasterPath,threshold:rasterThreshold,
    minAreaPx:rasterMinArea,simplifyPx:rasterSimplify});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function createRasterStencil(){
  const bridgeAllowed=printTemplateId!=='T54'||lineArtCompositionSupportsBridges(lineArtComposition);
  if(!connected||!rasterPath||!Number.isInteger(rasterThreshold)||rasterThreshold<1||rasterThreshold>254||
   !Number.isInteger(rasterMinArea)||rasterMinArea<1||rasterMinArea>10000||
   !Number.isFinite(rasterSimplify)||rasterSimplify<0||rasterSimplify>5||
   !Number.isFinite(svgWidth)||svgWidth<1||svgWidth>500||!Number.isFinite(svgHeight)||svgHeight<0.1||svgHeight>100||
   (bridgeAllowed&&rasterBridgeEnabled&&(!Number.isFinite(rasterBridgeWidth)||rasterBridgeWidth<0.6||rasterBridgeWidth>10))||
   (printTemplateId==='T54'&&(!validLineArtSettings(svgWidth,minimumFeatureWidth,lineArtComposition)||
    (bridgeAllowed&&rasterBridgeEnabled&&rasterBridgeWidth<minimumFeatureWidth)||
    (lineArtComposition==='plaque'&&!validPlaqueSettings(plaqueBaseThickness,svgHeight))||
    (lineArtComposition==='stamp'&&!validStampSettings(svgWidth,svgHeight,stampHeadThickness,stampHandleHeight)))))return;
  if(!confirm(printTemplateId==='T54'&&lineArtComposition==='plaque'?'Convert the line art to a raised plaque? Inspect the completed mesh before printing.':printTemplateId==='T54'&&lineArtComposition==='stamp'?'Convert the artwork to a mirrored hand stamp? Inspect the completed mesh before printing.':'Convert this image to a stencil mesh? Inspect the completed mesh before printing.'))return;
  setBusy(true);setError('');try{
   const feature=svgTemplateSettings(printTemplateId,minimumFeatureWidth);
   await invoke('studio_raster_stencil',{token,imagePath:rasterPath,threshold:rasterThreshold,
    minAreaPx:rasterMinArea,simplifyPx:rasterSimplify,widthMm:svgWidth,heightMm:svgHeight,
    bridgeMm:bridgeAllowed&&rasterBridgeEnabled?rasterBridgeWidth:0,templateId:feature.templateId,
    minimumFeatureWidthMm:feature.minimumFeatureWidthMm,
    composition:feature.templateId==='T54'?lineArtComposition:'stencil',
    plaqueBaseThicknessMm:feature.templateId==='T54'&&lineArtComposition==='plaque'?plaqueBaseThickness:1.6,
    stampHeadThicknessMm:feature.templateId==='T54'&&lineArtComposition==='stamp'?stampHeadThickness:4,
    stampHandleHeightMm:feature.templateId==='T54'&&lineArtComposition==='stamp'?stampHandleHeight:18,
    outputFormat:printFormat});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 function favorite(id:string){setFavorites(old=>{const next=old.includes(id)?old.filter(v=>v!==id):[...old,id];localStorage.setItem('meshory.templateFavorites',JSON.stringify(next));return next})}
 function openPrintTemplate(template:PrintTemplate){
  switch(template.editor){
   case 'image':setImageOperation('lithophane');setBaseMm(0.8);setReliefMm(1.6);setGrid(96);setInvert(true);setSection('Image Studio');return;
   case 'photo_relief':setImageOperation('photo_relief');setReliefWidth(120);setBaseMm(2);setReliefMm(3);setGrid(64);setInvert(false);setPrintFormat('3mf');setSection('Image Studio');return;
   case 'wall_art':setImageOperation('wall_art');setReliefWidth(120);setBaseMm(2);setReliefMm(4);setGrid(64);setInvert(false);setPrintFormat('3mf');setSection('Image Studio');return;
   case 'ornament':setImageOperation('ornament');setReliefWidth(80);setBaseMm(2);setReliefMm(3);setGrid(64);setInvert(false);setPrintFormat('3mf');setSection('Image Studio');return;
   case 'photo_bust':setImageOperation('photo_bust');setPhotoBustWidth(60);setPhotoBustBaseWidth(72);setPhotoBustBaseHeight(4);setSection('Image Studio');return;
   case 'magnet':setImageOperation('magnet');setReliefWidth(60);setBaseMm(2);setReliefMm(1.5);setGrid(96);setInvert(false);setSection('Image Studio');return;
   case 'lightbox':setImageOperation('lightbox');setReliefWidth(120);setBaseMm(1.2);setReliefMm(1.8);setLightboxBorderMm(6);setGrid(96);setInvert(true);setSection('Image Studio');return;
   case 'layered_relief':setImageOperation('layered_relief');setReliefWidth(120);setBaseMm(2);setReliefMm(1.2);setGrid(64);setInvert(false);setPrintFormat('3mf');setSection('Image Studio');return;
   case 'multicolor_logo':setImageOperation('multicolor_logo');setReliefWidth(120);setBaseMm(2);setReliefMm(1);setGrid(64);setInvert(false);setPrintFormat('3mf');setReliefLayerCount(3);setSection('Image Studio');return;
   case 'svg':setCutter(true);setSvgHeight(15);setSection('Printing Studio');return;
   case 'stencil':setPrintTemplateId('X12');setCutter(false);setSvgHeight(3);setBridgeEnabled(true);setBridgeWidth(2);setPrintFormat('3mf');setSection('Printing Studio');return;
   case 'line_art':setPrintTemplateId('T54');setCutter(false);setLineArtComposition('stencil');setSvgHeight(3);setBridgeEnabled(true);setBridgeWidth(2);setMinimumFeatureWidth(0.8);setPrintFormat('3mf');setSection('Printing Studio');return;
   case 'keychain':setShape('keychain');setWidth(35);setDepth(18);setHeight(3);break;
   case 'text':setShape('text_3d');setWidth(100);setDepth(30);break;
   case 'coaster':setShape('coaster');setDiameter(100);setHeight(4);setCoasterRimHeight(1.2);setCoasterRimWidth(2.5);break;
   case 'token':setShape('token');setDiameter(50);setHeight(3);setCoasterRimHeight(0.6);setCoasterRimWidth(1.5);setTokenArtPath('');setPrimitiveText('');break;
   case 'nameplate':setShape('nameplate');setWidth(100);setDepth(30);break;
   case 'multicolor_sign':setShape('multicolor_sign');setWidth(120);setDepth(40);setPrintFormat('3mf');break;
   case 'spacer':setShape('spacer');setHeight(8);break;
   case 'gridfinity':setShape('gridfinity');setPrintFormat('3mf');setGridCellsX(1);setGridCellsY(1);
    setGridHeightUnits(3);setGridClearance(0.25);setGridStackingLip(true);break;
   case 'dice_tray':setShape('dice_tray');setWidth(120);setDepth(90);setHeight(16);
    setDiceTrayColumns(2);setDiceTrayRows(2);setDiceTrayWall(2);setDiceTrayFloor(2);break;
   case 'phone_stand':setShape('phone_stand');setWidth(60);setDepth(80);setHeight(55);break;
   case 'trophy':setShape('trophy');setPrintFormat('3mf');setTrophyHandles(true);break;
   case 'decorative_insert':setShape('decorative_insert');setWidth(40);setDepth(30);break;
   default:return;
  }
  setLayered(false);setSection('Printing Studio');
 }
 async function action(id:string,action:'cancel'|'retry'|'resume'){
  setError('');try{await invoke('studio_job_action',{token,jobId:id,action});await refreshJobs()}catch(e){setError(String(e))}
 }
 async function rerunWorkflowStep(jobId:string,stepId:string){
  if(!connected||busy)return;
  if(!confirm(`Rerun workflow step “${stepId}” from its recorded input with the saved settings? This starts a new job and bypasses any conditional gate for that step.`))return;
  setBusy(true);setError('');try{
   await invoke('studio_rerun_workflow_step',{token,jobId,stepId});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function exportJob(id:string,importToLibrary:boolean,format:string,intermediate=false,artifactSha256?:string){try{
  setNotice('');setError('');
  const extension=format==='glb'||format==='3mf'||format==='png'||format==='zip'||format==='svg'||format==='obj'?format:'stl';
  const destination=await save({defaultPath:'studio-result.'+extension,filters:[{name:extension.toUpperCase(),extensions:[extension]}]});
  if(typeof destination==='string'){
   await invoke('studio_export',{token,jobId:id,destination,import:importToLibrary,intermediate,artifactSha256:artifactSha256??null});
   setNotice(importToLibrary?'Model saved and linked to its source in the library.':'Model copy saved.');
  }
 }catch(e){setError(String(e))}}
 async function generate(){
  if(!connected||!health?.generation_available||!imagePath||!Number.isInteger(seed)||seed<0||seed>2147483647)return;
  if(!confirm('Send the selected image to the local TripoSR worker for generation?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_generate',{token,imagePath,device,resolution,seed});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function processPhotoBust(templateId:'X08'|'P22'='X08',sourcePath=imagePath){
  if(!connected||!health?.generation_available||!sourcePath||
   !validPhotoGenerationSettings(photoBustWidth,photoBustBaseWidth,photoBustBaseHeight,seed,templateId==='P22'?100:130))return;
  const outputName=templateId==='P22'?'full 3D character token':'dimensioned photo bust';
  if(!confirm(`Send a copy of the selected image to the configured local TripoSR worker to create a ${outputName}?`))return;
  setBusy(true);setError('');try{
   await invoke('studio_generate_photo_bust',{token,imagePath:sourcePath,device,seed,widthMm:photoBustWidth,
    baseWidthMm:photoBustBaseWidth,baseHeightMm:photoBustBaseHeight,outputFormat:printFormat,templateId});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 function selectStyleProfile(id:string){
  setStyleProfileId(id);
  const profile=styleProfiles.find(item=>item.id===id);
  setStyleProfileName(profile?.name??'');
  setStylePromptSuffix(profile?.promptSuffix??'');
  setStyleNegativeSuffix(profile?.negativeSuffix??'');
 }
 async function saveStyleProfile(){
  const name=styleProfileName.trim();
  const profile:GenerationStyleProfile={id:styleProfileId||styleProfileIdentifier(name,styleProfiles),name,
   promptSuffix:stylePromptSuffix.trim(),negativeSuffix:styleNegativeSuffix.trim()};
  if(!validGenerationStyleProfile(profile))return;
  setStyleProfileBusy(true);setError('');try{
   const profiles=await invoke<GenerationStyleProfile[]>('studio_style_profiles',{action:'save',profile});
   setStyleProfiles(profiles);setStyleProfileId(profile.id);setStyleProfileName(profile.name);
   setStylePromptSuffix(profile.promptSuffix);setStyleNegativeSuffix(profile.negativeSuffix);
   setNotice(`Saved style profile “${profile.name}” in the local catalog.`);
  }catch(e){setError(String(e))}finally{setStyleProfileBusy(false)}
 }
 async function deleteStyleProfile(){
  const profile=styleProfiles.find(item=>item.id===styleProfileId);
  if(!profile||!confirm(`Delete saved style profile “${profile.name}”? Existing job recipes will keep their saved settings.`))return;
  setStyleProfileBusy(true);setError('');try{
   const profiles=await invoke<GenerationStyleProfile[]>('studio_style_profiles',{action:'delete',profile});
   setStyleProfiles(profiles);selectStyleProfile('');
   setNotice(`Deleted style profile “${profile.name}”.`);
  }catch(e){setError(String(e))}finally{setStyleProfileBusy(false)}
 }
 const styleProfileDraft:GenerationStyleProfile={id:styleProfileId||'style_draft',name:styleProfileName.trim(),
  promptSuffix:stylePromptSuffix.trim(),negativeSuffix:styleNegativeSuffix.trim()};
 const styleDraftHasText=!!(styleProfileDraft.promptSuffix||styleProfileDraft.negativeSuffix);
 const validStyleDraft=!styleDraftHasText||validGenerationStyleProfile(styleProfileDraft);
 const activeStyleProfile=styleDraftHasText&&validStyleDraft?styleProfileDraft:null;
 const styledText=composeTextStyleProfile(prompt,negative,activeStyleProfile);
 const validText=!!prompt.trim()&&styledText.prompt.length<=2048&&styledText.negative.length<=1024&&validStyleDraft&&
  Number.isInteger(textSeed)&&textSeed>=0&&textSeed<=2147483647&&
  [textWidth,textHeight].every(v=>Number.isInteger(v)&&v>=256&&v<=1024&&v%64===0)&&
  Number.isInteger(textSteps)&&textSteps>=1&&textSteps<=40;
 async function generateText(mesh:boolean){
  if(!connected||!health?.text_image_available||!validText)return;
  if(mesh&&!health.generation_available)return;
  if(!confirm(mesh?'Generate a local ComfyUI image and pass it to TripoSR to create a mesh?':'Send this prompt to the configured local ComfyUI server to generate an image?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_generate_text',{token,checkpoint,recipe:{prompt,negative,seed:textSeed,width:textWidth,height:textHeight,steps:textSteps},
    styleProfile:activeStyleProfile,
    mesh:mesh?{device,resolution,seed}:null});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 const validMagnet=imageOperation!=='magnet'||(Number.isFinite(reliefWidth)&&reliefWidth>=1&&reliefWidth<=150&&
  Number.isFinite(baseMm)&&baseMm>=1&&baseMm<=10&&Number.isFinite(reliefMm)&&reliefMm>=0.1&&reliefMm<=5&&
  Number.isFinite(magnetDiameter)&&magnetDiameter>=3&&magnetDiameter<=12&&Number.isFinite(magnetDepth)&&
  magnetDepth>=0.5&&magnetDepth<baseMm&&Number.isInteger(magnetCount)&&magnetCount>=1&&magnetCount<=4&&
  reliefWidth>=magnetCount*(magnetDiameter+4)&&(!magnetText.trim()||(magnetText.length<=24&&Number.isInteger(grid)&&grid>=24)));
 const validLightbox=imageOperation!=='lightbox'||(Number.isFinite(reliefWidth)&&reliefWidth>=80&&reliefWidth<=300&&
  Number.isFinite(baseMm)&&baseMm>=1&&baseMm<=10&&Number.isFinite(reliefMm)&&reliefMm>=0.2&&reliefMm<=3&&
  Number.isFinite(lightboxBorderMm)&&lightboxBorderMm>=3&&lightboxBorderMm<=20&&reliefWidth>2*lightboxBorderMm+10&&Number.isInteger(grid)&&grid>=32&&grid<=96&&
  Number.isFinite(lightboxEnclosureDepth)&&lightboxEnclosureDepth>=0&&lightboxEnclosureDepth<=80&&Number.isFinite(lightboxEnclosureWall)&&lightboxEnclosureWall>=1.2&&lightboxEnclosureWall<=5&&
  (lightboxEnclosureDepth===0||lightboxEnclosureDepth>=lightboxEnclosureWall+3)&&
  Number.isFinite(lightboxCableWidth)&&lightboxCableWidth>=0&&lightboxCableWidth<=25&&Number.isFinite(lightboxCableHeight)&&lightboxCableHeight>=0&&lightboxCableHeight<=20&&
  ((lightboxCableWidth===0&&lightboxCableHeight===0)||(lightboxCableWidth>=2&&lightboxCableHeight>=2&&lightboxEnclosureDepth>=lightboxEnclosureWall+3&&lightboxCableHeight<=lightboxEnclosureDepth-lightboxEnclosureWall-1))&&
  Number.isFinite(lightboxStripWidth)&&lightboxStripWidth>=0&&lightboxStripWidth<=15&&Number.isFinite(lightboxStripThickness)&&lightboxStripThickness>=0&&lightboxStripThickness<=4&&
  ((lightboxStripWidth===0&&lightboxStripThickness===0)||(lightboxStripWidth>=2&&lightboxStripThickness>=0.5&&lightboxEnclosureDepth>0&&lightboxStripThickness+0.4<=lightboxEnclosureWall-0.8))&&
  Number.isFinite(lightboxAccessWidth)&&lightboxAccessWidth>=0&&lightboxAccessWidth<=100&&Number.isFinite(lightboxAccessHeight)&&lightboxAccessHeight>=0&&lightboxAccessHeight<=40&&
  ((lightboxAccessWidth===0&&lightboxAccessHeight===0)||(lightboxAccessWidth>=10&&lightboxAccessHeight>=5&&lightboxEnclosureDepth>=lightboxEnclosureWall+3&&lightboxAccessHeight<=lightboxEnclosureDepth-lightboxEnclosureWall-1)));
 const validLayeredRelief=imageOperation!=='layered_relief'||(Number.isFinite(reliefWidth)&&reliefWidth>=20&&reliefWidth<=200&&
  Number.isFinite(baseMm)&&baseMm>=1&&baseMm<=10&&Number.isFinite(reliefMm)&&reliefMm>=0.4&&reliefMm<=20&&
  Number.isInteger(grid)&&grid>=32&&grid<=64&&Number.isInteger(reliefLayerCount)&&reliefLayerCount>=2&&reliefLayerCount<=4&&
  new Set([reliefBaseColor.toLowerCase(),...reliefPalette.slice(0,reliefLayerCount).map(v=>v.toLowerCase())]).size===reliefLayerCount+1);
 const validMulticolorLogo=imageOperation!=='multicolor_logo'||(Number.isFinite(reliefWidth)&&reliefWidth>=20&&reliefWidth<=200&&
  Number.isFinite(baseMm)&&baseMm>=1&&baseMm<=10&&Number.isFinite(reliefMm)&&reliefMm>=0.4&&reliefMm<=3&&
  Number.isInteger(grid)&&grid>=32&&grid<=96&&Number.isInteger(reliefLayerCount)&&reliefLayerCount>=2&&reliefLayerCount<=4&&
  new Set([reliefBaseColor.toLowerCase(),...reliefPalette.slice(0,reliefLayerCount).map(v=>v.toLowerCase())]).size===reliefLayerCount+1);
 const validPhotoRelief=imageOperation!=='photo_relief'||validPhotoReliefSettings(reliefWidth,baseMm,reliefMm,grid);
 const validWallArt=imageOperation!=='wall_art'||validPhotoReliefSettings(reliefWidth,baseMm,reliefMm,grid);
 const validOrnament=imageOperation!=='ornament'||validPhotoOrnamentSettings(reliefWidth,baseMm,reliefMm,grid);
 const validToken=shape!=='token'||validTokenSettings(diameter,height,coasterRimHeight,coasterRimWidth,!!tokenArtPath,primitiveText);
 async function processImage(){
  if(!connected||!imagePath)return;
  if(!validMagnet){setError('Custom magnets need a 150 mm maximum width, a 1–10 mm base, relief up to 5 mm, and insert pockets shallower than the base with room for each pocket.');return}
   if(!validLightbox){setError('Lightbox dimensions must fit the panel and enclosure; cable exits need paired bounds, and a light-strip channel needs a strip profile that leaves at least 0.8 mm of enclosure floor.');return}
  if(!validLayeredRelief){setError('Layered relief requires a 20–200 mm width, 1–10 mm base, 0.4–20 mm relief, a 32–64 cell grid, and two to four distinct colors.');return}
  if(!validMulticolorLogo){setError('Multicolor logos require a 20–200 mm width, 1–10 mm base, 0.4–3 mm relief, a 32–96 cell grid, and two to four distinct palette colors.');return}
  if(!validPhotoRelief){setError('T55 photo relief requires a 20–300 mm width, 1–10 mm base, 0.4–20 mm relief, and a 32–96 cell grid.');return}
  if(!validWallArt){setError('P15 relief wall art requires a 20–300 mm width, 1–10 mm base, 0.4–20 mm relief, and a 32–96 cell grid.');return}
  if(!validOrnament){setError('P16 photo ornaments require a 30–200 mm width, 1–10 mm base, 0.4–20 mm relief, and a 32–96 cell grid.');return}
  if(!confirm('Send a copy of the selected image to the local worker?'))return;
  const printRelief=imageOperation==='relief'||imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'||imageOperation==='lithophane'||imageOperation==='magnet'||imageOperation==='lightbox'||imageOperation==='layered_relief'||imageOperation==='multicolor_logo';
  const recipe={operation:printRelief?'relief':imageOperation,width:imageWidth,scale_factor:upscaleFactor,brightness,contrast,saturation,key_color:keyColor,tolerance,
   width_mm:reliefWidth,base_mm:baseMm,relief_mm:reliefMm,resolution:grid,border_mm:lightboxBorderMm,
   ...(imageOperation==='lightbox'?{mounting_holes:lightboxMountHoles,mount_hole_diameter_mm:lightboxHoleDiameter,
     enclosure_depth_mm:lightboxEnclosureDepth,enclosure_wall_mm:lightboxEnclosureWall,
     cable_exit_width_mm:lightboxCableWidth,cable_exit_height_mm:lightboxCableHeight,
     light_strip_width_mm:lightboxStripWidth,light_strip_thickness_mm:lightboxStripThickness}:{}),
     ...(imageOperation==='lightbox'?{service_access_width_mm:lightboxAccessWidth,service_access_height_mm:lightboxAccessHeight}:{}),
   ...(imageOperation==='magnet'?{magnet_diameter_mm:magnetDiameter,magnet_depth_mm:magnetDepth,magnet_count:magnetCount,
     ...(magnetText.trim()?{overlay_text:magnetText,overlay_font:printFont}:{})}:{}),
   base_color:reliefBaseColor,palette:reliefPalette.slice(0,reliefLayerCount),
   invert:imageOperation==='lithophane'||imageOperation==='lightbox'||(imageOperation==='relief'&&invert),
   normal_strength:normalStrength,template_id:imageOperation==='photo_relief'?'T55':imageOperation==='wall_art'?'P15':imageOperation==='ornament'?'P16':imageOperation==='lithophane'?'P11':imageOperation==='magnet'?'X01':imageOperation==='lightbox'?'X06':imageOperation==='layered_relief'?'X07':imageOperation==='multicolor_logo'?'X13':null};
  setBusy(true);setError('');try{
   await invoke('studio_process_image',{token,imagePath,logoPath:imageOperation==='magnet'?logoPath:null,recipe,outputFormat:imageOperation==='layered_relief'||imageOperation==='multicolor_logo'?'3mf':printRelief?printFormat:'stl'});await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function inpaint(){
  if(!connected||!health?.text_image_available||!imagePath||!maskPath||!editPrompt.trim()||
   editPrompt.length>2048||editNegative.length>1024||!Number.isInteger(editSeed)||editSeed<0||editSeed>2147483647||
   !Number.isInteger(editSteps)||editSteps<1||editSteps>40)return;
  if(!confirm('Send copies of the image and mask to local ComfyUI for inpainting?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_inpaint',{token,imagePath,maskPath,checkpoint,settings:{prompt:editPrompt,negative:editNegative,seed:editSeed,steps:editSteps}});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function transformImage(){
  if(!connected||!health?.text_image_available||!imagePath||!editPrompt.trim()||editPrompt.length>2048||
   editNegative.length>1024||!Number.isInteger(editSeed)||editSeed<0||editSeed>2147483647||
   !Number.isInteger(editSteps)||editSteps<1||editSteps>40||!Number.isFinite(styleStrength)||styleStrength<0.05||styleStrength>0.95)return;
  if(!confirm('Send a copy of the selected image to local ComfyUI for a seeded style transformation?'))return;
  setBusy(true);setError('');try{
   await invoke('studio_transform_image',{token,imagePath,checkpoint,settings:{prompt:editPrompt,negative:editNegative,seed:editSeed,steps:editSteps,strength:styleStrength}});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 function chooseImage(){
  void open({multiple:false,filters:[{name:'Images',extensions:['png','jpg','jpeg']}]}).then(v=>{if(typeof v==='string')setImagePath(v)}).catch(e=>setError(String(e)));
 }
 function chooseLogo(){
  void open({multiple:false,filters:[{name:'Logo artwork',extensions:['png','jpg','jpeg']}]}).then(v=>{if(typeof v==='string')setLogoPath(v)}).catch(e=>setError(String(e)));
 }

 return <section className="panel"><h2>Meshory Studio</h2>
  <nav aria-label="Studio sections" className="view-angles">{sections.map(s=><button key={s} aria-current={section===s?'page':undefined} className={section===s?'':'secondary'} onClick={()=>setSection(s)}>{s}</button>)}</nav>
  {!connected?<form onSubmit={e=>{e.preventDefault();void connect()}}><h3>Connect local processing service</h3><p>The library remains available while Studio is offline. Start the service on 127.0.0.1:8765 and enter its session token.</p>
   <label>Service token<input type="password" autoComplete="off" value={token} onChange={e=>setToken(e.target.value)} minLength={32} required/></label><button disabled={busy}>Connect</button></form>:
   <div className="view-angles"><span className="pill">Local CPU worker connected</span><button className="secondary" onClick={()=>{setConnected(false);setToken('');setHealth(null);setJobs([])}}>Disconnect</button></div>}
  {error&&<p role="alert">{error}</p>}
  {notice&&<p role="status">{notice}</p>}
  {section==='AI Studio'&&<><h3>Image to 3D</h3>{health?.generation_available?<>
   <p>TripoSR generates a GLB from one PNG or JPEG image. Prepare a clear foreground on a plain background.</p>
   <button onClick={chooseImage}>Choose image</button>
   <p>{imagePath?imagePath.split(/[\\/]/).pop():'No image selected'}</p>
   <label>Device<select value={device} onChange={e=>setDevice(e.target.value)}>{health.generation_devices?.map(d=><option key={d.id} value={d.id}>{d.name||d.id}</option>)}</select></label>
   <label>Mesh resolution<select value={resolution} onChange={e=>setResolution(Number(e.target.value))}><option value={128}>128</option><option value={256}>256</option></select></label>
   <label>Seed<input type="number" min="0" max="2147483647" value={seed} onChange={e=>setSeed(Number(e.target.value))}/></label>
   <button disabled={!imagePath||busy} onClick={()=>void generate()}>Generate GLB</button>
  </>:<p>No generation provider is connected. Configure the optional TripoSR worker to enable image generation.</p>}
    <h3>Text to image</h3>
    <section className="panel" aria-label="Reusable generation style profiles">
     <h4>Reusable style profiles</h4>
     <label>Saved profile<select value={styleProfileId} onChange={e=>selectStyleProfile(e.target.value)}>
      <option value="">New profile or no profile</option>{styleProfiles.map(profile=><option key={profile.id} value={profile.id}>{profile.name}</option>)}
     </select></label>
     <label>Profile name<input type="text" maxLength={48} value={styleProfileName} onChange={e=>setStyleProfileName(e.target.value)}/></label>
     <label>Prompt style suffix<textarea maxLength={512} value={stylePromptSuffix} onChange={e=>setStylePromptSuffix(e.target.value)}/></label>
     <label>Negative style suffix<textarea maxLength={512} value={styleNegativeSuffix} onChange={e=>setStyleNegativeSuffix(e.target.value)}/></label>
     <p>Style suffixes are appended to the prompt and negative prompt for local text-to-image and text-to-3D jobs. Draft settings apply immediately; save a profile to reuse it. Saved profiles stay in the local catalog and are included in its backups. Each job records the applied profile and full generation recipe.</p>
     {styleDraftHasText&&!validStyleDraft&&<p role="alert">Give the profile a name and keep each style suffix within 512 characters before generating.</p>}
     <div className="view-angles"><button className="secondary" disabled={styleProfileBusy||!validGenerationStyleProfile(styleProfileDraft)} onClick={()=>void saveStyleProfile()}>{styleProfileId?'Save profile changes':'Save style profile'}</button>
      {styleProfileId&&<button className="secondary" disabled={styleProfileBusy} onClick={()=>void deleteStyleProfile()}>Delete profile</button>}</div>
    </section>
    {health?.text_image_available?<>
     <label>Local checkpoint<select value={checkpoint} onChange={e=>setCheckpoint(e.target.value)}>{(health.text_image_checkpoints||[]).map(name=><option key={name} value={name}>{name}</option>)}</select></label>
     <p>Generate a PNG with the configured local ComfyUI checkpoint. Save the result in Processing Center to use it as an image-to-3D input.</p>
     <label>Prompt<textarea maxLength={2048} value={prompt} onChange={e=>setPrompt(e.target.value)}/></label>
     <label>Negative prompt<textarea maxLength={1024} value={negative} onChange={e=>setNegative(e.target.value)}/></label>
     {([['Seed',textSeed,setTextSeed,0,2147483647,1],['Width (pixels)',textWidth,setTextWidth,256,1024,64],
       ['Height (pixels)',textHeight,setTextHeight,256,1024,64],['Steps',textSteps,setTextSteps,1,40,1]] as const).map(([label,value,change,min,max,step])=>
       <label key={label}>{label}<input type="number" min={min} max={max} step={step} value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
     <button disabled={!validText||busy} onClick={()=>void generateText(false)}>Generate PNG</button>
     {health.generation_available&&<><h3>Text to 3D via image</h3>
      <p>ComfyUI creates an intermediate image for TripoSR. The image and recipe are retained in the local service.</p>
      <label>Mesh device<select value={device} onChange={e=>setDevice(e.target.value)}>{health.generation_devices?.map(d=><option key={d.id} value={d.id}>{d.name||d.id}</option>)}</select></label>
      <label>Mesh resolution<select value={resolution} onChange={e=>setResolution(Number(e.target.value))}><option value={128}>128</option><option value={256}>256</option></select></label>
      <label>Mesh seed<input type="number" min="0" max="2147483647" value={seed} onChange={e=>setSeed(Number(e.target.value))}/></label>
      <button disabled={!validText||busy||!Number.isInteger(seed)||seed<0||seed>2147483647} onClick={()=>void generateText(true)}>Generate GLB</button></>}
    </>:<p>Configure the optional local ComfyUI provider to enable text-to-image.</p>}
    <p>Multi-view and sketch generation remain unavailable.</p>
    <button className="secondary" onClick={()=>setSection('Printing Studio')}>Browse print presets</button></>}
  {section==='Image Studio'&&<section className="panel"><h3>Image processing</h3>
   {health?.text_image_available&&<label>Local checkpoint<select value={checkpoint} onChange={e=>setCheckpoint(e.target.value)}>{(health.text_image_checkpoints||[]).map(name=><option key={name} value={name}>{name}</option>)}</select></label>}
   <p>Local deterministic tools accept a single PNG or JPEG up to 4 megapixels.</p>
   <button onClick={chooseImage}>Choose image</button><p>{imagePath?imagePath.split(/[\\/]/).pop():'No image selected'}</p>
   <label>Operation<select value={imageOperation} onChange={e=>{const op=e.target.value as typeof imageOperation;setImageOperation(op);if(op==='photo_relief'){setReliefWidth(120);setBaseMm(2);setReliefMm(3);setGrid(64);setInvert(false);setPrintFormat('3mf')}else if(op==='wall_art'){setReliefWidth(120);setBaseMm(2);setReliefMm(4);setGrid(64);setInvert(false);setPrintFormat('3mf')}else if(op==='ornament'){setReliefWidth(80);setBaseMm(2);setReliefMm(3);setGrid(64);setInvert(false);setPrintFormat('3mf')}else if(op==='lithophane'){setBaseMm(0.8);setReliefMm(1.6);setGrid(96);setInvert(true)}else if(op==='magnet'){setReliefWidth(Math.min(150,Math.max(1,reliefWidth)));setBaseMm(2);setReliefMm(1.5);setInvert(false)}else if(op==='lightbox'){setReliefWidth(120);setBaseMm(1.2);setReliefMm(1.8);setLightboxBorderMm(6);setGrid(96);setInvert(true)}else if(op==='layered_relief'){setReliefWidth(120);setBaseMm(2);setReliefMm(1.2);setGrid(64);setInvert(false);setPrintFormat('3mf')}else if(op==='relief'){setInvert(false)}}}>
     <option value="resize">Resize</option><option value="adjust">Color adjustment</option><option value="chroma_key">Remove a solid color</option>
     <option value="upscale">Upscale image</option>
     <option value="remove_background" disabled={!health?.background_removal_available}>Remove background with U²-Net</option>
     <option value="relief">Print relief</option><option value="photo_relief">3D grayscale photo relief · T55</option><option value="wall_art">Relief wall art · P15</option><option value="ornament">Holiday photo ornament · P16</option><option value="photo_bust">Photo bust · X08</option><option value="lithophane">Lithophane · P11</option><option value="magnet">Custom photo magnet · X01</option><option value="lightbox">Lightbox diffuser panel · X06</option><option value="layered_relief">Layered filament relief · X07</option><option value="multicolor_logo">Multicolor logo plaque · X13</option><option value="texture">PBR texture package</option>
   </select></label>
    {!health?.background_removal_available&&<p>Semantic background removal requires the optional local rembg provider.</p>}
   {imageOperation==='resize'&&<label>Width (pixels)<input type="number" min="2" max="2048" value={imageWidth} onChange={e=>setImageWidth(Number(e.target.value))}/></label>}
    {imageOperation==='upscale'&&<><p>Lanczos interpolation enlarges the image up to 4 megapixels.</p>
     <label>Scale factor<select value={upscaleFactor} onChange={e=>setUpscaleFactor(Number(e.target.value) as 2|4)}>
      <option value={2}>2×</option><option value={4}>4×</option></select></label></>}
   {imageOperation==='texture'&&<><p>Creates square, border-blended color, normal and roughness maps. Roughness is estimated from inverse luminance.</p>
    <label>Texture size (pixels)<input type="number" min="16" max="1024" value={imageWidth} onChange={e=>setImageWidth(Number(e.target.value))}/></label>
    <label>Normal strength<input type="number" min="0.1" max="5" step="0.1" value={normalStrength} onChange={e=>setNormalStrength(Number(e.target.value))}/></label></>}
   {imageOperation==='adjust'&&<>{([['Brightness',brightness,setBrightness],['Contrast',contrast,setContrast],['Saturation',saturation,setSaturation]] as const).map(([name,value,change])=><label key={name}>{name}<input type="number" min="0.1" max="3" step="0.1" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}</>}
   {imageOperation==='chroma_key'&&<><label>Key color<input type="color" value={keyColor} onChange={e=>setKeyColor(e.target.value)}/></label>
    <label>Tolerance<input type="number" min="0" max="255" value={tolerance} onChange={e=>setTolerance(Number(e.target.value))}/></label></>}
   {imageOperation==='photo_bust'&&<p>X08 uses the optional local TripoSR worker to infer a single-view mesh, scales it to the requested width, and fuses it to a round print base. Portrait depth is inferred from one image; review the result before printing. Color and texture are not preserved.</p>}
   {imageOperation==='photo_bust'&&<>
    {([['Bust width (mm)',photoBustWidth,setPhotoBustWidth,30,100],['Base width (mm)',photoBustBaseWidth,setPhotoBustBaseWidth,40,130],['Base thickness (mm)',photoBustBaseHeight,setPhotoBustBaseHeight,2,10]] as const).map(([label,value,change,min,max])=><label key={label}>{label}<input type="number" min={min} max={max} step="any" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
    <p>The base must be at least 5% wider than the bust. One fused closed body is required.</p>
    <label>Generation device<select value={device} onChange={e=>setDevice(e.target.value)}>{health?.generation_devices?.map(d=><option key={d.id} value={d.id}>{d.name||d.id}</option>)}</select></label>
    <label>Seed<input type="number" min="0" max="2147483647" value={seed} onChange={e=>setSeed(Number(e.target.value))}/></label>
    <PrintFormatChoice value={printFormat} onChange={setPrintFormat}/>
   </>}
   {(imageOperation==='relief'||imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'||imageOperation==='lithophane'||imageOperation==='magnet'||imageOperation==='lightbox'||imageOperation==='layered_relief'||imageOperation==='multicolor_logo')&&<><p>{imageOperation==='photo_relief'?'Deterministic grayscale 2.5D relief: brightness controls height. Hidden photo depth is not inferred. Base thickness, scale and sampled grid are reported with the output.':imageOperation==='wall_art'?'Creates a closed grayscale relief plaque from image brightness. Hidden photo depth is not inferred; scale and sampled grid are reported for print review.':imageOperation==='ornament'?'Creates a closed grayscale photo ornament with an integral 12 mm hanging loop and 4 mm through-hole. Hidden photo depth is not inferred; verify loop strength and slicer placement before printing.':imageOperation==='lithophane'?'Dark pixels become thicker. Check the result with your intended filament and light source.':imageOperation==='magnet'?'Creates a closed image relief with configurable underside pockets for separate press-fit or adhesive magnets. Verify the insert fit and polarity/adhesive choice before printing; inserts are not included.':imageOperation==='lightbox'?'Creates a grayscale diffuser panel and optional rear shell. A declared light-strip profile can cut a shallow channel into the enclosure floor. The strip, power supply, wiring and mounting hardware are separate; verify the channel against actual parts.':imageOperation==='layered_relief'?'Brightness is quantized into discrete Z layers with real 3MF material assignments. Use a multicolor slicer, inspect the material transitions, and verify the result before printing.':imageOperation==='multicolor_logo'?'The raster image is reduced to a bounded grid and mapped to the nearest selected colors. The 3MF contains a base plaque and closed color shells. Verify color regions in a compatible multicolor slicer.':'Brighter pixels become higher surfaces. The closed STL preserves image aspect ratio.'}</p>
    {([['Width (mm)',reliefWidth,setReliefWidth,imageOperation==='photo_relief'||imageOperation==='wall_art'?20:imageOperation==='ornament'?30:imageOperation==='layered_relief'||imageOperation==='multicolor_logo'?20:1,imageOperation==='photo_relief'||imageOperation==='wall_art'?300:imageOperation==='ornament'?200:imageOperation==='layered_relief'||imageOperation==='multicolor_logo'?200:imageOperation==='magnet'?150:imageOperation==='lightbox'?300:500],['Base (mm)',baseMm,setBaseMm,imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'||imageOperation==='magnet'||imageOperation==='lightbox'||imageOperation==='layered_relief'||imageOperation==='multicolor_logo'?1:0.1,imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'||imageOperation==='magnet'||imageOperation==='lightbox'||imageOperation==='layered_relief'||imageOperation==='multicolor_logo'?10:50],['Relief (mm)',reliefMm,setReliefMm,imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'||imageOperation==='layered_relief'||imageOperation==='multicolor_logo'?0.4:imageOperation==='lightbox'?0.2:0.1,imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'?20:imageOperation==='layered_relief'?20:imageOperation==='multicolor_logo'?3:imageOperation==='magnet'?5:imageOperation==='lightbox'?3:50],['Grid width',grid,setGrid,imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'||imageOperation==='lightbox'||imageOperation==='layered_relief'||imageOperation==='multicolor_logo'?32:2,imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'?96:imageOperation==='layered_relief'?64:96]] as const).map(([name,value,change,min,max])=><label key={name}>{name}<input type="number" min={min} max={max} step={name==='Grid width'?1:'any'} value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
    {imageOperation==='lightbox'&&<><label>Perimeter border (mm)<input type="number" min="3" max="20" step="any" value={lightboxBorderMm} onChange={e=>setLightboxBorderMm(Number(e.target.value))}/></label>
     <label><input type="checkbox" checked={lightboxMountHoles} onChange={e=>setLightboxMountHoles(e.target.checked)}/>Add four corner through-holes for mounting</label>
     {lightboxMountHoles&&<label>Mounting-hole diameter (mm)<input type="number" min="2" max="4" step="any" value={lightboxHoleDiameter} onChange={e=>setLightboxHoleDiameter(Number(e.target.value))}/></label>}
     <label>Rear enclosure depth (mm; 0 disables)<input type="number" min="0" max="80" step="any" value={lightboxEnclosureDepth} onChange={e=>setLightboxEnclosureDepth(Number(e.target.value))}/></label>
     {lightboxEnclosureDepth>0&&<><label>Enclosure wall (mm)<input type="number" min="1.2" max="5" step="any" value={lightboxEnclosureWall} onChange={e=>setLightboxEnclosureWall(Number(e.target.value))}/></label>
      <label>Cable exit width along side (mm; 0 disables)<input type="number" min="0" max="25" step="any" value={lightboxCableWidth} onChange={e=>setLightboxCableWidth(Number(e.target.value))}/></label>
      <label>Cable exit height through wall (mm; 0 disables)<input type="number" min="0" max="20" step="any" value={lightboxCableHeight} onChange={e=>setLightboxCableHeight(Number(e.target.value))}/></label>
      <label>Light strip width (mm; 0 disables channel)<input type="number" min="0" max="15" step="any" value={lightboxStripWidth} onChange={e=>setLightboxStripWidth(Number(e.target.value))}/></label>
      <label>Light strip thickness (mm; 0 disables channel)<input type="number" min="0" max="4" step="any" value={lightboxStripThickness} onChange={e=>setLightboxStripThickness(Number(e.target.value))}/></label>
      <label>Left-side service opening width (mm; 0 disables)<input type="number" min="0" max="100" step="any" value={lightboxAccessWidth} onChange={e=>setLightboxAccessWidth(Number(e.target.value))}/></label>
      <label>Left-side service opening height through wall (mm; 0 disables)<input type="number" min="0" max="40" step="any" value={lightboxAccessHeight} onChange={e=>setLightboxAccessHeight(Number(e.target.value))}/></label>
      {lightboxStripWidth>0&&<p>The generated channel adds 0.6 mm width and 0.4 mm depth allowance, and keeps at least 0.8 mm of floor.</p>}
      {lightboxAccessWidth>0&&<p>The left-side opening has no cover; verify access clearance and enclosure strength.</p>}
      <p>The rectangular side opening is a generic clearance feature. Check actual cable, strain relief, enclosure and lighting fit before use.</p></>}</>}
    {imageOperation==='magnet'&&<><label>Magnet insert diameter (mm)<input type="number" min="3" max="12" step="any" value={magnetDiameter} onChange={e=>setMagnetDiameter(Number(e.target.value))}/></label><label>Magnet pocket depth (mm)<input type="number" min="0.5" max="5" step="any" value={magnetDepth} onChange={e=>setMagnetDepth(Number(e.target.value))}/></label><label>Number of pockets<input type="number" min="1" max="4" step="1" value={magnetCount} onChange={e=>setMagnetCount(Number(e.target.value))}/></label><label>Optional raised photo text (24 grid cells or more)<input maxLength={24} value={magnetText} onChange={e=>setMagnetText(e.target.value)}/></label>{magnetText.trim()&&<FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/>}<button className="secondary" onClick={chooseLogo}>Choose optional logo image</button><p>{logoPath?logoPath.split(/[\\/]/).pop():'No logo selected'}</p><p>Logo alpha is composited in the upper-left photo area before relief conversion.</p></>}
    {(imageOperation==='layered_relief'||imageOperation==='multicolor_logo')&&<><label>Base color<input type="color" value={reliefBaseColor} onChange={e=>setReliefBaseColor(e.target.value)}/></label>
     <label>{imageOperation==='multicolor_logo'?'Logo palette colors':'Relief color layers'}<select value={reliefLayerCount} onChange={e=>setReliefLayerCount(Number(e.target.value))}><option value={2}>2</option><option value={3}>3</option><option value={4}>4</option></select></label>
     {reliefPalette.slice(0,reliefLayerCount).map((color,index)=><label key={index}>{imageOperation==='multicolor_logo'?'Logo color':'Relief layer'} {index+1}<input type="color" value={color} onChange={e=>setReliefPalette(old=>old.map((value,i)=>i===index?e.target.value:value))}/></label>)}
     <p>{imageOperation==='multicolor_logo'?'Each visible raster cell is assigned to its nearest palette color. Unused palette colors are omitted.':'The base color fills the bottom slab. Relief colors are assigned in ascending height bands. Palette entries without visible facets are omitted from the exported 3MF.'}</p></>}
    {imageOperation==='relief'&&<label><input type="checkbox" checked={invert} onChange={e=>setInvert(e.target.checked)}/> Invert brightness</label>}</>}
   {(imageOperation==='relief'||imageOperation==='photo_relief'||imageOperation==='wall_art'||imageOperation==='ornament'||imageOperation==='lithophane'||imageOperation==='magnet'||imageOperation==='lightbox')&&<PrintFormatChoice value={printFormat} onChange={setPrintFormat}/>}
   <button disabled={!connected||!imagePath||busy||!validMagnet||!validLightbox||!validLayeredRelief||!validMulticolorLogo||!validPhotoRelief||!validWallArt||!validOrnament||imageOperation==='photo_bust'&&(!health?.generation_available||photoBustBaseWidth<photoBustWidth*1.05||seed<0||seed>2147483647)} onClick={()=>void(imageOperation==='photo_bust'?processPhotoBust():processImage())}>{imageOperation==='photo_bust'?'Create X08 photo bust':imageOperation==='photo_relief'?'Create T55 photo relief':imageOperation==='wall_art'?'Create P15 relief wall art':imageOperation==='ornament'?'Create P16 photo ornament':imageOperation==='lightbox'?'Create lightbox panel':imageOperation==='layered_relief'?'Create layered 3MF relief':imageOperation==='multicolor_logo'?'Create multicolor logo 3MF':'Process image copy'}</button>
   <h3>Local masked image editing</h3>{health?.text_image_available?<>
    <p>Select matching-size images. White areas in the mask are regenerated and gray areas are blended. Black areas preserve the original pixels.</p>
    <button className="secondary" onClick={()=>void open({multiple:false,filters:[{name:'Mask image',extensions:['png','jpg','jpeg']}]}).then(v=>{if(typeof v==='string')setMaskPath(v)}).catch(e=>setError(String(e)))}>Choose mask</button>
    <p>{maskPath?maskPath.split(/[\\/]/).pop():'No mask selected'}</p>
    <label>Prompt<textarea maxLength={2048} value={editPrompt} onChange={e=>setEditPrompt(e.target.value)}/></label>
    <label>Negative prompt<textarea maxLength={1024} value={editNegative} onChange={e=>setEditNegative(e.target.value)}/></label>
    <label>Seed<input type="number" min="0" max="2147483647" value={editSeed} onChange={e=>setEditSeed(Number(e.target.value))}/></label>
    <label>Steps<input type="number" min="1" max="40" value={editSteps} onChange={e=>setEditSteps(Number(e.target.value))}/></label>
    <button disabled={!imagePath||!maskPath||!editPrompt.trim()||busy} onClick={()=>void inpaint()}>Generate edited image</button>
    <h3>Image-to-image style transfer</h3>
    <p>Creates a new PNG using the selected source as a latent image. The configured checkpoint must support the input dimensions, which are limited to 256–1024 pixels per side.</p>
    <label>Change strength<input type="number" min="0.05" max="0.95" step="0.05" value={styleStrength} onChange={e=>setStyleStrength(Number(e.target.value))}/></label>
    <button disabled={!imagePath||!editPrompt.trim()||busy} onClick={()=>void transformImage()}>Transform image copy</button>
   </>:<p>Configure the optional local ComfyUI provider to enable masked editing.</p>}
  </section>}
  {section==='Model Workshop'&&<><h3>Model workshop</h3><form onSubmit={e=>{e.preventDefault();void search()}}><label>Search indexed models<input value={query} onChange={e=>setQuery(e.target.value)}/></label><label>Format<select value={formatFilter} onChange={e=>setFormatFilter(e.target.value as 'stl'|'obj'|'ply'|'glb'|'zip')}><option value="stl">STL</option><option value="obj">OBJ</option><option value="ply">PLY</option><option value="glb">GLB</option><option value="zip">ZIP archive</option></select></label><button disabled={busy}>Search</button></form>
   <label>Model<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select a model</option>{models.map(m=><option key={m.id} value={m.id}>{m.name} · {m.format.toUpperCase()}</option>)}</select></label>
   <label>Uniform scale<input type="number" min="0.000001" max="1000000" step="any" value={scale} onChange={e=>setScale(Number(e.target.value))}/></label>
   {['X','Y','Z'].map((axis,i)=><label key={axis}>Translation {axis}<input type="number" min="-1000000" max="1000000" step="any" value={translation[i]} onChange={e=>setTranslation(old=>old.map((v,j)=>j===i?Number(e.target.value):v))}/></label>)}
   <div className="view-angles"><button disabled={!connected||!selected||!selectedIsStl||busy} onClick={()=>void submit('analyze_stl')}>Analyze</button><button disabled={!connected||!selected||!selectedIsStl||busy||!validStudioTransform(scale,translation)} onClick={()=>void submit('transform_stl')}>Create transformed copy</button></div>
   <h3>Mesh editing</h3><p>Supports up to 50,000 triangles. Smoothing pins boundary and nonmanifold edges. Hole fill is limited to simple planar loops.</p>
   <label>Smoothing iterations<input type="number" min="1" max="10" value={iterations} onChange={e=>setIterations(Number(e.target.value))}/></label>
   <label>Smoothing strength<input type="number" min="0.01" max="1" step="any" value={strength} onChange={e=>setStrength(Number(e.target.value))}/></label>
   <div className="view-angles"><button disabled={!connected||!selected||!selectedIsStl||busy||!Number.isInteger(iterations)||iterations<1||iterations>10||strength<=0||strength>1} onClick={()=>void editMesh('smooth_stl')}>Smooth copy</button>
     <button disabled={!connected||!selected||!selectedIsStl||busy} onClick={()=>void editMesh('fill_triangle_holes')}>Fill simple planar holes</button>
     <button disabled={!connected||!selected||!selectedIsStl||busy} onClick={()=>void editMesh('orient_stl')}>Orient triangle winding</button></div>
    <p>Vertex clustering can reduce triangles and alter topology. Inspect the result before use.</p>
    <label>Clustering cell size (model units)<input type="number" min="0.000001" max="1000000" step="any" value={cellSize} onChange={e=>setCellSize(Number(e.target.value))}/></label>
    <button disabled={!connected||!selected||!selectedIsStl||busy||!Number.isFinite(cellSize)||cellSize<0.000001||cellSize>1_000_000} onClick={()=>void editMesh('cluster_stl')}>Create clustered copy</button>
    <label>Maximum triangle count<input type="number" min={1} max={49999} step={1} value={targetTriangles} onChange={e=>setTargetTriangles(Number(e.target.value))}/></label>
    <button disabled={!connected||!selected||!selectedIsStl||busy||!Number.isInteger(targetTriangles)||targetTriangles<1||targetTriangles>49999} onClick={()=>void editMesh('simplify_stl')}>Create low-poly copy</button>
    <section className="panel"><h4>Optional external mesh processing</h4>
     <p>Optional engines run through the local Studio worker. Model-Vault library features do not depend on them. Review topology and dimensions before use.</p>
     <label>Engine<select value={remesher} onChange={e=>setRemesher(e.target.value as typeof remesher)}>{(['autoremesher','instant_meshes','blender'] as const).map(id=><option key={id} value={id} disabled={!health?.mesh_engines?.some(engine=>engine.id===id&&engine.status==='available')}>{id} · {health?.mesh_engines?.some(engine=>engine.id===id&&engine.status==='available')?'available':'not detected'}</option>)}</select></label>
     {selectedMeshEngine?.status==='available'&&<p>{selectedMeshEngine.name||selectedMeshEngine.id}{selectedMeshEngine.version?' · '+selectedMeshEngine.version:''} · capabilities: {selectedMeshEngine.capabilities?.join(', ')||'reported by worker'}</p>}
     {remesher==='blender'&&<label>Blender operation<select value={blenderOperation} onChange={e=>setBlenderOperation(e.target.value as typeof blenderOperation)}><option value="quad_remesh">QuadriFlow remesh</option><option value="decimate">Decimate</option><option value="smooth">Smooth</option><option value="transform">Transform</option><option value="uv_unwrap">UV unwrap</option><option value="cleanup">Merge close vertices and recalculate normals</option></select></label>}
     {(remesher!=='blender'||blenderOperation==='quad_remesh')&&<label>Target quad faces<input type="number" min="4" max="25000" step="1" value={targetQuads} onChange={e=>setTargetQuads(Number(e.target.value))}/></label>}
     {remesher==='blender'&&blenderOperation==='decimate'&&<label>Retained ratio<input type="number" min="0.01" max="1" step="0.01" value={decimateRatio} onChange={e=>setDecimateRatio(Number(e.target.value))}/></label>}
     {remesher==='blender'&&blenderOperation==='smooth'&&<><label>Iterations<input type="number" min="1" max="10" value={iterations} onChange={e=>setIterations(Number(e.target.value))}/></label><label>Factor<input type="number" min="-1" max="1" step="0.05" value={strength} onChange={e=>setStrength(Number(e.target.value))}/></label></>}
     {remesher==='blender'&&blenderOperation==='transform'&&<p>Uses the scale and translation values above with zero rotation.</p>}
     {remesher==='blender'&&blenderOperation==='uv_unwrap'&&<p>Creates a smart UV layout using a fixed 0.02 island margin.</p>}
     {remesher==='blender'&&blenderOperation==='cleanup'&&<label>Merge distance in source units<input type="number" min="0" max="50" step="any" value={mergeDistance} onChange={e=>setMergeDistance(Number(e.target.value))}/></label>}
     <label>Maximum sampled surface deviation (source units; 0 disables)<input type="number" min="0" max="1000000" step="any" value={maxSurfaceDeviation} onChange={e=>setMaxSurfaceDeviation(Number(e.target.value))}/></label>
     <button disabled={!connected||!selected||!selectedIsStl||busy||!Number.isFinite(maxSurfaceDeviation)||maxSurfaceDeviation<0||maxSurfaceDeviation>1000000||!health?.mesh_engines?.some(e=>e.status==='available'&&e.id===remesher)||((remesher!=='blender'||blenderOperation==='quad_remesh')&&(!Number.isInteger(targetQuads)||targetQuads<4||targetQuads>25000))||(remesher==='blender'&&blenderOperation==='decimate'&&(!Number.isFinite(decimateRatio)||decimateRatio<0.01||decimateRatio>1))||(remesher==='blender'&&blenderOperation==='smooth'&&(!Number.isInteger(iterations)||iterations<1||iterations>10||strength < -1||strength>1))} onClick={()=>void runMeshEngine()}>Run optional mesh operation</button>
    </section>
    <label>Segmentation mode<select value={segmentationAngle===null?'connected':'crease'} onChange={e=>setSegmentationAngle(e.target.value==='connected'?null:segmentationAngle??30)}><option value="connected">Exact edge-connected parts</option><option value="crease">Geometric crease regions</option></select></label>
    {segmentationAngle!==null&&<label>Join facets at or below this dihedral angle (degrees)<input type="number" min="1" max="90" step="1" value={segmentationAngle} onChange={e=>setSegmentationAngle(Number(e.target.value))}/></label>}
    <p>Exact-edge mode separates disconnected components. Crease mode keeps adjacent facets together up to the selected angle and splits sharper boundaries. It reports geometric regions, not semantic object labels.</p>
    <button disabled={!connected||!selected||!segmentationSourceSupported(selectedModel?.format)||busy||(segmentationAngle!==null&&(!Number.isFinite(segmentationAngle)||segmentationAngle<1||segmentationAngle>90))} onClick={()=>void editMesh('split_stl')}>{segmentationAngle===null?'Segment connected parts':'Segment geometric regions'}</button>
    <button disabled={!connected||!selected||!selectedIsStl||busy} onClick={()=>void editMesh('compress_stl')}>Create lossless STL archive</button>
    <button disabled={!connected||!selected||!selectedIsStl||busy} onClick={()=>void editMesh('stl_to_obj')}>Convert STL to OBJ</button>
    <button disabled={!connected||!selected||!selectedIsStl||busy} onClick={()=>void editMesh('stl_to_ply')}>Convert STL to binary PLY</button>
    <button disabled={!connected||!selected||!selectedIsPly||busy} onClick={()=>void editMesh('ply_to_stl')}>Convert binary PLY to STL</button>
    <button disabled={!connected||!selected||!selectedIsObj||busy} onClick={()=>void editMesh('obj_to_stl')}>Convert OBJ to STL</button>
    <button disabled={!connected||!selected||!selectedIsObj||busy} onClick={()=>void editMesh('obj_to_ply')}>Convert OBJ to binary PLY</button>
    <button disabled={!connected||!selected||!selectedIsPly||busy} onClick={()=>void editMesh('ply_to_obj')}>Convert PLY to OBJ</button>
    {selectedIsGlbBatch&&<><label>ZIP compression level (1 fastest, 9 smallest)<input type="number" min="1" max="9" step="1" value={compressionLevel} onChange={e=>setCompressionLevel(Number(e.target.value))}/></label><label><input type="checkbox" checked={compactGlbJson} onChange={e=>setCompactGlbJson(e.target.checked)}/> Compact GLB JSON chunks losslessly</label><label><input type="checkbox" checked={optimizeGlbGeometry} onChange={e=>{const value=e.target.checked;setOptimizeGlbGeometry(value);if(value)setSimplifyGlbGeometry(false)}}/> Deduplicate exact vertices in supported static, untextured GLB meshes</label><label><input type="checkbox" checked={simplifyGlbGeometry} onChange={e=>{const value=e.target.checked;setSimplifyGlbGeometry(value);if(value)setOptimizeGlbGeometry(false)}}/> Simplify supported closed GLB solids within a surface tolerance</label>{simplifyGlbGeometry&&<label>Maximum surface movement (mesh-local scene units)<input type="number" min="0.000001" max="1000" step="any" value={glbSurfaceDeviation} onChange={e=>setGlbSurfaceDeviation(Number(e.target.value))}/></label>}<button disabled={!connected||busy||!Number.isInteger(compressionLevel)||compressionLevel<1||compressionLevel>9||(simplifyGlbGeometry&&(!Number.isFinite(glbSurfaceDeviation)||glbSurfaceDeviation<0.000001||glbSurfaceDeviation>1000))} onClick={()=>void editMesh('compress_glb_batch')}>Batch-compress GLB or ZIP archive</button></>}</>}
  {section==='Printing Studio'&&<><section className="panel"><h3>Available print presets</h3>
   {!connected?<p>Connect to load executable presets.</p>:<>
    <label>Search presets<input value={printQuery} onChange={e=>setPrintQuery(e.target.value)}/></label>
    <label><input type="checkbox" checked={favoritesOnly} onChange={e=>setFavoritesOnly(e.target.checked)}/> Favorites only</label>
    {filterPrintTemplates(printTemplates,printQuery,favorites,favoritesOnly).map(t=><article key={t.id}>
      <strong>{t.id} · {t.name} v{t.version}</strong><p>{t.description}</p>
      <button onClick={()=>openPrintTemplate(t)}>Open preset</button>
      <button className="secondary" aria-label={'Favorite '+t.name} aria-pressed={favorites.includes('print:'+t.id)}
       onClick={()=>favorite('print:'+t.id)}>{favorites.includes('print:'+t.id)?'★':'☆'}</button></article>)}
   </>}
  </section><section className="panel"><h3>Dimensioned print shapes</h3>
   <p>Create a closed print shape in millimeters. The coaster preset includes an optional raised rim.</p>
    <label>Shape<select value={shape} onChange={e=>{const next=e.target.value as typeof shape;setShape(next);setLayered(false);if(next==='phone_stand'){setWidth(60);setDepth(80);setHeight(55)}else if(next==='nameplate'||next==='text_3d'){setWidth(100);setDepth(30)}else if(next==='multicolor_sign'){setWidth(120);setDepth(40);setPrintFormat('3mf')}else if(next==='keychain'){setWidth(35);setDepth(18);setHeight(3)}else if(next==='coaster'){setDiameter(100);setHeight(4);setCoasterRimHeight(1.2);setCoasterRimWidth(2.5)}else if(next==='token'){setDiameter(50);setHeight(3);setCoasterRimHeight(0.6);setCoasterRimWidth(1.5);setTokenArtPath('');setPrimitiveText('')}else if(next==='dice_tray'){setWidth(120);setDepth(90);setHeight(16)}else{setHeight(3)}}}>
     <option value="plate">Plate</option><option value="disc">Disc</option><option value="coaster">Coaster · X05</option><option value="token">Character token · P22</option><option value="phone_stand">Phone stand · X14</option><option value="nameplate">Nameplate · X03</option><option value="text_3d">Font to 3D · T28</option><option value="multicolor_sign">Multicolor wall sign · X04</option><option value="keychain">Keychain blank · X02</option><option value="spacer">Cylindrical spacer · X10</option><option value="decorative_insert">Decorative insert · X15</option><option value="gridfinity">Gridfinity organizer · X11</option><option value="trophy">Trophy · X09</option><option value="dice_tray">D&amp;D dice tray · P21</option></select></label>
    {shape==='gridfinity'?<><p>Gridfinity keeps the nominal 42 mm pitch and 0.5 mm inter-bin body gap. Foot clearance tunes the mating feet; the body footprint stays fixed. Physical baseplate fit is not verified.</p>
     <label>Grid cells wide<input type="number" min="1" max="3" step="1" value={gridCellsX} onChange={e=>setGridCellsX(Number(e.target.value))}/></label>
     <label>Grid cells deep<input type="number" min="1" max="3" step="1" value={gridCellsY} onChange={e=>setGridCellsY(Number(e.target.value))}/></label>
     <label>Height units<input type="number" min="2" max="8" step="1" value={gridHeightUnits} onChange={e=>setGridHeightUnits(Number(e.target.value))}/></label>
     <label>Mating foot clearance per side (mm)<input type="number" min="0.1" max="0.5" step="0.05" value={gridClearance} onChange={e=>setGridClearance(Number(e.target.value))}/></label>
     <label>Compartments wide<input type="number" min="1" max={gridCellsX} step="1" value={gridCompartmentsX} onChange={e=>setGridCompartmentsX(Number(e.target.value))}/></label>
     <label>Compartments deep<input type="number" min="1" max={gridCellsY} step="1" value={gridCompartmentsY} onChange={e=>setGridCompartmentsY(Number(e.target.value))}/></label>
     <label>Wall thickness (mm)<input type="number" min="1" max="3" step="0.1" value={gridWallMm} onChange={e=>setGridWallMm(Number(e.target.value))}/></label>
     <label>Floor thickness (mm)<input type="number" min="0.8" max="3" step="0.1" value={gridFloorMm} onChange={e=>setGridFloorMm(Number(e.target.value))}/></label>
     <label><input type="checkbox" checked={gridStackingLip} onChange={e=>setGridStackingLip(e.target.checked)}/> Include 4.4 mm stacking lip (fit not physically validated)</label>
     <label><input type="checkbox" checked={gridScrewHoles} onChange={e=>setGridScrewHoles(e.target.checked)}/> Add optional M3 screw bores (3 mm × 6 mm)</label></>:
     shape==='dice_tray'?<><p>Builds a closed rectangular tray with independent dice wells. Wall themes add shallow printed relief to the exterior; the optional licensed-font label supports up to four lines and requires one spacious compartment.</p>
     <label>Compartments across<input type="number" min="1" max="4" step="1" value={diceTrayColumns} onChange={e=>setDiceTrayColumns(Number(e.target.value))}/></label>
     <label>Compartments deep<input type="number" min="1" max="4" step="1" value={diceTrayRows} onChange={e=>setDiceTrayRows(Number(e.target.value))}/></label>
     <label>Wall thickness (mm)<input type="number" min="1.2" max="6" step="0.1" value={diceTrayWall} onChange={e=>setDiceTrayWall(Number(e.target.value))}/></label>
     <label>Floor thickness (mm)<input type="number" min="1.2" max="6" step="0.1" value={diceTrayFloor} onChange={e=>setDiceTrayFloor(Number(e.target.value))}/></label>
     <label>Outer wall theme<select value={diceTrayTheme} onChange={e=>setDiceTrayTheme(e.target.value as typeof diceTrayTheme)}><option value="plain">Plain</option><option value="brick">Brick grooves</option><option value="rune">Rune marks</option><option value="panel">Inset panels</option><option value="chevron">Chevron carvings</option><option value="scales">Dragon or fish scales</option><option value="wave">Waves</option><option value="rivets">Industrial rivets</option><option value="prompt">Describe a theme</option></select></label>
     {diceTrayTheme==='prompt'&&<><label>Theme description<textarea rows={2} maxLength={160} value={diceTrayThemePrompt} onChange={e=>setDiceTrayThemePrompt(e.target.value)}/></label><p>Local bounded vocabulary recognizes brick/masonry, rune/glyph, sci-fi/panel, chevron/arrow, dragon/reptile/scales, wave/ocean, rivet/bolt or plain. It builds a deterministic shallow motif from one or two recognized families; three or more families are rejected. It does not call an AI provider or create unrestricted sculpted detail.</p></>}
     <label>Theme label (optional text)<textarea rows={4} maxLength={99} value={diceTrayText} onChange={e=>setDiceTrayText(e.target.value)}/></label>
     {diceTrayText.trim()&&<><FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/>
      <label>Label style<select value={diceTrayTextStyle} onChange={e=>setDiceTrayTextStyle(e.target.value as 'raised'|'recessed')}><option value="raised">Raised</option><option value="recessed">Recessed</option></select></label>
      <label>Label height or engraving depth (mm)<input type="number" min="0.4" max="1.5" step="0.1" value={diceTrayTextHeight} onChange={e=>setDiceTrayTextHeight(Number(e.target.value))}/></label></>}</>:
     shape==='spacer'?<><p>{spacerProfileHelp(Boolean(spacerProfileSvgPath),Boolean(spacerProfileStepPath))}</p>
     {([[spacerProfileSvgPath||spacerProfileStepPath?'Profile width (mm)':'Outer diameter (mm)',outerDiameter,setOuterDiameter,4,150],['Nominal bore (mm)',nominalBore,setNominalBore,1,100],['Diametral clearance (mm)',clearance,setClearance,-0.2,1.5]] as const).map(([name,value,change,min,max])=><label key={name}>{name}<input type="number" min={min} max={max} step="any" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
     <button className="secondary" onClick={()=>void open({multiple:false,filters:[{name:'SVG spacer profile',extensions:['svg']}]}).then(value=>{if(typeof value==='string'){setSpacerProfileSvgPath(value);setSpacerProfileStepPath('');setSpacerFlangeDiameter(0)}}).catch(e=>setError(String(e)))}>Choose SVG profile</button>
     <p>{spacerProfileSvgPath?spacerProfileSvgPath.split(/[\\/]/).pop():'No SVG profile selected'}</p>
     {spacerProfileSvgPath&&<button className="secondary" onClick={()=>setSpacerProfileSvgPath('')}>Clear SVG profile</button>}
     <button className="secondary" onClick={()=>void open({multiple:false,filters:[{name:'STEP spacer profile',extensions:['step','stp']}]}).then(value=>{if(typeof value==='string'){setSpacerProfileStepPath(value);setSpacerProfileStepAxis('automatic');setSpacerProfileSvgPath('');setSpacerFlangeDiameter(0)}}).catch(e=>setError(String(e)))}>Choose STEP profile</button>
     <p>{spacerProfileStepPath?spacerProfileStepPath.split(/[\\/]/).pop():'No STEP profile selected'}</p>
     {spacerProfileStepPath&&<><button className="secondary" onClick={()=>{setSpacerProfileStepPath('');setSpacerProfileStepAxis('automatic')}}>Clear STEP profile</button>
      <label>STEP source bore axis<select value={spacerProfileStepAxis} onChange={e=>setSpacerProfileStepAxis(e.target.value as typeof spacerProfileStepAxis)}><option value="automatic">Automatic (reject ambiguous)</option><option value="x">Source X</option><option value="y">Source Y</option><option value="z">Source Z</option></select></label>
      <p>Choose an axis only when the STEP model or engineering drawing identifies the intended through-bore direction. The selected axis must still pass section and clearance checks.</p>
      <p>{health?.step_import_available?'Local OCCT STEP tessellation is available.':'STEP tessellation is unavailable: '+(health?.step_import_reason??'connect a service with Node.js and occt-import-js configured')}</p></>}
     {!spacerProfileSvgPath&&!spacerProfileStepPath&&<><label>Optional flange diameter (mm; 0 disables)<input type="number" min="0" max="200" step="any" value={spacerFlangeDiameter} onChange={e=>setSpacerFlangeDiameter(Number(e.target.value))}/></label>
     {spacerFlangeDiameter>0&&<label>Flange height (mm)<input type="number" min="0.8" max="10" step="any" value={spacerFlangeHeight} onChange={e=>setSpacerFlangeHeight(Number(e.target.value))}/></label>}</>}</>:
     shape!=='disc'&&shape!=='coaster'&&shape!=='token'?<><label>{shape==='decorative_insert'?'Opening width':'Width'} (mm)<input type="number" min={shape==='multicolor_sign'?30:shape==='nameplate'||shape==='text_3d'||shape==='decorative_insert'?10:0.01} max={shape==='multicolor_sign'?300:shape==='nameplate'||shape==='text_3d'||shape==='decorative_insert'?300:500} step="any" value={width} onChange={e=>setWidth(Number(e.target.value))}/></label>
     <label>{shape==='decorative_insert'?'Opening depth':'Depth'} (mm)<input type="number" min={shape==='multicolor_sign'?15:shape==='decorative_insert'?10:shape==='nameplate'||shape==='text_3d'?8:0.01} max={shape==='multicolor_sign'||shape==='nameplate'||shape==='text_3d'?150:shape==='decorative_insert'?300:500} step="any" value={depth} onChange={e=>setDepth(Number(e.target.value))}/></label></>:
    <><label>Diameter (mm)<input type="number" min={shape==='coaster'?50:shape==='token'?20:0.01} max={shape==='coaster'?150:shape==='token'?100:500} step="any" value={diameter} onChange={e=>setDiameter(Number(e.target.value))}/></label>
     {shape==='disc'&&<label>Center hole diameter (mm)<input type="number" min="0" max={diameter} step="any" value={hole} onChange={e=>setHole(Number(e.target.value))}/></label>}</>}
    {shape!=='nameplate'&&shape!=='text_3d'&&shape!=='decorative_insert'&&shape!=='multicolor_sign'&&shape!=='gridfinity'&&<label>Height (mm)<input type="number" min={shape==='coaster'||shape==='token'?2:0.01} max={shape==='coaster'?8:shape==='token'?6:100} step="any" value={height} onChange={e=>setHeight(Number(e.target.value))}/></label>}
    {shape==='coaster'&&<><p>Rim width and rim height are bounded for a printable shallow lip. Check the finished diameter and total height before use.</p>
     {([['Rim width (mm)',coasterRimWidth,setCoasterRimWidth,1,12],['Rim height (mm)',coasterRimHeight,setCoasterRimHeight,0,3]] as const).map(([name,value,change,min,max])=><label key={name}>{name}<input type="number" min={min} max={max} step="any" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
    </>}
    {shape==='decorative_insert'&&<><p>Clearance is subtracted from each side of the measured opening.</p>
     {([['Clearance per side (mm)',insertClearance,setInsertClearance,0.1,2],['Base (mm)',insertBase,setInsertBase,1,20],['Relief (mm)',insertRelief,setInsertRelief,0.4,5],['Pattern repeats',insertRepeats,setInsertRepeats,2,10]] as const).map(([name,value,change,min,max])=><label key={name}>{name}<input type="number" min={min} max={max} step={name==='Pattern repeats'?1:'any'} value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
     <label>Pattern<select value={insertPattern} onChange={e=>setInsertPattern(e.target.value as typeof insertPattern)}><option value="diamond">Diamond</option><option value="ribs">Ribs</option></select></label></>}
    {shape==='keychain'&&<><p>The attachment hole sits near the left end. Clearance is measured from the hole edge to the end of the blank.</p>
     <label>Hole diameter (mm)<input type="number" min="2" max="12" step="any" value={keyHole} onChange={e=>setKeyHole(Number(e.target.value))}/></label>
     <label>Edge clearance (mm)<input type="number" min="0.8" max="10" step="any" value={keyEdge} onChange={e=>setKeyEdge(Number(e.target.value))}/></label>
     <p>Optional PNG/JPEG logo artwork becomes a bounded grayscale relief. Choose artwork or use text.</p>
     <button className="secondary" onClick={()=>void open({multiple:false,filters:[{name:'Keychain artwork',extensions:['png','jpg','jpeg']}]}).then(value=>{if(typeof value==='string'){setKeychainArtPath(value);setPrimitiveText('')}}).catch(e=>setError(String(e)))}>Choose logo artwork</button>
     <p>{keychainArtPath?keychainArtPath.split(/[\\/]/).pop():'No logo artwork selected'}</p>
     {keychainArtPath?<label>Logo relief height (mm)<input type="number" min="0.4" max="2" step="any" value={keychainArtRelief} onChange={e=>setKeychainArtRelief(Number(e.target.value))}/></label>:<>
      <label>Optional inscription<input maxLength={24} value={primitiveText} onChange={e=>setPrimitiveText(e.target.value)}/></label>
      {primitiveText.trim()&&<><FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/><label>Lettering style<select value={primitiveTextStyle} onChange={e=>setPrimitiveTextStyle(e.target.value as 'raised'|'recessed')}><option value="raised">Raised lettering</option><option value="recessed">Recessed engraving</option></select></label>
       <label>{primitiveTextStyle==='recessed'?'Engraving depth':'Text height'} (mm)<input type="number" min="0.4" max="2" step="any" value={primitiveTextHeight} onChange={e=>setPrimitiveTextHeight(Number(e.target.value))}/></label></>}</>}</>}
    {shape==='coaster'&&<><p>Optional PNG/JPEG artwork becomes a bounded grayscale relief inside the rim. The source image remains unchanged.</p>
     <button className="secondary" onClick={()=>void open({multiple:false,filters:[{name:'Coaster artwork',extensions:['png','jpg','jpeg']}]}).then(value=>{if(typeof value==='string')setCoasterArtPath(value)}).catch(e=>setError(String(e)))}>Choose artwork</button>
     <p>{coasterArtPath?coasterArtPath.split(/[\\/]/).pop():'No artwork selected'}</p>
     {coasterArtPath&&<label>Artwork relief height (mm)<input type="number" min="0.4" max="2" step="any" value={coasterArtRelief} onChange={e=>setCoasterArtRelief(Number(e.target.value))}/></label>}
     <label>Optional inscription<input maxLength={24} value={primitiveText} onChange={e=>setPrimitiveText(e.target.value)}/></label>
     {primitiveText.trim()&&<><FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/><label>Lettering style<select value={primitiveTextStyle} onChange={e=>setPrimitiveTextStyle(e.target.value as 'raised'|'recessed')}><option value="raised">Raised lettering</option><option value="recessed">Recessed engraving</option></select></label>
      <label>{primitiveTextStyle==='recessed'?'Engraving depth':'Text height'} (mm)<input type="number" min="0.4" max="2" step="any" value={primitiveTextHeight} onChange={e=>setPrimitiveTextHeight(Number(e.target.value))}/></label></>}</>}
    {shape==='token'&&<><p>Choose one supplied character image or a short inscription. Images become bounded grayscale 2.5D relief inside a round token; the worker does not infer hidden character depth or generate a full character model. Images and inscriptions cannot be combined.</p>
     {([['Rim width (mm)',coasterRimWidth,setCoasterRimWidth,0.8,6],['Rim height (mm)',coasterRimHeight,setCoasterRimHeight,0.3,2]] as const).map(([name,value,change,min,max])=><label key={name}>{name}<input type="number" min={min} max={max} step="any" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
     <button className="secondary" onClick={()=>void open({multiple:false,filters:[{name:'Token artwork',extensions:['png','jpg','jpeg']}]}).then(value=>{if(typeof value==='string'){setTokenArtPath(value);setPrimitiveText('')}}).catch(e=>setError(String(e)))}>Choose character image</button>
     <p>{tokenArtPath?tokenArtPath.split(/[\\/]/).pop():'No character image selected'}</p>
     {tokenArtPath&&<label>Image relief height (mm)<input type="number" min="0.4" max="2" step="any" value={tokenArtRelief} onChange={e=>setTokenArtRelief(Number(e.target.value))}/></label>}
     {tokenArtPath&&<section className="panel" aria-label="Optional full 3D character generation">
      <h4>Optional full 3D character</h4>
      <p>Use the configured local TripoSR worker to infer a full character mesh and fuse it to a round token base. The source image stays unchanged; generated color and texture are not retained. Real generation requires the optional model and worker.</p>
      {([['Character width (mm)',photoBustWidth,setPhotoBustWidth,30,100],['Token base diameter (mm)',photoBustBaseWidth,setPhotoBustBaseWidth,40,100],['Token base thickness (mm)',photoBustBaseHeight,setPhotoBustBaseHeight,2,10]] as const).map(([label,value,change,min,max])=><label key={label}>{label}<input type="number" min={min} max={max} step="any" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
      <label>Generation device<select value={device} onChange={e=>setDevice(e.target.value)}>{health?.generation_devices?.map(d=><option key={d.id} value={d.id}>{d.name||d.id}</option>)}</select></label>
      <label>Generation seed<input type="number" min="0" max="2147483647" value={seed} onChange={e=>setSeed(Number(e.target.value))}/></label>
      {!health?.generation_available&&<p>The local TripoSR provider is unavailable. Image-relief and licensed-font token modes remain available.</p>}
      <button className="secondary" disabled={!connected||!health?.generation_available||busy||!validPhotoGenerationSettings(photoBustWidth,photoBustBaseWidth,photoBustBaseHeight,seed,100)} onClick={()=>void processPhotoBust('P22',tokenArtPath)}>Generate full 3D character token</button>
     </section>}
     {!tokenArtPath&&<><label>Short inscription<input maxLength={24} value={primitiveText} onChange={e=>{setPrimitiveText(e.target.value);setTokenArtPath('')}}/></label>
      {primitiveText.trim()&&<><FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/><label>Lettering style<select value={primitiveTextStyle} onChange={e=>setPrimitiveTextStyle(e.target.value as 'raised'|'recessed')}><option value="raised">Raised lettering</option><option value="recessed">Recessed engraving</option></select></label>
       <label>{primitiveTextStyle==='recessed'?'Engraving depth':'Text height'} (mm)<input type="number" min="0.4" max="2" step="any" value={primitiveTextHeight} onChange={e=>setPrimitiveTextHeight(Number(e.target.value))}/></label></>}</>}</>}
    {(shape==='nameplate'||shape==='text_3d')&&<><p>Use up to four lines with 1–24 supported Latin, Greek or Cyrillic letters, digits or spaces and . _ - per line. The selected font must contain every glyph. Font and license are recorded with the result.</p>
     <label>Text<textarea rows={4} maxLength={99} value={plateText} onChange={e=>setPlateText(e.target.value)}/></label>
     <FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/>
     <label>Base thickness (mm)<input type="number" min="0.8" max="20" step="any" value={plateBase} onChange={e=>setPlateBase(Number(e.target.value))}/></label>
     <label>Letter depth or height (mm)<input type="number" min="0.4" max="10" step="any" value={plateRelief} onChange={e=>setPlateRelief(Number(e.target.value))}/></label>
     {shape==='nameplate'&&<><label><input type="checkbox" checked={plateRecessed} onChange={e=>setPlateRecessed(e.target.checked)}/> Recessed lettering</label>
     {plateRecessed&&<p>Base thickness is the material remaining beneath the deepest lettering.</p>}</>}</>}
    {shape==='multicolor_sign'&&<><p>Raised lettering is assigned a separate 3MF facet material. Confirm your slicer supports color-per-face assignments before printing.</p>
     <label>Text<textarea rows={4} maxLength={99} value={signText} onChange={e=>setSignText(e.target.value)}/></label>
     <FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/>
     <label>Base thickness (mm)<input type="number" min="0.8" max="10" step="any" value={signBase} onChange={e=>setSignBase(Number(e.target.value))}/></label>
     <label>Raised lettering height (mm)<input type="number" min="0.4" max="3" step="any" value={signRelief} onChange={e=>setSignRelief(Number(e.target.value))}/></label>
     <label>Sign body color<input type="color" value={signBaseColor} onChange={e=>setSignBaseColor(e.target.value)}/></label>
     <label>Lettering color<input type="color" value={signTextColor} onChange={e=>setSignTextColor(e.target.value)}/></label></>}
    {shape==='phone_stand'&&<><p>Set the slot to the device thickness including its case. Optional device dimensions produce a dimension-only clearance report; they do not establish stability.</p>
     <label><input type="checkbox" checked={checkStandDevice} onChange={e=>setCheckStandDevice(e.target.checked)}/> Check declared device dimensions</label>
     {checkStandDevice&&([['Device width including case (mm)',standDeviceWidth,setStandDeviceWidth,0.1,500],['Device thickness including case (mm)',standDeviceThickness,setStandDeviceThickness,0.1,40],['Fit clearance per side (mm)',standFitClearance,setStandFitClearance,0,2]] as const).map(([name,value,change,min,max])=><label key={name}>{name}<input type="number" min={min} max={max} step="any" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
     <label><input type="checkbox" checked={standCableChannel} onChange={e=>setStandCableChannel(e.target.checked)}/> Add centered charging cable notch through the front lip</label>
     {standCableChannel&&<label>Cable notch width (mm)<input type="number" min={6} max={Math.max(6,Math.min(24,width-10))} step="any" value={standCableWidth} onChange={e=>setStandCableWidth(Number(e.target.value))}/></label>}
     {([['Slot width (mm)',slot,setSlot,0.1,500],['Base thickness (mm)',standBase,setStandBase,0.1,100],['Wall thickness (mm)',wall,setWall,0.1,100],['Lip height (mm)',lip,setLip,0.1,100],['Back tilt (degrees)',tilt,setTilt,0,30]] as const).map(([name,value,change,min,max])=><label key={name}>{name}<input type="number" min={min} max={max} step="any" value={value} onChange={e=>change(Number(e.target.value))}/></label>)}
    </>}
    {shape==='trophy'&&<><p>Optional handles are fused into the cup body with the local manifold engine. Inspect wall transitions and handle strength before physical use.</p>
     <label><input type="checkbox" checked={trophyHandles} onChange={e=>setTrophyHandles(e.target.checked)}/>Add fused side handles</label>
     {trophyHandles&&<><label>Handle projection (mm)<input type="number" min={8} max={24} step="any" value={trophyHandleProjection} onChange={e=>setTrophyHandleProjection(Number(e.target.value))}/></label>
      <label>Handle tube diameter (mm)<input type="number" min={3} max={6} step="any" value={trophyHandleTube} onChange={e=>setTrophyHandleTube(Number(e.target.value))}/></label></>}
     <p>Lettering is cut into or raised above the small front plaque.</p>
     <label>Optional plaque inscription (up to four lines)<textarea rows={4} maxLength={99} value={trophyInscription} onChange={e=>setTrophyInscription(e.target.value)}/></label>
     {trophyInscription&&<><FontChoiceSelect value={printFont} onChange={setPrintFont} fonts={fontChoices}/><label>Lettering style<select value={trophyInscriptionStyle} onChange={e=>setTrophyInscriptionStyle(e.target.value as 'raised'|'recessed')}><option value="raised">Raised lettering</option><option value="recessed">Recessed engraving</option></select></label>
      <label>{trophyInscriptionStyle==='recessed'?'Engraving depth':'Raised text height'} (mm)<input type="number" min="0.4" max="1" step="any" value={trophyInscriptionHeight} onChange={e=>setTrophyInscriptionHeight(Number(e.target.value))}/></label></>}
    </>}
    {(shape==='plate'||shape==='disc')&&<label><input type="checkbox" checked={layered} onChange={e=>setLayered(e.target.checked)}/> Two material layers (3MF)</label>}
    {(shape==='plate'||shape==='disc')&&layered&&<><label>Base color<input type="color" value={baseColor} onChange={e=>setBaseColor(e.target.value)}/></label>
     <label>Top color<input type="color" value={topColor} onChange={e=>setTopColor(e.target.value)}/></label>
     <label>Top layer height (mm)<input type="number" min="0.01" max={height} step="any" value={topHeight} onChange={e=>setTopHeight(Number(e.target.value))}/></label></>}
    {!((shape==='plate'||shape==='disc')&&layered)&&shape!=='multicolor_sign'&&<PrintFormatChoice value={printFormat} onChange={setPrintFormat}/>}
    <button disabled={!connected||busy||!validToken||(shape==='dice_tray'&&diceTrayTheme==='prompt'&&!diceTrayThemePrompt.trim())||(shape==='spacer'&&spacerProfileStepPath&&!health?.step_import_available)||(shape==='phone_stand'&&standCableChannel&&(standCableWidth<6||standCableWidth>Math.min(24,width-10)||lip-standBase<3))||((shape==='plate'||shape==='disc')&&layered&&(topHeight<=0||topHeight>=height||baseColor===topColor))||(shape==='multicolor_sign'&&(!signText.trim()||signBaseColor.toLowerCase()===signTextColor.toLowerCase()))} onClick={()=>void createPrint()}>Create {shape==='token'?'P22 character token':shape==='multicolor_sign'?'multicolor 3MF geometry':(shape==='plate'||shape==='disc')&&layered?'3MF assembly':printFormat.toUpperCase()+' shape'}</button>
  </section><section className="panel"><h3>SVG extrusion</h3>
   <p>Supports up to 16 closed polygon/path contours, bounded curves and transforms, percentages against the SVG viewBox or viewport, and em/ex/rem shape lengths. Inline styles and local CSS classes may set fill and fill-rule only. Nested contours form through-holes and islands; optional bridges connect islands to surrounding material. Unsupported SVG elements, CSS properties, external resources and unit-bearing path coordinates are rejected.</p>
   <label><input type="checkbox" checked={cutter} onChange={e=>{setCutter(e.target.checked);setSvgHeight(e.target.checked?15:3)}}/> Use tapered cookie-cutter wall · P31</label>
   {cutter&&<><p>Cookie cutters require a strictly convex outline. Width sets the inner opening.</p>
    <label>Wall thickness (mm)<input type="number" min="0.6" max="5" step="any" value={cutterWall} onChange={e=>setCutterWall(Number(e.target.value))}/></label>
    <label>Tip thickness (mm)<input type="number" min="0.2" max={cutterWall} step="any" value={cutterTip} onChange={e=>setCutterTip(Number(e.target.value))}/></label></>}
   <button onClick={()=>void chooseSvg()}>Choose SVG</button>
   <p>{svgPath?svgPath.split(/[\\/]/).pop():'No SVG selected'}</p>
   <label>Width (mm)<input type="number" min="1" max={cutter?490:500} step="any" value={svgWidth} onChange={e=>setSvgWidth(Number(e.target.value))}/></label>
   <label>{printTemplateId==='T54'&&lineArtComposition==='plaque'?'Raised line-art height (mm)':printTemplateId==='T54'&&lineArtComposition==='stamp'?'Mirrored stamp relief (mm)':'Height (mm)'}<input type="number" min={cutter?3:printTemplateId==='T54'&&(lineArtComposition==='plaque'||lineArtComposition==='stamp')?0.2:0.1} max={cutter?50:printTemplateId==='T54'&&lineArtComposition==='plaque'?5:printTemplateId==='T54'&&lineArtComposition==='stamp'?2:100} step="any" value={svgHeight} onChange={e=>setSvgHeight(Number(e.target.value))}/></label>
   {printTemplateId==='T54'&&!cutter&&<><p>3D line-art mode checks that the outline survives an inward offset of half the requested width and returns within 0.01 mm when restored.</p>
    <label>Composition<select value={lineArtComposition} onChange={e=>{const value=e.target.value as LineArtComposition;setLineArtComposition(value);setSvgHeight(value==='plaque'||value==='stamp'?0.8:3);if(value!=='plaque')setPlaqueBaseThickness(1.6)}}><option value="stencil">Stencil / line-art outline</option><option value="keychain">Keychain with 5 mm attachment hole</option><option value="plaque">Raised line-art plaque</option><option value="stamp">Mirrored hand stamp</option></select></label>
    {lineArtComposition==='keychain'&&<p>The worker adds a fused loop and connector. The source line art must form one connected body; inspect the hole and connector before printing.</p>}
    {lineArtComposition==='plaque'&&<><p>The artwork is raised over a rectangular fused base with a 2 mm border. The backing supports separated contours.</p><label>Base thickness (mm)<input type="number" min="0.8" max="5" step="0.1" value={plaqueBaseThickness} onChange={e=>setPlaqueBaseThickness(Number(e.target.value))}/></label></>}
    {lineArtComposition==='stamp'&&<><p>The stamp face is mirrored horizontally for an upright paper impression. Raised artwork joins a rectangular head with a fused centered handle; stamps need a head footprint at least 8 mm deep.</p><label>Head thickness (mm)<input type="number" min="3" max="10" step="0.1" value={stampHeadThickness} onChange={e=>setStampHeadThickness(Number(e.target.value))}/></label><label>Handle height (mm)<input type="number" min="8" max="40" step="1" value={stampHandleHeight} onChange={e=>setStampHandleHeight(Number(e.target.value))}/></label></>}
    <label>SVG path cleanup editor<textarea rows={8} spellCheck={false} value={svgSource} onChange={e=>{setSvgSource(e.target.value);setSvgSourceEdited(true);setSvgContourPreview(null);setSvgContourPreviewSource('')}} aria-label="Editable SVG source"/></label>
    <p>Edit the selected SVG markup here before extrusion. Edits are size-bounded and still pass through the same supported SVG parser and minimum-width checks. The selected source file is left untouched.</p>
    {svgSourceEdited&&!validEditableSvgSource(svgSource)&&<p role="alert">Edited SVG source must contain text and stay within 256 KiB.</p>}
    <button disabled={!connected||busy||!validEditableSvgSource(svgSource)} onClick={()=>void previewSvgContours()}>Preview editable contours</button>
    {svgContourPreview&&svgContourPreviewSource===svgSource&&svgContourPreviewWidth===svgWidth&&<div className="svg-contour-editor">
     <p>Parsed contour preview · {svgContourPreview.contours.length} contours · {svgContourPreviewWidth.toFixed(1)} mm wide. Select a contour or point, then apply bounded coordinate changes. Refresh the preview to recheck nesting.</p>
     <svg role="img" aria-label="Parsed SVG line-art contour preview" viewBox={`0 0 ${svgContourPreview.width_mm} ${svgContourPreview.height_mm}`} width="100%" height="260" preserveAspectRatio="xMidYMid meet" style={{border:'1px solid var(--line)',borderRadius:8,background:'var(--bg)'}}>
      <path d={svgContourPreview.contours.map(editableContourPath).join(' ')} fill="#d9e2f0" fillRule="evenodd"/>
      {svgContourPreview.contours.map((contour,index)=><path key={`contour-${index}`} d={editableContourPath(contour)} fill="none" stroke={activeSvgContour===index?'#e76f00':'#285078'} strokeWidth="0.35" role="button" tabIndex={0} aria-label={`Select contour ${index+1}`} onClick={()=>{setActiveSvgContour(index);setActiveSvgPoint(0);setSvgPointX(contour.points[0]?.[0]??0);setSvgPointY(contour.points[0]?.[1]??0)}} onKeyDown={event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();setActiveSvgContour(index);setActiveSvgPoint(0);setSvgPointX(contour.points[0]?.[0]??0);setSvgPointY(contour.points[0]?.[1]??0)}}}/>)}
      {svgContourPreview.contours[activeSvgContour]?.points.map(([x,y],index)=><circle key={`point-${index}`} cx={x} cy={y} r={0.45} fill={activeSvgPoint===index?'#e76f00':'#fff'} stroke="#16324f" strokeWidth="0.15" role="button" tabIndex={0} aria-label={`Select point ${index+1} of contour ${activeSvgContour+1}`} onClick={()=>{setActiveSvgPoint(index);setSvgPointX(x);setSvgPointY(y)}} onKeyDown={event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();setActiveSvgPoint(index);setSvgPointX(x);setSvgPointY(y)}}}/>)}
     </svg>
     <label>Contour<select value={activeSvgContour} onChange={event=>{const index=Number(event.target.value);const point=svgContourPreview.contours[index]?.points[0]??[0,0];setActiveSvgContour(index);setActiveSvgPoint(0);setSvgPointX(point[0]);setSvgPointY(point[1])}}>{svgContourPreview.contours.map((contour,index)=><option key={index} value={index}>Contour {index+1} · {contour.depth===0?'outer contour':contour.depth%2?'hole':'island'}</option>)}</select></label>
     <label>Move selected contour X (mm)<input type="number" step="0.1" value={svgContourDeltaX} onChange={event=>setSvgContourDeltaX(Number(event.target.value))}/></label>
     <label>Move selected contour Y (mm)<input type="number" step="0.1" value={svgContourDeltaY} onChange={event=>setSvgContourDeltaY(Number(event.target.value))}/></label>
     <button disabled={svgContourDeltaX===0&&svgContourDeltaY===0} onClick={()=>applySvgContourEdit(()=>moveSvgContour(svgContourPreview.contours,activeSvgContour,svgContourDeltaX,svgContourDeltaY))}>Move selected contour</button>
     <label>Selected point X (mm)<input type="number" step="0.1" value={svgPointX} onChange={event=>setSvgPointX(Number(event.target.value))}/></label>
     <label>Selected point Y (mm)<input type="number" step="0.1" value={svgPointY} onChange={event=>setSvgPointY(Number(event.target.value))}/></label>
     <button disabled={!svgContourPreview.contours[activeSvgContour]} onClick={()=>applySvgContourEdit(()=>moveSvgContourPoint(svgContourPreview.contours,activeSvgContour,activeSvgPoint,svgPointX,svgPointY))}>Set selected point</button>
    </div>}
    <label>Minimum feature width (mm)<input type="number" min="0.2" max="10" step="0.1" value={minimumFeatureWidth} onChange={e=>setMinimumFeatureWidth(Number(e.target.value))}/></label></>}
   {!cutter&&(printTemplateId!=='T54'||lineArtCompositionSupportsBridges(lineArtComposition))&&<><label><input type="checkbox" checked={bridgeEnabled} onChange={e=>setBridgeEnabled(e.target.checked)}/> Connect nested stencil islands</label>
    {bridgeEnabled&&<label>Bridge width (mm)<input type="number" min="0.6" max="10" step="0.1" value={bridgeWidth} onChange={e=>setBridgeWidth(Number(e.target.value))}/></label>}
    {printTemplateId==='T54'&&bridgeEnabled&&bridgeWidth<minimumFeatureWidth&&<p role="alert">Bridge width must meet the requested minimum feature width.</p>}</>}
   <PrintFormatChoice value={printFormat} onChange={setPrintFormat}/>
   <button disabled={!connected||!svgPath||busy||(printTemplateId==='T54'&&(!validLineArtSettings(svgWidth,minimumFeatureWidth,lineArtComposition)||(bridgeEnabled&&bridgeWidth<minimumFeatureWidth)||(svgSourceEdited&&!validEditableSvgSource(svgSource))||(lineArtComposition==='plaque'&&!validPlaqueSettings(plaqueBaseThickness,svgHeight))||(lineArtComposition==='stamp'&&!validStampSettings(svgWidth,svgHeight,stampHeadThickness,stampHandleHeight))))} onClick={()=>void extrudeSvg()}>{cutter?'Create cookie cutter':printTemplateId==='T54'?`Create ${printFormat.toUpperCase()} ${lineArtComposition==='keychain'?'keychain':lineArtComposition==='plaque'?'plaque':lineArtComposition==='stamp'?'mirrored stamp':'line-art'} mesh`:printFormat==='3mf'?'Create stencil 3MF':'Extrude SVG copy'}</button>
  </section><section className="panel"><h3>Raster to SVG</h3>
   <p>Threshold a PNG or JPEG into bounded straight-edge contours. Transparent pixels are treated as white. Review the saved SVG before extrusion; diagonal-touching regions and highly complex outlines are rejected.</p>
   <button onClick={()=>void open({multiple:false,filters:[{name:'Raster image',extensions:['png','jpg','jpeg']}]}).then(v=>{if(typeof v==='string')setRasterPath(v)}).catch(e=>setError(String(e)))}>Choose PNG or JPEG</button>
   <p>{rasterPath?rasterPath.split(/[\\/]/).pop():'No image selected'}</p>
   <label>Foreground threshold<input type="number" min="1" max="254" value={rasterThreshold} onChange={e=>setRasterThreshold(Number(e.target.value))}/></label>
   <label>Minimum foreground area (pixels)<input type="number" min="1" max="10000" value={rasterMinArea} onChange={e=>setRasterMinArea(Number(e.target.value))}/></label>
   <label>Contour simplification (pixels)<input type="number" min="0" max="5" step="0.1" value={rasterSimplify} onChange={e=>setRasterSimplify(Number(e.target.value))}/></label>
   <label>Stencil width (mm)<input type="number" min="1" max="500" step="any" value={svgWidth} onChange={e=>setSvgWidth(Number(e.target.value))}/></label>
   <label>{printTemplateId==='T54'&&lineArtComposition==='plaque'?'Raised line-art height (mm)':printTemplateId==='T54'&&lineArtComposition==='stamp'?'Mirrored stamp relief (mm)':'Stencil depth (mm)'}<input type="number" min={printTemplateId==='T54'&&(lineArtComposition==='plaque'||lineArtComposition==='stamp')?0.2:0.1} max={printTemplateId==='T54'&&lineArtComposition==='plaque'?5:printTemplateId==='T54'&&lineArtComposition==='stamp'?2:100} step="any" value={svgHeight} onChange={e=>setSvgHeight(Number(e.target.value))}/></label>
   {printTemplateId==='T54'&&<><label>Composition<select value={lineArtComposition} onChange={e=>{const value=e.target.value as LineArtComposition;setLineArtComposition(value);setSvgHeight(value==='plaque'||value==='stamp'?0.8:3);if(value!=='plaque')setPlaqueBaseThickness(1.6)}}><option value="stencil">Stencil / line-art outline</option><option value="keychain">Keychain with 5 mm attachment hole</option><option value="plaque">Raised line-art plaque</option><option value="stamp">Mirrored hand stamp</option></select></label>
    {lineArtComposition==='keychain'&&<p>The converted image must form one connected body. The worker adds a fused loop and connector; inspect the result before printing.</p>}
    {lineArtComposition==='plaque'&&<><p>The artwork is raised over a rectangular fused base with a 2 mm border. The backing supports separated contours.</p><label>Base thickness (mm)<input type="number" min="0.8" max="5" step="0.1" value={plaqueBaseThickness} onChange={e=>setPlaqueBaseThickness(Number(e.target.value))}/></label></>}
    {lineArtComposition==='stamp'&&<><p>The stamp face is mirrored horizontally for an upright paper impression. Raised artwork joins a rectangular head with a fused centered handle; stamps need a head footprint at least 8 mm deep.</p><label>Head thickness (mm)<input type="number" min="3" max="10" step="0.1" value={stampHeadThickness} onChange={e=>setStampHeadThickness(Number(e.target.value))}/></label><label>Handle height (mm)<input type="number" min="8" max="40" step="1" value={stampHandleHeight} onChange={e=>setStampHandleHeight(Number(e.target.value))}/></label></>}
    <label>Minimum feature width (mm)<input type="number" min="0.2" max="10" step="0.1" value={minimumFeatureWidth} onChange={e=>setMinimumFeatureWidth(Number(e.target.value))}/></label></>}
   {(printTemplateId!=='T54'||lineArtCompositionSupportsBridges(lineArtComposition))&&<label><input type="checkbox" checked={rasterBridgeEnabled} onChange={e=>setRasterBridgeEnabled(e.target.checked)}/> Connect nested island bridges</label>}
   {rasterBridgeEnabled&&<label>Bridge width (mm)<input type="number" min="0.6" max="10" step="0.1" value={rasterBridgeWidth} onChange={e=>setRasterBridgeWidth(Number(e.target.value))}/></label>}
   {printTemplateId==='T54'&&rasterBridgeEnabled&&rasterBridgeWidth<minimumFeatureWidth&&<p role="alert">Bridge width must meet the requested minimum feature width.</p>}
   <PrintFormatChoice value={printFormat} onChange={setPrintFormat}/>
   <button disabled={!connected||!rasterPath||busy} onClick={()=>void vectorizeRaster()}>Create reviewable SVG</button>
   <button disabled={!connected||!rasterPath||busy||(printTemplateId==='T54'&&(!validLineArtSettings(svgWidth,minimumFeatureWidth,lineArtComposition)||(rasterBridgeEnabled&&rasterBridgeWidth<minimumFeatureWidth)||(lineArtComposition==='plaque'&&!validPlaqueSettings(plaqueBaseThickness,svgHeight))||(lineArtComposition==='stamp'&&!validStampSettings(svgWidth,svgHeight,stampHeadThickness,stampHandleHeight))))} onClick={()=>void createRasterStencil()}>{printTemplateId==='T54'&&lineArtComposition==='plaque'?'Create raised plaque':printTemplateId==='T54'&&lineArtComposition==='stamp'?'Create mirrored stamp':`Create ${printFormat.toUpperCase()} ${printTemplateId==='T54'&&lineArtComposition==='keychain'?'keychain':'stencil'} mesh`}</button>
  </section><section className="panel"><h3>Binary STL print checks</h3>
   <p>Checks edge topology and dimensions for up to 100,000 triangles. Wall thickness and self-intersections require separate inspection.</p>
   <form onSubmit={e=>{e.preventDefault();void search()}}><label>Search indexed STL models<input value={query} onChange={e=>setQuery(e.target.value)}/></label><button disabled={busy}>Search</button></form>
   <label>Model<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select a model</option>{models.map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
   <label>Millimeters per model unit<input type="number" min="0.000001" max="1000000" step="any" value={printUnits} onChange={e=>setPrintUnits(Number(e.target.value))}/></label>
   <button disabled={!connected||!selected||busy||!validStudioTransform(printUnits,[0,0,0])} onClick={()=>void inspectPrint()}>Check print topology</button>
  </section><Printing/></>}
  {section==='Automation Studio'&&<><h3>Workflow templates</h3><p>Versioned recipes for bounded mesh operations, including SVG-first extrusion workflows.</p>
   {!connected&&<p>Connect to load available templates.</p>}
   <label>Search templates<input value={templateQuery} onChange={e=>setTemplateQuery(e.target.value)}/></label>
   <div className="view-angles">{templates.filter(t=>t.name.toLowerCase().includes(templateQuery.toLowerCase())).map(t=><span key={t.id}>
    <button className={templateId===t.id&&!custom?'':'secondary'} onClick={()=>{setTemplateId(t.id);setCustom(false)}}>{t.name} v{t.version}</button>
    <button className="secondary" aria-label={'Favorite '+t.name} aria-pressed={favorites.includes(t.id)} onClick={()=>favorite(t.id)}>{favorites.includes(t.id)?'★':'☆'}</button>
   </span>)}</div>
   <label><input type="checkbox" checked={custom} onChange={e=>setCustom(e.target.checked)}/> Edit custom workflow</label>
   {custom?<><label><input type="checkbox" checked={visualWorkflow} onChange={e=>setVisualWorkflow(e.target.checked)}/> Visual editor</label>
    {visualWorkflow?<WorkflowEditor value={steps} onChange={setSteps}/>:<label>Workflow steps (JSON)<textarea rows={8} value={steps} onChange={e=>setSteps(e.target.value)}/></label>}</>:templates.find(t=>t.id===templateId)?.transform&&<>
    <label>Uniform scale<input type="number" step="any" value={scale} onChange={e=>setScale(Number(e.target.value))}/></label>
    {['X','Y','Z'].map((axis,i)=><label key={axis}>Translation {axis}<input type="number" step="any" value={translation[i]} onChange={e=>setTranslation(old=>old.map((v,j)=>j===i?Number(e.target.value):v))}/></label>)}
   </>}
   <form onSubmit={e=>{e.preventDefault();void search()}}><label>Search indexed mesh models<input value={query} onChange={e=>setQuery(e.target.value)}/></label><label>Workflow source format<select disabled={!custom} value={workflowSourceFormat} onChange={e=>setWorkflowSourceFormat(e.target.value as 'stl'|'obj'|'ply')}><option value="stl">STL</option><option value="obj">OBJ</option><option value="ply">PLY</option></select></label><button disabled={busy}>Search</button></form>
   {custom&&!svgWorkflow&&<label><input type="checkbox" checked={batch} onChange={e=>{setBatch(e.target.checked);setBatchModels([])}}/> Batch up to 32 models</label>}
   {custom&&svgWorkflow?<><label>SVG source file</label><button onClick={()=>void open({multiple:false,filters:[{name:'SVG',extensions:['svg']}]}).then(v=>{if(typeof v==='string')setWorkflowSvgPath(v)}).catch(e=>setError(String(e)))}>Choose workflow SVG</button><p>{workflowSvgPath?workflowSvgPath.split(/[\\/]/).pop():'No SVG selected'}</p>
    <button disabled={!connected||!workflowSvgPath||busy} onClick={()=>void runSvgWorkflow()}>Run SVG workflow</button></>:
   custom&&batch?<><p>{batchModels.length} source model{batchModels.length===1?'':'s'} selected across format searches.</p><fieldset><legend>Source models · {workflowSourceFormat.toUpperCase()}</legend>{models.map(m=><label key={m.id}><input type="checkbox" checked={batchModels.includes(String(m.id))}
    disabled={batchModels.length>=32&&!batchModels.includes(String(m.id))} onChange={e=>setBatchModels(old=>e.target.checked?(old.includes(String(m.id))?old:[...old,String(m.id)]):old.filter(id=>id!==String(m.id)))}/> {m.name} <small>{m.format.toUpperCase()}</small></label>)}</fieldset>
    <button disabled={!connected||!batchModels.length||busy} onClick={()=>void runBatch()}>Run batch</button></>:
   <><label>Source model<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select a model</option>{models.map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
    <button disabled={!connected||!selected||busy||(!custom&&!templates.length)||!workflowSourceMatches(custom,selectedModel?.format,workflowSourceFormat)} onClick={()=>void runWorkflow()}>Run workflow</button></>}
    {custom&&connected&&<section className="panel"><h3>Saved workflow recipes</h3>
     <label>Recipe<select value={recipeId} onChange={e=>{setRecipeId(e.target.value);
      const selectedRecipe=recipes.find(r=>r.id===e.target.value);if(selectedRecipe){setRecipeName(selectedRecipe.name);setRecipeVersion(selectedRecipe.version)}}}>
      <option value="">New recipe</option>{recipes.map(r=><option key={r.id} value={r.id}>{r.name} · v{r.version}</option>)}</select></label>
     {recipeId&&<><label>Version<input type="number" min="1" max={recipes.find(r=>r.id===recipeId)?.version??1} step="1"
      value={recipeVersion} onChange={e=>setRecipeVersion(Number(e.target.value))}/></label>
      <button disabled={busy||!Number.isInteger(recipeVersion)||recipeVersion<1||recipeVersion>(recipes.find(r=>r.id===recipeId)?.version??1)}
       onClick={()=>void loadRecipe()}>Load version</button></>}
     <label>Recipe name<input maxLength={80} value={recipeName} onChange={e=>setRecipeName(e.target.value)}/></label>
     <button disabled={busy} onClick={()=>void saveRecipe(false)}>Save as new recipe</button>
     <button disabled={busy||!recipeId} onClick={()=>void saveRecipe(true)}>Save new version</button>
     <label>Portable recipe JSON<textarea rows={6} value={recipeJson} onChange={e=>setRecipeJson(e.target.value)}/></label>
     <button className="secondary" onClick={()=>{try{setRecipeJson(JSON.stringify(currentRecipe(),null,2));setError('')}catch(e){setError(String(e))}}}>Prepare JSON export</button>
     <button className="secondary" onClick={importRecipe}>Load JSON into editor</button>
    </section>}
    {custom&&!batch&&!svgWorkflow&&<section className="panel"><h3>Recurring workflow</h3>
     <p>Runs while the Studio service is active. Missed intervals are combined and overlapping runs are skipped.</p>
     <label>Interval (seconds)<input type="number" min="60" max="86400" step="1" value={intervalSeconds} onChange={e=>setIntervalSeconds(Number(e.target.value))}/></label>
     <button disabled={!connected||!selected||busy||!Number.isInteger(intervalSeconds)||intervalSeconds<60||intervalSeconds>86400} onClick={()=>void scheduleWorkflow()}>Create schedule</button>
    </section>}
    {connected&&<section className="panel"><h3>Saved schedules</h3><button className="secondary" onClick={()=>void refreshSchedules().catch(e=>setError(String(e)))}>Refresh</button>
     {!schedules.length&&<p>No recurring workflows.</p>}
     {schedules.map(s=><article key={s.id}><p>{s.enabled?'Active':'Paused'} · Every {s.interval_seconds} seconds</p>
      {s.enabled&&<p>Next run {new Date(s.next_run*1000).toLocaleString()}</p>}
      <button disabled={busy} onClick={()=>void changeSchedule(s.id,s.enabled?'pause':'resume')}>{s.enabled?'Pause':'Resume'}</button>
      <button className="secondary" disabled={busy} onClick={()=>void changeSchedule(s.id,'delete')}>Delete schedule</button></article>)}
    </section>}
  </>}
  {section==='Processing Center'&&<><h3>Studio jobs</h3>{!connected&&<p>Connect to view service jobs.</p>}{connected&&!jobs.length&&<p>No Studio jobs yet.</p>}
   {Array.from(batchGroups,([batchId,batchJobs])=><BatchComparison key={batchId} batchId={batchId} jobs={batchJobs}/>)}
   {jobs.map(j=><article className="panel" key={j.id}><strong>{j.request.operation} · {j.status}</strong>{j.batch_id&&<p>Batch {j.batch_id.slice(0,8)}</p>}<progress max={1} value={j.progress}/>
    {j.error&&<p role="alert">{j.error}</p>}{j.result?.triangles!==undefined&&<p>{j.result.triangles.toLocaleString()} triangles · {j.result.degenerate_triangles} degenerate</p>}
    {j.result?.unfilled_holes!==undefined&&j.result.unfilled_holes>0&&<p>{j.result.unfilled_holes} hole(s) left unfilled because the boundary is nonplanar or outside the supported limits.</p>}
    {j.result?.reoriented_faces!==undefined&&<p>Winding adjusted on {j.result.reoriented_faces} triangle(s) · {j.result.closed_components} closed component(s) oriented outward.</p>}
    {j.result?.max_vertex_displacement!==undefined&&<p>Clustering vertex displacement · max {j.result.max_vertex_displacement.toFixed(5)} · RMS {j.result.rms_vertex_displacement?.toFixed(5)}</p>}
    {j.result?.feature_width_check&&<p>T54 minimum outline width passed · requested {j.result.feature_width_check.minimum_feature_width_mm.toFixed(2)} mm · maximum sampled boundary deviation {j.result.feature_width_check.maximum_sampled_boundary_deviation_mm.toFixed(5)} mm · {j.result.feature_width_check.samples_per_contour_edge} samples per contour edge.</p>}
    {j.result?.keychain_attachment&&<p>T54 fused keychain loop · {j.result.keychain_attachment.hole_diameter_mm.toFixed(1)} mm clear hole · {j.result.keychain_attachment.outer_diameter_mm.toFixed(1)} mm outer diameter · {j.result.keychain_attachment.minimum_ring_wall_mm.toFixed(1)} mm ring wall and connector. Verify the opening and print strength for the selected material.</p>}
    {j.result?.plaque_report&&<p>T54 raised plaque · {j.result.plaque_report.base_footprint_mm.map(value=>value.toFixed(1)).join(' × ')} mm backing · {j.result.plaque_report.base_thickness_mm.toFixed(1)} mm base · {j.result.plaque_report.relief_height_mm.toFixed(1)} mm raised line art · {j.result.plaque_report.border_margin_mm.toFixed(1)} mm border · {j.result.plaque_report.total_height_mm.toFixed(1)} mm total height. Check thin features and slicer settings.</p>}
    {j.result?.template==='X08'&&<p>X08 photo bust · {j.result.engine||'local engine'} · body {j.result.body_width_mm?.toFixed(1)} × {j.result.body_depth_mm?.toFixed(1)} × {j.result.body_height_mm?.toFixed(1)} mm · round base {j.result.base_width_mm?.toFixed(1)} × {j.result.base_height_mm?.toFixed(1)} mm · {j.result.generation_triangles?.toLocaleString()} generated triangles · {j.result.color_texture_preserved?'texture retained':'color and texture not retained'}. Review inferred portrait depth before printing.</p>}\n    {j.result?.stamp_report&&<p>T54 mirrored hand stamp · {j.result.stamp_report.face_footprint_mm.map(value=>value.toFixed(1)).join(' × ')} mm face · {j.result.stamp_report.relief_height_mm.toFixed(1)} mm raised art · {j.result.stamp_report.head_thickness_mm.toFixed(1)} mm head · {j.result.stamp_report.handle_diameter_mm.toFixed(1)} × {j.result.stamp_report.handle_height_mm.toFixed(1)} mm handle · {j.result.stamp_report.total_height_mm.toFixed(1)} mm total. Verify mirror orientation and inspect the print before use.</p>}
    {j.result?.template==='P22'&&<p>P22 full 3D character token · {j.result.engine||'local engine'} · character width {j.result.body_width_mm?.toFixed(1)} mm · round base {j.result.base_width_mm?.toFixed(1)} × {j.result.base_height_mm?.toFixed(1)} mm · {j.result.generation_triangles?.toLocaleString()} generated triangles. Color and texture are not retained; inspect the inferred mesh and slicer result before printing.</p>}
    {j.result?.relief_report&&<p>{j.result.template==='P15'?'P15 grayscale relief plaque':j.result.template==='P16'?'P16 photo ornament':'T55 grayscale 2.5D relief'} · {j.result.relief_report.width_mm.toFixed(1)} × {j.result.relief_report.depth_mm.toFixed(1)} mm · {j.result.relief_report.base_thickness_mm.toFixed(1)} mm base + {j.result.relief_report.relief_amplitude_mm.toFixed(1)} mm relief · surface height {j.result.relief_report.minimum_surface_height_mm.toFixed(2)}–{j.result.relief_report.maximum_height_mm.toFixed(2)} mm (configured ceiling {j.result.relief_report.configured_maximum_height_mm.toFixed(1)} mm) · {j.result.relief_report.grid_cells.join(' × ')} samples · {j.result.relief_report.method}</p>}
    {j.result?.ornament_report&&<p>Integrated ornament loop · {j.result.ornament_report.loop_outer_diameter_mm.toFixed(1)} mm outer × {j.result.ornament_report.loop_hole_diameter_mm.toFixed(1)} mm through-hole · {j.result.ornament_report.connector_width_mm.toFixed(1)} mm connector · {j.result.ornament_report.closed_manifold?'closed fused mesh':'mesh validation failed'}. Verify slicer orientation and print strength before hanging.</p>}
    {j.result?.lossless&&<p>Lossless archive · {j.result.input_bytes?.toLocaleString()} source bytes · {j.result.archive_bytes?.toLocaleString()} archive bytes · {j.result.archive_bytes_saved?.toLocaleString()} bytes saved (negative means larger) · {((j.result.archive_ratio??1)*100).toFixed(1)}% of source size · SHA-256 {j.result.source_sha256}</p>}
    {j.result?.successful_files!==undefined&&<><p>GLB batch packaging · ZIP level {j.result.compression_level} · {j.result.successful_files} files · {j.result.failed_files} failed · {j.result.input_bytes?.toLocaleString()} input bytes → {j.result.archive_bytes?.toLocaleString()} ZIP bytes · {j.result.archive_bytes_saved?.toLocaleString()} bytes saved (negative means larger) · GLB JSON compaction saved {j.result.glb_json_bytes_saved?.toLocaleString()} bytes across {j.result.glb_json_compacted_files} files · {j.result.sha256}</p>{glbGeometryOptimizationSummary(j.result)&&<p>{glbGeometryOptimizationSummary(j.result)}</p>}{glbGeometrySimplificationSummary(j.result)&&<p>{glbGeometrySimplificationSummary(j.result)}</p>}{j.result.files?.filter(file=>file.status==='failed').map(file=><p key={file.name}>Failed: {file.name} · {file.error}</p>)}</>}
    {j.result&&<LODOutputs jobId={j.id} result={j.result} onExport={(id,importToLibrary,format,intermediate,artifactSha256)=>void exportJob(id,importToLibrary,format,intermediate,artifactSha256)}/>}
    {j.request.operation==='workflow'&&j.result&&<><WorkflowStepArtifacts jobId={j.id} result={j.result} onExport={(id,importToLibrary,format,intermediate,artifactSha256)=>void exportJob(id,importToLibrary,format,intermediate,artifactSha256)}/>{j.status==='completed'&&<WorkflowStepReruns jobId={j.id} result={j.result} onRerun={(id,stepId)=>void rerunWorkflowStep(id,stepId)} disabled={busy}/>}</>}
    {j.request.operation==='stl_to_obj'&&j.result?.format==='obj'&&<p>OBJ conversion · {j.result.triangles?.toLocaleString()} triangles · {j.result.vertices?.toLocaleString()} vertices · {j.result.output_bytes?.toLocaleString()} bytes</p>}
    {(j.request.operation==='obj_to_ply'||j.request.operation==='ply_to_obj')&&j.result?.format&&<p>{j.result.format.toUpperCase()} conversion · {j.result.triangles?.toLocaleString()} triangles · {j.result.vertices?.toLocaleString()} vertices · {j.result.output_bytes?.toLocaleString()} bytes · source SHA-256 {j.result.source_sha256}{j.result.losses?.map(loss=><span key={loss}> · {loss}</span>)}</p>}
    {['quad_remesh','blender_mesh'].includes(j.request.operation)&&j.result?.format==='obj'&&<><p>{j.result.engine_id||'External mesh engine'} · {j.result.validation?.quad_faces?.toLocaleString()??'—'} quad faces · target {j.result.validation?.target_quads?.toLocaleString()??'—'} · delta {j.result.validation?.quad_count_delta?.toLocaleString()??'—'} · topology report available · {j.result.output_bytes?.toLocaleString()} bytes</p>{j.result.validation?.quality_gate&&<p>Sampled deviation gate: {j.result.validation.quality_gate.status}.</p>}{j.result.validation?.surface_deviation?.status==='sampled'?<p>Sampled bidirectional surface deviation · max {j.result.validation.surface_deviation.max_distance?.toFixed(5)} · RMS {j.result.validation.surface_deviation.rms_distance?.toFixed(5)} {j.result.validation.surface_deviation.units} · {j.result.validation.surface_deviation.sample_count} samples. Diagnostic estimate; not a certified Hausdorff bound.</p>:j.result.validation?.surface_deviation&&<p>Surface deviation was not computed ({j.result.validation.surface_deviation.reason}).</p>}</>}
    {j.result?.target_triangles!==undefined&&<><p>Low-poly result · {j.result.source_triangles?.toLocaleString()} source triangles → {j.result.triangles?.toLocaleString()} (maximum {j.result.target_triangles.toLocaleString()}) · max vertex displacement {j.result.max_vertex_displacement?.toFixed(5)}</p>{j.result.silhouette_error&&<p>{silhouetteErrorSummary(j.result.silhouette_error)}</p>}</>}
    {j.request.operation==='split_stl'&&j.result?.parts!==undefined&&<p>{segmentationSummary(j.result)} · {j.result.triangles?.toLocaleString()} source triangles · SHA-256 {j.result.source_sha256}{j.result.source_conversion&&<> · Converted from {j.result.source_conversion.source_format.toUpperCase()} ({j.result.source_conversion.input_bytes.toLocaleString()} input bytes)</>}</p>}
    {j.result?.dimensions_mm&&<div><p>Dimensions {j.result.dimensions_mm.map(v=>v.toFixed(2)).join(' × ')} mm</p>
     {j.result.template==='P21'&&diceTraySummary(j.result.fit_report)&&<p>{diceTraySummary(j.result.fit_report)}</p>}
     {j.result.template==='P22'&&tokenSummary(j.result.fit_report)&&<p>{tokenSummary(j.result.fit_report)}</p>}
     {j.result.fit_report?.fit_check==='dimension_only'&&<p>Phone fit check · {j.result.fit_report.device_width_mm} mm device in {j.result.fit_report.stand_width_mm} mm stand: {j.result.fit_report.width_clearance_per_side_mm?.toFixed(2)} mm per side (requested at least {j.result.fit_report.fit_clearance_per_side_mm?.toFixed(2)} mm) · {j.result.fit_report.device_thickness_mm} mm device in {j.result.fit_report.slot_width_mm} mm slot: {j.result.fit_report.slot_clearance_per_side_mm?.toFixed(2)} mm per side (requested at least {j.result.fit_report.fit_clearance_per_side_mm?.toFixed(2)} mm). Declared dimensions only; stability is not assessed.</p>}
     {j.result.fit_report?.cable_channel&&<p>Phone stand cable notch · {j.result.fit_report.cable_channel.width_mm} mm wide through the front lip, opening {j.result.fit_report.cable_channel.opening_height_mm} mm high into the slot. Check connector fit and print strength.</p>}
     {j.result.fit_report?.light_strip_channel&&<p>Light-strip channel · {j.result.fit_report.light_strip_channel.orientation} · {j.result.fit_report.light_strip_channel.channel_length_mm.toFixed(1)} mm long × {j.result.fit_report.light_strip_channel.channel_width_mm.toFixed(1)} mm wide × {j.result.fit_report.light_strip_channel.channel_depth_mm.toFixed(1)} mm deep · {j.result.fit_report.light_strip_channel.remaining_floor_mm.toFixed(1)} mm floor remains. Declared dimensions only; strip and wiring fit are not verified.</p>}
     {j.result.fit_report?.service_access&&<p>Left-side service opening · {j.result.fit_report.service_access.width_mm.toFixed(1)} × {j.result.fit_report.service_access.height_mm.toFixed(1)} mm · no cover included. Verify access clearance and enclosure strength.</p>}
     {spacerFitSummary(j.result?.fit_report)}
     <p>{j.result.closed_consistent_edges?'Closed, consistently wound edges':'Topology needs review'} · {j.result.boundary_edges} boundary edges · {j.result.nonmanifold_edges} nonmanifold edges · {j.result.inconsistent_winding_edges} winding errors</p>
     {j.result.manifold_valid!==undefined&&<p>{j.result.manifold_valid?'Manifold backend: valid':'Manifold backend: rejected'}{j.result.manifold_valid&&j.result.manifold_volume_mm3!==undefined?` · ${j.result.manifold_components} component(s) · ${j.result.manifold_volume_mm3.toFixed(2)} mm³`:''}</p>}
     {j.result.manifold_error&&<p>{j.result.manifold_error}</p>}
     {j.result.limitations?.map(v=><p key={v}>{v}</p>)}</div>}
    <div className="view-angles">{['queued','running'].includes(j.status)&&<button onClick={()=>void action(j.id,'cancel')}>Cancel</button>}
    {j.status==='interrupted'&&<button onClick={()=>void action(j.id,'resume')}>Resume</button>}
    {['failed','cancelled','interrupted'].includes(j.status)&&<button onClick={()=>void action(j.id,'retry')}>Retry</button>}
    {j.status==='completed'&&j.result?.sha256&&<>
     <button onClick={()=>void exportJob(j.id,false,j.result?.format??'stl')}>Save output copy</button>
     {j.result?.intermediate_image_sha256&&<button className="secondary" onClick={()=>void exportJob(j.id,false,'png',true)}>Save intermediate image</button>}
     {!['png','zip'].includes(j.result?.format??'')&&<button onClick={()=>void exportJob(j.id,true,j.result?.format??'stl')}>Save and import to library</button>}
    </>}</div>
    <details><summary>Job events</summary>{j.events.map((e,i)=><p key={i}>{new Date(e.at*1000).toLocaleString()} · {e.message}</p>)}</details></article>)}
   {moreJobs&&<button className="secondary" onClick={()=>void loadMoreJobs()}>Load more jobs</button>}
   <BackgroundActivity/></>}
 </section>
}
