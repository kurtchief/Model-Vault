import * as THREE from 'three';
import { SaxesParser } from 'saxes';
import { prepareAmfData } from './SafeAmf';

const MiB = 1024 * 1024;
const defaultLimits = {
  maxXmlBytes: 64 * MiB,
  maxDepth: 64,
  maxElements: 20_000_000,
  maxVertices: 1_000_000,
  maxTriangles: 3_000_000,
  maxGeometryBytes: 128 * MiB,
};

export type AmfGeometryLimits = Partial<typeof defaultLimits>;

type Frame = { name: string; text: string };
type Vertex = { x?: number; y?: number; z?: number };
type Triangle = { v1?: number; v2?: number; v3?: number };
type MeshBuilder = { positions: number[]; indices: number[] };

const decimalPattern = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i;
const lengthScale: Record<string, number> = {
  millimeter: 1,
  inch: 25.4,
  feet: 304.8,
  meter: 1000,
  micron: 0.001,
};

function numericText(frame: Frame, integer = false): number {
  const text = frame.text.trim();
  if ((integer && !/^\d+$/.test(text)) || (!integer && !decimalPattern.test(text))) {
    throw Error(`Invalid AMF ${frame.name} value`);
  }
  const value = Number(text);
  if (!Number.isFinite(value) || (integer && !Number.isSafeInteger(value))) {
    throw Error(`Invalid AMF ${frame.name} value`);
  }
  return value;
}

/** Parse bounded AMF mesh geometry without DOMParser for worker contexts. */
export function parseAmfGeometry(raw: ArrayBuffer, requestedLimits: AmfGeometryLimits = {}): THREE.Group {
  const limits = { ...defaultLimits, ...requestedLimits };
  const xmlBytes = prepareAmfData(raw, limits.maxXmlBytes);
  if (xmlBytes.byteLength > limits.maxXmlBytes) throw Error('AMF XML size limit exceeded');
  let xml: string;
  try {
    xml = new TextDecoder('utf-8', { fatal: true }).decode(xmlBytes);
  } catch {
    throw Error('AMF XML is not valid UTF-8');
  }

  const result = new THREE.Group();
  result.userData.loader = 'AMF';
  const stack: Frame[] = [];
  let rootSeen = false;
  let rootClosed = false;
  let scale = 1;
  let currentObject: THREE.Group | undefined;
  let currentMesh: MeshBuilder | undefined;
  let currentVertex: Vertex | undefined;
  let currentTriangle: Triangle | undefined;
  let elementCount = 0;
  let vertexCount = 0;
  let triangleCount = 0;
  let geometryBytes = 0;
  let parserError: Error | undefined;

  const parser = new SaxesParser({ xmlns: true });
  parser.on('error', error => { parserError ??= error; });
  parser.on('doctype', () => { throw Error('AMF document types are not supported'); });
  parser.on('opentag', tag => {
    const name = (tag.local ?? tag.name).toLowerCase();
    const parent = stack.at(-1)?.name;
    if (stack.length + 1 > limits.maxDepth) throw Error('AMF XML nesting limit exceeded');
    if (++elementCount > limits.maxElements) throw Error('AMF XML element limit exceeded');
    if (!rootSeen) {
      if (name !== 'amf') throw Error('AMF document element is missing');
      rootSeen = true;
      const unit = tag.attributes.unit?.value?.toLowerCase();
      scale = unit ? (lengthScale[unit] ?? 1) : 1;
    } else if (name === 'amf') {
      throw Error('AMF document has multiple roots');
    }

    if (name === 'object' && parent === 'amf') {
      if (currentObject) throw Error('Nested AMF objects are not supported');
      currentObject = new THREE.Group();
    } else if (name === 'mesh' && parent === 'object') {
      if (!currentObject || currentMesh) throw Error('Invalid AMF mesh structure');
      currentMesh = { positions: [], indices: [] };
    } else if (name === 'vertex' && parent === 'vertices') {
      if (!currentMesh || currentVertex) throw Error('Invalid AMF vertex structure');
      currentVertex = {};
    } else if (name === 'triangle' && parent === 'volume') {
      if (!currentMesh || currentTriangle) throw Error('Invalid AMF triangle structure');
      currentTriangle = {};
    }

    stack.push({ name, text: '' });
  });
  const appendText = (value: string) => {
    const frame = stack.at(-1);
    if (!frame || !['x', 'y', 'z', 'v1', 'v2', 'v3'].includes(frame.name)) return;
    frame.text += value;
    if (frame.text.length > 256) throw Error('AMF numeric value limit exceeded');
  };
  parser.on('text', appendText);
  parser.on('cdata', appendText);
  parser.on('closetag', () => {
    const frame = stack.pop();
    if (!frame) throw Error('Invalid AMF XML structure');
    const parent = stack.at(-1)?.name;
    const parentParent = stack.at(-2)?.name;

    if (['x', 'y', 'z'].includes(frame.name) && parent === 'coordinates' && parentParent === 'vertex') {
      if (!currentVertex) throw Error('AMF coordinate is outside a vertex');
      const axis = frame.name as 'x' | 'y' | 'z';
      if (currentVertex[axis] !== undefined) throw Error('Duplicate AMF vertex coordinate');
      currentVertex[axis] = numericText(frame) * scale;
    } else if (['v1', 'v2', 'v3'].includes(frame.name) && parent === 'triangle') {
      if (!currentTriangle) throw Error('AMF index is outside a triangle');
      const index = frame.name as 'v1' | 'v2' | 'v3';
      if (currentTriangle[index] !== undefined) throw Error('Duplicate AMF triangle index');
      currentTriangle[index] = numericText(frame, true);
    } else if (frame.name === 'vertex') {
      if (!currentMesh || !currentVertex || currentVertex.x === undefined || currentVertex.y === undefined || currentVertex.z === undefined) {
        throw Error('AMF vertex is missing coordinates');
      }
      for (const coordinate of [currentVertex.x, currentVertex.y, currentVertex.z]) {
        if (!Number.isFinite(Math.fround(coordinate))) throw Error('AMF coordinate is outside supported range');
        currentMesh.positions.push(coordinate);
      }
      currentVertex = undefined;
      if (++vertexCount > limits.maxVertices) throw Error('AMF vertex limit exceeded');
    } else if (frame.name === 'triangle') {
      if (!currentMesh || !currentTriangle || currentTriangle.v1 === undefined || currentTriangle.v2 === undefined || currentTriangle.v3 === undefined) {
        throw Error('AMF triangle is missing an index');
      }
      const vertexLimit = currentMesh.positions.length / 3;
      for (const index of [currentTriangle.v1, currentTriangle.v2, currentTriangle.v3]) {
        if (index >= vertexLimit) throw Error('AMF triangle index is outside the vertex list');
        currentMesh.indices.push(index);
      }
      currentTriangle = undefined;
      if (++triangleCount > limits.maxTriangles) throw Error('AMF triangle limit exceeded');
    } else if (frame.name === 'mesh') {
      if (!currentObject || !currentMesh || currentVertex || currentTriangle) throw Error('Invalid AMF mesh structure');
      if (currentMesh.indices.length) {
        const bytes = currentMesh.positions.length * 4 + currentMesh.indices.length * 4 + (currentMesh.positions.length / 3) * 12;
        geometryBytes += bytes;
        if (geometryBytes > limits.maxGeometryBytes) throw Error('AMF geometry memory limit exceeded');
        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute('position', new THREE.Float32BufferAttribute(currentMesh.positions, 3));
        geometry.setIndex(currentMesh.indices);
        geometry.computeVertexNormals();
        currentObject.add(new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: 0x86a8ed, side: THREE.DoubleSide })));
      }
      currentMesh = undefined;
    } else if (frame.name === 'object') {
      if (!currentObject || currentMesh || currentVertex || currentTriangle) throw Error('Invalid AMF object structure');
      if (currentObject.children.length) result.add(currentObject);
      currentObject = undefined;
    } else if (frame.name === 'amf') {
      rootClosed = true;
    }
  });

  try {
    parser.write(xml).close();
  } catch (error) {
    if (error instanceof Error) throw error;
    throw Error('Invalid AMF XML');
  }
  if (parserError) throw Error(`Invalid AMF XML: ${parserError.message}`);
  if (!rootSeen || !rootClosed || stack.length) throw Error('Invalid AMF XML document');
  if (!result.children.length) throw Error('AMF contains no supported mesh geometry');
  return result;
}
