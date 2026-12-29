const fs = require('node:fs');
const path = require('node:path');

async function main() {
  const [sourcePath, destinationPath, packageRoot] = process.argv.slice(2);
  if (!sourcePath || !destinationPath || !packageRoot) throw Error('Invalid STEP worker arguments');
  const source = fs.readFileSync(sourcePath);
  if (source.length < 128 || source.length > 64 * 1024 * 1024) throw Error('STEP input size is outside the supported range');

  const initialize = require(packageRoot);
  const wasmBinary = fs.readFileSync(path.join(packageRoot, 'dist', 'occt-import-js.wasm'));
  const occt = await initialize({ wasmBinary });
  const result = occt.ReadStepFile(new Uint8Array(source), {
    linearUnit: 'millimeter',
    linearDeflectionType: 'bounding_box_ratio',
    linearDeflection: 0.001,
    angularDeflection: 0.5,
  });
  if (!result || !result.success || !Array.isArray(result.meshes) || !result.meshes.length) {
    throw Error('OpenCascade could not tessellate the STEP profile');
  }

  let triangleCount = 0;
  for (const mesh of result.meshes) {
    if (!mesh?.attributes?.position?.array || !mesh?.index?.array) throw Error('STEP tessellation returned incomplete geometry');
    triangleCount += mesh.index.array.length / 3;
    if (!Number.isInteger(triangleCount) || triangleCount > 250000) throw Error('STEP tessellation exceeds the 250000 triangle limit');
  }
  const output = Buffer.allocUnsafe(84 + triangleCount * 50);
  output.write('Meshory OpenCascade STEP profile in mm', 0, 80, 'ascii');
  output.writeUInt32LE(triangleCount, 80);
  let offset = 84;
  for (const mesh of result.meshes) {
    const positions = mesh.attributes.position.array;
    const indices = mesh.index.array;
    for (let index = 0; index < indices.length; index += 3) {
      const points = [];
      for (let vertex = 0; vertex < 3; vertex++) {
        const position = indices[index + vertex] * 3;
        const point = [positions[position], positions[position + 1], positions[position + 2]];
        if (!point.every(Number.isFinite)) throw Error('STEP tessellation contains non-finite coordinates');
        points.push(point);
      }
      const a = points[1].map((value, axis) => value - points[0][axis]);
      const b = points[2].map((value, axis) => value - points[0][axis]);
      const n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
      const length = Math.hypot(...n);
      if (!Number.isFinite(length) || length === 0) throw Error('STEP tessellation contains a degenerate triangle');
      for (let axis = 0; axis < 3; axis++) output.writeFloatLE(n[axis] / length, offset + axis * 4);
      for (let vertex = 0; vertex < 3; vertex++) {
        for (let axis = 0; axis < 3; axis++) output.writeFloatLE(points[vertex][axis], offset + 12 + vertex * 12 + axis * 4);
      }
      output.writeUInt16LE(0, offset + 48);
      offset += 50;
    }
  }
  fs.writeFileSync(destinationPath, output, { flag: 'wx' });
}

main().catch(error => {
  process.stderr.write(`${error?.message || String(error)}\n`);
  process.exitCode = 1;
});
