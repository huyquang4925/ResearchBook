#!/usr/bin/env node
"use strict";

const assert = require("assert");
const fs = require("fs");
const os = require("os");
const path = require("path");
const http = require("http");
const { spawn, spawnSync } = require("child_process");

const CLI = path.join(__dirname, "..", "bin", "rsbook.js");

function rsbook(home, args) {
  const r = spawnSync(process.execPath, [CLI, ...args], {
    env: { ...process.env, RESEARCHBOOK_HOME: home, RSBOOK_LANG: "vi" },
    encoding: "utf8",
  });
  return { code: r.status, out: `${r.stdout}${r.stderr}` };
}

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "rb-cli-test-"));
let passed = 0;
const check = (name, fn) => {
  fn();
  passed += 1;
  console.log(`  ✓ ${name}`);
};

/** Máy chủ giả: /api/health (ResearchBook đang chạy) và /researchbook/latest (registry npm). */
function fakeServer(latest) {
  const srv = http.createServer((req, res) => {
    const body = { "/api/health": { status: "ok" }, "/researchbook/latest": latest && { version: latest } }[req.url];
    res.writeHead(body ? 200 : 404, { "Content-Type": "application/json" });
    res.end(JSON.stringify(body || {}));
  });
  return new Promise((resolve) => srv.listen(0, "127.0.0.1", () => resolve({ srv, url: `http://127.0.0.1:${srv.address().port}` })));
}

/**
 * Chạy rsbook như trong cửa sổ lệnh thật (giả TTY), gõ phím `key` khi thấy `when`. Lệnh mở trình duyệt bị chặn lại và
 * ghi vào tệp thay vì mở thật; trả về các địa chỉ đã định mở.
 */
function typed(home, args, when, key) {
  const opened = path.join(tmp, `opened-${Math.random().toString(36).slice(2)}`);
  const preload = path.join(tmp, "fake-tty.js");
  fs.writeFileSync(preload, `
    const cp = require("child_process"), fs = require("fs");
    process.stdin.isTTY = process.stdout.isTTY = true;
    process.stdin.setRawMode = () => process.stdin;
    const real = cp.spawn;
    cp.spawn = (cmd, args, opts) => {
      const url = (args || []).find((a) => /^http/.test(a));
      if (!url) return real(cmd, args, opts);
      fs.appendFileSync(process.env.TEST_OPENED, url + "\\n");
      return { on() {}, unref() {} };
    };`);
  return new Promise((resolve) => {
    const child = spawn(process.execPath, ["-r", preload, CLI, ...args], {
      env: { ...process.env, RESEARCHBOOK_HOME: home, RSBOOK_LANG: "vi", TEST_OPENED: opened },
    });
    let out = "";
    let sent = false;
    const seen = (d) => {
      out += d;
      if (!sent && out.includes(when)) {
        sent = true;
        child.stdin.write(key);
      }
    };
    child.stdout.on("data", seen);
    child.stderr.on("data", seen);
    const timer = setTimeout(() => child.kill(), 15000);
    child.on("exit", (code) => {
      clearTimeout(timer);
      resolve({ code, out, opened: fs.existsSync(opened) ? fs.readFileSync(opened, "utf8").trim().split("\n") : [] });
    });
  });
}

/** Menu của rsbook với bản mới nhất trên npm là `latest` (null = không hỏi được); trả về nhãn các mục. */
function menuItems(home, latest) {
  const code = `
    const { Menu } = require(${JSON.stringify(CLI)});
    const m = new Menu(null);
    m.latest = ${JSON.stringify(latest)};
    console.log(JSON.stringify(m.items().map((i) => [i.label, i.hint || ""])));`;
  const r = spawnSync(process.execPath, ["-e", code], {
    env: { ...process.env, RESEARCHBOOK_HOME: home, RSBOOK_LANG: "vi" }, encoding: "utf8",
  });
  assert.strictEqual(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
}

async function main() {
try {
  const userHome = rsbook(os.homedir(), ["lang", "en"]);
  check("12 từ chối thư mục người dùng làm thư mục dữ liệu", () => {
    assert.notStrictEqual(userHome.code, 0);
    assert.match(userHome.out, /không dùng làm thư mục dữ liệu được/);
    assert.ok(!fs.existsSync(path.join(os.homedir(), ".researchbook-home")));
  });

  const root = rsbook(path.parse(tmp).root, ["lang", "en"]);
  check("12 từ chối ổ đĩa gốc", () => assert.notStrictEqual(root.code, 0));

  const shared = path.join(tmp, "shared");
  fs.mkdirSync(shared);
  fs.writeFileSync(path.join(shared, "luan-van.docx"), "x");
  const r = rsbook(shared, ["lang", "en"]);
  check("12 từ chối thư mục đã có tệp lạ", () => {
    assert.notStrictEqual(r.code, 0);
    assert.match(r.out, /đã có tệp khác/);
    assert.ok(!fs.existsSync(path.join(shared, ".researchbook-home")));
    assert.deepStrictEqual(fs.readdirSync(shared), ["luan-van.docx"]);
  });

  const fresh = path.join(tmp, "fresh");
  const ok = rsbook(fresh, ["lang", "en"]);
  check("12 nhận thư mục mới", () => {
    assert.strictEqual(ok.code, 0, ok.out);
    assert.ok(fs.existsSync(path.join(fresh, ".researchbook-home")));
  });
  const again = rsbook(fresh, ["lang", "vi"]);
  check("12 dùng lại thư mục đã đánh dấu", () => assert.strictEqual(again.code, 0, again.out));

  const helpIn = (home, env) => {
    const clean = { ...process.env };
    for (const k of ["RSBOOK_LANG", "LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"]) delete clean[k];
    const run = spawnSync(process.execPath, [CLI, "--help"], {
      env: { ...clean, RESEARCHBOOK_HOME: home, ...env },
      encoding: "utf8",
    });
    assert.strictEqual(run.status, 0, run.stderr);
    return run.stdout;
  };
  const EN = /start ResearchBook and show the menu/;
  const VI = /chạy ResearchBook và hiện menu/;
  const none = path.join(tmp, "none");
  check("ngôn ngữ: C, POSIX và ngôn ngữ chưa hỗ trợ dùng tiếng Anh", () => {
    for (const LANG of ["C", "C.UTF-8", "POSIX", "en_US.UTF-8", "ja_JP.UTF-8"]) assert.match(helpIn(none, { LANG }), EN);
  });
  check("ngôn ngữ: theo ngôn ngữ của máy", () => {
    assert.match(helpIn(none, { LANG: "vi_VN.UTF-8" }), VI);
    assert.match(helpIn(none, { LANG: "en_US.UTF-8", LC_ALL: "vi_VN.UTF-8" }), VI);
    assert.match(helpIn(none, { LANG: "ja_JP.UTF-8", LANGUAGE: "ja:vi" }), VI);
    assert.ok(!fs.existsSync(none));
  });
  check("ngôn ngữ: lựa chọn đã lưu và RSBOOK_LANG được ưu tiên", () => {
    assert.match(helpIn(fresh, { LANG: "en_US.UTF-8" }), VI);
    assert.match(helpIn(fresh, { LANG: "vi_VN.UTF-8", RSBOOK_LANG: "en" }), EN);
  });
  check("ngôn ngữ: chọn lần đầu luôn báo cho trang web", () => {
    const first = path.join(tmp, "first");
    assert.strictEqual(rsbook(first, ["lang", "en"]).code, 0);
    assert.strictEqual(fs.readFileSync(path.join(first, ".lang-web"), "utf8"), "en");
  });

  const version = require("../package.json").version;
  check("menu: có bản mới trên npm thì hiện mục cập nhật", () => {
    const [, , , item] = menuItems(fresh, "999.1.2");
    assert.deepStrictEqual(item, ["Cập nhật lên bản mới", `v${version.replace(/^(\d+\.\d+)\.0$/, "$1")} → v999.1.2`]);
  });
  check("menu: đang là bản mới nhất / mất mạng thì là mục kiểm tra", () => {
    for (const latest of [version, "0.0.1", null, undefined]) {
      const items = menuItems(fresh, latest === undefined ? null : latest);
      assert.strictEqual(items[3][0], "Kiểm tra bản mới");
      assert.strictEqual(items.length, 6);
    }
  });

  const live = await fakeServer(null);
  try {
    fs.writeFileSync(path.join(fresh, "run.json"), JSON.stringify({ url: live.url }));
    const hint = "Enter để mở trên trình duyệt";
    const enter = await typed(fresh, [], hint, "\r");
    const other = await typed(fresh, [], hint, "x");
    const old = await typed(fresh, ["--no-browser", "--plain"], hint, "");
    check("trình duyệt: đang chạy ở cửa sổ khác thì chỉ mở khi nhấn Enter", () => {
      assert.strictEqual(enter.code, 0, enter.out);
      assert.strictEqual(enter.opened.length, 1);
      assert.ok(enter.opened[0].startsWith(live.url));
      assert.strictEqual(other.code, 0, other.out);
      assert.deepStrictEqual(other.opened, []);
    });
    check("trình duyệt: --no-browser của script cũ vẫn nhận, không hỏi gì khi --plain", () => {
      assert.strictEqual(old.code, 0, old.out);
      assert.deepStrictEqual(old.opened, []);
      assert.ok(!old.out.includes(hint));
    });
  } finally {
    live.srv.close();
    fs.rmSync(path.join(fresh, "run.json"), { force: true });
  }

  check("codex: cài lại giữ nguyên thiết lập thêm và không nhân đôi tiêu đề có ngoặc kép", () => {
    const fakeUser = path.join(tmp, "codex-user");
    const codexDir = path.join(fakeUser, ".codex");
    const cfgPath = path.join(codexDir, "config.toml");
    fs.mkdirSync(codexDir, { recursive: true });
    fs.writeFileSync(
      cfgPath,
      [
        "[mcp_servers.other]",
        'command = "other"',
        "",
        '[mcp_servers."researchbook"]',
        'command = "old-node"',
        'args = ["old.js"]',
        "tool_timeout_sec = 60",
        "startup_timeout_sec = 45",
        'env = { RESEARCHBOOK_MCP_READONLY = "1" }',
        "",
        "[features]",
        "enabled = true",
        "",
      ].join("\n"),
      "utf8",
    );
    const runCodex = () =>
      spawnSync(process.execPath, [CLI, "mcp", "install", "codex"], {
        env: { ...process.env, HOME: fakeUser, USERPROFILE: fakeUser, RESEARCHBOOK_HOME: fresh, RSBOOK_LANG: "en" },
        encoding: "utf8",
      });
    const first = runCodex();
    assert.strictEqual(first.status, 0, `${first.stdout}${first.stderr}`);
    const afterFirst = fs.readFileSync(cfgPath, "utf8");
    assert.strictEqual((afterFirst.match(/\[mcp_servers\.(?:"researchbook"|'researchbook'|researchbook)\]/g) || []).length, 1);
    assert.match(afterFirst, /\[mcp_servers\."researchbook"\]/);
    assert.match(afterFirst, /startup_timeout_sec = 45/);
    assert.match(afterFirst, /env = \{ RESEARCHBOOK_MCP_READONLY = "1" \}/);
    assert.match(afterFirst, /tool_timeout_sec = 300/);
    assert.match(afterFirst, /\[mcp_servers\.other\]/);
    assert.match(afterFirst, /\[features\]\nenabled = true/);
    assert.ok(!afterFirst.includes('"old-node"'));
    const second = runCodex();
    assert.strictEqual(second.status, 0, `${second.stdout}${second.stderr}`);
    assert.strictEqual(fs.readFileSync(cfgPath, "utf8"), afterFirst);
  });

  check("codex: cập nhật đúng khi giá trị nằm trên nhiều dòng hoặc khoá có ngoặc kép", () => {
    const home = path.join(tmp, "codex-multiline");
    const file = path.join(home, ".codex", "config.toml");
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const install = (lines) => {
      fs.writeFileSync(file, lines.join("\n"), "utf8");
      const r = spawnSync(process.execPath, [CLI, "mcp", "install", "codex"], {
        env: { ...process.env, HOME: home, USERPROFILE: home, RESEARCHBOOK_HOME: fresh, RSBOOK_LANG: "en" },
        encoding: "utf8",
      });
      assert.strictEqual(r.status, 0, `${r.stdout}${r.stderr}`);
      return fs.readFileSync(file, "utf8").split("\n");
    };
    const managed = [
      `command = ${JSON.stringify(process.execPath)}`,
      `args = ${JSON.stringify([CLI, "mcp"])}`,
    ];
    assert.deepStrictEqual(
      install([
        "[mcp_servers.researchbook]", 'command = "old"', "args = [", '  "old.js", # ]', '  "mcp",', "]",
        "enabled_tools = [", '  "search_notebook",', "]", 'note = """', "command = text", "[text]", '"""', "", "[features]", "x = true", "",
      ]),
      [
        "[mcp_servers.researchbook]", ...managed,
        "enabled_tools = [", '  "search_notebook",', "]", 'note = """', "command = text", "[text]", '"""', "tool_timeout_sec = 300", "", "[features]", "x = true", "",
      ],
    );
    assert.deepStrictEqual(
      install(['["mcp_servers"."researchbook"]', '"command" = "old"', "'args' = [\"x\"]", "startup_timeout_sec = 9", ""]),
      ['["mcp_servers"."researchbook"]', ...managed, "startup_timeout_sec = 9", "tool_timeout_sec = 300", ""],
    );
  });

  check("uv: chỉ chấp nhận uv >= 0.7.22 và phân biệt lỗi mạng", () => {
    const vm = require("vm");
    const src = fs.readFileSync(CLI, "utf8");
    const start = src.indexOf("const MIN_UV_VERSION =");
    const end = src.indexOf("async function ensureUv()");
    assert.ok(start > 0 && end > start);
    const ctx = { spawnSync, uvEnv: () => ({}) };
    vm.runInNewContext(src.slice(start, end), ctx);
    assert.deepStrictEqual(Array.from(ctx.parseUvVersion("uv 0.7.0 (abc123)")), [0, 7, 0]);
    assert.deepStrictEqual(Array.from(ctx.parseUvVersion("uv 0.7.22")), [0, 7, 22]);
    assert.strictEqual(ctx.parseUvVersion("not uv"), null);
    assert.strictEqual(ctx.isUvVersionSupported(ctx.parseUvVersion("uv 0.7.0")), false);
    assert.strictEqual(ctx.isUvVersionSupported(ctx.parseUvVersion("uv 0.7.21")), false);
    assert.strictEqual(ctx.isUvVersionSupported(ctx.parseUvVersion("uv 0.7.22")), true);
    assert.strictEqual(ctx.isUvVersionSupported(ctx.parseUvVersion("uv 0.8.0")), true);
    assert.strictEqual(ctx.isUvVersionSupported(ctx.parseUvVersion("uv 1.0.0")), true);
    assert.strictEqual(ctx.isUvVersionSupported(null), false);
    assert.strictEqual(ctx.isNetworkError("error: unexpected argument '--no-bin' found"), false);
    assert.strictEqual(ctx.isNetworkError("error: failed to download: connection timed out"), true);
    assert.strictEqual(ctx.isNetworkError("dns error: ENOTFOUND github.com"), true);
    assert.strictEqual(ctx.isNetworkError("error: No download found for request: cpython-3.12-linux-riscv64-gnu"), false);
  });

  console.log(`\n${passed} kiểm tra đạt.`);
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
