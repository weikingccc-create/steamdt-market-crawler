import json
import os
import posixpath
import threading
import time
import traceback
import uuid
from datetime import datetime
from http import HTTPStatus
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from steamdt_spider import autocomplete, fetch_market_page, save_csv, save_json


ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "steamdt_runs"
RUNS_DIR.mkdir(exist_ok=True)

JOBS = {}
JOBS_LOCK = threading.Lock()


INDEX_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>SteamDT 爬取控制台</title>
  <style>
    :root {
      --bg: #0e141d;
      --panel: #172131;
      --panel-2: #111a27;
      --line: #2b3a4d;
      --line-strong: #40546d;
      --text: #edf3fb;
      --muted: #9baac0;
      --blue: #4ea3ff;
      --blue-weak: rgba(78, 163, 255, .15);
      --gold: #e0a526;
      --gold-weak: rgba(224, 165, 38, .16);
      --green: #4cc38a;
      --red: #ff6477;
      --shadow: 0 18px 46px rgba(0, 0, 0, .28);
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      background:
        linear-gradient(180deg, rgba(28, 42, 61, .96), rgba(14, 20, 29, 1) 280px),
        var(--bg);
      color: var(--text);
      font-family: Inter, "Segoe UI", "Microsoft YaHei", Arial, sans-serif;
      font-size: 14px;
    }

    button, input, select {
      font: inherit;
    }

    .app {
      min-height: 100vh;
      display: grid;
      grid-template-rows: 64px 1fr;
    }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 28px;
      background: #0b111a;
      color: #fff;
      border-bottom: 1px solid #27364b;
      box-shadow: 0 8px 24px rgba(0, 0, 0, .25);
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }

    .mark {
      width: 34px;
      height: 34px;
      border-radius: 8px;
      background: linear-gradient(135deg, #e0a526, #4ea3ff);
      display: grid;
      place-items: center;
      font-weight: 800;
      letter-spacing: 0;
      color: #09111d;
    }

    h1 {
      margin: 0;
      font-size: 18px;
      font-weight: 700;
      letter-spacing: 0;
      white-space: nowrap;
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 10px;
      color: #b7c3d7;
      font-size: 13px;
    }

    main {
      display: grid;
      grid-template-columns: 360px minmax(0, 1fr);
      gap: 18px;
      padding: 18px;
      max-width: 1480px;
      width: 100%;
      margin: 0 auto;
    }

    .panel {
      background: linear-gradient(180deg, rgba(25, 36, 53, .98), rgba(17, 26, 39, .98));
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
      min-width: 0;
    }

    .side {
      display: flex;
      flex-direction: column;
      gap: 14px;
    }

    .panel-head {
      min-height: 50px;
      padding: 15px 16px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid var(--line);
      background: rgba(255, 255, 255, .025);
    }

    .panel-head h2 {
      margin: 0;
      font-size: 15px;
      font-weight: 700;
      letter-spacing: 0;
    }

    .panel-body {
      padding: 16px;
    }

    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
    }

    .field {
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin-bottom: 12px;
    }

    label {
      color: var(--muted);
      font-size: 12px;
    }

    input, select {
      width: 100%;
      height: 38px;
      border: 1px solid var(--line-strong);
      border-radius: 6px;
      padding: 0 10px;
      background: #111a27;
      color: var(--text);
      outline: none;
    }

    input:focus, select:focus {
      border-color: var(--gold);
      box-shadow: 0 0 0 3px var(--gold-weak);
    }

    .button-row {
      display: flex;
      gap: 10px;
      margin-top: 14px;
    }

    button {
      height: 38px;
      border: 1px solid var(--line-strong);
      border-radius: 6px;
      background: #172131;
      color: var(--text);
      padding: 0 14px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
    }

    button.primary {
      background: linear-gradient(180deg, #f0b437, #bf7d17);
      border-color: #f0b437;
      color: #111827;
      font-weight: 700;
      flex: 1;
    }

    button:disabled {
      cursor: not-allowed;
      opacity: .55;
    }

    .status-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 14px;
    }

    .metric {
      background: linear-gradient(180deg, #1a2638, #121c2a);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 13px 14px;
      min-height: 78px;
    }

    .metric span {
      color: var(--muted);
      display: block;
      font-size: 12px;
      margin-bottom: 8px;
    }

    .metric strong {
      font-size: 22px;
      letter-spacing: 0;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      height: 26px;
      padding: 0 10px;
      border-radius: 999px;
      background: #26354a;
      color: #c9d5e6;
      font-size: 12px;
      white-space: nowrap;
    }

    .badge.running { background: var(--gold-weak); color: #f4c96b; }
    .badge.done { background: rgba(76, 195, 138, .14); color: var(--green); }
    .badge.error { background: rgba(255, 100, 119, .14); color: var(--red); }

    .progress {
      height: 10px;
      background: #26354a;
      border-radius: 999px;
      overflow: hidden;
      margin-bottom: 14px;
    }

    .progress div {
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, #e0a526, #4ea3ff);
      transition: width .2s ease;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
    }

    th, td {
      padding: 11px 10px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      vertical-align: middle;
    }

    tbody tr:hover {
      background: rgba(78, 163, 255, .07);
    }

    th {
      color: var(--muted);
      font-size: 12px;
      font-weight: 700;
      background: #111a27;
    }

    td {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      color: #d8e4f5;
    }

    .item-cell {
      display: flex;
      align-items: center;
      gap: 9px;
      min-width: 0;
    }

    .item-tag {
      width: 34px;
      height: 24px;
      flex: 0 0 auto;
      border-radius: 5px;
      border: 1px solid rgba(224, 165, 38, .45);
      background: linear-gradient(135deg, rgba(224, 165, 38, .28), rgba(78, 163, 255, .16));
      color: #f4c96b;
      display: grid;
      place-items: center;
      font-size: 11px;
      font-weight: 800;
    }

    .item-name {
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-weight: 600;
    }

    .market-hash {
      color: #b7c7dc;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .downloads {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }

    .downloads a, .run-link {
      color: var(--blue);
      text-decoration: none;
      font-weight: 600;
    }

    .log {
      height: 210px;
      overflow: auto;
      background: #070c13;
      color: #d7e2f4;
      border-radius: 8px;
      padding: 12px;
      border: 1px solid #26354a;
      font-family: Consolas, "SFMono-Regular", monospace;
      font-size: 12px;
      line-height: 1.55;
    }

    .runs {
      display: flex;
      flex-direction: column;
      gap: 8px;
      max-height: 260px;
      overflow: auto;
    }

    .run {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      display: grid;
      gap: 6px;
      background: rgba(255, 255, 255, .025);
    }

    .run-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    .muted {
      color: var(--muted);
      font-size: 12px;
    }

    .empty {
      min-height: 210px;
      display: grid;
      place-items: center;
      color: var(--muted);
      border-bottom: 1px solid var(--line);
    }

    @media (max-width: 980px) {
      main { grid-template-columns: 1fr; }
      .status-grid { grid-template-columns: 1fr 1fr; }
    }

    @media (max-width: 560px) {
      header { padding: 0 14px; }
      main { padding: 12px; }
      .grid, .status-grid { grid-template-columns: 1fr; }
      .header-actions { display: none; }
      th:nth-child(3), td:nth-child(3),
      th:nth-child(4), td:nth-child(4) { display: none; }
    }
  </style>
</head>
<body>
  <div class="app">
    <header>
      <div class="brand">
        <div class="mark">DT</div>
        <h1>SteamDT 爬取控制台</h1>
      </div>
      <div class="header-actions">
        <span id="serverTime"></span>
      </div>
    </header>

    <main>
      <section class="side">
        <div class="panel">
          <div class="panel-head">
            <h2>抓取参数</h2>
            <span class="badge" id="jobBadge">待机</span>
          </div>
          <div class="panel-body">
            <div class="field">
              <label for="keyword">关键词</label>
              <input id="keyword" value="蝴蝶刀" autocomplete="off">
            </div>
            <div class="grid">
              <div class="field">
                <label for="pageSize">每页数量</label>
                <input id="pageSize" type="number" min="1" max="100" value="20">
              </div>
              <div class="field">
                <label for="maxPages">最大页数</label>
                <input id="maxPages" type="number" min="1" max="200" value="5">
              </div>
              <div class="field">
                <label for="delay">页间延迟秒</label>
                <input id="delay" type="number" min="0" step="0.1" value="0.8">
              </div>
              <div class="field">
                <label for="sort">排序</label>
                <select id="sort">
                  <option value="pvNums:desc">默认热度</option>
                  <option value="price:asc">价格升序</option>
                  <option value="price:desc">价格降序</option>
                </select>
              </div>
            </div>
            <div class="button-row">
              <button id="suggestBtn" type="button">搜索建议</button>
              <button id="startBtn" class="primary" type="button">开始抓取</button>
            </div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <h2>历史结果</h2>
            <button id="refreshRunsBtn" type="button">刷新</button>
          </div>
          <div class="panel-body">
            <div class="runs" id="runs"></div>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>运行状态</h2>
          <div class="downloads" id="downloads"></div>
        </div>
        <div class="panel-body">
          <div class="status-grid">
            <div class="metric"><span>已抓页数</span><strong id="pages">0</strong></div>
            <div class="metric"><span>已保存条数</span><strong id="items">0</strong></div>
            <div class="metric"><span>最大页数</span><strong id="limit">5</strong></div>
            <div class="metric"><span>本次目录</span><strong id="runId">-</strong></div>
          </div>
          <div class="progress"><div id="progressBar"></div></div>
          <div id="tableWrap" class="empty">暂无运行数据</div>
          <div style="height: 14px;"></div>
          <div class="log" id="log"></div>
        </div>
      </section>
    </main>
  </div>

  <script>
    const $ = (id) => document.getElementById(id);
    let currentJob = null;
    let pollTimer = null;

    function nowText() {
      $("serverTime").textContent = new Date().toLocaleString();
    }

    function appendLog(line) {
      const log = $("log");
      const time = new Date().toLocaleTimeString();
      log.textContent += `[${time}] ${line}\n`;
      log.scrollTop = log.scrollHeight;
    }

    async function api(path, options = {}) {
      const res = await fetch(path, {
        headers: {"Content-Type": "application/json"},
        ...options
      });
      const text = await res.text();
      const data = text ? JSON.parse(text) : {};
      if (!res.ok) {
        throw new Error(data.error || res.statusText);
      }
      return data;
    }

    function escapeHtml(value) {
      return String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
      }[char]));
    }

    function setBadge(status) {
      const badge = $("jobBadge");
      badge.className = "badge";
      if (status === "running") {
        badge.classList.add("running");
        badge.textContent = "运行中";
      } else if (status === "done") {
        badge.classList.add("done");
        badge.textContent = "完成";
      } else if (status === "error") {
        badge.classList.add("error");
        badge.textContent = "失败";
      } else {
        badge.textContent = "待机";
      }
    }

    function renderItems(items) {
      if (!items || items.length === 0) {
        $("tableWrap").className = "empty";
        $("tableWrap").textContent = "暂无运行数据";
        return;
      }
      $("tableWrap").className = "";
      const rows = items.map((item) => `
        <tr>
          <td>
            <div class="item-cell">
              <div class="item-tag">CS</div>
              <div class="item-name" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</div>
            </div>
          </td>
          <td title="${escapeHtml(item.marketHashName)}"><div class="market-hash">${escapeHtml(item.marketHashName)}</div></td>
          <td>${item.sellNum ?? ""}</td>
          <td>${item.lowestPrice ?? ""}</td>
          <td>${item.increasePrice ?? ""}</td>
        </tr>
      `).join("");
      $("tableWrap").innerHTML = `
        <table>
          <thead>
            <tr>
              <th style="width: 34%;">饰品</th>
              <th>英文名</th>
              <th style="width: 90px;">在售</th>
              <th style="width: 100px;">最低价</th>
              <th style="width: 90px;">涨跌</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    }

    function renderDownloads(status) {
      const el = $("downloads");
      if (!status || !status.run_id) {
        el.innerHTML = "";
        return;
      }
      const base = `/files/${encodeURIComponent(status.run_id)}`;
      el.innerHTML = `
        <a href="${base}/items.json" target="_blank">JSON</a>
        <a href="${base}/items.csv" target="_blank">CSV</a>
        <a href="${base}/meta.json" target="_blank">元数据</a>
      `;
    }

    function renderStatus(status) {
      $("pages").textContent = status.pages_done || 0;
      $("items").textContent = status.items_saved || 0;
      $("limit").textContent = status.max_pages || $("maxPages").value || 0;
      $("runId").textContent = status.run_id ? status.run_id.slice(9, 17) : "-";
      setBadge(status.status);
      renderDownloads(status);
      renderItems(status.last_items || []);

      const max = Number(status.max_pages || 0);
      const pages = Number(status.pages_done || 0);
      const pct = max ? Math.min(100, Math.round(pages / max * 100)) : 0;
      $("progressBar").style.width = `${pct}%`;
    }

    async function poll() {
      if (!currentJob) return;
      const status = await api(`/api/status?job_id=${encodeURIComponent(currentJob)}`);
      renderStatus(status);
      if (status.log && status.log.length) {
        const known = Number($("log").dataset.count || 0);
        status.log.slice(known).forEach(appendLog);
        $("log").dataset.count = status.log.length;
      }
      if (status.status === "done" || status.status === "error") {
        $("startBtn").disabled = false;
        clearInterval(pollTimer);
        pollTimer = null;
        await loadRuns();
      }
    }

    async function startJob() {
      $("startBtn").disabled = true;
      $("log").textContent = "";
      $("log").dataset.count = 0;
      const payload = {
        keyword: $("keyword").value.trim() || "蝴蝶刀",
        page_size: Number($("pageSize").value || 20),
        max_pages: Number($("maxPages").value || 5),
        delay: Number($("delay").value || 0.8),
        sort: $("sort").value
      };
      try {
        const data = await api("/api/start", {
          method: "POST",
          body: JSON.stringify(payload)
        });
        currentJob = data.job_id;
        appendLog(`开始运行：${data.run_id}`);
        await poll();
        pollTimer = setInterval(() => poll().catch((err) => appendLog(err.message)), 900);
      } catch (err) {
        appendLog(err.message);
        $("startBtn").disabled = false;
        setBadge("error");
      }
    }

    async function suggest() {
      const keyword = $("keyword").value.trim();
      if (!keyword) return;
      $("suggestBtn").disabled = true;
      try {
        const data = await api(`/api/suggest?keyword=${encodeURIComponent(keyword)}`);
        $("tableWrap").className = "";
        $("tableWrap").innerHTML = `
          <table>
            <thead><tr><th>建议名称</th><th>Market Hash Name</th></tr></thead>
            <tbody>
              ${data.items.map((item) => `
                <tr>
                  <td><div class="item-cell"><div class="item-tag">CS</div><div class="item-name">${escapeHtml(item.name)}</div></div></td>
                  <td><div class="market-hash">${escapeHtml(item.marketHashName)}</div></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        `;
      } catch (err) {
        appendLog(err.message);
      } finally {
        $("suggestBtn").disabled = false;
      }
    }

    async function loadRuns() {
      const data = await api("/api/runs");
      const runs = $("runs");
      if (!data.runs.length) {
        runs.innerHTML = `<div class="muted">暂无历史结果</div>`;
        return;
      }
      runs.innerHTML = data.runs.map((run) => `
        <div class="run">
          <div class="run-top">
            <strong>${escapeHtml(run.keyword)}</strong>
            <span class="badge ${escapeHtml(run.status)}">${escapeHtml(run.status)}</span>
          </div>
          <div class="muted">${escapeHtml(run.run_id)} · ${run.items_saved || 0} 条 · ${run.pages_done || 0} 页</div>
          <div class="downloads">
            <a href="/files/${encodeURIComponent(run.run_id)}/items.json" target="_blank">JSON</a>
            <a href="/files/${encodeURIComponent(run.run_id)}/items.csv" target="_blank">CSV</a>
          </div>
        </div>
      `).join("");
    }

    $("startBtn").addEventListener("click", startJob);
    $("suggestBtn").addEventListener("click", suggest);
    $("refreshRunsBtn").addEventListener("click", loadRuns);
    $("maxPages").addEventListener("input", () => $("limit").textContent = $("maxPages").value || "0");

    nowText();
    setInterval(nowText, 1000);
    loadRuns().catch((err) => appendLog(err.message));
  </script>
</body>
</html>
"""


def json_response(handler, data, status=HTTPStatus.OK):
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def read_json_body(handler):
    length = int(handler.headers.get("Content-Length", "0"))
    if length <= 0:
        return {}
    return json.loads(handler.rfile.read(length).decode("utf-8"))


def safe_int(value, default, min_value, max_value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_value, min(max_value, parsed))


def safe_float(value, default, min_value, max_value):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return max(min_value, min(max_value, parsed))


def lowest_price(item):
    prices = [
        price.get("price")
        for price in item.get("sellingPriceList") or []
        if isinstance(price.get("price"), (int, float)) and price.get("price") > 0
    ]
    return min(prices) if prices else ""


def summarize_item(item):
    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "marketHashName": item.get("marketHashName"),
        "imageUrl": item.get("imageUrl"),
        "sellNum": item.get("sellNum"),
        "increasePrice": item.get("increasePrice"),
        "lowestPrice": lowest_price(item),
    }


def write_meta(run_dir, status):
    meta = {
        key: value
        for key, value in status.items()
        if key not in {"last_items", "log", "lock"}
    }
    meta["updated_at"] = datetime.now().isoformat(timespec="seconds")
    with (run_dir / "meta.json").open("w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def save_page(run_dir, page, page_data, all_items, status):
    pages_dir = run_dir / "pages"
    pages_dir.mkdir(exist_ok=True)
    save_json(page_data, pages_dir / f"page_{page:03d}.json")
    save_csv(page_data.get("list") or [], pages_dir / f"page_{page:03d}.csv")
    save_json(all_items, run_dir / "items.json")
    save_csv(all_items, run_dir / "items.csv")
    write_meta(run_dir, status)


def new_run_id():
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{stamp}_{uuid.uuid4().hex[:8]}"


def run_crawler(job_id):
    with JOBS_LOCK:
        status = JOBS[job_id]
    run_dir = RUNS_DIR / status["run_id"]
    all_items = []
    next_id = ""

    try:
        status["status"] = "running"
        status["started_at"] = datetime.now().isoformat(timespec="seconds")
        status["log"].append("创建保存目录")
        write_meta(run_dir, status)

        while True:
            if status["pages_done"] >= status["max_pages"]:
                status["log"].append("达到最大页数限制")
                break

            page = status["pages_done"] + 1
            status["log"].append(f"开始抓取第 {page} 页")
            data = fetch_market_page(
                keyword=status["keyword"],
                next_id=next_id,
                page_size=status["page_size"],
                sort=status["sort"],
            )
            page_items = data.get("list") or []
            all_items.extend(page_items)
            next_id = data.get("nextId")

            status["pages_done"] = page
            status["items_saved"] = len(all_items)
            status["next_id"] = next_id
            status["last_items"] = [summarize_item(item) for item in page_items[:10]]
            status["log"].append(
                f"第 {page} 页保存完成，本页 {len(page_items)} 条，累计 {len(all_items)} 条"
            )
            save_page(run_dir, page, data, all_items, status)

            if not next_id:
                status["log"].append("接口返回 nextId=None，抓取完成")
                break

            time.sleep(status["delay"])

        status["status"] = "done"
        status["finished_at"] = datetime.now().isoformat(timespec="seconds")
        write_meta(run_dir, status)
    except Exception as exc:
        status["status"] = "error"
        status["error"] = str(exc)
        status["traceback"] = traceback.format_exc()
        status["finished_at"] = datetime.now().isoformat(timespec="seconds")
        status["log"].append(f"失败：{exc}")
        write_meta(run_dir, status)


def list_runs():
    runs = []
    for meta_path in RUNS_DIR.glob("*/meta.json"):
        try:
            with meta_path.open("r", encoding="utf-8") as f:
                runs.append(json.load(f))
        except (OSError, json.JSONDecodeError):
            continue
    runs.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return runs[:20]


class WebUIHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[webui] {self.address_string()} - {fmt % args}")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = INDEX_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/status":
            job_id = parse_qs(parsed.query).get("job_id", [""])[0]
            with JOBS_LOCK:
                status = JOBS.get(job_id)
            if not status:
                json_response(self, {"error": "job not found"}, HTTPStatus.NOT_FOUND)
                return
            json_response(self, status)
            return

        if parsed.path == "/api/runs":
            json_response(self, {"runs": list_runs()})
            return

        if parsed.path == "/api/suggest":
            keyword = parse_qs(parsed.query).get("keyword", [""])[0].strip()
            if not keyword:
                json_response(self, {"items": []})
                return
            json_response(self, {"items": autocomplete(keyword)[:30]})
            return

        if parsed.path.startswith("/files/"):
            self.serve_run_file(parsed.path)
            return

        json_response(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/start":
            json_response(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)
            return

        try:
            body = read_json_body(self)
            keyword = (body.get("keyword") or "蝴蝶刀").strip()
            page_size = safe_int(body.get("page_size"), 20, 1, 100)
            max_pages = safe_int(body.get("max_pages"), 5, 1, 200)
            delay = safe_float(body.get("delay"), 0.8, 0, 60)
            sort = body.get("sort") or "pvNums:desc"
            if sort not in {"pvNums:desc", "price:asc", "price:desc"}:
                sort = "pvNums:desc"

            run_id = new_run_id()
            job_id = uuid.uuid4().hex
            run_dir = RUNS_DIR / run_id
            run_dir.mkdir(parents=True, exist_ok=True)

            status = {
                "job_id": job_id,
                "run_id": run_id,
                "status": "queued",
                "keyword": keyword,
                "page_size": page_size,
                "max_pages": max_pages,
                "delay": delay,
                "sort": sort,
                "pages_done": 0,
                "items_saved": 0,
                "next_id": "",
                "last_items": [],
                "log": [],
                "error": None,
                "created_at": datetime.now().isoformat(timespec="seconds"),
            }
            with JOBS_LOCK:
                JOBS[job_id] = status

            write_meta(run_dir, status)
            thread = threading.Thread(target=run_crawler, args=(job_id,), daemon=True)
            thread.start()

            json_response(self, {"job_id": job_id, "run_id": run_id})
        except Exception as exc:
            json_response(self, {"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def serve_run_file(self, request_path):
        rel = unquote(request_path[len("/files/") :])
        rel = posixpath.normpath(rel).lstrip("/")
        if rel.startswith("../"):
            json_response(self, {"error": "invalid path"}, HTTPStatus.BAD_REQUEST)
            return

        target = (RUNS_DIR / Path(rel)).resolve()
        try:
            target.relative_to(RUNS_DIR.resolve())
        except ValueError:
            json_response(self, {"error": "invalid path"}, HTTPStatus.BAD_REQUEST)
            return

        if not target.is_file():
            json_response(self, {"error": "file not found"}, HTTPStatus.NOT_FOUND)
            return

        content_type = "application/octet-stream"
        if target.suffix == ".json":
            content_type = "application/json; charset=utf-8"
        elif target.suffix == ".csv":
            content_type = "text/csv; charset=utf-8"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", f'attachment; filename="{target.name}"')
        self.end_headers()
        self.wfile.write(data)


def main():
    host = os.environ.get("STEAMDT_WEBUI_HOST", "127.0.0.1")
    port = int(os.environ.get("STEAMDT_WEBUI_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), WebUIHandler)
    print(f"SteamDT WebUI: http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
