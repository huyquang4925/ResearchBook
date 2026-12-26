// Quét frontend/src bằng trình phân tích của TypeScript (đúng cả JSX, regex, template):
//  - keys: mọi câu trong t("…") / tr("…") / N("…") -> nơi dùng
//  - violations: chữ có dấu (tiếng Việt) nằm ngoài t/tr/N - chưa dịch được
// Bỏ qua dòng có (hoặc ngay dưới dòng có) chú thích "i18n-ignore".
// In JSON ra stdout; scripts/i18n_check.py gọi script này.
import { createRequire } from "node:module";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(root, "frontend", "src");
const require = createRequire(join(root, "frontend", "package.json"));
const load = (name) => import(pathToFileURL(require.resolve(name)).href);
const ts = await load("typescript/ast");
const { API } = await load("typescript/sync");
const api = new API({ cwd: root });

const VI = /[\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F\u1E00-\u1EFF]/;
const CALLS = new Set(["t", "tr", "N"]);

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) {
      if (name === "locales") continue;
      walk(p, out);
    } else if (/\.(ts|tsx)$/.test(name) && !name.endsWith(".d.ts")) out.push(p);
  }
  return out;
}

const only = process.argv.slice(2).map((f) => resolve(f));
const files = walk(src).filter((f) => only.length === 0 || only.some((o) => f === o || f.startsWith(o + "\\") || f.startsWith(o + "/")));
const keys = {};
const violations = [];

for (const file of files) {
  const text = readFileSync(file, "utf8");
  const lines = text.split(/\r?\n/);
  const rel = relative(root, file).replace(/\\/g, "/");
  const parsed = api.createSourceFile(file, text);
  const sf = parsed.sourceFile;
  const lineOf = (node) => sf.getLineAndCharacterOfPosition(node.getStart(sf)).line;
  const ignored = (line) => /i18n-ignore/.test(lines[line] ?? "") || /i18n-ignore/.test(lines[line - 1] ?? "");
  const report = (node, snippet) => {
    const line = lineOf(node);
    if (ignored(line)) return;
    violations.push({ file: rel, line: line + 1, text: snippet.trim().slice(0, 160) });
  };
  const isKeyArg = (node) => {
    const call = node.parent;
    return (
      call && ts.isCallExpression(call) && call.arguments[0] === node &&
      ts.isIdentifier(call.expression) && CALLS.has(call.expression.text)
    );
  };

  const visit = (node) => {
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
      if (isKeyArg(node)) {
        (keys[node.text] ??= []).push(`${rel}:${lineOf(node) + 1}`);
      } else if (VI.test(node.text) && !ts.isImportDeclaration(node.parent)) {
        report(node, node.text);
      }
    } else if (ts.isTemplateExpression(node)) {
      const parts = [node.head.text, ...node.templateSpans.map((s) => s.literal.text)];
      if (parts.some((p) => VI.test(p))) report(node, node.getText(sf));
    } else if (ts.isJsxText(node)) {
      if (VI.test(node.text)) report(node, node.text);
    } else if (ts.isRegularExpressionLiteral(node)) {
      return; // regex (vd. bỏ dấu tiếng Việt) không phải chữ hiển thị
    }
    node.forEachChild((child) => void visit(child));
  };
  visit(sf);
  parsed.dispose();
}
api.close();

process.stdout.write(JSON.stringify({ keys, violations }));
