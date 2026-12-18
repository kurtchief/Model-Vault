import * as THREE from 'three';
import { unzipSync } from 'fflate';
import { SaxesParser } from 'saxes';
import { validate3mfArchive } from './Safe3mf';

const MiB = 1024 * 1024;
const maxModelXmlBytes = 64 * MiB;
const maxRelationshipsBytes = 1024 * 1024;
const defaultLimits = {
  maxDepth: 64,
  maxElements: 20_000_000,
  maxObjects: 100_000,
  maxInstances: 50_000,
  maxVertices: 1_000_000,
  maxTriangles: 3_000_000,
  maxGeometryBytes: 128 * MiB,
};

export type ThreeMfGeometryLimits = Partial<typeof defaultLimits>;

type MeshBuilder = { positions: number[]; indices: number[] };
type Component = { objectId: string; transform?: THREE.Matrix4 };
type ObjectBuilder = { id: string; mesh?: MeshBuilder; components: Component[] };
type BuildItem = { objectId: string; transform?: THREE.Matrix4 };
type Frame = { name: string };

const decimalPattern = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i;

function attr(tag: { attributes: Record<string, { value: string }> }, name: string): string | undefined {
  return tag.attributes[name]?.value;
}

function numberValue(value: string | undefined, label: string, integer = false): number {
  const text = value?.trim() ?? '';
  if ((integer && !/^\d+$/.test(text)) || (!integer && !decimalPattern.test(text))) {
    throw Error(`Invalid 3MF ${label}`);
  }
  const number = Number(text);
  if (!Number.isFinite(number) || (integer && !Number.isSafeInteger(number))) throw Error(`Invalid 3MF ${label}`);
  return number;
}

function parseTransform(value: string | undefined): THREE.Matrix4 | undefined {
  if (value === undefined) return undefined;
  const values = value.trim().split(/\s+/).map((part, index) => numberValue(part, `transform value ${index + 1}`));
  if (values.length !== 12) throw Error('Invalid 3MF transform');
  const matrix = new THREE.Matrix4();
  matrix.set(
    values[0], values[3], values[6], values[9],
    values[1], values[4], values[7], values[10],
    values[2], values[5], values[8], values[11],
    0, 0, 0, 1,
  );
  return matrix;
}

function relatedModelPath(xml: string): string {
  const parser = new SaxesParser({ xmlns: true });
  let target: string | undefined;
  let parseError: Error | undefined;
  parser.on('error', error => { parseError ??= error; });
  parser.on('doctype', () => { throw Error('3MF document types are not supported'); });
  parser.on('opentag', tag => {
    if ((tag.local ?? tag.name).toLowerCase() !== 'relationship') return;
    const type = attr(tag, 'Type') ?? attr(tag, 'type') ?? '';
    if (!type.toLowerCase().endsWith('/3dmodel')) return;
    if (target) throw Error('3MF relationships contain multiple model parts');
    target = attr(tag, 'Target') ?? attr(tag, 'target');
  });
  parser.write(xml).close();
  if (parseError) throw Error(`Invalid 3MF relationship XML: ${parseError.message}`);
  if (!target) throw Error('3MF relationship is missing its model part');
  let path: string;
  try {
    path = decodeURIComponent(target.replace(/^\//, ''));
  } catch {
    throw Error('Invalid 3MF model relationship path');
  }
  const segments = path.split('/');
  if (segments.length < 2 || segments[0].toLowerCase() !== '3d' || segments.some(segment => !segment || segment === '.' || segment === '..') || !segments.at(-1)!.toLowerCase().endsWith('.model') || /[\0\\?#:]/.test(path)) {
    throw Error('Unsafe 3MF model relationship path');
  }
  return path;
}

/** Parse bounded 3MF mesh geometry for analysis and thumbnail workers. */
export function parseThreeMfGeometry(raw: ArrayBuffer, requestedLimits: ThreeMfGeometryLimits = {}): THREE.Group {
  const limits = { ...defaultLimits, ...requestedLimits };
  validate3mfArchive(raw);
  const bytes = new Uint8Array(raw);
  const relationshipPart = unzipSync(bytes, { filter: file => file.name.toLowerCase() === '_rels/.rels' && file.originalSize <= maxRelationshipsBytes });
  const relationshipKey = Object.keys(relationshipPart).find(name => name.toLowerCase() === '_rels/.rels');
  if (!relationshipKey) throw Error('3MF relationship part is unavailable');
  const relationshipXml = new TextDecoder('utf-8', { fatal: true }).decode(relationshipPart[relationshipKey]);
  if (relationshipXml.length > maxRelationshipsBytes) throw Error('3MF relationship size limit exceeded');
  const modelPath = relatedModelPath(relationshipXml);
  const modelPart = unzipSync(bytes, { filter: file => file.name === modelPath && file.originalSize <= maxModelXmlBytes });
  const modelKey = Object.keys(modelPart).find(name => name === modelPath);
  if (!modelKey) throw Error('3MF model part is unavailable or oversized');
  const xmlBytes = modelPart[modelKey];
  if (xmlBytes.byteLength > maxModelXmlBytes) throw Error('3MF model XML size limit exceeded');
  const xml = new TextDecoder('utf-8', { fatal: true }).decode(xmlBytes);

  const objects = new Map<string, ObjectBuilder>();
  const buildItems: BuildItem[] = [];
  const stack: Frame[] = [];
  let currentObject: ObjectBuilder | undefined;
  let currentMesh: MeshBuilder | undefined;
  let rootSeen = false;
  let rootClosed = false;
  let elementCount = 0;
  let objectCount = 0;
  let vertexCount = 0;
  let triangleCount = 0;
  let referenceCount = 0;
  let geometryBytes = 0;
  let parserError: Error | undefined;

  const parser = new SaxesParser({ xmlns: true });
  parser.on('error', error => { parserError ??= error; });
  parser.on('doctype', () => { throw Error('3MF document types are not supported'); });
  parser.on('opentag', tag => {
    const name = (tag.local ?? tag.name).toLowerCase();
    const parent = stack.at(-1)?.name;
    if (stack.length + 1 > limits.maxDepth) throw Error('3MF XML nesting limit exceeded');
    if (++elementCount > limits.maxElements) throw Error('3MF XML element limit exceeded');
    if (!rootSeen) {
      if (name !== 'model') throw Error('3MF model document element is missing');
      rootSeen = true;
    }
    if (name === 'object' && parent === 'resources') {
      const id = attr(tag, 'id');
      if (!id || objects.has(id) || currentObject) throw Error('Invalid or duplicate 3MF object');
      if (++objectCount > limits.maxObjects) throw Error('3MF object limit exceeded');
      currentObject = { id, components: [] };
    } else if (name === 'mesh' && parent === 'object') {
      if (!currentObject || currentMesh || currentObject.mesh) throw Error('Invalid 3MF mesh structure');
      currentMesh = { positions: [], indices: [] };
    } else if (name === 'vertex' && parent === 'vertices') {
      if (!currentMesh) throw Error('3MF vertex is outside a mesh');
      const point = ['x', 'y', 'z'].map(axis => numberValue(attr(tag, axis), `vertex ${axis}`));
      if (point.some(value => !Number.isFinite(Math.fround(value)))) throw Error('3MF vertex is outside supported range');
      currentMesh.positions.push(...point);
      if (++vertexCount > limits.maxVertices) throw Error('3MF vertex limit exceeded');
    } else if (name === 'triangle' && parent === 'triangles') {
      if (!currentMesh) throw Error('3MF triangle is outside a mesh');
      const indices = ['v1', 'v2', 'v3'].map(axis => numberValue(attr(tag, axis), `triangle ${axis}`, true));
      const vertexLimit = currentMesh.positions.length / 3;
      if (indices.some(index => index >= vertexLimit)) throw Error('3MF triangle index is outside the vertex list');
      currentMesh.indices.push(...indices);
      if (++triangleCount > limits.maxTriangles) throw Error('3MF triangle limit exceeded');
    } else if (name === 'component' && parent === 'components') {
      if (!currentObject) throw Error('3MF component is outside an object');
      const objectId = attr(tag, 'objectid');
      if (!objectId) throw Error('3MF component is missing its object reference');
      if (++referenceCount > limits.maxInstances) throw Error('3MF instance limit exceeded');
      currentObject.components.push({ objectId, transform: parseTransform(attr(tag, 'transform')) });
    } else if (name === 'item' && parent === 'build') {
      const objectId = attr(tag, 'objectid');
      if (!objectId) throw Error('3MF build item is missing its object reference');
      if (++referenceCount > limits.maxInstances) throw Error('3MF instance limit exceeded');
      buildItems.push({ objectId, transform: parseTransform(attr(tag, 'transform')) });
    }
    stack.push({ name });
  });
  parser.on('closetag', () => {
    const frame = stack.pop();
    if (!frame) throw Error('Invalid 3MF XML structure');
    if (frame.name === 'mesh') {
      if (!currentObject || !currentMesh) throw Error('Invalid 3MF mesh structure');
      if (!currentMesh.indices.length) throw Error('3MF mesh has no triangles');
      const bytesUsed = currentMesh.positions.length * 4 + currentMesh.indices.length * 4 + (currentMesh.positions.length / 3) * 12;
      geometryBytes += bytesUsed;
      if (geometryBytes > limits.maxGeometryBytes) throw Error('3MF geometry memory limit exceeded');
      currentObject.mesh = currentMesh;
      currentMesh = undefined;
    } else if (frame.name === 'object' && stack.at(-1)?.name === 'resources') {
      if (!currentObject || currentMesh) throw Error('Invalid 3MF object structure');
      if (currentObject.mesh && currentObject.components.length) throw Error('3MF objects cannot combine mesh and component geometry');
      objects.set(currentObject.id, currentObject);
      currentObject = undefined;
    } else if (frame.name === 'model') {
      rootClosed = true;
    }
  });
  try {
    parser.write(xml).close();
  } catch (error) {
    if (error instanceof Error) throw error;
    throw Error('Invalid 3MF model XML');
  }
  if (parserError) throw Error(`Invalid 3MF model XML: ${parserError.message}`);
  if (!rootSeen || !rootClosed || stack.length) throw Error('Invalid 3MF model XML document');
  if (!buildItems.length) throw Error('3MF model has no build items');

  const templates = new Map<string, THREE.Group>();
  let expandedInstances = 0;
  let expandedTriangles = 0;
  let expandedGeometryBytes = 0;
  const buildObject = (id: string, visiting = new Set<string>(), depth = 0): THREE.Group => {
    if (depth > limits.maxDepth || visiting.has(id)) throw Error('3MF component cycle or depth limit exceeded');
    if (++expandedInstances > limits.maxInstances) throw Error('3MF expanded instance limit exceeded');
    const definition = objects.get(id);
    if (!definition) throw Error('3MF component references an unknown object');
    if (definition.mesh) {
      expandedTriangles += definition.mesh.indices.length / 3;
      expandedGeometryBytes += definition.mesh.positions.length * 8 + definition.mesh.indices.length * 4;
      if (expandedTriangles > limits.maxTriangles) throw Error('3MF expanded triangle limit exceeded');
      if (expandedGeometryBytes > limits.maxGeometryBytes) throw Error('3MF expanded geometry memory limit exceeded');
    }
    const cached = templates.get(id);
    if (cached) return cached.clone();
    visiting.add(id);
    const group = new THREE.Group();
    if (definition.mesh) {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(definition.mesh.positions, 3));
      geometry.setIndex(definition.mesh.indices);
      geometry.computeVertexNormals();
      group.add(new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: 0x86a8ed, side: THREE.DoubleSide })));
    }
    for (const component of definition.components) {
      const child = buildObject(component.objectId, new Set(visiting), depth + 1);
      if (component.transform) child.applyMatrix4(component.transform);
      group.add(child);
    }
    visiting.delete(id);
    templates.set(id, group);
    return group.clone();
  };

  const result = new THREE.Group();
  result.userData.loader = '3MF';
  for (const item of buildItems) {
    const object = buildObject(item.objectId);
    if (item.transform) object.applyMatrix4(item.transform);
    result.add(object);
  }
  let hasMesh = false;
  result.traverse(object => { if (object instanceof THREE.Mesh && object.geometry.index?.count) hasMesh = true; });
  if (!hasMesh) throw Error('3MF model contains no supported mesh geometry');
  return result;
}
