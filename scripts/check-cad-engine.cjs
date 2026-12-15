// Exercise the same OpenCascade settings used by the CAD worker against
// fixtures distributed with the locked dependency.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

async function main() {
  const packageRoot = path.dirname(require.resolve('occt-import-js/package.json'));
  const wasmBinary = fs.readFileSync(path.join(packageRoot, 'dist/occt-import-js.wasm'));
  const occt = await require('occt-import-js')({ wasmBinary });
  const params = { linearUnit: 'millimeter', linearDeflectionType: 'bounding_box_ratio', linearDeflection: 0.001, angularDeflection: 0.5 };
  for (const [method, fixture] of [
    ['ReadStepFile', 'simple-basic-cube/cube.stp'],
    ['ReadIgesFile', 'cube-10x10mm/Cube 10x10.igs'],
  ]) {
    const bytes = fs.readFileSync(path.join(packageRoot, 'test/testfiles', fixture));
    const result = occt[method](bytes, params);
    assert.equal(result.success, true, method);
    assert.ok(result.meshes.some(mesh => mesh.index.array.length >= 3), method);
    console.log(`${method}: ${result.meshes.length} mesh(es)`);
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
