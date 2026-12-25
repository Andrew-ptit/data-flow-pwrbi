/* Folder browsing and import for the Nguồn tab. */
(function (root) {
  "use strict";
  const ISSUE_LABELS = {
    CSV_HEADER: "CSV thiếu tiêu đề hoặc có tên cột trống sau khi cắt khoảng trắng.",
    CSV_DUPLICATE_HEADER: "Có tên cột trùng nhau sau khi cắt khoảng trắng và so sánh không phân biệt hoa thường.",
    CSV_TABLE_EMPTY: "Chỉ có dòng tiêu đề, chưa tạo được Excel Table.",
    CSV_TABLE_HEADER: "Tên cột sau khi chuẩn hóa không hợp lệ cho Excel Table."
  };
  const EMPTY_FOLDER = "Thư mục này không có file .csv hoặc .xlsx.";
  const EMPTY_CHOICE = "Chưa chọn thư mục.";

  function create({document, bridge, onImported = () => {}, onImportProgress = () => {}}) {
    if (!document || !bridge) throw new Error("Trình duyệt nguồn cần document và bridge.");
    const get = id => document.getElementById(id);
    const element = (tag, text) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; return node; };
    let relativePath = "";
    let rootName = "";
    let entries = [];
    let breadcrumb = [];
    let parent = null;
    let selection = new Map();
    let busy = false;
    let hasRoot = false;

    const key = (path, name) => `${path}\u0000${name}`;
    const itemKey = item => key(item.relativePath, item.fileName);
    const files = () => entries.filter(entry => entry.kind === "file");
    const status = message => { get("assistant-browser-status").textContent = message; };
    const summary = () => {
      const count = selection.size;
      get("assistant-selected-summary").textContent = `${count} file`;
      get("assistant-import-selected").disabled = busy || !count;
    };
    const canImport = () => !busy && selection.size > 0;

    function renderPath() {
      const names = breadcrumb.map(crumb => crumb.name).filter(Boolean);
      get("assistant-browser-path").textContent = names.length ? names.join(" / ") : (rootName || "");
      get("assistant-browser-up").disabled = busy || parent === null || parent === undefined;
    }
    function renderList() {
      const list = get("assistant-browser-list");
      list.replaceChildren();
      if (!entries.length) { status(EMPTY_FOLDER); return; }
      for (const entry of entries) {
        if (entry.kind === "folder") {
          const row = element("div");
          row.className = "assistant-browser-row";
          const open = element("button", entry.name);
          open.type = "button";
          open.className = "button button-ghost assistant-browser-folder";
          open.disabled = busy;
          open.addEventListener("click", () => { if (!busy) navigate(relativePath ? `${relativePath}/${entry.name}` : entry.name); });
          row.append(open);
          list.append(row);
          continue;
        }
        const row = element("label");
        row.className = "assistant-browser-row assistant-file-option";
        const check = element("input");
        check.type = "checkbox";
        check.setAttribute("aria-label", entry.name);
        const item = {relativePath, fileName: entry.name};
        check.checked = selection.has(itemKey(item));
        check.disabled = busy;
        check.addEventListener("change", () => { if (busy) return; check.checked ? selection.set(itemKey(item), item) : selection.delete(itemKey(item)); summary(); });
        const detail = element("span", `${entry.name} · ${entry.extension ? entry.extension.toUpperCase() : "file"}${entry.extension === "xlsx" ? " (nhập toàn bộ nhóm)" : ""}`);
        row.append(check, detail);
        list.append(row);
      }
      if (!entries.some(entry => entry.kind === "file")) status(EMPTY_FOLDER);
      else status("");
    }
    function render() { renderPath(); renderList(); summary(); }

    async function browse(path, depth = 0) {
      if (busy) return;
      busy = true;
      get("assistant-browser-up").disabled = true;
      status("Đang đọc thư mục…");
      try {
        const result = await bridge.browse(path);
        relativePath = result.relativePath || "";
        rootName = result.rootName || rootName;
        entries = Array.isArray(result.entries) ? result.entries : [];
        breadcrumb = Array.isArray(result.breadcrumb) ? result.breadcrumb : [];
        parent = result.parentRelativePath ?? null;
        const folders = entries.filter(entry => entry.kind === "folder");
        const hasFiles = entries.some(entry => entry.kind === "file");
        if (!hasFiles && folders.length === 1 && !result.truncated && depth < 3) {
          // A picked folder that only wraps a same-named child (common after
          // unzipping) should open directly, not look empty.
          const child = relativePath ? `${relativePath}/${folders[0].name}` : folders[0].name;
          busy = false;
          return await browse(child, depth + 1);
        }
        busy = false;
        render();
        if (result.truncated) status("Thư mục có quá nhiều mục; chỉ hiện 500 mục đầu tiên.");
      } catch (error) {
        status(error.message || "Không đọc được thư mục đã chọn.");
        throw error;
      } finally {
        busy = false;
        renderPath();
        summary();
      }
    }
    const navigate = path => browse(path);
    async function open() {
      if (busy) return;
      busy = true;
      const sourceStatus = get("assistant-source-message");
      const browserWasVisible = !get("assistant-browser").hidden;
      get("assistant-browser").hidden = true;
      sourceStatus.textContent = "Đang mở hộp chọn thư mục…";
      try {
        const chosen = await bridge.pickRoot();
        if (!chosen || chosen.cancelled) {
          get("assistant-browser").hidden = !browserWasVisible;
          sourceStatus.textContent = EMPTY_CHOICE;
          return;
        }
        rootName = chosen.rootName || "";
        hasRoot = true;
        selection = new Map();
        relativePath = ""; parent = null; breadcrumb = []; entries = [];
        get("assistant-browser-list").replaceChildren();
        sourceStatus.textContent = "";
        busy = false;
        get("assistant-browser").hidden = false;
        get("assistant-import-skipped").hidden = true;
        await browse("");
      } catch (error) {
        const message = error.message || "Chưa mở được thư mục nguồn.";
        if (get("assistant-browser").hidden) {
          get("assistant-browser").hidden = !browserWasVisible;
          sourceStatus.textContent = message;
        } else status(message);
      } finally {
        busy = false;
        summary();
      }
    }
    async function reopen() {
      if (busy) return;
      if (!hasRoot) return open();
      get("assistant-browser").hidden = false;
      try { await browse(relativePath); }
      catch { /* browse already rendered the navigation error */ }
    }
    function selectAll() {
      if (busy) return;
      const current = files();
      const all = current.length > 0 && current.every(entry => selection.has(key(relativePath, entry.name)));
      for (const entry of current) {
        const item = {relativePath, fileName: entry.name};
        all ? selection.delete(itemKey(item)) : selection.set(itemKey(item), item);
      }
      renderList();
      summary();
    }
    function renderSkipped(skippedFiles) {
      const skipped = get("assistant-import-skipped");
      skipped.replaceChildren();
      if (skippedFiles.length) skipped.append(element("p", `Bỏ qua ${skippedFiles.length} file.`));
      const reasons = element("ul");
      for (const file of skippedFiles) reasons.append(element("li", `${file.fileName} · ${file.issues?.[0] ? (ISSUE_LABELS[file.issues[0].code] || file.issues[0].message || file.issues[0].code) : "Không nhập được file."}`));
      skipped.append(reasons);
      skipped.hidden = !skippedFiles.length;
    }
    async function runImport() {
      if (!canImport()) return;
      const items = Array.from(selection.values());
      busy = true;
      summary();
      get("assistant-import-skipped").hidden = true;
      status("");
      let dateSystem;
      onImportProgress("Đang kiểm tra định dạng ngày của workbook…");
      try {
        dateSystem = await bridge.probeDateSystem();
      } catch (error) {
        busy = false;
        summary();
        status(error.message || "Không xác định được hệ ngày của workbook (1900/1904). Không nhập để tránh sai ngày.");
        onImportProgress(null);
        return;
      }
      try {
        onImportProgress(`Đang đọc ${items.length} file đã chọn…`);
        const result = await bridge.importSelection({items, dateSystem, onProgress: value => {
          if (typeof value === "string") {
            onImportProgress(value);
            return;
          }
          const name = value.fileName || value.fileId || "";
          const position = value.processed && value.total ? `${value.processed}/${value.total}` : "";
          onImportProgress(position ? `Đang nhập ${position}: ${name}…` : `Đang đọc ${name}…`);
        }});
        const importedNames = new Set((result.report?.files || []).filter(file => file.status === "imported").map(file => file.fileName));
        for (const item of items) if (importedNames.has(item.fileName)) selection.delete(itemKey(item));
        renderList();
        renderSkipped((result.report?.files || []).filter(file => file.status === "skipped"));
        const skipped = (result.report?.totals?.skipped) || 0;
        if (result.report?.totals?.files > 0) {
          status(skipped && get("assistant-import-skipped").hidden ? `Bỏ qua ${skipped} file.` : "");
          onImportProgress("Đang đọc workbook sau khi nhập…");
          await onImported(result);
        } else {
          status(skipped ? `Chưa nhập file nào. Bỏ qua ${skipped} file.` : "Chưa có file nào được nhập.");
        }
      } catch (error) {
        status(error.message || "Chưa nhập được nguồn đã chọn.");
      } finally {
        onImportProgress(null);
        busy = false;
        summary();
      }
    }
    get("assistant-browser-up").addEventListener("click", () => { if (!busy && parent !== null) navigate(parent); });
    get("assistant-select-all").addEventListener("click", selectAll);
    get("assistant-import-selected").addEventListener("click", runImport);
    get("assistant-browser").hidden = true;
    get("assistant-import-skipped").hidden = true;
    summary();
    return {open, reopen, browse, selectAll, runImport, state: () => ({relativePath, rootName, entries, selection: Array.from(selection.values()), busy})};
  }
  const api = {create};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ReqwiseAssistantBrowser = api;
})(typeof window !== "undefined" ? window : globalThis);
