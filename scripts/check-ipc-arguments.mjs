import { readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import ts from 'typescript';

function files(directory, pattern) {
  return readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const path = join(directory, entry.name);
    return entry.isDirectory() ? files(path, pattern) : pattern.test(path) ? [path] : [];
  });
}
function parameters(source, start) {
  let parentheses = 1, angle = 0, brackets = 0, begin = start;
  const result = [];
  for (let i = start; i < source.length; i++) {
    const char = source[i];
    if (char === '(') parentheses++;
    if (char === ')') parentheses--;
    if (char === '<') angle++;
    if (char === '>') angle--;
    if (char === '[') brackets++;
    if (char === ']') brackets--;
    if ((char === ',' && parentheses === 1 && angle === 0 && brackets === 0) || parentheses === 0) {
      if (source.slice(begin, i).trim()) result.push(source.slice(begin, i).trim());
      begin = i + 1;
      if (!parentheses) return result;
    }
  }
  throw Error('Unterminated Rust command signature');
}
const camel = name => name.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase());
const configFile = ts.readConfigFile('tsconfig.json', ts.sys.readFile);
if (configFile.error) throw Error(ts.flattenDiagnosticMessageText(configFile.error.messageText, '\n'));
const config = ts.parseJsonConfigFileContent(configFile.config, ts.sys, process.cwd());
const program = ts.createProgram(config.fileNames, config.options);
const checker = program.getTypeChecker();
const programSources = new Map(program.getSourceFiles().map(source => [resolve(source.fileName), source]));
function stringLiteralUnion(node) {
  const type = checker.getTypeAtLocation(node);
  const members = type.isUnion() ? type.types : [type];
  if (!members.length || members.some(member => !(member.flags & ts.TypeFlags.StringLiteral))) return null;
  return members.map(member => member.value);
}
function stringLiteralUnionForType(type) {
  if (!type) return null;
  const members = type.isUnion() ? type.types : [type];
  if (!members.length || members.some(member => !(member.flags & ts.TypeFlags.StringLiteral))) return null;
  return members.map(member => member.value);
}
const commands = new Map();
for (const path of files('src-tauri/src', /\.rs$/)) {
  const source = readFileSync(path, 'utf8');
  for (const match of source.matchAll(/#\[tauri::command(?:\([^\]]*\))?\]\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)\s*\(/g)) {
    const args = new Map();
    for (const parameter of parameters(source, match.index + match[0].length)) {
      const field = /^(?:mut\s+)?(\w+)\s*:\s*([\s\S]+)$/.exec(parameter);
      if (!field) throw Error(`Unsupported parameter in ${match[1]}`);
      const [, name, type] = field;
      if (/(?:^|::)(?:State|AppHandle|Window|WebviewWindow|Webview)(?:<|$)/.test(type)) continue;
      args.set(camel(name), !/^Option\s*</.test(type));
    }
    commands.set(match[1], args);
  }
}
let checked = 0;
let checkedHelperPayloads = 0;
const dynamicCalls = [];
const errors = [];
const helperCommandsByFile = new Map();
function checkPayload(payload, command, location, mode = 'literal') {
  const expected = commands.get(command);
  const commandLocation = `${location} ${command}`;
  if (!expected) {
    errors.push(`${commandLocation} has no parsed signature`);
    return false;
  }
  if (!ts.isObjectLiteralExpression(payload)) {
    dynamicCalls.push(`${commandLocation} payload is dynamic`);
    return false;
  }
  const properties = new Set();
  let spread = false;
  for (const property of payload.properties) {
    if (ts.isSpreadAssignment(property)) { spread = true; continue; }
    if (property.name && (ts.isIdentifier(property.name) || ts.isStringLiteralLike(property.name))) {
      properties.add(property.name.text);
    } else spread = true;
  }
  for (const key of properties) if (!expected.has(key)) errors.push(`${location} unexpected ${key}`);
  if (spread) dynamicCalls.push(`${commandLocation} payload contains a spread`);
  if (!spread) for (const [key, required] of expected) {
    if (required && !properties.has(key)) errors.push(`${location} missing ${key}`);
  }
  if (mode !== 'literal') {
    checkedHelperPayloads++;
    if (mode === 'typed-helper') {
      const checkedCommands = helperCommandsByFile.get(location.split(':')[0]) ?? new Set();
      checkedCommands.add(command);
      helperCommandsByFile.set(location.split(':')[0], checkedCommands);
    }
  } else checked++;
  return !spread;
}
for (const path of files('src', /(?<!\.test)\.tsx?$/)) {
  const source = programSources.get(resolve(path));
  if (!source) throw Error(`TypeScript program did not include ${path}`);
  function visit(node) {
    if (ts.isCallExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === 'invoke') {
      const [name, payload] = node.arguments;
      const line = source.getLineAndCharacterOfPosition(node.getStart()).line + 1;
      const location = `${path}:${line}`;
      if (!name || !ts.isStringLiteralLike(name)) {
        const constrained = name && stringLiteralUnion(name);
        if (constrained) {
          for (const command of constrained) if (!commands.has(command)) errors.push(`${location} constrained command ${command} has no parsed signature`);
          const payload = node.arguments[1];
          if (payload && ts.isObjectLiteralExpression(payload)) {
            for (const command of constrained) checkPayload(payload, command, location, 'dynamic-union');
          } else if (!payload || !ts.isIdentifier(payload)) {
            dynamicCalls.push(`${location} command is constrained to ${constrained.join(', ')}; verify helper payload mapping`);
          } else {
            dynamicCalls.push({ location, commands: constrained, payload: payload.text });
          }
        } else dynamicCalls.push(`${location} command name is dynamic`);
      }
      else if (!name.text.startsWith('plugin:')) {
        const expected = commands.get(name.text);
        if (!expected) errors.push(`${location} ${name.text} has no parsed signature`);
        else if (!payload) {
          if (expected.size) errors.push(`${location} missing payload`);
          else checked++;
        } else checkPayload(payload, name.text, location);
      }
    }
    if (ts.isCallExpression(node) && !(ts.isIdentifier(node.expression) && node.expression.text === 'invoke') && node.arguments.length >= 2) {
      const signature = checker.getResolvedSignature(node);
      const commandParameter = signature?.parameters[0];
      const commandType = commandParameter && checker.getTypeOfSymbolAtLocation(commandParameter, node);
      const constrained = stringLiteralUnionForType(commandType);
      const command = node.arguments[0];
      const payload = node.arguments[1];
      if (
        constrained &&
        command &&
        ts.isStringLiteralLike(command) &&
        constrained.includes(command.text) &&
        commands.has(command.text) &&
        payload
      ) {
        checkPayload(payload, command.text, `${path}:${source.getLineAndCharacterOfPosition(node.getStart()).line + 1}`, 'typed-helper');
      }
    }
    ts.forEachChild(node, visit);
  }
  visit(source);
}
const unresolvedDynamicCalls = dynamicCalls.filter(call => {
  if (typeof call === 'string') return true;
  const checkedCommands = helperCommandsByFile.get(call.location.split(':')[0]) ?? new Set();
  return !call.commands.every(command => checkedCommands.has(command));
});
console.log(`Checked ${checked} literal IPC payloads and ${checkedHelperPayloads} typed-helper payloads; ${unresolvedDynamicCalls.length} dynamic calls require manual review`);
if (unresolvedDynamicCalls.length) {
  console.log(unresolvedDynamicCalls.map(call => typeof call === 'string' ? call : `${call.location} command is constrained to ${call.commands.join(', ')}; helper mapping is incomplete`).join('\n'));
}
if (errors.length) {
  console.error(errors.join('\n'));
  process.exitCode = 1;
}
