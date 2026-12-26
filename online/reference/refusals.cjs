// Static refusal inventory generator over /game/apps/api/src using TypeScript AST.
// Limitations:
// - Static call-graph traversal only: dynamic dispatch, higher-order callbacks passed across
//   unrelated modules, and runtime-computed status/code expressions are not resolved.
// - Middleware (auth, admin, seasonGuard, rateLimiter, generic Zod validation) is excluded;
//   parent audits guards and validation separately.
// - Shared worker dispatcher (activityWorkerClient) is routed by job.type literal so
//   exploration and travel do not contaminate each other.
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const SRC_ROOT = fs.existsSync('/game/apps/api/src')
  ? '/game/apps/api/src'
  : path.resolve(__dirname, '../../apps/api/src');

const HTTP_VERBS = new Set(['get', 'post', 'put', 'patch', 'delete']);
const SKIP_MIDDLEWARE = new Set([
  'authenticate', 'optionalAuthenticate', 'requireAdmin', 'requireActiveSeason',
  'createEndpointLimiter', 'createLocalEndpointLimiter', 'internalBotAuth',
]);
const WORKER_ROUTES = {
  'exploration.start': { file: 'services/exploration/startRouteService.ts', name: 'startExploration' },
  'zones.travel': { file: 'services/zoneRoutesService.ts', name: 'travelToZone' },
};

const fileCache = new Map();
const relPath = (abs) => path.relative(SRC_ROOT, abs).replaceAll('\\', '/');

function resolveTsFile(fromFile, spec) {
  if (!spec || !spec.startsWith('.')) return null;
  const base = path.resolve(path.dirname(fromFile), spec).replace(/\.(js|ts)$/, '');
  for (const cand of [`${base}.ts`, path.join(base, 'index.ts')]) {
    if (fs.existsSync(cand) && fs.statSync(cand).isFile()) {
      return relPath(cand).startsWith('middleware/') ? null : cand;
    }
  }
  return null;
}

function getFileInfo(absPath) {
  if (fileCache.has(absPath)) return fileCache.get(absPath);
  const sf = ts.createSourceFile(absPath, fs.readFileSync(absPath, 'utf8'), ts.ScriptTarget.Latest, true);
  const imports = new Map(), reexports = new Map(), decls = new Map();
  for (const stmt of sf.statements) {
    if (ts.isImportDeclaration(stmt) && ts.isStringLiteral(stmt.moduleSpecifier)) {
      const target = resolveTsFile(absPath, stmt.moduleSpecifier.text);
      const nb = stmt.importClause?.namedBindings;
      if (target && nb && ts.isNamedImports(nb)) {
        for (const el of nb.elements) imports.set(el.name.text, { file: target, name: (el.propertyName || el.name).text });
      } else if (target && nb && ts.isNamespaceImport(nb)) {
        imports.set(nb.name.text, { file: target, namespace: true });
      }
    } else if (ts.isExportDeclaration(stmt) && stmt.moduleSpecifier && ts.isStringLiteral(stmt.moduleSpecifier)) {
      const target = resolveTsFile(absPath, stmt.moduleSpecifier.text);
      if (target && stmt.exportClause && ts.isNamedExports(stmt.exportClause)) {
        for (const el of stmt.exportClause.elements) reexports.set(el.name.text, { file: target, name: (el.propertyName || el.name).text });
      }
    } else if (ts.isFunctionDeclaration(stmt) && stmt.name) {
      decls.set(stmt.name.text, stmt);
    } else if (ts.isVariableStatement(stmt)) {
      for (const d of stmt.declarationList.declarations) {
        if (ts.isIdentifier(d.name) && d.initializer) decls.set(d.name.text, d.initializer);
      }
    }
  }
  const info = { absPath, sf, imports, reexports, decls };
  fileCache.set(absPath, info);
  return info;
}

function resolveSymbol(fileInfo, name, seen = new Set()) {
  const key = `${fileInfo.absPath}#${name}`;
  if (seen.has(key)) return null;
  seen.add(key);
  if (fileInfo.decls.has(name)) return { fileInfo, node: fileInfo.decls.get(name) };
  const target = fileInfo.imports.get(name) || fileInfo.reexports.get(name);
  if (!target || target.namespace) return null;
  return resolveSymbol(getFileInfo(target.file), target.name, seen);
}

function unwrap(node) {
  while (node && (ts.isAsExpression(node) || ts.isTypeAssertionExpression(node) ||
    ts.isParenthesizedExpression(node) || (ts.isSatisfiesExpression && ts.isSatisfiesExpression(node)))) {
    node = node.expression;
  }
  return node;
}

function litStr(node) {
  node = unwrap(node);
  return node && (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) ? node.text : undefined;
}

function litStatuses(node) {
  node = unwrap(node);
  if (!node) return [];
  if (ts.isNumericLiteral(node)) {
    const n = Number(node.text);
    return n >= 400 && n <= 599 ? [n] : [];
  }
  return ts.isConditionalExpression(node) ? [...litStatuses(node.whenTrue), ...litStatuses(node.whenFalse)] : [];
}

function extractProps(obj) {
  obj = unwrap(obj);
  if (!obj || !ts.isObjectLiteralExpression(obj)) return {};
  let code, message, status, okFalse = false;
  for (const p of obj.properties) {
    if (!ts.isPropertyAssignment(p) || !ts.isIdentifier(p.name)) continue;
    const k = p.name.text, val = unwrap(p.initializer);
    if (k === 'code') code = litStr(val);
    else if (k === 'message') message = litStr(val);
    else if (k === 'status') status = litStatuses(val)[0];
    else if (k === 'ok' && val.kind === ts.SyntaxKind.FalseKeyword) okFalse = true;
    else if (k === 'error' && ts.isObjectLiteralExpression(val)) {
      const inner = extractProps(val);
      code = code ?? inner.code;
      message = message ?? inner.message;
    }
  }
  return { code, message, status, okFalse };
}

function collectRoutes(fileInfo, prefix, rootNode, routeHandlers, targetRouter) {
  (function walk(node) {
    if (ts.isCallExpression(node)) {
      const expr = node.expression;
      if (ts.isPropertyAccessExpression(expr)) {
        const recv = ts.isIdentifier(expr.expression) ? expr.expression.text : null;
        if (targetRouter && recv !== targetRouter) return ts.forEachChild(node, walk);
        const method = expr.name.text;
        if (method === 'use') {
          const sub = litStr(node.arguments[0]);
          const args = sub !== undefined ? node.arguments.slice(1) : [...node.arguments];
          const nextPrefix = sub !== undefined ? `${prefix}${sub}` : prefix;
          for (const a of args) {
            if (!ts.isIdentifier(a) || SKIP_MIDDLEWARE.has(a.text)) continue;
            if (fileInfo.decls.has(a.text)) collectRoutes(fileInfo, nextPrefix, fileInfo.sf, routeHandlers, a.text);
            else {
              const target = fileInfo.imports.get(a.text);
              const resolved = target && !target.namespace ? resolveSymbol(getFileInfo(target.file), target.name) : null;
              if (resolved) collectRoutes(resolved.fileInfo, nextPrefix, resolved.fileInfo.sf, routeHandlers, resolved.fileInfo.decls.has(target.name) ? target.name : null);
            }
          }
        } else if (HTTP_VERBS.has(method) && node.arguments.length >= 2) {
          const sub = litStr(node.arguments[0]);
          if (sub !== undefined) {
            const key = `${method.toUpperCase()} ${`${prefix}${sub}`.replace(/\/+/g, '/').replace(/\/$/, '') || '/'}`;
            const list = routeHandlers.get(key) || [];
            for (const arg of node.arguments.slice(1)) {
              if (ts.isIdentifier(arg) && SKIP_MIDDLEWARE.has(arg.text)) continue;
              const fn = ts.isCallExpression(arg) && ts.isIdentifier(arg.expression) && arg.expression.text === 'asyncHandler' ? arg.arguments[0] : arg;
              if (fn) list.push({ fileInfo, node: fn });
            }
            routeHandlers.set(key, list);
          }
        }
      } else if (ts.isIdentifier(expr) && /^register[A-Za-z0-9]+Routes$/.test(expr.text)) {
        const resolved = resolveSymbol(fileInfo, expr.text);
        if (resolved) {
          const param = resolved.node.parameters?.[0]?.name;
          collectRoutes(resolved.fileInfo, prefix, resolved.node, routeHandlers, param && ts.isIdentifier(param) ? param.text : null);
        }
      }
    }
    ts.forEachChild(node, walk);
  })(rootNode);
}

function scanHandler(fileInfo, rootNode, visitedFns, out) {
  const push = (status, code, node, message) => out.push({
    status, ...(code ? { code } : {}), file: relPath(fileInfo.absPath),
    line: fileInfo.sf.getLineAndCharacterOfPosition(node.getStart(fileInfo.sf)).line + 1, ...(message ? { message } : {}),
  });
  const visitFn = (fi, fnNode) => {
    const key = `${fi.absPath}:${fnNode.pos}`;
    if (!visitedFns.has(key)) { visitedFns.add(key); scanHandler(fi, fnNode, visitedFns, out); }
  };
  (function walk(node) {
    if (ts.isNewExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === 'AppError') {
      const args = node.arguments || [];
      for (const s of litStatuses(args[0])) push(s, litStr(args[2]), node, litStr(args[1]));
    } else if (ts.isObjectLiteralExpression(node)) {
      const p = extractProps(node);
      if (p.okFalse && p.status) push(p.status, p.code, node, p.message);
    } else if (ts.isCallExpression(node)) {
      const expr = node.expression;
      if (ts.isPropertyAccessExpression(expr) && expr.name.text === 'json' && ts.isCallExpression(expr.expression) &&
          ts.isPropertyAccessExpression(expr.expression.expression) && expr.expression.expression.name.text === 'status') {
        const statuses = litStatuses(expr.expression.arguments[0]);
        if (statuses.length) {
          const p = extractProps(node.arguments[0]);
          for (const s of statuses) push(s, p.code, node, p.message);
        }
      } else if (ts.isIdentifier(expr) && expr.text === 'runActivityWithWorker' && ts.isObjectLiteralExpression(node.arguments[0])) {
        const typeProp = node.arguments[0].properties.find((p) => ts.isPropertyAssignment(p) && ts.isIdentifier(p.name) && p.name.text === 'type');
        const target = typeProp ? WORKER_ROUTES[litStr(typeProp.initializer)] : null;
        const resolved = target ? resolveSymbol(getFileInfo(path.join(SRC_ROOT, target.file)), target.name) : null;
        if (resolved) visitFn(resolved.fileInfo, resolved.node);
      } else if (ts.isIdentifier(expr)) {
        const resolved = resolveSymbol(fileInfo, expr.text);
        if (resolved) visitFn(resolved.fileInfo, resolved.node);
      } else if (ts.isPropertyAccessExpression(expr) && ts.isIdentifier(expr.expression)) {
        const imp = fileInfo.imports.get(expr.expression.text);
        const resolved = imp && imp.namespace ? resolveSymbol(getFileInfo(imp.file), expr.name.text) : null;
        if (resolved) visitFn(resolved.fileInfo, resolved.node);
      }
    }
    ts.forEachChild(node, walk);
  })(rootNode);
}

const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const appInfo = getFileInfo(path.join(SRC_ROOT, 'app.ts'));
const routeHandlers = new Map();
collectRoutes(appInfo, '', appInfo.sf, routeHandlers, 'app');

const result = {};
for (const key of Array.isArray(input.included) ? input.included : []) {
  const seen = new Map(), visitedFns = new Set();
  for (const h of routeHandlers.get(key) || []) {
    const raw = [];
    scanHandler(h.fileInfo, h.node, visitedFns, raw);
    for (const r of raw) seen.set(`${r.status}|${r.code || ''}|${r.file}|${r.line}`, r);
  }
  result[key] = [...seen.values()].sort((a, b) =>
    a.file.localeCompare(b.file) || a.line - b.line || a.status - b.status || (a.code || '').localeCompare(b.code || ''));
}
process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
