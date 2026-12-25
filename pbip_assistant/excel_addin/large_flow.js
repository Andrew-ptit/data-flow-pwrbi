(function (root) {
  "use strict";

  const STEP_TITLES = ["Nguồn", "Đọc file", "Phát hiện", "Ghi mẫu", "Thẻ", "Quy tắc", "Bài toán", "Ghi file sạch", "Power BI", "Chỉ số DAX"];
  const SAVE_HINT = "Công cụ không lưu file thay bạn. Hãy tự lưu file .pbix trong Power BI Desktop.";
  const SEND_HINT = "Sẽ gửi cho AI: câu bài toán, tên bảng, tên cột, kiểu cột và quan hệ. Không gửi giá trị ô, số dòng, tổng hay đường dẫn.";
  const MESSAGES = {
    REQUEST_LIMIT: "Mẫu và dữ liệu đang có vượt giới hạn ghi. Hãy dùng workbook trống hoặc chọn ít file hơn.",
    DP_BACKUP_LIMIT: "Workbook vượt giới hạn kiểm tra. Hãy dùng workbook trống.",
    LD_SCAN_BUSY: "Đang có một lượt đọc khác chạy.",
    LD_SOURCE_OUTSIDE: "File nằm ngoài thư mục đã chọn.",
    LD_SOURCE_UNSUPPORTED: "Chỉ nhận file .csv và .xlsx.",
    LD_SOURCE_LIMIT: "File vượt giới hạn 512 MiB mỗi file hoặc 1 GiB cả bộ.",
    LD_SOURCE_UNREADABLE: "Không đọc được file đã chọn.",
    LD_SOURCE_CHANGED: "File nguồn đã đổi trong lúc đọc. Hãy đọc lại.",
    LD_DECODE_FAILED: "Không đọc được bảng mã của file.",
    LD_JOB_UNKNOWN: "Không tìm thấy lượt chạy này.",
    LD_JOB_NOT_DONE: "Lượt chạy chưa xong hoặc đã bị huỷ.",
    LD_DUPLICATE_PENDING: "Còn dòng lặp chưa quyết định ở bước 3.",
    LD_CARDS_PENDING: "Còn thẻ chưa quyết định ở bước 5.",
    LD_RULES_PENDING: "Còn quy tắc ở trạng thái đề xuất ở bước 6.",
    LD_RULE_INCOMPLETE: "Quy tắc còn thiếu tham số bắt buộc.",
    LD_RULE_INVALID: "Tham số quy tắc không hợp lệ.",
    LD_LOOKUP_NOT_UNIQUE: "Bảng tra có nhiều dòng cùng khoá; không làm bảng tra được.",
    LD_LOOKUP_TOO_LARGE: "Bảng tra quá 100.000 dòng.",
    LD_GROUPING_TOO_MANY: "Cột có hơn 200 giá trị khác nhau; chưa gộp nhóm bằng AI được.",
    LD_GROUPING_PENDING: "Còn dòng chưa duyệt trong bảng gộp nhóm.",
    LD_DEST_INVALID: "Thư mục đích không hợp lệ (trùng hoặc lồng với thư mục nguồn, hoặc qua reparse point).",
    LD_DEST_NOT_EMPTY: "Thư mục đích phải trống, hoặc chỉ chứa file sạch do công cụ này ghi.",
    LD_CLEAN_STALE: "Kết quả lượt C không còn hiệu lực vì lựa chọn đã đổi. Hãy chạy lại.",
    AF_SAMPLE_SOURCE: "Sheet này là mẫu. Con số phải tính trên file gốc.",
    DP_BINDING_REQUIRED: "Mất kết nối phiên. Hãy đọc lại workbook.",
    DP_REVIEW_STALE: "Dữ liệu đã đổi. Hãy đọc lại nguồn.",
    LD_PBI_MCP_MISSING: "Chưa có lệnh Power BI MCP trên máy này.",
    LD_PBI_TOOL_MISMATCH: "Công cụ Power BI MCP không khớp bản đã xác minh. Hãy kiểm tra lại bản cài.",
    LD_PBI_NOT_RUNNING: "Không thấy cửa sổ Power BI Desktop. Hãy mở Power BI với một file trống rồi bấm lại.",
    LD_PBI_INSTANCE_UNKNOWN: "Không tìm thấy cửa sổ Power BI đã chọn. Hãy bấm Tìm cửa sổ Power BI lại.",
    LD_PBI_MODEL_NOT_EMPTY: "File Power BI đang mở không trống. Hãy mở một file .pbix trống.",
    LD_PBI_MCP_TIMEOUT: "Power BI không trả lời trong thời gian cho phép. Hãy thử lại.",
    LD_PBI_REFRESH_FAILED: "Power BI không làm mới được mô hình. Hãy thử dựng lại.",
    LD_PBI_KEY_NOT_UNIQUE: "Một khoá trong file sạch có giá trị lặp hoặc trống. Hãy xem lại dữ liệu và chạy lại bước 8.",
    LD_PBI_CLEAN_INVALID: "File sạch đã bị đổi hoặc thiếu. Hãy ghi lại ở bước 8.",
    LD_PBI_CLEAN_REQUIRED: "Hãy ghi file sạch ở bước 8 trước khi dựng mô hình.",
    LD_PBI_BUILD_REQUIRED: "Hãy dựng mô hình khớp với file sạch ở bước 9 trước.",
    LD_PBI_RECONCILE_MISMATCH: "Mô hình lệch với file sạch. Hãy xem bảng đối chiếu.",
    LD_PBI_NO_PROBLEMS: "Chưa có bài toán nào. Hãy thêm bài toán ở bước 7.",
    LD_PBI_MEASURE_NOT_READY: "Chỉ số này chưa sẵn sàng để tạo. Hãy chọn đề xuất đã chạy thử.",
    LD_MEASURE_CONFLICT: "Trùng tên một chỉ số đã có trong mô hình. Hãy đổi tên hoặc bỏ chọn.",
    INVALID_REQUEST: "Yêu cầu không hợp lệ."
  };
  const MEASURE_STATE = {
    tested: "Đã chạy thử", rejected: "Bị từ chối", error: "Lỗi",
    conflict: "Trùng tên", created: "Đã tạo", merged: "Gộp"
  };
  const DUP_CHOICES = [
    {value: "drop_identical", text: "Bỏ các dòng giống hệt"},
    {value: "keep_all", text: "Giữ tất cả"},
    {value: "review_conflicting", text: "Xem các dòng khác nội dung"}
  ];
  const TARGETS = [
    {value: "date", text: "Ngày (YYYY-MM-DD, kiểu ngày)"},
    {value: "text_iso", text: "Chữ ISO (YYYY-MM-DD, kiểu chữ)"},
    {value: "text_dmy", text: "Chữ Việt (DD/MM/YYYY, kiểu chữ)"}
  ];

  function numberText(value) {
    if (value === null || value === undefined || value === "") return "—";
    const parsed = Number(value);
    if (!Number.isFinite(parsed)) return String(value);
    return String(Math.round(parsed * 1000) / 1000).replace(".", ",");
  }
  function countText(value) {
    const parsed = Number(value);
    if (!Number.isFinite(parsed)) return String(value ?? "—");
    return String(Math.round(parsed)).split("").reverse().join("").replace(/(\d{3})(?=\d)/g, "$1.").split("").reverse().join("");
  }

  function mount(options) {
    const doc = options.document;
    const environment = options.environment || {};
    const apiPost = options.api;
    const bridge = options.bridge;
    const runtime = options.runtime;
    const panel = options.panel;
    const onExit = options.onExit || (() => {});
    const setInterval = environment.setInterval ? environment.setInterval.bind(environment) : globalThis.setInterval;
    const clearInterval = environment.clearInterval ? environment.clearInterval.bind(environment) : globalThis.clearInterval;
    const setTimeout = environment.setTimeout ? environment.setTimeout.bind(environment) : globalThis.setTimeout;
    const clearTimeout = environment.clearTimeout ? environment.clearTimeout.bind(environment) : globalThis.clearTimeout;

    const S = {
      step: 1, maxStep: 1, busy: false, closed: false,
      rootName: "", browsePath: "", entries: [], checked: new Set(),
      selectionId: null, selection: null, answers: {},
      scanId: null, scan: null, dupDecided: {},
      sampleId: null, sampleSheets: null, sampleExamples: null, samplePhase: "ready", receipt: null,
      cards: [], cardsLoaded: false, rules: [], rulesHash: null, rulesListed: false,
      findingsDone: {}, grouping: null, keys: null, numberStyle: null, writeUnhandled: false, relationships: [],
      problems: [""], problemResult: null,
      destName: null, cleanResult: null, cleanMode: null,
      pollTimer: null, clockTimer: null, statusText: "",
      jobStarted: 0, clockNode: null, currentJob: null,
      itemPaths: [], lastItems: [], sheetTicks: {}, sheetMeta: {},
      pbi: {instances: null, chosen: "", build: null,
            measures: null, measuresInfo: null,
            picks: new Set(), created: false}
    };

    // The step 9-10 capability travels on the shared `state` binding that
    // taskpane_core.js fills from bootstrap (same channel as largeDataV1).
    function pbiCapable() {
      return typeof state === "object" && state !== null
        && state.largePowerBiV1 === true;
    }

    // ---------- DOM helpers (textContent only; never innerHTML with data) ----------
    function el(tag, text, cls) {
      const node = doc.createElement(tag);
      if (cls) node.className = cls;
      if (text !== undefined && text !== null) node.textContent = String(text);
      return node;
    }
    function card(title, cls) {
      const box = el("section", null, "ld-card" + (cls ? " " + cls : ""));
      if (title) box.appendChild(el("h3", title, "ld-card-title"));
      return box;
    }
    function btn(text, cls, onClick) {
      const b = el("button", text, cls || "ld-btn");
      b.type = "button";
      b.addEventListener("click", onClick);
      return b;
    }
    function hint(text) { return el("p", text, "ld-hint"); }
    function errNode(error) {
      const code = error && (error.code || (error.error && error.error.code));
      const base = (code && MESSAGES[code]) || (error && error.message) || "Không thể hoàn tất thao tác.";
      return el("p", base + (code ? " (" + code + ")" : ""), "ld-error");
    }
    function tableOf(headers, rows) {
      const t = el("table", null, "ld-table");
      const thead = el("thead"); const tr = el("tr");
      headers.forEach(h => tr.appendChild(el("th", h)));
      thead.appendChild(tr); t.appendChild(thead);
      const tbody = el("tbody");
      rows.forEach(cells => {
        const line = el("tr");
        cells.forEach(c => line.appendChild(el("td", c)));
        tbody.appendChild(line);
      });
      t.appendChild(tbody);
      return t;
    }
    function chipBar() {
      const bar = el("div", null, "ld-steps");
      const titles = STEP_TITLES.slice(0, pbiCapable() ? 10 : 8);
      titles.forEach((title, index) => {
        const n = index + 1;
        const chip = el("button", n + ". " + title, "ld-step"
          + (n === S.step ? " ld-step-current" : "")
          + (n <= S.maxStep ? "" : " ld-step-off"));
        chip.type = "button";
        chip.disabled = S.busy || n > S.maxStep ||
          (n !== 4 && ["confirm", "unknown"].includes(S.samplePhase));
        chip.addEventListener("click", () => { S.step = n; render(); });
        bar.appendChild(chip);
      });
      return bar;
    }
    function progressBox(text, withCancel, onCancel) {
      const box = el("div", null, "ld-progress");
      const msg = el("p", text || S.statusText || "Đang xử lý…", "ld-progress-text");
      box.appendChild(msg);
      if (withCancel) box.appendChild(btn("Huỷ", "ld-btn ld-btn-ghost", onCancel));
      return box;
    }
    function clockBox() {
      if (!S.clockNode) S.clockNode = el("span", "0 giây", "ld-clock");
      return S.clockNode;
    }
    function startClock() {
      S.jobStarted = Date.now();
      if (S.clockTimer) clearInterval(S.clockTimer);
      S.clockTimer = setInterval(() => {
        if (S.clockNode) S.clockNode.textContent =
          String(Math.floor((Date.now() - S.jobStarted) / 1000)) + " giây";
      }, 1000);
    }
    function pbiBusy() {
      const pb = progressBox(S.statusText, Boolean(S.currentJob), async () => {
        if (S.currentJob) {
          try { await call("scan/cancel", {jobId: S.currentJob}); } catch (_) {}
        }
      });
      pb.appendChild(clockBox());
      return pb;
    }
    function secondsBox(prefix) {
      const span = el("span", "0", "ld-clock");
      return {node: span, note: prefix};
    }

    // ---------- HTTP ----------
    function failureText(error) {
      const code = error && error.code;
      return (code && MESSAGES[code]) || (error && error.message) || "Không thể hoàn tất thao tác.";
    }
    async function call(action, body, opts) {
      // G2: after a cancel the next start may race the worker's cleanup; retry
      // LD_SCAN_BUSY every 0.5s for up to 10s before surfacing the error.
      const deadline = Date.now() + 10000;
      for (;;) {
        try {
          return await apiPost("/api/large/" + action, body, opts || {});
        } catch (error) {
          if (error && error.code === "LD_SCAN_BUSY" && Date.now() < deadline) {
            await new Promise(resolve => setTimeout(resolve, 500));
            continue;
          }
          if (error && typeof error === "object" && error.command === undefined) error.command = action;
          throw error;
        }
      }
    }
    function stopPolls() {
      if (S.pollTimer) { clearInterval(S.pollTimer); S.pollTimer = null; }
      if (S.clockTimer) { clearInterval(S.clockTimer); S.clockTimer = null; }
    }
    async function waitJob(jobId, onTick) {
      for (;;) {
        if (S.closed) throw Object.assign(new Error("Đã đóng quy trình làm sạch."), {code: "CLOSED"});
        const result = await call("scan/status", {jobId});
        if (onTick) onTick(result);
        if (["done", "failed", "cancelled"].includes(result.state)) return result;
        await new Promise(resolve => { S.pollTimer = setTimeout(resolve, 1000); });
      }
    }
    async function runJob(startAction, startBody, label, renderStatus) {
      const started = await call(startAction, startBody);
      const jobId = started.jobId;
      return await waitJob(jobId, renderStatus);
    }
    function scanProgressText(status) {
      const pct = status.bytesTotal ? Math.floor(100 * (status.bytesRead || 0) / status.bytesTotal) : 0;
      const file = status.currentFile ? " · " + status.currentFile : "";
      return pct + "% · " + countText(status.rowsRead || 0) + " dòng đã đọc" + file;
    }

    // ---------- Office.js helpers ----------
    async function existingSheetNames() {
      const Excel = environment.Excel;
      if (!Excel) return [];
      return Excel.run(async context => {
        const sheets = context.workbook.worksheets;
        sheets.load("items/name");
        await context.sync();
        return sheets.items.map(sheet => sheet.name);
      });
    }
    async function sheetColumns() {
      // Column names come from the measured structure, not from Excel.
      const tables = (S.scan && S.scan.dataModel && S.scan.dataModel.tables) || [];
      const map = {};
      for (const table of tables) {
        map[table.name] = (table.columns || []).map(c => typeof c === "string" ? c : c.name);
      }
      return map;
    }

    // ---------- step 1: pick folder + tick files ----------
    function renderStep1(body) {
      const c = card("Bước 1 · Chọn file");
      if (S.busy) { c.appendChild(progressBox(S.statusText)); body.appendChild(c); return; }
      c.appendChild(hint("Tick các file .csv hoặc .xlsx cần dùng. Công cụ đọc thẳng file trong thư mục và không sửa file gốc. Excel chỉ nhận bảng nhỏ và mẫu để xem; dữ liệu đầy đủ nằm ở file sạch."));
      const pickRow = el("div", null, "ld-row");
      pickRow.appendChild(btn("Đổi thư mục…", "ld-btn", async () => {
        await act(c, async () => {
          const picked = await bridge.pickRoot();
          if (picked && !picked.cancelled) {
            resetFlow();
            S.busy = true;
            S.rootName = picked.rootName || "thư mục đã chọn";
            await browse("");
          }
        });
      }));
      if (S.rootName) pickRow.appendChild(el("span", "Thư mục: " + S.rootName, "ld-picked"));
      c.appendChild(pickRow);
      if (S.rootName) {
        const crumbs = el("div", null, "ld-crumbs");
        crumbs.appendChild(btn(S.rootName, "ld-btn ld-btn-link", () => browse("")));
        if (S.browsePath) {
          const parts = S.browsePath.split("/");
          parts.forEach((part, index) => {
            crumbs.appendChild(el("span", " / "));
            crumbs.appendChild(btn(part, "ld-btn ld-btn-link",
              () => browse(parts.slice(0, index + 1).join("/"))));
          });
        }
        c.appendChild(crumbs);
        const list = el("div", null, "ld-files");
        S.entries.forEach(entry => {
          if (entry.kind === "folder") {
            const row = el("div", "📁 " + entry.name, "ld-file ld-folder");
            row.addEventListener("click", () => browse((S.browsePath ? S.browsePath + "/" : "") + entry.name));
            list.appendChild(row);
            return;
          }
          const rel = (S.browsePath ? S.browsePath + "/" : "") + entry.name;
          const row = el("label", null, "ld-file");
          const cb = el("input");
          cb.type = "checkbox";
          cb.checked = S.checked.has(rel);
          cb.addEventListener("change", () => {
            S.maxStep = 1;
            if (cb.checked) S.checked.add(rel); else S.checked.delete(rel);
            render();
          });
          row.appendChild(cb);
          row.appendChild(el("span", " " + entry.name + " (" + countText(entry.size || 0) + " B)", "ld-file-name"));
          list.appendChild(row);
        });
        if (!S.entries.length) list.appendChild(hint("Thư mục này không có file .csv/.xlsx."));
        c.appendChild(list);
        c.appendChild(btn("Đọc " + S.checked.size + " file đã chọn", "ld-btn ld-btn-primary", async () => {
          if (!S.checked.size || S.busy) return;
          await act(c, async () => {
            const items = [...S.checked].sort().map(rel => ({relativePath: rel}));
            const result = await call("select", {items});
            clearResults(2);
            S.sheetMeta = {};
            S.selectionId = result.selectionId;
            S.selection = result;
            S.answers = {};
            S.itemPaths = items.map(i => i.relativePath);
            S.lastItems = items;
            initSheetTicks();
            S.step = 2; S.maxStep = Math.max(S.maxStep, 2);
          });
        }));
      }
      body.appendChild(c);
    }
    let browseRequest = 0;
    async function browse(path) {
      const current = ++browseRequest;
      try {
        const result = await bridge.browse(path);
        if (current !== browseRequest) return;
        S.statusText = "";
        S.browsePath = result.relativePath || "";
        S.entries = Array.isArray(result.entries) ? result.entries : [];
      } catch (error) {
        if (current !== browseRequest) return;
        S.entries = [];
        S.statusText = failureText(error);
      }
      render();
    }

    // ---------- step 2: format questions + scan ----------
    // files[] của select không trả relativePath; ghép mỗi mục với đường dẫn đã
    // gửi bằng thứ tự (server trả items theo thứ tự gửi, sheet của một file
    // liền nhau) — hai file cùng tên ở hai thư mục con vẫn phân biệt được.
    function fileRels() {
      const files = S.selection?.files || [];
      const rels = [];
      let cursor = 0;
      for (const item of S.lastItems || []) {
        const first = files[cursor];
        if (!first) break;
        const n = item.sheets ? item.sheets.length
          : (first.kind === "xlsx" && (first.sheets || []).length > 1 ? first.sheets.length : 1);
        for (let i = 0; i < n && cursor < files.length; i++, cursor++)
          rels.push(item.relativePath);
      }
      return rels;
    }
    function initSheetTicks() {
      S.sheetTicks = {};
      const files = S.selection?.files || [];
      const rels = fileRels();
      files.forEach((f, i) => {
        const rel = rels[i];
        if (!rel) return;
        if (f.kind === "xlsx" && (f.sheets || []).length > 1) {
          S.sheetMeta[rel] = {name: f.name, kind: "xlsx", bytes: f.bytes, sheets: f.sheets};
          (S.sheetTicks[rel] = S.sheetTicks[rel] || new Set()).add(f.sheet);
        }
      });
    }
    function itemsForSelect() {
      return (S.itemPaths || []).map(rel => {
        const meta = S.sheetMeta[rel];
        if (meta && meta.kind === "xlsx" && (meta.sheets || []).length > 1) {
          const set = S.sheetTicks[rel] || new Set();
          return {relativePath: rel, sheets: meta.sheets.filter(sheet => set.has(sheet))};
        }
        return {relativePath: rel};
      });
    }
    async function toggleSheet(scope, rel, sheet, on) {
      const set = S.sheetTicks[rel] || (S.sheetTicks[rel] = new Set());
      if (on) set.add(sheet); else set.delete(sheet);
      clearResults(2);
      if (Object.values(S.sheetTicks).some(ticks => !ticks.size)) { render(); return; }
      await act(scope, async () => {
        const items = itemsForSelect();
        let result;
        try { result = await call("select", {items}); }
        catch (error) { initSheetTicks(); throw error; }
        S.lastItems = items;
        S.selectionId = result.selectionId;
        S.selection = result;
        S.answers = {};
        initSheetTicks();
      });
    }
    function renderStep2(body) {
      const c = card("Bước 2 · Định dạng và lượt đọc A");
      const sel = S.selection;
      if (!sel) { c.appendChild(hint("Chọn file ở bước 1 trước.")); body.appendChild(c); return; }
      const questions = sel.questions || [];
      if (!sel.ready) {
        c.appendChild(hint("Cần trả lời về định dạng file trước khi đọc."));
        const missing = () => questions.some(q => q.kind === "delimiter"
          ? !q.candidates.includes(S.answers[q.questionId])
          : !String(S.answers[q.questionId] || "").trim());
        const send = btn("Gửi câu trả lời", "ld-btn ld-btn-primary", async () => {
          await act(c, async () => {
            const answers = questions.map(q => ({questionId: q.questionId, value: S.answers[q.questionId]}));
            const result = await call("reading", {selectionId: S.selectionId, answers});
            S.selection = result;
            if (result.ready) { S.step = 2; S.maxStep = Math.max(S.maxStep, 2); }
          });
        });
        send.disabled = S.busy || missing();
        questions.forEach(q => {
          const row = el("div", null, "ld-question");
          const file = (sel.files || []).find(f => f.fileId === q.fileId);
          const prefix = file ? file.name + " — " : "";
          if (q.kind === "delimiter") {
            row.appendChild(el("p", prefix + "File này đọc được với nhiều dấu phân cách. Chọn dấu đúng.", "ld-question-text"));
            (q.candidates || []).forEach(candidate => {
              const opt = el("label", null, "ld-opt");
              const radio = el("input");
              radio.type = "radio"; radio.name = "ldq_" + q.questionId;
              radio.checked = S.answers[q.questionId] === candidate;
              radio.addEventListener("change", () => {
                S.answers[q.questionId] = candidate;
                send.disabled = S.busy || missing();
              });
              opt.appendChild(radio);
              opt.appendChild(el("span", " " + (candidate === "\t" ? "Tab" : candidate)));
              row.appendChild(opt);
            });
          } else {
            row.appendChild(el("p", prefix + (q.kind === "tableName"
              ? "Tên bảng này trùng với một bảng khác. Đặt tên mới."
              : (q.text || q.kind)), "ld-question-text"));
            const input = el("input");
            input.type = "text"; input.className = "ld-input";
            input.value = S.answers[q.questionId] || "";
            input.addEventListener("input", () => {
              S.answers[q.questionId] = input.value;
              send.disabled = S.busy || missing();
            });
            row.appendChild(input);
          }
          c.appendChild(row);
        });
        c.appendChild(send);
        body.appendChild(c);
        return;
      }
      const files = sel.files || [];
      const rels = fileRels();
      const nameCount = {};
      (S.itemPaths || []).forEach(rel => {
        const n = rel.split("/").pop();
        nameCount[n] = (nameCount[n] || 0) + 1;
      });
      const disp = rel => {
        const n = (S.sheetMeta[rel] || {}).name || rel.split("/").pop();
        return (nameCount[n] || 0) > 1 ? rel : n;
      };
      const multi = {};
      Object.keys(S.sheetMeta).forEach(rel => {
        if ((S.sheetMeta[rel].sheets || []).length > 1) multi[rel] = true;
      });
      const table = el("table", null, "ld-table");
      const thead = el("thead"); const headRow = el("tr");
      ["", "File", "Loại", "Kích thước", "Đọc như"].forEach(h => headRow.appendChild(el("th", h)));
      thead.appendChild(headRow); table.appendChild(thead);
      const tbody = el("tbody");
      const tickRow = (rel, meta, sheet) => {
        const line = el("tr");
        const tickCell = el("td");
        const cb = el("input");
        cb.type = "checkbox";
        cb.checked = (S.sheetTicks[rel] || new Set()).has(sheet);
        cb.disabled = S.busy;
        cb.addEventListener("change", () => toggleSheet(c, rel, sheet, cb.checked));
        tickCell.appendChild(cb);
        line.appendChild(tickCell);
        line.appendChild(el("td", disp(rel)));
        line.appendChild(el("td", "xlsx"));
        line.appendChild(el("td", countText(meta.bytes || 0) + " B"));
        line.appendChild(el("td", sheet));
        tbody.appendChild(line);
      };
      const seen = new Set();
      files.forEach((f, i) => {
        const rel = rels[i];
        if (rel && multi[rel]) {
          if (seen.has(rel)) return;
          seen.add(rel);
          const meta = S.sheetMeta[rel];
          meta.sheets.forEach(sheet => tickRow(rel, meta, sheet));
          return;
        }
        const line = el("tr");
        line.appendChild(el("td"));
        line.appendChild(el("td", rel && (nameCount[f.name] || 0) > 1 ? rel : f.name));
        line.appendChild(el("td", f.kind));
        line.appendChild(el("td", countText(f.bytes) + " B"));
        line.appendChild(el("td", f.kind === "csv" && f.reading
          ? (f.reading.encoding + " · " + (f.reading.delimiter === "\t" ? "Tab" : f.reading.delimiter)) : (f.sheet || "")));
        tbody.appendChild(line);
      });
      Object.keys(multi).forEach(rel => {
        if (seen.has(rel)) return;
        const meta = S.sheetMeta[rel];
        meta.sheets.forEach(sheet => tickRow(rel, meta, sheet));
      });
      table.appendChild(tbody);
      c.appendChild(table);
      Object.keys(multi).forEach(rel =>
        c.appendChild(hint(disp(rel) + " — File này có nhiều sheet; mỗi sheet thành một bảng. Bỏ tick sheet không phải bảng dữ liệu.")));
      const emptyGroup = Object.keys(multi).some(rel => !(S.sheetTicks[rel] || new Set()).size);
      if (emptyGroup) c.appendChild(hint("Chọn ít nhất một sheet, hoặc bỏ file này ở bước 1."));
      if (S.busy) {
        const box = progressBox(S.statusText, true, async () => {
          if (S.currentJob) {
            try { await call("scan/cancel", {jobId: S.currentJob}); } catch (_) {}
          }
        });
        c.appendChild(box);
      } else {
        const start = btn("Bắt đầu đọc", "ld-btn ld-btn-primary", async () => {
          await act(c, async () => {
            clearResults(2);
            const started = await call("scan/start", {selectionId: S.selectionId});
            S.currentJob = started.jobId;
            S.statusText = "Đang đọc các file…";
            render();
            const final = await waitJob(started.jobId, status => {
              S.statusText = scanProgressText(status); render();
            });
            S.currentJob = null;
            if (final.state === "done") {
              const result = await call("scan/result", {jobId: started.jobId});
              S.statusText = "";
              S.scanId = result.scanId;
              S.scan = result;
              invalidateCards();
              Object.assign(S, {keys:null,dupDecided:{},step:3,maxStep:3,writeUnhandled:false,
                sampleId:null,sampleSheets:null,sampleExamples:null,samplePhase:"ready",receipt:null});
            } else if (final.state === "cancelled") {
              S.statusText = "Đã huỷ lượt đọc.";
            } else {
              const err = final.error || {};
              const parts = String(err.fileName || "").split(" · ");
              S.statusText = (parts.length === 2 && parts[0] && parts[1])
                ? "Sheet " + parts[1] + " của file " + parts[0] + " không đọc được như một bảng. Bỏ tick sheet đó rồi đọc lại."
                : "Lượt đọc thất bại" + (err.code ? " (" + err.code + ")" : "") + ".";
            }
          });
        });
        start.disabled = S.busy || emptyGroup;
        c.appendChild(start);
      }
      body.appendChild(c);
    }

    // ---------- step 3: findings ----------
    function renderStep3(body) {
      const c = card("Bước 3 · Phát hiện về cấu trúc");
      const scan = S.scan;
      if (!scan) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      const tables = (scan.dataModel && scan.dataModel.tables) || [];
      const profileTables = (scan.dataProfile && scan.dataProfile.tables) || [];
      const rels = (scan.dataModel && scan.dataModel.relationships) || [];
      const dups = scan.duplicateKeys || [];
      const notices = scan.notices || {numeric: [], unmatchedKeys: [], spellingVariants: []};
      const findings = (scan.dataProfile && scan.dataProfile.findings) || [];

      const tbl = card("Các bảng");
      tbl.appendChild(tableOf(["Bảng", "Dòng", "Khoá"],
        tables.map(t => {
          const prof = profileTables.find(p => p.table === t.name || p.name === t.name) || {};
          return [t.name, countText(t.rowCount ?? prof.rowCount ?? t.rows ?? prof.rows),
            (t.grain?.keys || t.key || prof.key || []).join(", ") || "—"];
        })));
      body.appendChild(tbl);

      if (rels.length) {
        const names = new Map(tables.map(t => [t.tableId, t.name]));
        const endpoint = (id, columns) => (names.get(id) || id) + "." + columns.join(", ");
        const rc = card("Quan hệ đã đo");
        rc.appendChild(tableOf(["Từ", "Tới", "Khớp"],
          rels.map(r => [endpoint(r.fromTable, r.fromColumns || [r.fromColumn]),
            endpoint(r.toTable, r.toColumns || [r.toColumn]),
            countText(r.matched ?? r.matchedRows) + " / " + countText(r.total ?? r.fromRows)])));
        body.appendChild(rc);
      }

      if (dups.length) {
        const dc = card("Dòng lặp khoá");
        dups.forEach(d => {
          const row = el("div", null, "ld-dup");
          row.appendChild(el("p",
            d.table + ": " + countText(d.identicalRows + d.conflictingRows) + " dòng lặp " + (d.columns || []).join(", ")
            + " — " + countText(d.identicalRows) + " giống hệt, " + countText(d.conflictingRows) + " khác nội dung",
            "ld-dup-text"));
          const decided = S.dupDecided[duplicateId(d)];
          if (decided) {
            row.appendChild(el("p", "Đã chọn: " + decided.label + " → còn " + countText(decided.rowsAfter) + " dòng.", "ld-hint"));
          } else {
            const opts = el("div", null, "ld-dup-opts");
            DUP_CHOICES.forEach(choice => {
              opts.appendChild(btn(choice.text, "ld-btn ld-btn-ghost", async () => {
                if (choice.value === "review_conflicting") {
                  showConflicting(d);
                  return;
                }
                await act(dc, async () => {
                  const result = await call("duplicate-decision",
                    {scanId:S.scanId, tableId:d.tableId, choice:choice.value, columns:d.columns, origin:d.origin || "scan"});
                  S.dupDecided[duplicateId(d)] = {label: choice.text, rowsAfter: result.rowsAfter};
                });
              }));
            });
            row.appendChild(opts);
          }
          dc.appendChild(row);
        });
        body.appendChild(dc);
      }

      (notices.autoTrim || []).forEach(x=>body.appendChild(hint(x.table+
        " · Sẽ cắt khoảng trắng đầu cuối ở "+countText(x.cells)+" ô khi ghi file sạch.")));
      const mixed = findings.filter(f => ["DQ_DATE_AS_TEXT","DQ_CASE_WHITESPACE_VARIANT","DQ_MIXED_TYPE"].includes(f.code) || f.kind === "mixed_types");
      if (mixed.length) {
        const mc = card("Cột cần chú ý");
        mixed.forEach(f => mc.appendChild(hint(f.sentence ||
          [f.tableName || f.table, f.column].filter(Boolean).join(".") + " — " + (f.summary || f.code || f.kind))));
        body.appendChild(mc);
      }

      const nc = card("Báo khác");
      let any = false;
      (notices.numeric || []).forEach(n => {
        any = true;
        nc.appendChild(hint(n.table + "." + n.column + ": " + countText(n.negativeRows) + " dòng âm, " + countText(n.zeroRows) + " dòng bằng 0 (trong dòng có số khác)."));
      });
      (notices.unmatchedKeys || []).forEach(n => {
        any = true;
        nc.appendChild(hint(n.fromTable + "." + n.fromColumn + ": " + countText(n.rows) + " mã không có trong " + n.toTable + "." + n.toColumn + "."));
      });
      (notices.spellingVariants || []).forEach(n => {
        any = true;
        nc.appendChild(hint(n.table + "." + n.column + ": " + countText(n.groups) + " nhóm cách viết, " + countText(n.rows) + " dòng nên gộp."));
      });
      if (!any) nc.appendChild(hint("Không có báo nào khác."));
      body.appendChild(nc);

      const allDecided = dups.every(d => S.dupDecided[duplicateId(d)]);
      const nav = el("div", null, "ld-row");
      const next = btn("Tới bước ghi mẫu", "ld-btn ld-btn-primary", () => { S.step = 4; S.maxStep = Math.max(S.maxStep, 4); render(); });
      next.disabled = !allDecided || S.busy;
      nav.appendChild(next);
      if (!allDecided) nav.appendChild(hint("Quyết định hết các mục dòng lặp trước khi tiếp tục."));
      body.appendChild(nav);
    }
    function showConflicting(d) {
      // "Xem các dòng khác nội dung" — listing only; the decision buttons stay.
      const existing = panel.querySelector(".ld-dup-review");
      if (existing) existing.remove();
      const box = el("div", null, "ld-dup-review");
      box.appendChild(el("p", "Các dòng khác nội dung của " + d.table + " (tối đa 3 số dòng): "
        + (d.exampleRows || []).map(countText).join(", ")
        + ". Công cụ không tự bỏ các dòng này; hãy chọn Giữ tất cả, hoặc Bỏ các dòng giống hệt nếu chỉ muốn bỏ phần trùng hệt.", "ld-hint"));
      panel.appendChild(box);
    }

    // ---------- step 4: sample ----------
    function renderStep4(body) {
      const c = card("Bước 4 · Ghi mẫu vào workbook");
      if (!S.scanId) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      if (S.busy) {
        const progress = progressBox(S.statusText);
        if (S.clockTimer) progress.appendChild(clockBox());
        c.appendChild(progress); body.appendChild(c); return;
      }
      if (S.samplePhase === "written") {
        c.appendChild(hint("Đã ghi và xác nhận mẫu trong workbook."));
        c.appendChild(btn("Tới bước thẻ", "ld-btn", () => { S.step = 5; render(); }));
      } else if (S.samplePhase === "confirm") {
        c.appendChild(hint("Đã ghi mẫu. Chỉ gửi lại xác nhận, không ghi lại sheet."));
        c.appendChild(btn("Xác nhận lại", "ld-btn", () => act(c, confirmSample)));
      } else if (S.samplePhase === "unknown") {
        c.appendChild(hint("Chưa xác minh được kết quả ghi. Kiểm tra các sheet trong Excel và mở phiên mới trước khi tiếp tục."));
      }
      if (S.samplePhase !== "ready") { body.appendChild(c); return; }
      if (!S.sampleSheets) {
        const plan = S.scan.samplePlan || {};
        c.appendChild(hint("Mẫu lấy theo khoá " + (plan.key || "—") + " ở ngưỡng " + (plan.threshold || "—")
          + (plan.lowered ? " (đã hạ " + plan.lowered + " bậc do giới hạn truyền)" : "") + "."));
        if (plan.key == null && (plan.tables || []).some(t => t.mode === "sample"))
          c.appendChild(hint("Bộ này không có mã chung giữa các bảng, nên mỗi bảng được lấy mẫu riêng."));
        const action = el("div", null, "ld-row");
        action.appendChild(btn("Chuẩn bị mẫu", "ld-btn ld-btn-primary", async () => {
          await act(c, async () => {
            // G1: prepare is a synchronous, possibly minutes-long call.
            S.statusText = "Đang chuẩn bị mẫu từ file gốc…";
            startClock();
            render();
            try {
              const result = await call("sample/prepare", {scanId: S.scanId}, {timeoutMs: 3600000});
              S.sampleId = result.sampleId;
              S.sampleSheets = result.sheets || [];
              S.sampleExamples = result.examples || null;
              S.statusText = "";
            } finally { stopPolls(); }
          });
        }));
        action.appendChild(btn("Lấy mẫu lại theo khoá khác…", "ld-btn ld-btn-ghost", () => {
          if (action.querySelector("input")) return;
          const input = el("input");
          input.type = "text"; input.className = "ld-input"; input.placeholder = "Tên cột khoá, ví dụ SKU";
          action.appendChild(input);
          action.appendChild(btn("Chạy lại lượt A", "ld-btn", async () => {
            const key = input.value.trim();
            if (!key) { action.appendChild(hint("Nhập tên cột khoá.")); return; }
            await act(c, async () => {
              const started = await call("sample/resample", {scanId:S.scanId, key});
              S.currentJob = started.jobId;
              const final = await waitJob(started.jobId, status => { S.statusText = scanProgressText(status); render(); });
              if (final.state !== "done") {
                S.statusText = final.state === "cancelled" ? "Đã huỷ lượt đọc." : failureText(final.error || {});
                return;
              }
              S.scan = await call("scan/result", {jobId:started.jobId});
              S.scanId = S.scan.scanId;
              S.statusText = "";
            });
          }));
        }));
        c.appendChild(action);
        body.appendChild(c);
        return;
      }
      c.appendChild(tableOf(["Sheet sẽ tạo", "Bảng", "Chế độ", "Dòng"],
        S.sampleSheets.map(s => [s.sheetName, s.table,
          s.mode === "sample" ? "Mẫu" : "Đầy đủ",
          countText(s.rows) + (s.totalRows ? " / " + countText(s.totalRows) : "")])));
      S.sampleSheets.forEach(s => { if (s.label) c.appendChild(hint(s.label)); });
      if (S.sampleExamples) {
        c.appendChild(hint("Kèm sheet ví dụ lỗi: " + S.sampleExamples.sheetName + " (" + countText(S.sampleExamples.rows) + " dòng)."));
      }
      c.appendChild(hint("Với bộ nhiều dòng, bước này có thể mất vài phút. Không đóng task pane."));
      c.appendChild(btn("Ghi mẫu vào workbook", "ld-btn ld-btn-primary", async () => {
        await act(c, async () => {
          S.statusText = "Đang ghi mẫu vào workbook…";
          const attachState = await bridge.attach();
          const dateSystem = await bridge.probeDateSystem();
          const names = await existingSheetNames();
          const result = await call("sample/import", {
            sampleId: S.sampleId,
            preparationId: attachState.preparationId,
            expectedClaimVersion: attachState.claimVersion,
            existingNames: names,
            dateSystem
          }, {timeoutMs: 600000});
          const transfer = result.transfer;
          S.statusText = "Đang ghi các sheet mẫu…";
          render();
          const sheets = [...result.sheets];
          if (result.examples?.rows) sheets.push({...result.examples, table:"examples"});
          const marked = sheets.filter(s => s.marker);
          if (marked.length && typeof runtime?.applySampleMarkers !== "function")
            throw new Error("Excel chưa hỗ trợ đánh dấu sheet mẫu.");
          try {
            const written = await bridge.importTransfer(transfer, {onProgress:message => {
              S.statusText = message; render();
            }});
            if (written?.status !== "verified") throw new Error("Excel chưa xác minh kết quả ghi.");
          } catch (error) {
            // Only an explicit pre-write rejection permits another attempt.
            if (!["REQUEST_LIMIT","DP_BACKUP_LIMIT","DP_SOURCE_STALE","DP_REVIEW_STALE"].includes(error.code))
              S.samplePhase = "unknown";
            throw error;
          }
          S.samplePhase = "unknown";
          if (marked.length) await runtime.applySampleMarkers(environment, marked);
          S.receipt = {sampleId:S.sampleId, sheets:sheets.map(s => ({
            table:s.table, sheetName:s.sheetName, rowsWritten:s.rows
          }))};
          S.samplePhase = "confirm";
          await confirmSample();
        });
      }));
      body.appendChild(c);
    }
    async function confirmSample() {
      const result = await call("sample/confirm", S.receipt);
      if (result.state !== "written") throw new Error("Chưa nhận được xác nhận ghi mẫu.");
      S.samplePhase = "written";
      S.statusText = "";
      S.step = 5; S.maxStep = Math.max(S.maxStep, 5);
    }

    function tick(box, label, checked, change) {
      const line = el("label", null, "ld-row");
      const input = el("input");
      input.type = "checkbox";
      input.checked = !!checked;
      line.appendChild(input);
      line.appendChild(el("span", label));
      if (change) input.addEventListener("change", () => change(input.checked));
      box.appendChild(line);
      return input;
    }
    function choose(box, label, items, value) {
      const line = el("label", null, "ld-row");
      line.appendChild(el("span", label, "ld-hint"));
      const select = el("select", null, "ld-input");
      items.forEach(([key,text]) => {
        const option = el("option", text);
        option.value = key;
        select.appendChild(option);
      });
      select.value = value ?? items[0]?.[0] ?? "";
      line.appendChild(select);
      box.appendChild(line);
      return select;
    }
    function duplicateId(d) {
      return JSON.stringify([d.tableId,d.origin || "scan",d.columns]);
    }
    function invalidateRules() {
      Object.assign(S, {problemResult:null,cleanResult:null,cleanMode:null});
      S.pbi.build = null;
      S.pbi.measures = null;
      S.maxStep = Math.min(S.maxStep,6);
    }
    function invalidateCards() {
      invalidateRules();
      Object.assign(S, {cards:[],cardsLoaded:false,relationships:[],rules:[],rulesListed:false,
                        grouping:null,numberStyle:null,rulesHash:null,maxStep:5});
    }
    function showExamples(box, preview) {
      if (preview?.examples?.length) box.appendChild(tableOf(["Trước","Sau"],
        preview.examples.slice(0,3).map(x => [x.from ?? x.before,x.to ?? x.after])));
    }
    function keyPanel(body) {
      const box = card("Bước 4b · Chuẩn hoá khoá");
      body.appendChild(box);
      const notices = S.scan.notices?.keyMatchIfNormalised || [];
      notices.forEach(n => box.appendChild(hint(n.fromTable + "." + n.fromColumn + " → " + n.toTable
        + " · " + n.unmatchedRows + " mã chưa khớp. Có thể khớp thêm " + n.matchIfDefault
        + " dòng, hoặc " + n.matchIfLeadingZeros + " dòng nếu bỏ số 0 đầu.")));
      async function load() {
        S.keys = await call("keys/list", {scanId:S.scanId});
        if (S.cardsLoaded && S.keys.rules.some(rule=>rule.state==="proposed")) invalidateCards();
      }
      const change = (action, params, rule) => act(box, async () => {
        await call("keys/"+action, params);
        if (rule && action !== "approve") (S.keys.duplicates || []).filter(d=>d.ruleId===rule.ruleId)
          .forEach(d=>delete S.dupDecided[duplicateId(d)]);
        invalidateCards();
        S.keys = null;
        await load();
      });
      if (!S.keys) {
        box.appendChild(btn("Xem quy tắc khoá", "ld-btn", () => act(box,load)));
        return notices.length > 0;
      }
      const rules = S.keys.rules || [];
      const columns = new Set((S.scan.dataModel?.relationships || [])
        .filter(r=>r.status==="measured" && r.fromColumns?.length===1).map(r=>r.fromColumns[0]));
      rules.forEach(rule => {
        const column = rule.params.column, view = rule.preview || {};
        columns.delete(column);
        const item = card(column + " · " + (rule.state==="approved" ? "Đã duyệt" : "Đề xuất"));
        item.appendChild(hint("Áp dụng cho " + (rule.appliesTo || []).join(", ")));
        const collapse = tick(item,"Gộp khoảng trắng",rule.params.ops.includes("collapse"));
        const casing = choose(item,"Kiểu chữ",[["","Giữ nguyên"],["upper","Chữ hoa"],["lower","Chữ thường"]],
          rule.params.ops.find(op=>op==="upper"||op==="lower") || "");
        const zeros = tick(item,"Bỏ số 0 đầu nếu toàn chữ số",rule.params.ops.includes("leadingZeros"));
        const preview = btn("Cập nhật xem trước","ld-btn",()=>change("edit",{ruleId:rule.ruleId,
          ops:[collapse.checked && "collapse",casing.value,zeros.checked && "leadingZeros"].filter(Boolean)},rule));
        item.appendChild(preview);
        const rate = x => (100*Number(x || 0)).toLocaleString("vi-VN",{maximumFractionDigits:3})+"%";
        item.appendChild(hint("Tỷ lệ khớp " + rate(view.matchRateBefore) + " → " + rate(view.matchRateAfter)));
        (view.oneSide || []).forEach(d=>item.appendChild(hint(d.table+" · "+d.distinctBefore+" → "
          +d.distinctAfter+" mã riêng, "+d.duplicateValues+" mã trùng trong "+d.duplicateRows+" dòng.")));
        (view.powerBiDuplicates || []).forEach(name=>item.appendChild(el("p",name+
          " có khoá trùng khi so theo Power BI. Nếu vẫn trùng trong file sạch, bước 9 sẽ chặn quan hệ.","ld-error")));
        showExamples(item,view);
        const approve = btn("Duyệt khoá","ld-btn ld-btn-primary",()=>change("approve",{ruleId:rule.ruleId},rule));
        approve.disabled = rule.state==="approved";
        [collapse,casing,zeros].forEach(control=>control.addEventListener("change",()=>{approve.disabled=true;}));
        item.appendChild(approve);
        item.appendChild(btn("Bỏ quy tắc khoá","ld-btn ld-btn-ghost",()=>change("remove",{ruleId:rule.ruleId},rule)));
        box.appendChild(item);
      });
      columns.forEach(column=>box.appendChild(btn("Đề xuất cho "+column,"ld-btn ld-btn-ghost",
        ()=>change("propose",{scanId:S.scanId,column}))));
      if (!columns.size && !rules.length) box.appendChild(hint("Không có quan hệ cần chuẩn hoá."));
      const undecided = (S.keys.duplicates || []).filter(d=>!S.dupDecided[duplicateId(d)]);
      undecided.forEach(d=>{
        box.appendChild(hint(d.table+" · "+d.columns.join(", ")+" có "+d.identicalRows+
          " dòng giống hệt, "+d.differentRows+" dòng khác nội dung."));
        DUP_CHOICES.forEach(choice=>box.appendChild(btn(choice.text,"ld-btn",()=>{
          if (choice.value==="review_conflicting") return showConflicting(d);
          return act(box,async()=>{
            const result=await call("duplicate-decision",{scanId:S.scanId,tableId:d.tableId,
              origin:d.origin,columns:d.columns,choice:choice.value});
            S.dupDecided[duplicateId(d)]={label:choice.text,rowsAfter:result.rowsAfter};
            invalidateCards();
          });
        })));
      });
      return !!undecided.length || rules.some(r=>r.state!=="approved");
    }

    function separators(box, p) {
      const t = choose(box,"Hàng nghìn",[["?","Chọn dấu"],[".","Dấu chấm"],[",","Dấu phẩy"],
        [" ","Khoảng trắng"],["","Không dùng"]],p.thousands);
      const d = choose(box,"Thập phân",[["?","Chọn dấu"],[",","Dấu phẩy"],[".","Dấu chấm"]],p.decimal);
      return () => {
        if (t.value==="?" || d.value==="?" || t.value===d.value) throw new Error("Hãy chọn hai dấu khác nhau.");
        return {thousands:t.value, decimal:d.value};
      };
    }
    function numberSettings(body) {
      const style = card("Kiểu viết số của bộ file");
      const p = S.numberStyle || {};
      style.appendChild(hint(p.source==="evidence" ? "Đã điền theo bằng chứng của bộ file."
        : p.source==="user" ? "Đang dùng cài đặt của bạn." : "Chưa đủ bằng chứng. Bạn có thể chọn riêng từng cột."));
      const read = separators(style,p);
      style.appendChild(btn("Lưu kiểu viết số","ld-btn",()=>act(style,async()=>{
        const res = await call("number-style/set",{scanId:S.scanId,...read()});
        S.numberStyle=res;
        await refreshRules();
        if (res.rulesReset.length) S.statusText="Cần duyệt lại "+res.rulesReset.length+" quy tắc dùng cài đặt chung.";
      })));
      const all = (S.scan.dataProfile?.tables || []).flatMap(t=>(t.columns || [])
        .filter(c=>["number","text","mixed"].includes(c.kind)).map(c=>({table:t.name,column:c.name,kind:c.kind})));
      if (all.length) {
        const select=choose(style,"Cột",all.map((x,i)=>[String(i),x.table+"."+x.column]));
        style.appendChild(btn("Đề xuất chuẩn hoá số","ld-btn",()=>act(style,async()=>{
          const {table,column}=all[Number(select.value)];
          await call("rules/propose",{scanId:S.scanId,table,column,kind:"number_normalise"});
          await refreshRules();
        })));
        style.appendChild(btn("Gộp nhóm bằng AI…","ld-btn ld-btn-ghost",()=>{
          const {table,column}=all[Number(select.value)];
          return groupingDisclosure(table,column);
        }));
      }
      body.appendChild(style);
    }
    function extraRuleOptions(box,rule) {
      const p=rule.params || {}, view=rule.preview || {};
      const scope = rule.groupId ? choose(box,"Sửa hoặc xoá",[["rule","Riêng bảng này"],["group","Cả nhóm"]]) : null;
      if (scope) scope.addEventListener("change",()=>{rule.editScope=scope.value;});
      if (scope) rule.editScope="rule";
      showExamples(box,view);
      if (view.byKind) box.appendChild(hint("Khoảng trắng lặp "+view.byKind.innerSpace+
        " · Khoảng trắng đặc biệt "+view.byKind.specialSpace+" · Ký tự ẩn "+view.byKind.control));
      if (rule.kind==="number_normalise") {
        const settings=el("div");
        box.appendChild(settings);
        const read=separators(settings,p);
        if (rule.differsFromSet) box.appendChild(hint("Dấu đã chứng minh của cột khác cài đặt chung."));
        if (view.strippedUnits?.length) box.appendChild(hint((view.mixedUnits?"Lẫn đơn vị. ":"")
          +view.strippedUnits.map(u=>u.unit+" ("+u.cells+")").join(", ")));
        if (view.rowsUnhandled) box.appendChild(hint(view.rowsUnhandled+" ô sẽ giữ nguyên."));
        const unit=view.strippedUnits?.length ? tick(settings,"Thêm cột đơn vị · "+p.column+"_don_vi",p.unitColumn) : null;
        if (rule.needs?.includes("unitColumnName")) box.appendChild(hint("Tên cột đơn vị đã có. Hãy bỏ chọn để tiếp tục."));
        const update=btn("Cập nhật xem trước","ld-btn",()=>act(box, async()=>{
          const pair=read();
          const params=pair.decimal===p.decimal && pair.thousands===p.thousands ? {} : pair;
          if (unit) params.unitColumn=unit.checked;
          await call("rules/edit",{...ruleRef(rule),params});
          await refreshRules();
        }));
        settings.addEventListener("change",()=>{
          for (const b of box.querySelectorAll("button")) {
            if (b.textContent.startsWith("Duyệt")) b.disabled=true;
          }
        });
        box.appendChild(update);
      }
      if (rule.groupId) {
        const approve=btn("Duyệt cả nhóm","ld-btn",()=>act(box,async()=>{
          await call("rules/group-approve",{groupId:rule.groupId});
          await refreshRules();
        }));
        const members=S.rules.filter(r=>r.groupId===rule.groupId);
        approve.disabled=members.some(r=>r.needs?.length) || members.every(r=>r.state==="approved");
        box.appendChild(approve);
        return;
      }
      if (!rule.sameName?.length) return;
      const form=card("Áp cho các bảng có cột trùng tên?");
      const options=[];
      rule.sameName.forEach(entry=>{
        const row=card(entry.table);
        form.appendChild(row);
        if (!entry.applicable) {
          row.appendChild(hint(({kind:"Khác kiểu hoặc là khoá",exists:"Đã có quy tắc",evidence:"Thiếu bằng chứng phù hợp"})[entry.reason]));
          return;
        }
        row.appendChild(hint("Số dòng đổi dự kiến · "+(entry.preview?.rowsChanged ?? "Chưa đủ tham số")));
        showExamples(row,entry.preview);
        const choices=[["keep","Giữ nguyên"],["proposal","Dùng đề xuất"]];
        if (rule.kind!=="text_clean") choices.push(["custom","Khác"]);
        const pick=choose(row,"Áp dụng",choices);
        const custom=el("div");
        custom.hidden=true;
        row.appendChild(custom);
        pick.addEventListener("change",()=>{custom.hidden=pick.value!=="custom";});
        const base=entry.proposal;
        let read;
        if (rule.kind==="number_normalise") {
          const sep=separators(custom,base);
          const unit=entry.preview.strippedUnits?.length ? tick(custom,"Thêm cột đơn vị",base.unitColumn) : null;
          read=()=>({...sep(),...(unit?{unitColumn:unit.checked}:{})});
        } else if (rule.kind==="date_normalise") {
          const order=choose(custom,"Thứ tự",[["dmy","Ngày trước"],["mdy","Tháng trước"]],base.order);
          const target=choose(custom,"Kết quả",[["date","Ngày"],["text_iso","Chữ năm-tháng-ngày"],["text_dmy","Chữ ngày/tháng/năm"]],base.target);
          read=()=>({order:order.value,target:target.value});
        } else {
          const edits=Object.entries(base.map || {}).map(([k,v])=>{
            const input=el("input");input.value=v;input.className="ld-input";
            custom.appendChild(hint(k));custom.appendChild(input);
            return [k,input];
          });
          read=()=>({map:Object.fromEntries(edits.map(([k,input])=>[k,input.value]))});
        }
        options.push(()=>({table:entry.table,choice:pick.value,...(pick.value==="custom"?{params:read()}:{})}));
      });
      if (options.length) {
        form.appendChild(btn("Tạo nhóm để xem trước","ld-btn",()=>act(box,async()=>{
          const tables=options.map(read=>read());
          if (tables.every(t=>t.choice==="keep")) throw new Error("Hãy chọn ít nhất một bảng để áp cùng.");
          await call("rules/group-apply",{ruleId:rule.ruleId,tables});
          await refreshRules();
        })));
        box.appendChild(form);
      }
    }
    function ruleRef(rule) {
      return {ruleId:rule.ruleId,...(rule.groupId?{scope:rule.editScope || "rule"}:{})};
    }

    // ---------- step 5: cards ----------
    function renderStep5(body) {
      const c = card("Bước 5 · Thẻ quyết định về khoá");
      if (!S.scanId) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      if (S.busy) { c.appendChild(progressBox(S.statusText, Boolean(S.currentJob), async () => {
        if (S.currentJob) { try { await call("scan/cancel", {jobId: S.currentJob}); } catch (_) {} }
      })); body.appendChild(c); return; }
      if (keyPanel(body)) {
        body.appendChild(hint("Duyệt hoặc bỏ từng quy tắc khoá và xử lý các dòng lặp trước lượt B."));
        return;
      }
      if (!S.cards.length && !S.cardsLoaded) {
        c.appendChild(hint("Đọc lại các file có khoá ngoại và đếm các dòng có ô khoá trống."));
        c.appendChild(btn("Đọc lượt B", "ld-btn ld-btn-primary", async () => {
          await act(c, async () => {
            const started = await call("cards/start", {scanId: S.scanId});
            S.currentJob = started.jobId;
            S.statusText = "Đang đọc lại và đếm…";
            render();
            const final = await waitJob(started.jobId, status => { S.statusText = scanProgressText(status); render(); });
            S.currentJob = null;
            if (final.state === "done") {
              const result = await call("cards/result", {jobId: started.jobId});
              S.relationships = result.relationships || [];
              S.cards = result.cards || [];
              S.cardsLoaded = true;
              S.statusText = "";
            } else {
              S.statusText = final.state === "cancelled" ? "Đã huỷ lượt B."
                : "Lượt B thất bại. " + failureText(final.error || {}) +
                  (final.error?.code ? " (" + final.error.code + ")" : "");
            }
          });
        }));
        body.appendChild(c);
        return;
      }
      (S.relationships || []).filter(r=>r.matchRateNormalised!=null).forEach(r=>
        c.appendChild(hint(r.fromTable+"."+r.fromColumn+" → "+r.toTable+" · Tỷ lệ khớp "+
          r.matchRateRaw+" → "+r.matchRateNormalised)));
      if (!S.cards.length) {
        c.appendChild(hint("Không có khoá ngoại nào có ô trống — không có thẻ nào."));
      }
      S.cards.forEach(cd => {
        const box = card(cd.table + "." + cd.column + " → " + cd.toTable + "." + cd.toColumn);
        box.appendChild(hint(cd.reasonText || ""));
        const ev = cd.evidence || {};
        box.appendChild(hint(countText(ev.rows) + " dòng có " + cd.column + " trống, trong " + countText(ev.tableRows) + " dòng."));
        if (ev.unmatchedRows != null) box.appendChild(hint(countText(ev.unmatchedRows)+" dòng có mã nhưng không khớp."));
        const opts = el("div", null, "ld-opts");
        (cd.options || []).forEach(option => {
          const chosen = cd.decision === option.choice;
          const b = btn(option.text || option.choice,
            "ld-btn" + (chosen ? " ld-btn-chosen" : " ld-btn-ghost"),
            async () => {
              await act(box, async () => {
                const updated = await call("cards/decide", {scanId: S.scanId, cardId: cd.cardId, choice: option.choice});
                cd.decision = (updated && updated.decision) || option.choice;
                S.cleanResult = null;
              });
            });
          b.disabled = Boolean(cd.decision) || S.busy;
          opts.appendChild(b);
        });
        box.appendChild(opts);
        const tools = el("div", null, "ld-row");
        if (!cd.decision && cd.recommended) tools.appendChild(btn("Dùng đề xuất", "ld-btn ld-btn-ghost", async () => {
          if (!cd.recommended) return;
          await act(box, async () => {
            const updated = await call("cards/decide", {scanId: S.scanId, cardId: cd.cardId, choice: cd.recommended});
            cd.decision = (updated && updated.decision) || cd.recommended;
            S.cleanResult = null;
          });
        }));
        if (cd.decision) {
          tools.appendChild(el("span", "Đã chọn: " + cd.decision, "ld-hint"));
          tools.appendChild(btn("Lựa chọn khác", "ld-btn ld-btn-link", () => { cd.decision = null; S.maxStep = 5; S.cleanResult = null; render(); }));
        }
        box.appendChild(tools);
        c.appendChild(box);
      });
      const nav = el("div", null, "ld-row");
      const next = btn("Tới bước quy tắc", "ld-btn ld-btn-primary", () => { S.step = 6; S.maxStep = Math.max(S.maxStep, 6); render(); });
      next.disabled = S.busy || S.cards.some(cd => !cd.decision);
      nav.appendChild(next);
      if (S.cards.some(cd => !cd.decision)) nav.appendChild(hint("Quyết định hết các thẻ trước khi tiếp tục."));
      body.appendChild(c);
      body.appendChild(nav);
    }

    // ---------- step 6: rules ----------
    function renderStep6(body) {
      const c = card("Bước 6 · Quy tắc làm sạch");
      if (!S.scanId) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      if (S.busy) { c.appendChild(progressBox(S.statusText)); body.appendChild(c); return; }
      if (!S.rulesListed) {
        c.appendChild(btn("Xem các quy tắc đề xuất", "ld-btn ld-btn-primary", async () => {
          await act(c, async () => {
            const result = await call("rules/list", {scanId: S.scanId});
            S.rules = result.rules || [];
            S.rulesHash = result.rulesHash || null;
            S.numberStyle = await call("number-style/get", {scanId:S.scanId});
            S.rulesListed = true;
          });
        }));
        body.appendChild(c);
        return;
      }
      numberSettings(body);
      // Findings to propose rules from.
      const findings = (S.scan.dataProfile && S.scan.dataProfile.findings) || [];
      const notices = (S.scan.notices && S.scan.notices.spellingVariants) || [];
      const fc = card("Phát hiện");
      let any = false;
      findings.forEach(f => {
        const usable = f.code === "DQ_NUMBER_AS_TEXT" || f.code === "DQ_DATE_AS_TEXT" || f.code === "DQ_CASE_WHITESPACE_VARIANT";
        any = true;
        const row = el("div", null, "ld-finding");
        row.appendChild(el("span", f.tableName ? f.tableName+"." : ""));
        row.appendChild(el("span", (f.table ? f.table + "." : "") + (f.column || "") + " — " + (f.summary || f.code), "ld-finding-text"));
        row.appendChild(btn(usable ? "Đề xuất quy tắc" : "Đề xuất", "ld-btn ld-btn-ghost", async () => {
          await act(fc, async () => {
            const result = await call("rules/propose", {scanId: S.scanId, findingId: f.id});
            if (result && result.state === "unsupported") {
              S.statusText = "Chưa có phép làm sạch tự động cho phát hiện này.";
            } else if (result && result.ruleId) {
              S.rules.push(result);
            }
            await refreshRules();
          });
        }));
        fc.appendChild(row);
      });
      notices.forEach(n => {
        any = true;
        const row = el("div", null, "ld-finding");
        row.appendChild(el("span", n.table + "." + n.column + " — " + countText(n.groups) + " nhóm cách viết", "ld-finding-text"));
        row.appendChild(btn("Đề xuất quy tắc thay giá trị", "ld-btn ld-btn-ghost", async () => {
          await act(fc, async () => {
            const result = await call("rules/propose", {scanId: S.scanId, table: n.table, column: n.column, kind: "replace_values"});
            if (result && result.state === "unsupported") {
              S.statusText = "Chưa có phép làm sạch tự động cho cột này.";
            } else if (result && result.ruleId) {
              S.rules.push(result);
            }
            await refreshRules();
          });
        }));
        row.appendChild(btn("Gộp nhóm bằng AI…", "ld-btn ld-btn-ghost", () => groupingDisclosure(n.table, n.column)));
        fc.appendChild(row);
      });
      (S.scan.notices?.textClean || []).forEach(n=>{
        any=true;
        fc.appendChild(btn("Làm sạch chữ · "+n.table+"."+n.column+" ("+countText(n.cells)+" ô)",
          "ld-btn ld-btn-ghost",()=>act(fc,async()=>{
            await call("rules/propose",{scanId:S.scanId,table:n.table,column:n.column,kind:"text_clean"});
            await refreshRules();
          })));
      });
      if (!any) fc.appendChild(hint("Không có phát hiện nào."));
      body.appendChild(fc);

      // Manual lookup builder.
      const lk = card("Thêm bảng tra");
      buildLookupForm(lk);
      body.appendChild(lk);

      // Rules list.
      const rc = card("Quy tắc (" + S.rules.length + ")");
      S.rules.forEach((rule, index) => rc.appendChild(ruleCard(rule, index)));
      if (!S.rules.length) rc.appendChild(hint("Chưa có quy tắc nào."));
      body.appendChild(rc);

      if (S.grouping) body.appendChild(groupingCard());

      const nav = el("div", null, "ld-row");
      nav.appendChild(btn("Tới bước bài toán", "ld-btn ld-btn-primary", () => { S.step = 7; S.maxStep = Math.max(S.maxStep, 7); render(); }));
      nav.appendChild(hint("Bước 7 từ chối khi còn quy tắc ở trạng thái đề xuất (LD_RULES_PENDING)."));
      body.appendChild(nav);
    }
    async function refreshRules() {
      invalidateRules();
      const result = await call("rules/list", {scanId: S.scanId});
      S.rules = result.rules || [];
      S.rulesHash = result.rulesHash || null;
    }
    function ruleCard(rule, index) {
      const box = el("div", null, "ld-rule" + (rule.state === "approved" ? " ld-rule-done" : ""));
      box.appendChild(el("p", (index + 1) + ". " + (rule.name || rule.kind) + " — " + rule.table
        + (rule.params && rule.params.column ? "." + rule.params.column : "")
        + " (" + (rule.state === "approved" ? "đã duyệt" : "đề xuất")
        + (rule.origin ? ", " + rule.origin : "") + ")", "ld-rule-title"));
      if (rule.evidence && Array.isArray(rule.evidence.shapes)) {
        box.appendChild(hint("Các dạng: " + rule.evidence.shapes.map(s => s.shape + " (" + countText(s.rows) + ")"
          + (s.proven === false ? " chưa chứng minh thứ tự" : "")).join("; ")));
      }
      if (rule.preview && rule.preview.rowsChanged !== null && rule.preview.rowsChanged !== undefined) {
        box.appendChild(hint("Sẽ đổi " + countText(rule.preview.rowsChanged) + " dòng."));
      }
      extraRuleOptions(box,rule);
      const needs = Array.isArray(rule.needs) ? rule.needs : [];
      const params = Object.assign({}, rule.params);
      if (needs.includes("order")) {
        const row = el("div", null, "ld-row");
        row.appendChild(el("span", "Thứ tự ngày tháng: ", "ld-hint"));
        [["dmy", "ngày trước (31/12)"], ["mdy", "tháng trước (12/31)"]].forEach(([value, label]) => {
          const opt = el("label", null, "ld-opt");
          const radio = el("input");
          radio.type = "radio"; radio.name = "ld_order_" + rule.ruleId;
          radio.checked = params.order === value;
          radio.addEventListener("change", async () => {
            await act(box, async () => {
              const updated = await call("rules/edit", {...ruleRef(rule), params: {order: value}});
              replaceRule(updated);
            });
          });
          opt.appendChild(radio); opt.appendChild(el("span", " " + label));
          row.appendChild(opt);
        });
        box.appendChild(row);
      }
      if (needs.includes("target")) {
        const row = el("div", null, "ld-row");
        row.appendChild(el("span", "Dạng đích: ", "ld-hint"));
        TARGETS.forEach(t => {
          const opt = el("label", null, "ld-opt");
          const radio = el("input");
          radio.type = "radio"; radio.name = "ld_target_" + rule.ruleId;
          radio.checked = params.target === t.value;
          radio.addEventListener("change", async () => {
            await act(box, async () => {
              const updated = await call("rules/edit", {...ruleRef(rule), params: {target: t.value}});
              replaceRule(updated);
            });
          });
          opt.appendChild(radio); opt.appendChild(el("span", " " + t.text));
          row.appendChild(opt);
        });
        box.appendChild(row);
      }
      if (rule.kind === "replace_values" && rule.params && rule.params.map) {
        box.appendChild(mapEditor(rule));
      }
      const tools = el("div", null, "ld-row");
      const approve = btn("Duyệt", "ld-btn", async () => {
        await act(box, async () => {
          const updated = await call("rules/approve", {ruleId: rule.ruleId});
          replaceRule(updated);
          await refreshRules();
        });
      });
      approve.disabled = S.busy || rule.state === "approved" || needs.length > 0;
      tools.appendChild(approve);
      tools.appendChild(btn("↑", "ld-btn ld-btn-ghost", async () => {
        if (index === 0) return;
        const ids = S.rules.map(r => r.ruleId);
        [ids[index - 1], ids[index]] = [ids[index], ids[index - 1]];
        await act(box, async () => {
          const result = await call("rules/reorder", {scanId: S.scanId, ruleIds: ids});
          S.rules = result.rules || result || S.rules;
          if (result.rulesHash) S.rulesHash = result.rulesHash;
        });
      }));
      tools.appendChild(btn("Bỏ", "ld-btn ld-btn-ghost", async () => {
        await act(box, async () => {
          await call("rules/remove", ruleRef(rule));
          S.rules = S.rules.filter(r => r.ruleId !== rule.ruleId);
          await refreshRules();
        });
      }));
      box.appendChild(tools);
      return box;
    }
    function replaceRule(updated) {
      if (!updated || !updated.ruleId) return;
      const index = S.rules.findIndex(r => r.ruleId === updated.ruleId);
      if (index >= 0) S.rules[index] = updated; else S.rules.push(updated);
    }
    function mapEditor(rule) {
      const box = el("div", null, "ld-map");
      const map = Object.assign({}, rule.params.map);
      Object.keys(map).sort().forEach(key => {
        const row = el("div", null, "ld-row");
        row.appendChild(el("span", key + " → ", "ld-map-key"));
        const input = el("input");
        input.type = "text"; input.className = "ld-input"; input.value = map[key];
        row.appendChild(input);
        row.appendChild(btn("Sửa", "ld-btn ld-btn-ghost", async () => {
          const next = Object.assign({}, map);
          next[key] = input.value;
          await act(box, async () => {
            const updated = await call("rules/edit", {...ruleRef(rule), params: {map: next}});
            replaceRule(updated);
          });
        }));
        row.appendChild(btn("Bỏ", "ld-btn ld-btn-ghost", async () => {
          const next = Object.assign({}, map);
          delete next[key];
          await act(box, async () => {
            const updated = await call("rules/edit", {...ruleRef(rule), params: {map: next}});
            replaceRule(updated);
          });
        }));
        box.appendChild(row);
      });
      const add = el("div", null, "ld-row");
      const from = el("input"); from.type = "text"; from.className = "ld-input"; from.placeholder = "Giá trị hiện có trong cột";
      const to = el("input"); to.type = "text"; to.className = "ld-input"; to.placeholder = "Thành";
      add.appendChild(from); add.appendChild(to);
      add.appendChild(btn("Thêm cặp", "ld-btn ld-btn-ghost", async () => {
        if (!from.value || !to.value) return;
        const next = Object.assign({}, map);
        next[from.value] = to.value;
        await act(box, async () => {
          const updated = await call("rules/edit", {...ruleRef(rule), params: {map: next}});
          replaceRule(updated);
        });
      }));
      box.appendChild(add);
      return box;
    }
    async function buildLookupForm(lk) {
      const columns = await sheetColumns();
      const tables = Object.keys(columns);
      const sel = {};
      const rowFor = (label, pick, multi) => {
        const row = el("div", null, "ld-row");
        row.appendChild(el("span", label, "ld-hint"));
        const select = el("select"); select.className = "ld-input";
        if (!multi) select.appendChild(el("option", "—"));
        (pick || []).forEach(v => { const o = el("option", v); o.value = v; select.appendChild(o); });
        select.addEventListener("change", () => { sel[label] = multi ? [...select.selectedOptions].map(o => o.value) : select.value; });
        row.appendChild(select);
        lk.appendChild(row);
        return select;
      };
      rowFor("Bảng cần tra", tables);
      const tableSel = lk.querySelectorAll("select")[0];
      rowFor("Bảng tra", tables);
      rowFor("Cột khoá (1–2)", [], true);
      rowFor("Cột lấy về", [], true);
      tableSel.addEventListener("change", () => {
        const cols = columns[tableSel.value] || [];
        const selects = lk.querySelectorAll("select");
        [selects[2], selects[3]].forEach(s => { s.replaceChildren(); });
        cols.forEach(v => { const o = el("option", v); o.value = v; selects[2].appendChild(o); });
      });
      const fromSel = lk.querySelectorAll("select")[1];
      fromSel.addEventListener("change", () => {
        const cols = columns[fromSel.value] || [];
        const selects = lk.querySelectorAll("select");
        selects[3].replaceChildren();
        cols.forEach(v => { const o = el("option", v); o.value = v; selects[3].appendChild(o); });
      });
      lk.appendChild(btn("Tạo quy tắc bảng tra", "ld-btn", async () => {
        const selects = lk.querySelectorAll("select");
        const keys = [...selects[2].selectedOptions].map(o => o.value).slice(0, 2);
        const cols = [...selects[3].selectedOptions].map(o => o.value);
        await act(lk, async () => {
          const result = await call("rules/lookup", {
            scanId: S.scanId, table: selects[0].value, keys, from: selects[1].value, columns: cols});
          if (result && result.ruleId) S.rules.push(result);
          await refreshRules();
        });
      }));
    }

    // ---------- grouping (AI) ----------
    async function groupingDisclosure(table, column, tables=[]) {
      const request={scanId:S.scanId, table, column, tables};
      const box=card("Gộp nhóm "+table+"."+column+" bằng AI");
      try {
        const pack=await call("grouping/disclosure",request);
        if (request.scanId!==S.scanId || S.step!==6) return;
        const selected=new Set(tables);
        const send=btn("Gửi cho AI đề xuất nhóm","ld-btn ld-btn-primary",()=>act(box,async()=>{
          S.grouping=await call("grouping/propose",{...request,acknowledged:true});
        }));
        (pack.sameName || []).forEach(other=>{
          const input=tick(box,"Gộp cùng "+other.table+(other.applicable?"":" · Khác kiểu"),selected.has(other.table),on=>{
            if (on) selected.add(other.table); else selected.delete(other.table);
            send.disabled=true;
          });
          input.disabled=!other.applicable;
        });
        if (pack.sameName?.length) box.appendChild(btn("Cập nhật gói xem trước","ld-btn",()=>{
          render();
          return groupingDisclosure(table,column,[...selected]);
        }));
        box.appendChild(hint("Chỉ gửi tên cột "+pack.column+", "+countText(pack.distinct)+
          " giá trị dưới đây cùng số dòng. Đã gộp tại máy "+countText(pack.localMerged || 0)+
          " biến thể. Không gửi tên bảng hay đường dẫn."));
        box.appendChild(tableOf(["Giá trị","Số dòng"],pack.values.map(v=>[v.value,countText(v.rows)])));
        box.appendChild(send);
      } catch(error) {box.appendChild(errNode(error));}
      panel.appendChild(box);
      box.scrollIntoView?.({block:"nearest"});
    }
    function groupingCard() {
      const g = S.grouping;
      const box = card("Duyệt gộp nhóm " + g.table + "." + g.column);
      const nameRow = el("div", null, "ld-row");
      nameRow.appendChild(el("span", "Tên cột nhóm: ", "ld-hint"));
      const nameInput = el("input");
      nameInput.type = "text"; nameInput.className = "ld-input"; nameInput.value = g.groupColumn || "";
      nameRow.appendChild(nameInput);
      box.appendChild(nameRow);
      const rows = g.rows || [];
      const inputs=[];
      rows.forEach((r, i) => {
        const row = el("div", null, "ld-row");
        row.appendChild(el("span", r.value + " (" + countText(r.rows) + ")", "ld-map-key"));
        const input = el("input");
        input.type = "text"; input.className = "ld-input"; input.value = r.group || "";
        row.appendChild(input);
        inputs.push(input);
        row.appendChild(hint(({ai:"AI",local:"Máy gộp tại chỗ",user:"Bạn sửa"})[r.source] || "Chưa gán"));
        const state = r.state === "approved" ? "đã duyệt" : (r.state === "unassigned" ? "chưa gán" : "đề xuất");
        row.appendChild(el("span", " " + state, "ld-hint"));
        row.appendChild(btn("Duyệt dòng", "ld-btn ld-btn-ghost", async () => {
          await act(box, async () => {
            const next = rows.map(x => x === r
              ? {value: r.value, group: input.value || null, state: "approved"}
              : {value: x.value, group: x.group, state: x.state});
            const result = await call("grouping/review", {lookupId: g.lookupId, rows: next});
            S.grouping = result || S.grouping;
          });
        }));
        box.appendChild(row);
      });
      box.appendChild(btn("Duyệt toàn bộ và tạo quy tắc", "ld-btn ld-btn-primary", async () => {
        await act(box, async () => {
          await call("grouping/review", {lookupId:g.lookupId,rows:rows.map((r,i)=>({
            value:r.value,group:inputs[i].value || null,state:"approved"
          }))});
          await call("grouping/approve", {lookupId: g.lookupId, groupColumn: nameInput.value || g.groupColumn});
          S.grouping = null;
          await refreshRules();
        });
      }));
      return box;
    }

    // ---------- step 7: problems ----------
    function renderStep7(body) {
      const c = card("Bước 7 · Các bài toán");
      if (!S.scanId) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      if (S.busy) { c.appendChild(progressBox(S.statusText)); body.appendChild(c); return; }
      c.appendChild(hint("Mỗi bài toán là một câu (1–500 ký tự), tối đa 10 câu. Khi gửi, máy chỉ đưa cho AI câu bài toán cùng cấu trúc (tên bảng, tên cột, kiểu) — không gửi giá trị ô, dòng mẫu hay đường dẫn."));
      S.problems.forEach((text, i) => {
        const row = el("div", null, "ld-row");
        const input = el("input");
        input.type = "text"; input.className = "ld-input ld-input-wide"; input.value = text; input.maxLength = 500;
        input.addEventListener("input", () => { S.problems[i] = input.value; });
        row.appendChild(input);
        row.appendChild(btn("Sửa", "ld-btn ld-btn-ghost", () => { S.problems[i] = input.value; render(); }));
        row.appendChild(btn("Xoá", "ld-btn ld-btn-ghost", () => { S.problems.splice(i, 1); render(); }));
        c.appendChild(row);
      });
      if (S.problems.length < 10) {
        c.appendChild(btn("+ Thêm bài toán", "ld-btn ld-btn-ghost", () => { S.problems.push(""); render(); }));
      }
      const send = btn("Gửi bài toán cho AI", "ld-btn ld-btn-primary", async () => {
        const list = S.problems.map(p => p.trim()).filter(Boolean);
        await act(c, async () => {
          const result = await call("problems", {scanId: S.scanId, problems: list});
          S.problemResult = result;
          S.cleanResult = null;
        });
      });
      send.disabled = S.busy || !S.problems.some(p => p.trim());
      c.appendChild(send);
      const res = S.problemResult;
      if (res && Array.isArray(res.problems)) {
        res.problems.forEach(p => {
          const box = el("div", null, "ld-finding");
          box.appendChild(el("p", "“" + p.prompt + "” → chỉ số: " + (p.metric || "—"), "ld-finding-text"));
          box.appendChild(hint("Dùng cột: " + ((p.uses || []).map(u => u.table + "." + u.column).join(", ") || "—")
            + (p.joins && p.joins.length ? " · nối: " + p.joins.length : "")
            + (p.dropped && p.dropped.length ? " · bỏ: " + p.dropped.map(d => d.table + "." + d.column).join(", ") : "")));
          c.appendChild(box);
        });
      }
      const nav = el("div", null, "ld-row");
      nav.appendChild(btn("Tới bước ghi file sạch", "ld-btn ld-btn-primary", () => { S.step = 8; S.maxStep = Math.max(S.maxStep, 8); render(); }));
      body.appendChild(c);
      body.appendChild(nav);
    }

    // ---------- step 8: clean ----------
    function renderStep8(body) {
      const c = card("Bước 8 · Kiểm và ghi file sạch");
      if (!S.scanId) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      if (S.busy) { c.appendChild(progressBox(S.statusText, Boolean(S.currentJob), async () => {
        if (S.currentJob) { try { await call("scan/cancel", {jobId: S.currentJob}); } catch (_) {} }
      })); body.appendChild(c); return; }
      tick(c,"Ghi file dòng chưa xử lý",S.writeUnhandled,on=>{S.writeUnhandled=on;});
      const pickRow = el("div", null, "ld-row");
      pickRow.appendChild(btn("Chọn thư mục đích…", "ld-btn", async () => {
        await act(c, async () => {
          const result = await call("clean/pick-destination", {});
          if (result && !result.cancelled) S.destName = result.name || "thư mục đã chọn";
        });
      }));
      if (S.destName) pickRow.appendChild(el("span", "Thư mục đích: " + S.destName, "ld-picked"));
      c.appendChild(pickRow);
      const actions = el("div", null, "ld-row");
      actions.appendChild(btn("Chạy kiểm (không ghi)", "ld-btn", () => startClean(c, "check")));
      const writeBtn = btn("Ghi file sạch", "ld-btn ld-btn-primary", () => startClean(c, "write"));
      writeBtn.disabled = !S.destName || S.busy;
      actions.appendChild(writeBtn);
      c.appendChild(actions);
      const res = S.cleanResult;
      if (res) {
        c.appendChild(hint("Kết quả lượt " + (S.cleanMode === "write" ? "ghi" : "kiểm")
          + " · " + countText(res.rulesHash ? 1 : 0) + " · quy tắc " + (res.rulesHash || "").slice(0, 12) + "…"));
        Object.entries(res.autoTrim || {}).forEach(([table,n])=>
          c.appendChild(hint(table+" · Đã cắt khoảng trắng đầu cuối ở "+countText(n)+" ô.")));
        const rr = res.rules || [];
        rr.filter(r=>r.reason==="unhandled").forEach(r=>c.appendChild(hint(
          r.name+" giữ kiểu chữ vì còn ô chưa xử lý.")));
        if (rr.length) {
          c.appendChild(tableOf(["Quy tắc", "Dòng đổi", "Chưa xử lý", "Dạng chưa xử lý"],
            rr.map(r => [r.name || r.ruleId, countText(r.rowsChanged), countText(r.rowsUnhandled),
              (r.unhandledShapes || []).map(x=>x.shape+" × "+x.rows).join(", ") || "—"])));
        }
        const tt = res.tables || [];
        if (tt.length) {
          c.appendChild(tableOf(["Bảng", "Dòng vào", "Dòng ra", "Tổng kiểm soát"],
            tt.map(t => [t.table, countText(t.rowsIn),
              countText(t.rowsOut) + (t.rowsAdded > 0 ? " (+1 dòng Không rõ)" : ""),
              (t.controlTotals || []).map(v=>v.column+" = "+numberText(v.sum)).join(" · ") || "—"])));
        }
        if (S.cleanMode === "write" && Array.isArray(res.files) && res.files.length) {
          const fc = card("File đã ghi");
          res.files.forEach(f => fc.appendChild(hint(f.name+(f.rows==null?"":" · "+countText(f.rows)+" dòng"))));
          c.appendChild(fc);
        }
      }
      body.appendChild(c);
      if (S.cleanResult && S.cleanMode === "write" && pbiCapable()) {
        S.maxStep = Math.max(S.maxStep, 9);
        const nav = el("div", null, "ld-row");
        nav.appendChild(btn("Tới bước dựng mô hình Power BI", "ld-btn ld-btn-primary",
          () => { S.step = 9; render(); }));
        body.appendChild(nav);
      }
    }
    async function startClean(c, mode) {
      await act(c, async () => {
        const started = await call("clean/start", {scanId:S.scanId,mode,writeUnhandled:mode==="write" && S.writeUnhandled});
        S.currentJob = started.jobId;
        S.statusText = mode === "check" ? "Đang chạy kiểm, không ghi…" : "Đang ghi file sạch…";
        render();
        const final = await waitJob(started.jobId, status => { S.statusText = scanProgressText(status); render(); });
        S.currentJob = null;
        if (final.state === "done") {
          S.cleanResult = await call("clean/result", {jobId: started.jobId});
          S.cleanMode = mode;
        } else {
          S.statusText = final.state === "cancelled" ? "Đã huỷ lượt C." : "Lượt C thất bại.";
        }
      });
    }

    // ---------- step 9: build the Power BI model ----------
    function renderStep9(body) {
      const c = card("Bước 9 · Dựng mô hình Power BI");
      if (!pbiCapable()) {
        c.appendChild(hint("Bước này chưa mở trên máy này."));
        body.appendChild(c); return;
      }
      if (!S.scanId) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      if (!(S.cleanResult && S.cleanMode === "write")) {
        c.appendChild(hint("Hãy ghi file sạch ở bước 8 trước khi dựng mô hình."));
        body.appendChild(c); return;
      }
      if (S.busy) { c.appendChild(pbiBusy()); body.appendChild(c); return; }
      c.appendChild(hint("Mở Power BI Desktop với một file trống trước khi bấm."));
      const findRow = el("div", null, "ld-row");
      findRow.appendChild(btn("Tìm cửa sổ Power BI", "ld-btn", async () => {
        await act(c, async () => {
          const res = await call("pbi/instances", {});
          const list = Array.isArray(res.instances) ? res.instances : [];
          S.pbi.instances = list;
          S.pbi.chosen = list.length === 1
            ? (list[0].instanceId || "") : "";
        });
      }));
      c.appendChild(findRow);
      const inst = S.pbi.instances;
      if (inst && inst.length === 0) {
        c.appendChild(hint(MESSAGES.LD_PBI_NOT_RUNNING));
      } else if (inst && inst.length === 1) {
        c.appendChild(hint("Cửa sổ: " + (inst[0].title || inst[0].instanceId || "—")));
      } else if (inst && inst.length > 1) {
        const list = el("div", null, "ld-files");
        inst.forEach(item => {
          const row = el("label", null, "ld-file");
          const rb = el("input");
          rb.type = "radio"; rb.name = "ld_pbi_inst";
          rb.checked = S.pbi.chosen === item.instanceId;
          rb.addEventListener("change", () => {
            S.pbi.chosen = item.instanceId; render();
          });
          row.appendChild(rb);
          row.appendChild(el("span", " " + (item.title || item.instanceId),
                             "ld-file-name"));
          list.appendChild(row);
        });
        c.appendChild(list);
        c.appendChild(hint("Chọn một cửa sổ trước khi dựng."));
      }
      const buildBtn = btn("Dựng mô hình", "ld-btn ld-btn-primary",
                           () => startPbiBuild(c));
      buildBtn.disabled = S.busy || !S.pbi.chosen;
      c.appendChild(buildBtn);
      renderBuildResult(c);
      body.appendChild(c);
    }
    function renderBuildResult(c) {
      const b = S.pbi.build;
      if (!b) return;
      if (b.state === "cancelled") {
        c.appendChild(hint(b.note || "Việc dựng đã bị huỷ."));
        return;
      }
      const steps = Array.isArray(b.steps) ? b.steps : [];
      if (steps.length) {
        const list = el("div", null, "ld-files");
        steps.forEach(s => {
          const label = s.state === "ok" ? "Đã tạo"
            : s.state === "skip" ? "Đã có" : "Lỗi";
          list.appendChild(el("div",
            (s.step || "") + (s.name ? " · " + s.name : "") + " — " + label,
            "ld-file"));
        });
        c.appendChild(list);
      }
      const rec = b.reconcile;
      if (rec && Array.isArray(rec.tables)) {
        c.appendChild(tableOf(
          ["Bảng", "Dòng mong đợi", "Dòng Power BI", "Tổng kiểm soát",
           "Đối chiếu"],
          rec.tables.map(t => {
            const r = t.rows || {};
            const totals = (t.totals || []).map(x =>
              x.column + ": " + numberText(x.expected) + " / "
              + numberText(x.observed)).join("; ") || "—";
            const matched = r.match !== false
              && (t.totals || []).every(x => x.match !== false);
            return [t.table, countText(r.expected), countText(r.observed),
                    totals, matched ? "Khớp" : "Lệch"];
          })));
      }
      (b.notes || []).forEach(n => c.appendChild(hint(n)));
      if (rec && rec.allMatch === true) {
        const ok = el("p", "Mô hình khớp với file sạch", "ld-ok");
        c.appendChild(ok);
        c.appendChild(hint(SAVE_HINT));
        const nav = el("div", null, "ld-row");
        nav.appendChild(btn("Tới bước chỉ số DAX", "ld-btn ld-btn-primary",
          () => { S.step = 10; S.maxStep = Math.max(S.maxStep, 10); render(); }));
        c.appendChild(nav);
      } else if (b.error) {
        const parts = [b.error.code || "Lỗi"];
        if (b.error.table) parts.push("bảng " + b.error.table);
        if (b.error.column) parts.push("cột " + b.error.column);
        const text = (MESSAGES[b.error.code] || b.error.detail || "")
          + " (" + parts.join(" · ") + ")";
        c.appendChild(el("p", text || "Dựng mô hình thất bại.", "ld-error"));
      }
    }
    async function startPbiBuild(c) {
      await act(c, async () => {
        const started = await call("pbi/build/start", {
          scanId: S.scanId, instanceId: S.pbi.chosen});
        S.currentJob = started.jobId;
        S.pbi.build = null;
        S.statusText = "Đang dựng mô hình trong Power BI…";
        startClock();
        render();
        const final = await waitJob(started.jobId, status => {
          S.statusText = "Đang dựng mô hình trong Power BI… "
            + (status.state || "");
          render();
        });
        S.currentJob = null;
        stopPolls();
        S.pbi.build = await call("pbi/build/result",
                                 {jobId: started.jobId});
        if (final.state === "done"
            && (S.pbi.build.reconcile || {}).allMatch === true) {
          S.maxStep = Math.max(S.maxStep, 10);
        }
      });
    }

    // ---------- step 10: DAX measures ----------
    function renderStep10(body) {
      const c = card("Bước 10 · Chỉ số DAX");
      if (!pbiCapable()) {
        c.appendChild(hint("Bước này chưa mở trên máy này."));
        body.appendChild(c); return;
      }
      if (!S.scanId) { c.appendChild(hint("Chưa có kết quả lượt đọc.")); body.appendChild(c); return; }
      if (!(S.pbi.build && (S.pbi.build.reconcile || {}).allMatch === true)) {
        c.appendChild(hint("Hãy dựng một mô hình khớp với file sạch ở bước 9 trước."));
        body.appendChild(c); return;
      }
      c.appendChild(el("p", SEND_HINT, "ld-disclosure"));
      if (S.busy) { c.appendChild(pbiBusy()); body.appendChild(c); return; }
      c.appendChild(btn("Đề xuất chỉ số", "ld-btn ld-btn-primary",
                        () => startPropose(c)));
      const info = S.pbi.measuresInfo;
      if (info) {
        if (info.state === "cancelled") {
          c.appendChild(hint(info.note || "Việc đề xuất đã bị huỷ."));
        } else if (info.error) {
          const code = (info.error || {}).code;
          c.appendChild(el("p",
            (MESSAGES[code] || info.error.detail || "Đề xuất thất bại.")
            + (code ? " (" + code + ")" : ""), "ld-error"));
        }
      }
      (S.pbi.measures || []).forEach(m => c.appendChild(measureCard(m)));
      if (S.pbi.measures && S.pbi.measures.length) {
        const createBtn = btn("Tạo các chỉ số đã chọn",
                              "ld-btn ld-btn-primary",
                              () => createSelected(c));
        createBtn.disabled = S.busy || !S.pbi.picks.size;
        c.appendChild(createBtn);
        if (!S.pbi.picks.size) {
          c.appendChild(hint("Chỉ đề xuất đã chạy thử mới có ô chọn; chọn trước khi tạo."));
        }
      }
      if (S.pbi.created) c.appendChild(hint(SAVE_HINT));
      body.appendChild(c);
    }
    function measureCard(m) {
      const box = el("div", null, "ld-finding");
      const head = el("div", null, "ld-row");
      if (m.state === "tested") {
        const cb = el("input");
        cb.type = "checkbox";
        cb.checked = S.pbi.picks.has(m.measureId);
        cb.addEventListener("change", () => {
          if (cb.checked) S.pbi.picks.add(m.measureId);
          else S.pbi.picks.delete(m.measureId);
          render();
        });
        head.appendChild(cb);
      }
      head.appendChild(el("span",
        " " + (m.name || "—") + " · " + (m.table || "—"),
        "ld-finding-text"));
      box.appendChild(head);
      box.appendChild(el("pre", m.expression || "", "ld-dax"));
      const stateText = MEASURE_STATE[m.state] || m.state || "—";
      box.appendChild(hint(stateText
        + (m.reason ? " — " + (MESSAGES[m.reason] || m.reason) : "")));
      const t = m.test;
      if (t) {
        box.appendChild(hint("Chạy thử: "
          + (t.isBlank ? "trống" : (t.value || "—"))
          + (t.groupRows !== null && t.groupRows !== undefined
             ? " · " + countText(t.groupRows) + " dòng nhóm" : "")));
      }
      if (m.repaired) box.appendChild(hint("AI đã sửa một lần"));
      return box;
    }
    async function startPropose(c) {
      await act(c, async () => {
        const started = await call("pbi/measures/propose",
                                   {scanId: S.scanId});
        S.currentJob = started.jobId;
        S.pbi.measuresInfo = null;
        S.statusText = "Đang đề xuất chỉ số…";
        startClock();
        render();
        const final = await waitJob(started.jobId, status => {
          S.statusText = "Đang đề xuất chỉ số… " + (status.state || "");
          render();
        });
        S.currentJob = null;
        stopPolls();
        const res = await call("pbi/measures/result",
                               {jobId: started.jobId});
        if (final.state === "done") {
          S.pbi.measures = Array.isArray(res.measures) ? res.measures : [];
          S.pbi.picks = new Set();
          S.pbi.created = false;
          if (res.error) S.pbi.measuresInfo = res;
        } else {
          S.pbi.measuresInfo = res;
        }
      });
    }
    async function createSelected(c) {
      await act(c, async () => {
        const res = await call("pbi/measures/create", {
          scanId: S.scanId, measureIds: [...S.pbi.picks]});
        const byId = {};
        (res.measures || []).forEach(m => { byId[m.measureId] = m; });
        (S.pbi.measures || []).forEach(m => {
          const got = byId[m.measureId];
          if (got) { m.state = got.state; m.reason = got.reason; }
        });
        S.pbi.picks = new Set();
        S.pbi.created = (res.measures || [])
          .some(m => m.state === "created");
      });
    }

    // ---------- shell ----------
    async function act(scope, work) {
      if (S.busy) return;
      S.busy = true;
      S.statusText = "";
      render();
      try { await work(); }
      catch (error) {
        if (error && error.code !== "CLOSED") {
          // E4: some server codes carry the step they belong to.
          const code = error.code;
          if (code === "LD_PBI_CLEAN_REQUIRED" || code === "LD_CLEAN_STALE") S.step = 8;
          else if (code === "LD_PBI_BUILD_REQUIRED") S.step = 9;
          const selErr = code === "INVALID_REQUEST"
            && (error.command === "select" || error.command === "reading");
          S.statusText = selErr
            ? "Lựa chọn không khớp với file. Hãy chọn lại."
            : failureText(error) + (code ? " (" + code + ")" : "");
          const box = panel.querySelector(".ld-error");
          if (box) box.remove();
          panel.appendChild(errNode(error));
        }
      }
      finally { S.currentJob = null; S.busy = false; render(); }
    }
    function render() {
      if (S.closed || !panel) return;
      panel.replaceChildren();
      panel.appendChild(chipBar());
      const body = el("div", null, "ld-body");
      if (S.statusText && !S.busy) body.appendChild(hint(S.statusText));
      [renderStep1, renderStep2, renderStep3, renderStep4, renderStep5, renderStep6, renderStep7, renderStep8, renderStep9, renderStep10][S.step - 1](body);
      panel.appendChild(body);
      const foot = el("div", null, "ld-row");
      const exit = btn("Đóng và về bước Nguồn", "ld-btn ld-btn-link", () => close());
      exit.disabled = S.busy && S.step <= 5;
      foot.appendChild(exit);
      panel.appendChild(foot);
    }
    function clearResults(step) {
      const {rootName, browsePath, entries, checked, selectionId, selection, answers,
        itemPaths, lastItems, sheetTicks, sheetMeta, busy} = S;
      resetFlow();
      Object.assign(S, {rootName, browsePath, entries, checked, selectionId, selection,
        answers, itemPaths, lastItems, sheetTicks, sheetMeta, busy, step, maxStep:step});
    }
    function resetFlow() {
      stopPolls();
      Object.assign(S, {
        step: 1, maxStep: 1, busy: false,
        rootName: "", browsePath: "", entries: [], checked: new Set(),
        selectionId: null, selection: null, answers: {},
        scanId: null, scan: null, dupDecided: {},
        sampleId: null, sampleSheets: null, sampleExamples: null, samplePhase: "ready", receipt: null,
        cards: [], cardsLoaded: false, rules: [], rulesHash: null, rulesListed: false,
        findingsDone: {}, grouping: null, keys: null, numberStyle: null, writeUnhandled: false, relationships: [],
        problems: [""], problemResult: null,
        destName: null, cleanResult: null, cleanMode: null,
        statusText: "", jobStarted: 0, clockNode: null, currentJob: null,
        itemPaths: [], lastItems: [], sheetTicks: {}, sheetMeta: {},
        pbi: {instances: null, chosen: "", build: null,
              measures: null, measuresInfo: null,
              picks: new Set(), created: false}
      });
    }
    function close() {
      S.closed = true;
      stopPolls();
      onExit();
    }
    async function open(options) {
      S.closed = false;
      panel.hidden = false;
      if (options && options.rootName !== undefined) {
        resetFlow();
        S.rootName = options.rootName || "thư mục đã chọn";
        await browse("");
        return;
      }
      render();
    }
    render();
    return {open, close, render, state: () => S};
  }

  const api = {mount};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ReqwiseLargeFlow = api;
})(typeof window !== "undefined" ? window : globalThis);
