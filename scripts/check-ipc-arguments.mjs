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
const dynamicCalls = [];
const errors = [];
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
          dynamicCalls.push(`${location} command is constrained to ${constrained.join(', ')}; verify helper payload mapping`);
        } else dynamicCalls.push(`${location} command name is dynamic`);
      }
      else if (!name.text.startsWith('plugin:')) {
        const expected = commands.get(name.text);
        const commandLocation = `${location} ${name.text}`;
        if (!expected) errors.push(`${commandLocation} has no parsed signature`);
        else if (payload && !ts.isObjectLiteralExpression(payload)) dynamicCalls.push(`${commandLocation} payload is dynamic`);
        else {
          const properties = new Set();
          let spread = false;
          for (const property of payload?.properties ?? []) {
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
          checked++;
        }
      }
    }
    ts.forEachChild(node, visit);
  }
  visit(source);
}
console.log(`Checked ${checked} literal IPC payloads; ${dynamicCalls.length} dynamic calls require manual review`);
if (dynamicCalls.length) console.log(dynamicCalls.join('\n'));
if (errors.length) {
  console.error(errors.join('\n'));
  process.exitCode = 1;
}
