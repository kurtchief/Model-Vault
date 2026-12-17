import * as THREE from 'three';

// Keep this version in sync with GEOMETRY_ALGORITHM in src-tauri/src/geometry_analysis.rs.
export const geometryAlgorithm = 3;
const edgeBinCount = 32;
const momentFeatureCount = 4;
const momentSensitivity = 10;
const descriptorLength = edgeBinCount + momentFeatureCount;

export type GeometryFingerprint = {
  algorithm: number;
  triangleCount: number;
  fingerprint: string;
  descriptor: number[];
};

// Invariant triangle-edge signatures are exact candidates, not proof of congruence.
// The descriptor adds surface covariance and radial fourth moments so uneven
// retessellation of the same surface does not dominate its review score.
export async function fingerprintGeometry(root: THREE.Object3D): Promise<GeometryFingerprint> {
  root.updateMatrixWorld(true);
  const edges: number[] = [];
  let count = 0;
  let max = 0;
  let totalArea = 0;
  const firstMoment = [0, 0, 0];
  const secondMoment = [0, 0, 0, 0, 0, 0];
  const origin = new THREE.Vector3();
  let hasOrigin = false;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const u = new THREE.Vector3();
  const v = new THREE.Vector3();
  const relativeA = new THREE.Vector3();
  const relativeB = new THREE.Vector3();
  const relativeC = new THREE.Vector3();
  const relativePoints = [relativeA, relativeB, relativeC];

  root.traverse(obj => {
    if (!(obj instanceof THREE.Mesh)) return;
    const geometry = obj.geometry as THREE.BufferGeometry;
    const positions = geometry.getAttribute('position');
    const indices = geometry.getIndex();
    if (!positions) return;
    const vertexCount = indices ? indices.count : positions.count;
    if (vertexCount % 3 !== 0) throw Error('Incomplete triangle geometry');
    if (count + vertexCount / 3 > 500000) throw Error('Geometry analysis triangle limit exceeded');

    for (let i = 0; i < vertexCount; i += 3) {
      a.fromBufferAttribute(positions, indices ? indices.getX(i) : i).applyMatrix4(obj.matrixWorld);
      b.fromBufferAttribute(positions, indices ? indices.getX(i + 1) : i + 1).applyMatrix4(obj.matrixWorld);
      c.fromBufferAttribute(positions, indices ? indices.getX(i + 2) : i + 2).applyMatrix4(obj.matrixWorld);
      const lengths = [a.distanceTo(b), b.distanceTo(c), c.distanceTo(a)].sort((x, y) => x - y);
      const area = u.subVectors(b, a).cross(v.subVectors(c, a)).length() / 2;
      if (!lengths.every(Number.isFinite) || !Number.isFinite(area)) throw Error('Non-finite geometry');
      if (area === 0) continue;

      max = Math.max(max, lengths[2]);
      edges.push(...lengths);
      count++;
      totalArea += area;

      // The covariance is translation invariant. Subtracting an input point
      // before accumulation avoids catastrophic cancellation for distant meshes.
      if (!hasOrigin) {
        origin.copy(a);
        hasOrigin = true;
      }
      relativeA.subVectors(a, origin);
      relativeB.subVectors(b, origin);
      relativeC.subVectors(c, origin);
      for (let axis = 0; axis < 3; axis++) {
        firstMoment[axis] += area * (relativeA.getComponent(axis) + relativeB.getComponent(axis) + relativeC.getComponent(axis)) / 3;
      }
      for (let row = 0; row < 3; row++) {
        const rowSum = relativeA.getComponent(row) + relativeB.getComponent(row) + relativeC.getComponent(row);
        for (let column = row; column < 3; column++) {
          const columnSum = relativeA.getComponent(column) + relativeB.getComponent(column) + relativeC.getComponent(column);
          const diagonal = relativePoints.reduce((sum, point) => sum + point.getComponent(row) * point.getComponent(column), 0);
          const moment = area * (rowSum * columnSum + diagonal) / 12;
          const slot = row === 0 ? column : row === 1 ? column + 2 : 5;
          secondMoment[slot] += moment;
        }
      }
    }
  });

  if (!count || !max || !totalArea) throw Error('No nondegenerate triangles');
  const bins = Array<number>(edgeBinCount).fill(0);
  const signatures: string[] = [];
  for (let i = 0; i < count; i++) {
    const triangleEdges = edges.slice(i * 3, i * 3 + 3).map(length => length / max);
    signatures.push(triangleEdges.map(length => Math.round(length * 100000)).join(','));
    for (const length of triangleEdges) bins[Math.min(edgeBinCount - 1, Math.floor(length * edgeBinCount))]++;
  }
  signatures.sort();
  const bytes = new TextEncoder().encode(signatures.join(';'));
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  const radialKurtosis = surfaceRadialKurtosis(root, origin, totalArea, firstMoment, secondMoment);
  const descriptor = bins.map(value => value / (count * 3)).concat(surfaceMomentFeatures(totalArea, firstMoment, secondMoment, radialKurtosis));
  if (descriptor.length !== descriptorLength) throw Error('Invalid geometry descriptor');
  return {
    algorithm: geometryAlgorithm,
    triangleCount: count,
    fingerprint: Array.from(new Uint8Array(hash), value => value.toString(16).padStart(2, '0')).join(''),
    descriptor,
  };
}

function surfaceRadialKurtosis(root: THREE.Object3D, origin: THREE.Vector3, area: number, first: number[], second: number[]): number {
  const mean = first.map(value => value / area);
  const covarianceTrace = (second[0] + second[3] + second[5]) / area - mean.reduce((sum, value) => sum + value * value, 0);
  if (!Number.isFinite(covarianceTrace) || covarianceTrace <= 0) throw Error('Invalid geometry moments');

  // Dunavant degree-4 quadrature integrates the radial fourth moment exactly
  // over each planar triangle, independent of how that surface is retessellated.
  const quadrature = [
    [0.445948490915965, 0.445948490915965, 0.108103018168070, 0.223381589678011],
    [0.445948490915965, 0.108103018168070, 0.445948490915965, 0.223381589678011],
    [0.108103018168070, 0.445948490915965, 0.445948490915965, 0.223381589678011],
    [0.091576213509771, 0.091576213509771, 0.816847572980459, 0.109951743655322],
    [0.091576213509771, 0.816847572980459, 0.091576213509771, 0.109951743655322],
    [0.816847572980459, 0.091576213509771, 0.091576213509771, 0.109951743655322],
  ];
  let fourthMoment = 0;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const u = new THREE.Vector3();
  const v = new THREE.Vector3();
  const relativeA = new THREE.Vector3();
  const relativeB = new THREE.Vector3();
  const relativeC = new THREE.Vector3();

  root.traverse(obj => {
    if (!(obj instanceof THREE.Mesh)) return;
    const geometry = obj.geometry as THREE.BufferGeometry;
    const positions = geometry.getAttribute('position');
    const indices = geometry.getIndex();
    if (!positions) return;
    const vertexCount = indices ? indices.count : positions.count;
    for (let i = 0; i < vertexCount; i += 3) {
      a.fromBufferAttribute(positions, indices ? indices.getX(i) : i).applyMatrix4(obj.matrixWorld);
      b.fromBufferAttribute(positions, indices ? indices.getX(i + 1) : i + 1).applyMatrix4(obj.matrixWorld);
      c.fromBufferAttribute(positions, indices ? indices.getX(i + 2) : i + 2).applyMatrix4(obj.matrixWorld);
      const triangleArea = u.subVectors(b, a).cross(v.subVectors(c, a)).length() / 2;
      if (!triangleArea) continue;
      relativeA.subVectors(a, origin);
      relativeB.subVectors(b, origin);
      relativeC.subVectors(c, origin);
      relativeA.x -= mean[0]; relativeA.y -= mean[1]; relativeA.z -= mean[2];
      relativeB.x -= mean[0]; relativeB.y -= mean[1]; relativeB.z -= mean[2];
      relativeC.x -= mean[0]; relativeC.y -= mean[1]; relativeC.z -= mean[2];
      for (const [wa, wb, wc, weight] of quadrature) {
        const x = wa * relativeA.x + wb * relativeB.x + wc * relativeC.x;
        const y = wa * relativeA.y + wb * relativeB.y + wc * relativeC.y;
        const z = wa * relativeA.z + wb * relativeB.z + wc * relativeC.z;
        const radiusSquared = x * x + y * y + z * z;
        fourthMoment += triangleArea * weight * radiusSquared * radiusSquared;
      }
    }
  });

  const kurtosis = fourthMoment / area / (covarianceTrace * covarianceTrace);
  if (!Number.isFinite(kurtosis) || kurtosis <= 0) throw Error('Invalid geometry moments');
  return kurtosis > 1 ? 1 / (1 + 1 / kurtosis) : kurtosis / (1 + kurtosis);
}

function surfaceMomentFeatures(area: number, first: number[], second: number[], radialKurtosis: number): number[] {
  const mean = first.map(value => value / area);
  const xx = second[0] / area - mean[0] * mean[0];
  const xy = second[1] / area - mean[0] * mean[1];
  const xz = second[2] / area - mean[0] * mean[2];
  const yy = second[3] / area - mean[1] * mean[1];
  const yz = second[4] / area - mean[1] * mean[2];
  const zz = second[5] / area - mean[2] * mean[2];
  const p1 = xy * xy + xz * xz + yz * yz;
  let eigenvalues: number[];
  if (p1 < 1e-24) {
    eigenvalues = [xx, yy, zz];
  } else {
    const q = (xx + yy + zz) / 3;
    const p2 = (xx - q) ** 2 + (yy - q) ** 2 + (zz - q) ** 2 + 2 * p1;
    const p = Math.sqrt(p2 / 6);
    if (!Number.isFinite(p) || p <= 0) throw Error('Invalid geometry moments');
    const a = (xx - q) / p;
    const b = (xy) / p;
    const c = (xz) / p;
    const d = (yy - q) / p;
    const e = (yz) / p;
    const f = (zz - q) / p;
    const determinant = a * (d * f - e * e) - b * (b * f - c * e) + c * (b * e - c * d);
    const phi = Math.acos(Math.max(-1, Math.min(1, determinant / 2))) / 3;
    const firstEigenvalue = q + 2 * p * Math.cos(phi);
    const thirdEigenvalue = q + 2 * p * Math.cos(phi + (2 * Math.PI / 3));
    eigenvalues = [firstEigenvalue, 3 * q - firstEigenvalue - thirdEigenvalue, thirdEigenvalue];
  }
  eigenvalues = eigenvalues.map(value => Math.max(0, value)).sort((a, b) => b - a);
  const sum = eigenvalues.reduce((total, value) => total + value, 0);
  if (!Number.isFinite(sum) || sum <= 0) throw Error('Invalid geometry moments');
  const normalized = eigenvalues.map(value => Math.max(value / sum, 1e-6));
  const normalizedSum = normalized.reduce((total, value) => total + value, 0);
  return normalized.map(value => value / normalizedSum).concat(radialKurtosis);
}

export function geometrySimilarityScore(a: number[], b: number[]): number | undefined {
  if (a.length !== descriptorLength || b.length !== descriptorLength || [...a, ...b].some(value => !Number.isFinite(value) || value < 0)) {
    return undefined;
  }
  const edgeSumA = a.slice(0, edgeBinCount).reduce((sum, value) => sum + value, 0);
  const edgeSumB = b.slice(0, edgeBinCount).reduce((sum, value) => sum + value, 0);
  if (edgeSumA <= 0 || edgeSumB <= 0) return undefined;
  const edgeScore = a.slice(0, edgeBinCount).reduce((score, value, index) => score + Math.min(value / edgeSumA, b[index] / edgeSumB), 0);
  const momentsA = a.slice(edgeBinCount);
  const momentsB = b.slice(edgeBinCount);
  if (momentsA.some(value => value <= 0) || momentsB.some(value => value <= 0)) return undefined;
  const distance = Math.sqrt(momentsA.reduce((sum, value, index) => sum + Math.log(value / momentsB[index]) ** 2, 0) / momentFeatureCount);
  const momentScore = Math.exp(-momentSensitivity * distance);
  return Math.max(0, Math.min(1, .2 * edgeScore + .8 * momentScore));
}
