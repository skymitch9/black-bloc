// Fails when a site script uses a name nothing defines, or imports a name its module does not export.
//   node site/mock/undef.mjs [file or folder ...]     (default: site/public/assets)
// Exits 0 when every name resolved, 1 with file:line:column for each that did not, 2 when it could not run.

import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

if (!process.execArgv.includes('--expose-internals')) {
  const again = spawnSync(
    process.execPath,
    ['--expose-internals', ...process.execArgv, fileURLToPath(import.meta.url), ...process.argv.slice(2)],
    { stdio: 'inherit' },
  );
  if (again.status === null) console.error(`undef: the check's own process did not finish (${again.error?.message ?? again.signal}); this check did NOT run`);
  process.exit(again.status ?? 2);
}

let acorn;
try {
  acorn = createRequire(import.meta.url)('internal/deps/acorn/acorn/dist/acorn');
} catch (err) {
  console.error(`undef: could not load node's bundled parser (${err.message}); this check did NOT run`);
  process.exit(2);
}

const REPO = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const PUBLIC = join(REPO, 'site', 'public');

const LANGUAGE = [
  'globalThis', 'Infinity', 'NaN', 'undefined', 'eval', 'isFinite', 'isNaN', 'parseFloat', 'parseInt',
  'decodeURI', 'decodeURIComponent', 'encodeURI', 'encodeURIComponent',
  'AggregateError', 'Array', 'ArrayBuffer', 'Atomics', 'BigInt', 'BigInt64Array', 'BigUint64Array',
  'Boolean', 'DataView', 'Date', 'Error', 'EvalError', 'FinalizationRegistry', 'Float32Array',
  'Float64Array', 'Function', 'Int8Array', 'Int16Array', 'Int32Array', 'Intl', 'Iterator', 'JSON', 'Map',
  'Math', 'Number', 'Object', 'Promise', 'Proxy', 'RangeError', 'ReferenceError', 'Reflect', 'RegExp',
  'Set', 'SharedArrayBuffer', 'String', 'Symbol', 'SyntaxError', 'TypeError', 'Uint8Array',
  'Uint8ClampedArray', 'Uint16Array', 'Uint32Array', 'URIError', 'WeakMap', 'WeakRef', 'WeakSet',
];

const BROWSER = [
  'window', 'document', 'navigator', 'location', 'history', 'console', 'crypto',
  'performance', 'localStorage', 'sessionStorage', 'indexedDB', 'caches',
  'fetch', 'setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'queueMicrotask',
  'requestAnimationFrame', 'cancelAnimationFrame', 'requestIdleCallback', 'cancelIdleCallback',
  'structuredClone', 'atob', 'btoa', 'alert', 'confirm', 'prompt', 'getComputedStyle', 'getSelection',
  'matchMedia', 'scrollTo', 'scrollBy', 'addEventListener',
  'removeEventListener', 'dispatchEvent', 'innerWidth', 'innerHeight', 'outerWidth', 'outerHeight',
  'scrollX', 'scrollY', 'pageXOffset', 'pageYOffset', 'devicePixelRatio', 'isSecureContext',
  'URL', 'URLSearchParams', 'Headers', 'Request', 'Response', 'FormData', 'Blob', 'File', 'FileReader',
  'FileList', 'AbortController', 'AbortSignal', 'TextEncoder', 'TextDecoder', 'DOMParser',
  'XMLSerializer', 'MutationObserver', 'ResizeObserver', 'IntersectionObserver', 'BroadcastChannel',
  'EventSource', 'WebSocket', 'Worker', 'MessageChannel', 'Notification', 'Image', 'Audio', 'Option',
  'CSS', 'ClipboardItem', 'DataTransfer', 'Range', 'Selection', 'NodeFilter', 'NodeList',
  'HTMLCollection', 'DOMRect', 'DOMException', 'Event', 'CustomEvent', 'EventTarget', 'KeyboardEvent',
  'MouseEvent', 'PointerEvent', 'FocusEvent', 'InputEvent', 'ClipboardEvent', 'DragEvent',
  'SubmitEvent', 'TouchEvent', 'WheelEvent', 'Node', 'Element', 'Document', 'DocumentFragment', 'Text',
  'Comment', 'ShadowRoot', 'HTMLElement', 'HTMLAnchorElement', 'HTMLButtonElement', 'HTMLCanvasElement',
  'HTMLDetailsElement', 'HTMLDialogElement', 'HTMLDivElement', 'HTMLFormElement', 'HTMLImageElement',
  'HTMLInputElement', 'HTMLLabelElement', 'HTMLOptionElement', 'HTMLSelectElement',
  'HTMLTemplateElement', 'HTMLTextAreaElement', 'SVGElement', 'customElements',
];

const PAGE = [];

const GLOBALS = new Set([...LANGUAGE, ...BROWSER, ...PAGE]);

const parse = (text) =>
  acorn.parse(text, { ecmaVersion: 'latest', sourceType: 'module', locations: true, allowHashBang: true });

const shown = (file) => {
  const near = relative(process.cwd(), file);
  return (near.startsWith('..') ? file : near).split(sep).join('/');
};

function walk(ast) {
  const refs = [];
  const imports = [];
  const scopeOf = (parent, fn) => ({ names: new Set(), parent, fn });
  const fnScope = (scope) => {
    while (!scope.fn) scope = scope.parent;
    return scope;
  };

  const declare = (pattern, scope) => {
    if (!pattern) return;
    switch (pattern.type) {
      case 'Identifier': scope.names.add(pattern.name); break;
      case 'ObjectPattern': for (const p of pattern.properties) declare(p.type === 'RestElement' ? p.argument : p.value, scope); break;
      case 'ArrayPattern': for (const e of pattern.elements) declare(e, scope); break;
      case 'AssignmentPattern': declare(pattern.left, scope); break;
      case 'RestElement': declare(pattern.argument, scope); break;
    }
  };

  const patternParts = (pattern, scope) => {
    if (!pattern) return;
    switch (pattern.type) {
      case 'ObjectPattern':
        for (const p of pattern.properties) {
          if (p.type === 'RestElement') patternParts(p.argument, scope);
          else {
            if (p.computed) visit(p.key, scope);
            patternParts(p.value, scope);
          }
        }
        break;
      case 'ArrayPattern': for (const e of pattern.elements) patternParts(e, scope); break;
      case 'AssignmentPattern': patternParts(pattern.left, scope); visit(pattern.right, scope); break;
      case 'RestElement': patternParts(pattern.argument, scope); break;
    }
  };

  const fn = (node, scope) => {
    const inner = scopeOf(scope, true);
    if (node.type === 'FunctionExpression' && node.id) inner.names.add(node.id.name);
    if (node.type !== 'ArrowFunctionExpression') inner.names.add('arguments');
    for (const p of node.params) declare(p, inner);
    for (const p of node.params) patternParts(p, inner);
    if (node.body.type === 'BlockStatement') for (const s of node.body.body) visit(s, inner);
    else visit(node.body, inner);
  };

  const cls = (node, scope) => {
    if (node.superClass) visit(node.superClass, scope);
    const inner = scopeOf(scope, false);
    if (node.id) inner.names.add(node.id.name);
    for (const member of node.body.body) {
      if (member.type === 'StaticBlock') {
        const block = scopeOf(inner, true);
        for (const s of member.body) visit(s, block);
        continue;
      }
      if (member.computed) visit(member.key, inner);
      if (member.value) visit(member.value, member.type === 'PropertyDefinition' ? scopeOf(inner, true) : inner);
    }
  };

  const importOf = (source, name, node) => imports.push({ source, name, line: node.loc.start.line, column: node.loc.start.column + 1 });
  const nameOf = (node) => (node.type === 'Literal' ? String(node.value) : node.name);

  function visit(node, scope) {
    if (!node || typeof node.type !== 'string') return;
    switch (node.type) {
      case 'Identifier':
        refs.push({ name: node.name, scope, line: node.loc.start.line, column: node.loc.start.column + 1 });
        return;
      case 'ImportDeclaration':
        for (const s of node.specifiers) {
          fnScope(scope).names.add(s.local.name);
          if (s.type === 'ImportSpecifier') importOf(node.source.value, nameOf(s.imported), s);
          if (s.type === 'ImportDefaultSpecifier') importOf(node.source.value, 'default', s);
        }
        return;
      case 'ExportNamedDeclaration':
        if (node.declaration) visit(node.declaration, scope);
        for (const s of node.specifiers) {
          if (node.source) importOf(node.source.value, nameOf(s.local), s);
          else visit(s.local, scope);
        }
        return;
      case 'ExportDefaultDeclaration':
        visit(node.declaration, scope);
        return;
      case 'ExportAllDeclaration':
        return;
      case 'FunctionDeclaration':
        if (node.id) scope.names.add(node.id.name);
        fn(node, scope);
        return;
      case 'FunctionExpression':
      case 'ArrowFunctionExpression':
        fn(node, scope);
        return;
      case 'ClassDeclaration':
        if (node.id) scope.names.add(node.id.name);
        cls(node, scope);
        return;
      case 'ClassExpression':
        cls(node, scope);
        return;
      case 'VariableDeclaration': {
        const target = node.kind === 'var' ? fnScope(scope) : scope;
        for (const d of node.declarations) {
          declare(d.id, target);
          patternParts(d.id, scope);
          visit(d.init, scope);
        }
        return;
      }
      case 'BlockStatement': {
        const inner = scopeOf(scope, false);
        for (const s of node.body) visit(s, inner);
        return;
      }
      case 'ForStatement':
      case 'ForInStatement':
      case 'ForOfStatement': {
        const inner = scopeOf(scope, false);
        for (const key of ['init', 'left', 'right', 'test', 'update', 'body']) visit(node[key], inner);
        return;
      }
      case 'SwitchStatement': {
        visit(node.discriminant, scope);
        const inner = scopeOf(scope, false);
        for (const c of node.cases) {
          visit(c.test, inner);
          for (const s of c.consequent) visit(s, inner);
        }
        return;
      }
      case 'CatchClause': {
        const inner = scopeOf(scope, false);
        declare(node.param, inner);
        patternParts(node.param, inner);
        visit(node.body, inner);
        return;
      }
      case 'LabeledStatement':
        visit(node.body, scope);
        return;
      case 'BreakStatement':
      case 'ContinueStatement':
      case 'MetaProperty':
      case 'PrivateIdentifier':
        return;
      case 'MemberExpression':
        visit(node.object, scope);
        if (node.computed) visit(node.property, scope);
        return;
      case 'Property':
        if (node.computed) visit(node.key, scope);
        visit(node.value, scope);
        return;
      case 'UnaryExpression':
        if (node.operator === 'typeof' && node.argument.type === 'Identifier') return;
        visit(node.argument, scope);
        return;
    }
    for (const key of Object.keys(node)) {
      if (key === 'type' || key === 'loc' || key === 'start' || key === 'end') continue;
      const child = node[key];
      if (Array.isArray(child)) for (const c of child) visit(c, scope);
      else if (child && typeof child === 'object') visit(child, scope);
    }
  }

  const top = scopeOf(null, true);
  for (const s of ast.body) visit(s, top);
  return { refs, imports };
}

const parsed = new Map();
function load(file) {
  if (!parsed.has(file)) parsed.set(file, parse(readFileSync(file, 'utf8')));
  return parsed.get(file);
}

function target(from, source) {
  const path = source.split(/[?#]/)[0];
  if (path.startsWith('./') || path.startsWith('../')) return resolve(dirname(from), path);
  if (path.startsWith('/')) return join(PUBLIC, path);
  return null;
}

function exportsOf(file, seen = new Set()) {
  if (seen.has(file)) return new Set();
  seen.add(file);
  const names = new Set();
  for (const node of load(file).body) {
    if (node.type === 'ExportDefaultDeclaration') names.add('default');
    if (node.type === 'ExportAllDeclaration') {
      if (node.exported) names.add(node.exported.type === 'Literal' ? String(node.exported.value) : node.exported.name);
      else {
        const next = target(file, node.source.value);
        if (next && existsSync(next)) for (const n of exportsOf(next, seen)) if (n !== 'default') names.add(n);
      }
    }
    if (node.type !== 'ExportNamedDeclaration') continue;
    for (const s of node.specifiers) names.add(s.exported.type === 'Literal' ? String(s.exported.value) : s.exported.name);
    const d = node.declaration;
    if (!d) continue;
    if (d.id) names.add(d.id.name);
    if (d.type === 'VariableDeclaration') {
      const scope = { names: new Set() };
      const collect = (p) => {
        if (!p) return;
        if (p.type === 'Identifier') scope.names.add(p.name);
        else if (p.type === 'ObjectPattern') for (const q of p.properties) collect(q.type === 'RestElement' ? q.argument : q.value);
        else if (p.type === 'ArrayPattern') for (const q of p.elements) collect(q);
        else if (p.type === 'AssignmentPattern') collect(p.left);
        else if (p.type === 'RestElement') collect(p.argument);
      };
      for (const decl of d.declarations) collect(decl.id);
      for (const n of scope.names) names.add(n);
    }
  }
  return names;
}

function filesOf(args) {
  const roots = args.length ? args.map((a) => resolve(a)) : [join(PUBLIC, 'assets')];
  const files = [];
  for (const root of roots) {
    if (statSync(root).isDirectory()) {
      for (const name of readdirSync(root).sort()) if (name.endsWith('.js')) files.push(join(root, name));
    } else files.push(root);
  }
  return files;
}

const findings = [];
let refCount = 0;
let importCount = 0;
const files = filesOf(process.argv.slice(2));
if (!files.length) {
  console.error('undef: found no scripts to check; this check did NOT run');
  process.exit(2);
}
for (const file of files) {
  let ast;
  try {
    ast = load(file);
  } catch (err) {
    findings.push(`${shown(file)}:${err.loc?.line ?? 0}:${(err.loc?.column ?? 0) + 1}  does not parse: ${err.message}`);
    continue;
  }
  const { refs, imports } = walk(ast);
  refCount += refs.length;
  importCount += imports.length;
  for (const ref of refs) {
    let scope = ref.scope;
    while (scope && !scope.names.has(ref.name)) scope = scope.parent;
    if (!scope && !GLOBALS.has(ref.name)) findings.push(`${shown(file)}:${ref.line}:${ref.column}  '${ref.name}' is not defined`);
  }
  for (const imp of imports) {
    const from = target(file, imp.source);
    if (!from) continue;
    if (!existsSync(from)) {
      findings.push(`${shown(file)}:${imp.line}:${imp.column}  '${imp.name}' is imported from '${imp.source}', which does not exist`);
      continue;
    }
    let names;
    try {
      names = exportsOf(from);
    } catch (err) {
      findings.push(`${shown(file)}:${imp.line}:${imp.column}  '${imp.source}' does not parse: ${err.message}`);
      continue;
    }
    if (!names.has(imp.name)) findings.push(`${shown(file)}:${imp.line}:${imp.column}  '${imp.name}' is not exported by '${imp.source}'`);
  }
}

if (findings.length) {
  console.error(`undef: not ok - ${findings.length} finding(s)`);
  for (const said of findings) console.error(`  ${said}`);
  process.exit(1);
}
console.log(`undef: ok - ${files.length} scripts, ${refCount} names and ${importCount} imports all resolve`);
