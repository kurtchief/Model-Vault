// Shared, process-local coordination for background model parsing.
let geometryRunning=false;
export function geometryActive(){return geometryRunning}
export function claimGeometry(){if(geometryRunning)return false;geometryRunning=true;return true}
export function releaseGeometry(){geometryRunning=false}
