/* Understand-data step view: table warnings, column statistics, grain and repair.
 * Pure view: reads getState(), writes through the injected callbacks; no fetch,
 * no Office, no token. */
(function (root) {
  "use strict";
  const KIND_LABELS = {event: "Sự kiện", snapshot: "Ảnh chụp", lookup: "Tra cứu",
    bridge: "Nối", unknown: "Chưa phân loại"};
  const LEVEL_LABELS = {1: "Cần xử lý", 2: "Có thể làm lệch số liệu", 3: "Chỉ để biết"};
  const COLUMN_KIND_LABELS = {number: "số", date: "ngày", datetime: "ngày giờ",
    text: "chữ", empty: "trống"};
  const FLAG_LABELS = {key: "Thuộc khóa", candidateKey: "Ứng viên khóa", constant: "Hằng số"};
  const DETAIL_HEADERS = ["Cột", "Kiểu", "Trống", "Khác nhau", "Nhỏ nhất", "Lớn nhất"];
  const NO_GRAIN = "Chưa xác định mỗi dòng đại diện cho gì.";
  const SAMPLE_MODEL = "Chưa đo được trên toàn bộ dữ liệu. Chưa thể kết luận dữ liệu không có lỗi.";
  const ACCESS_DESCRIPTION = "Khi bạn yêu cầu AI, add-in gửi hồ sơ cột, phát hiện liên quan và tối đa 100 dòng mỗi sheet do máy chọn (dòng đầu và dòng có vấn đề), 256 ký tự mỗi ô, 200 cột và 512 KiB mỗi yêu cầu. Phạm vi gửi loại trừ toàn bộ workbook, file và đường dẫn. Quyền có hiệu lực trong phiên này và có thể thu hồi.";
  const AI_LABEL = "AI · chưa kiểm chứng";
  const ASKING = "Đang nhờ AI giải thích…";
  const ADVICE_MISSING = "Chưa có giải thích từ AI.";
  const DATE_FORMATS = [
    "yyyy-MM-dd", "yyyy-MM-dd HH:mm", "yyyy-MM-dd HH:mm:ss",
    "yyyy-MM-ddTHH:mm", "yyyy-MM-ddTHH:mm:ss",
    "dd/MM/yyyy", "dd/MM/yyyy HH:mm", "dd/MM/yyyy HH:mm:ss",
    "MM/dd/yyyy", "MM/dd/yyyy HH:mm", "MM/dd/yyyy HH:mm:ss",
  ];
  const KEY_NOUNS = {
    product: "sản phẩm", customer: "khách hàng", order: "đơn hàng",
    line: "dòng đơn hàng", item: "dòng đơn hàng", detail: "dòng đơn hàng",
    store: "cửa hàng", shop: "cửa hàng", supplier: "nhà cung cấp", vendor: "nhà cung cấp",
    employee: "nhân viên", staff: "nhân viên", warehouse: "kho", shipment: "lô hàng",
    invoice: "hóa đơn", category: "nhóm hàng", region: "khu vực",
  };
  const UNSUPPORTED_REASONS = {
    table_not_exact: "Excel Table không trùng khớp toàn bộ vùng dữ liệu của sheet",
    totals_or_filter: "Table đang có dòng tổng hoặc đang lọc",
    formula_or_error: "bảng có công thức hoặc ô lỗi",
    cells_below_table: "có dữ liệu hoặc định dạng ngay dưới Table",
    data_validation: "vùng có kiểm tra dữ liệu (data validation)",
    dependents: "có công thức khác đang tham chiếu vùng này",
    merged_or_array: "có ô gộp hoặc công thức mảng",
    sheet_protected: "workbook hoặc sheet đang được bảo vệ hoặc có kết nối dữ liệu",
    workbook_guard: "workbook hoặc sheet đang được bảo vệ hoặc có kết nối dữ liệu",
    table_headers: "Table đang ẩn dòng tiêu đề",
    scope_limit: "bảng vượt giới hạn kiểm tra",
    excel_api: "chưa đọc được vùng trong Excel",
    read_failed: "chưa đọc được vùng trong Excel",
  };
  const numberText = value => new Intl.NumberFormat("vi-VN").format(Number(value) || 0);
  const anchorKey = (tableName, column) => tableName + "\u0000" + (column ?? "");
  function columnLetter(index) {
    let value = Number(index), text = "";
    if (!Number.isInteger(value) || value < 0) return "";
    for (value += 1; value > 0; value = Math.floor((value - 1) / 26)) {
      text = String.fromCharCode(65 + ((value - 1) % 26)) + text;
    }
    return text;
  }
  const DEFAULT_DATE_FORMAT = "dd/MM/yyyy";
  function cellAddresses(result, rows, limit = 10) {
    const shown = (rows || []).slice(0, limit).map(row => {
      const address = Number.isInteger(result.worksheetColumnOffset)
        ? columnLetter(result.worksheetColumnOffset) + (row + (result.worksheetRowOffset || 0) + 1)
        : null;
      return address || `Dòng Excel ${row + (result.worksheetRowOffset || 0) + 1}`;
    });
    return {shown, extra: Math.max(0, (rows || []).length - shown.length)};
  }
  function keyQuestion(tableName, columns) {
    const base = String(tableName || "").replace(/^(?:dim|fact|tbl)_/i, "");
    const token = (base.split("_").filter(Boolean).pop() || "").toLowerCase().replace(/ies$/, "y").replace(/s$/, "");
    const noun = KEY_NOUNS[token] || `bản ghi trong bảng ${tableName}`;
    const names = (columns || []).filter(Boolean);
    if (!names.length) return `Mỗi dòng có đại diện cho đúng một ${noun} không?`;
    if (names.length === 1) return `Mỗi ${names[0]} có đại diện cho đúng một ${noun} không?`;
    return `Mỗi tổ hợp ${names.join(" + ")} có đại diện cho đúng một ${noun} không?`;
  }

  function isDateWarning(warning, column) {
    return warning.column === column && ["DQ_DATE_AS_TEXT", "DQ_MIXED_TYPE"].includes(warning.code);
  }

  function repairOutcome(receipt, model) {
    const result = receipt.result || {};
    const family = ["duplicate", "number", "variants"].includes(receipt.family) ? receipt.family : "date";
    const unit = family === "duplicate" ? "dòng" : "ô";
    const changed = Number.isInteger(result.changed) ? result.changed : 0;
    const unresolved = Number.isInteger(result.unresolved) ? result.unresolved : 0;
    if (result.status === "write_unknown") {
      return {kind: "unknown", headline: "Chưa xác minh được kết quả ghi",
        details: ["Lần xác minh tiếp theo chỉ đọc dữ liệu."]};
    }
    if (result.status === "grant_required") {
      return {kind: "failed", headline: "Cần quyền đọc mẫu để dùng AI", details: []};
    }
    if (result.status === "needs_verification") {
      if (result.reasonCode === "order_already_proven") {
        return {kind: "needs_verification",
          headline: "Cần xác minh · Thứ tự ngày/tháng đã được chứng minh",
          details: ["Chưa ghi ô nào."]};
      }
      if (result.reasonCode === "style_already_proven") {
        return {kind: "needs_verification",
          headline: "Cần xác minh · Kiểu dấu thập phân đã được chứng minh",
          details: ["Chưa ghi ô nào."]};
      }
      if (result.reasonCode === "order_unproven") {
        return {kind: "needs_verification",
          headline: "Cần xác minh · Chưa đủ căn cứ về thứ tự ngày/tháng",
          details: ["Chưa ghi ô nào."]};
      }
      if (result.reasonCode === "format_no_match") {
        const rows = result.unresolvedRows || [];
        const {shown, extra} = cellAddresses(result, rows);
        const count = Number.isInteger(result.unresolved) ? result.unresolved : rows.length;
        const example = shown.length
          ? `, ví dụ ${shown.join(", ")}${extra ? ` và ${numberText(extra)} ô khác` : ""}` : "";
        return {kind: "needs_verification",
          headline: `Cần xác minh · Không ô nào khớp ${result.dateFormat || ""}`,
          details: [`${numberText(count)} ô cần xác minh${example}. Chưa ghi ô nào. Chọn định dạng khớp với dữ liệu rồi bấm AI xử lý.`]};
      }
      if (result.reasonCode === "ai_needs_verification") {
        return {kind: "needs_verification",
          headline: `Cần xác minh · AI chưa đủ căn cứ áp dụng ${result.dateFormat || ""}`,
          details: [`Đã gửi ${numberText(result.sentRows ?? 0)} dòng mẫu. Chưa ghi ô nào.`]};
      }
      if (result.reasonCode === "format_not_selected") {
        return {kind: "needs_verification", headline: "Cần xác minh",
          details: ["Hãy chọn định dạng ngày giờ đã xác nhận."]};
      }
      return {kind: "needs_verification", headline: "Cần xác minh", details: result.message ? [result.message] : []};
    }
    if (result.status === "failed") {
      if (result.observedChanged) {
        return {kind: "needs_verification", headline: "Chưa xác minh được kết quả ghi",
          details: result.message ? [result.message] : []};
      }
      return {kind: "failed", headline: "Chưa xử lý được", details: result.message ? [result.message] : []};
    }
    if (result.remeasured === false) {
      return {kind: "remeasure_required",
        headline: `Đã ${family === "duplicate" ? "xóa" : "sửa"} ${numberText(changed)} ${unit} · Cần đo lại dữ liệu`,
        details: unresolved > 0 ? [`${numberText(unresolved)} ${unit} cần xác minh.`] : []};
    }
    const table = (model?.tables || []).find(item => item.name === receipt.tableName);
    if (!result.refreshDeferred && !(family === "date" && result.sampledRefresh) &&
        (!table || table.measuredOn?.mode !== "full")) {
      return {kind: "sampled",
        headline: `Đã ${family === "duplicate" ? "xóa" : "sửa"} ${numberText(changed)} ${unit} · Chưa đo toàn bộ, chưa thể kết luận cảnh báo đã hết`,
        details: []};
    }
    const remaining = (["date", "number", "variants"].includes(family) && unresolved > 0)
      || (!result.refreshDeferred && table && (model.warnings || [])
      .filter(warning => warning.tableId === table.tableId && warning.level <= 2)
      .some(warning => {
        if (family === "date") {
          return isDateWarning(warning, receipt.column);
        }
        if (family === "duplicate") {
          if (receipt.originalCode === "DQ_DUPLICATE_KEY") {
            return warning.code === "DQ_DUPLICATE_KEY" && warning.column === receipt.column;
          }
          return warning.code === "DQ_DUPLICATE_ROW";
        }
        return warning.code === receipt.originalCode && (warning.column ?? "") === receipt.column;
      }));
    if (!remaining) {
      return {kind: "closed", headline: "Đã xử lý",
        details: [`Đã ${family === "duplicate" ? "xóa" : "sửa"} ${numberText(changed)} ${unit}`]};
    }
    if (["date", "number", "variants"].includes(family)) {
      const details = [];
      if (result.unresolvedRows?.length) {
        const {shown, extra} = cellAddresses(result, result.unresolvedRows);
        details.push(`Ô cần xác minh: ${shown.join(", ")}${extra ? ` và ${numberText(extra)} ô khác` : ""}`);
      }
      if (Number.isInteger(result.unchanged) && Number.isInteger(result.blank)) {
        details.push(`${numberText(result.unchanged)} ô đã đúng kiểu · ${numberText(result.blank)} ô trống`);
      }
      return {kind: "remaining",
        headline: `Đã sửa ${numberText(changed)} ô · ${numberText(unresolved)} ô cần xác minh`, details};
    }
    const details = [];
    if (result.conflictRows > 0) {
      details.push(`${numberText(result.conflictRows)} dòng cùng khóa nhưng khác thông tin, cần xác minh.`);
    }
    return {kind: "remaining",
      headline: `Đã xóa ${numberText(changed)} dòng · ${receipt.originalCode === "DQ_DUPLICATE_ROW"
        ? "vẫn còn dòng trùng hoàn toàn" : `${receipt.column} vẫn còn trùng`}`, details};
  }


  function mount({document, getState, onContinue, fixGrain, askAdvice, revokeAccess, grantAccess, repair,
                  precheck: precheckRequest, dateFormats: dateFormatsRequest, cancelProposal, remeasure}) {
    if (!document || typeof getState !== "function") {
      throw new Error("Bước Hiểu cần document và getState.");
    }
    const get = id => document.getElementById(id);
    const element = (tag, text) => {
      const node = document.createElement(tag);
      if (text !== undefined) node.textContent = String(text);
      return node;
    };
    const expanded = new Set();
    const detailView = new Set();
    const openWarnings = new Set();
    const fixOpen = new Set();
    const fixSelection = new Map();
    const dateFormats = new Map();
    const dateFormatCandidates = new Map();
    const confirmedKeys = new Map();
    const acknowledgedWarnings = new Map();
    const receipts = new Map();
    let deleteReview = null;
    let precheck = null;
    let context = null;
    let pending = null;
    let repairAction = null;
    let revokePending = false;
    let qualityError = false;
    let localMessage = "";
    let lastOwnedMessage = "";
    let accessAsked = false;
    let localAdvice = null;
    let adviceCleared = false;
    let lastAdvice = null;

    const confirmedKeyOf = (tableName, column) =>
      (context?.sessionId ?? "") + "\u0000" + tableName + "\u0000" + (column ?? "");
    function rememberKey(tableName, column, keys) {
      confirmedKeys.set(confirmedKeyOf(tableName, column),
        {tableName, column: column ?? "", keys: [...keys]});
    }
    function rememberedKey(table, warning) {
      const entry = confirmedKeys.get(confirmedKeyOf(table.name, warning.column));
      if (!entry) return null;
      const names = new Set((table.columns || []).map(column => column.name));
      return entry.keys.every(name => names.has(name)) ? entry.keys : null;
    }
    function forgetKey(tableName, column) {
      confirmedKeys.delete(confirmedKeyOf(tableName, column));
    }

    function warningRevision(warning) {
      const hashes = context.tableContentHashes;
      return hashes && Object.hasOwn(hashes, warning.tableName) ? hashes[warning.tableName] : context.modelVersion;
    }

    function warningIsOpen(warning) {
      const receipt = receipts.get(anchorKey(warning.tableName, warning.column ?? ""));
      if (receipt?.result?.refreshDeferred && receipt.result.status === "verified" &&
          isDateWarning(warning, receipt.column)) return false;
      return acknowledgedWarnings.get(warning.id) !== warningRevision(warning);
    }

    function warningsOfTable(model, table) {
      return (model.warnings || []).filter(warning =>
        warning.tableId === table.tableId && warningIsOpen(warning));
    }

    function grainText(table) {
      return table.grain && table.grain.text ? table.grain.text : NO_GRAIN;
    }

    function renderMessage(state) {
      const message = localMessage || state.message || "";
      const target = get("assistant-understand-message");
      if (message) {
        target.textContent = message;
        lastOwnedMessage = message;
      } else if (lastOwnedMessage) {
        target.textContent = "";
        lastOwnedMessage = "";
      }
    }

    function unrepresentedRepairs(model) {
      const counts = new Map();
      for (const receipt of receipts.values()) {
        if (receipt.phase || !receipt.result) continue;
        const {kind} = repairOutcome(receipt, model);
        if (!["unknown", "sampled", "remeasure_required", "remaining"].includes(kind) &&
            !receipt.result.observedChanged) continue;
        const table = model.tables?.find(item => item.name === receipt.tableName);
        if (!table || warningsOfTable(model, table).some(warning => {
          if (warning.level !== 1) return false;
          return receipt.family === "date" ? isDateWarning(warning, receipt.column)
            : warning.code === receipt.originalCode && (warning.column ?? "") === receipt.column;
        })) continue;
        counts.set(table.tableId, (counts.get(table.tableId) || 0) + 1);
      }
      return counts;
    }

    function renderAlerts(model, unrepresented, state) {
      const container = get("assistant-understand-alerts");
      container.replaceChildren();
      if (!model) {
        const retained = [...receipts.values()].filter(receipt => !receipt.phase &&
          (receipt.result?.observedChanged || ["unknown", "remeasure_required"].includes(repairOutcome(receipt, null).kind)));
        if (!retained.length && (state.measuredOn === "sample" || !state.busy)) {
          container.appendChild(element("p", state.measuredOn === "sample"
            ? "Đã đo cấu trúc trên mẫu. Kết quả chưa bao quát toàn bộ dữ liệu." : SAMPLE_MODEL));
        }
        for (const receipt of retained) {
          const block = element("div");
          block.appendChild(element("p", receipt.result.target));
          renderReceipt(block, receipt, state);
          container.appendChild(block);
        }
        return;
      }
      const warnings = (model.warnings || []).filter(warning =>
        warning.level <= 2 && warningIsOpen(warning));
      const confirmedRemaining = [...unrepresented.values()].reduce((total, count) => total + count, 0);
      const level1 = warnings.filter(warning => warning.level === 1).length + confirmedRemaining;
      const sampledTables = (model.tables || []).filter(table => table.measuredOn?.mode === "head");
      const sampleSizes = [...new Set(sampledTables.map(table => table.measuredOn.rows))];
      const scope = sampleSizes.length === 1 ? ` · Ước lượng trên ${sampleSizes[0]} dòng đầu`
        : sampleSizes.length ? " · Một số bảng chỉ được đo trên dòng đầu" : "";
      const line = element("p", `Có ${warnings.length + confirmedRemaining} điểm cần lưu ý, ${level1} cần xử lý${scope}.`);
      line.className = "understand-alert-line";
      container.appendChild(line);
      if (state.refreshDeferred) {
        container.appendChild(element("p", "Bấm Tiếp tục để cập nhật hồ sơ sau khi sửa ngày."));
      }
      if (state.measuredOn === "sample") {
        container.appendChild(element("p", "Cấu trúc được đo trên mẫu."));
      }
      if (!level1 && !state.refreshDeferred) {
        container.appendChild(element("p", sampleSizes.length
          ? "Chưa thấy lỗi cần xử lý trong phần đã đo." : "Không có lỗi cần xử lý trước khi tính."));
      }
    }

    function adviceFor(state, warning) {
      if (state.refreshDeferred) return null;
      if (adviceCleared || state.valueAccess !== "granted" || !warning.sourceFindingId) return null;
      const advice = localAdvice || state.qualityAdvice;
      if (!advice || !Array.isArray(advice.items)) return null;
      return advice.items.find(item => item.findingId === warning.sourceFindingId) || null;
    }

    function adviceBlock(item) {
      const block = element("div");
      block.className = "understand-warning-advice";
      for (const text of [item.explanation, item.suggestion, item.question]) {
        if (text) block.appendChild(element("p", text));
      }
      return block;
    }

    function repairButton(label, className, action, disabled = false) {
      const button = element("button", label);
      button.type = "button";
      button.className = `button button-ghost ${className}`;
      button.disabled = disabled;
      button.addEventListener("click", action);
      return button;
    }

    function numberStyle(state, warning) {
      const finding = (state?.dataProfile?.findings || [])
        .find(item => item.id === warning.sourceFindingId);
      const style = finding?.numberEvidence?.style;
      return style === "A" || style === "B" ? style : null;
    }

    function repairKind(warning, column, state) {
      if (!warning.sourceFindingId) return null;
      if (warning.level === 1 && ["DQ_DUPLICATE_KEY", "DQ_DUPLICATE_ROW"].includes(warning.code)) {
        return "duplicate";
      }
      if (warning.level === 1 && column && (warning.code === "DQ_DATE_AS_TEXT" ||
          (warning.code === "DQ_MIXED_TYPE" && [column.kind, column.suggestedKind]
            .some(kind => kind === "date" || kind === "datetime")))) {
        return "date";
      }
      if (warning.level === 1 && column && warning.code === "DQ_NUMBER_AS_TEXT") {
        return numberStyle(state, warning) ? "number" : "number_unproven";
      }
      if (warning.level === 2 && column && warning.code === "DQ_CASE_WHITESPACE_VARIANT") {
        return "variants";
      }
      return null;
    }

    function evidenceLines(warning, column, state) {
      const lines = [];
      if (["DQ_DATE_AS_TEXT", "DQ_MIXED_TYPE"].includes(warning.code) && warning.dateEvidence) {
        for (const shape of warning.dateEvidence.shapes || []) {
          if (shape.order === "DMY" || shape.order === "MDY") {
            const direction = shape.order === "DMY" ? "ngày trước, tháng sau" : "tháng trước, ngày sau";
            lines.push(`Dấu "${shape.separator}": ${numberText(shape.dayFirst)} ô có phần đầu lớn hơn 12, `
              + `${numberText(shape.monthFirst)} ô có phần giữa lớn hơn 12 → ${direction}. `
              + `${numberText(shape.ambiguous)} ô còn lại đọc theo quy tắc này.`);
          } else if (shape.order === "conflict") {
            lines.push(`Dấu "${shape.separator}": có cả ô ngày trước (${numberText(shape.dayFirst)}) `
              + `và ô tháng trước (${numberText(shape.monthFirst)}). Máy không tự chọn.`);
          } else {
            lines.push(`Dấu "${shape.separator}": không ô nào đủ để biết ngày trước hay tháng trước. `
              + "Hãy chọn định dạng đúng.");
          }
        }
      }
      if (warning.code === "DQ_NUMBER_AS_TEXT") {
        const finding = (state?.dataProfile?.findings || [])
          .find(item => item.id === warning.sourceFindingId);
        const evidence = finding?.numberEvidence;
        if (evidence && (evidence.style === "A" || evidence.style === "B")) {
          const proof = evidence.style === "A" ? evidence.proofA : evidence.proofB;
          lines.push(`${numberText(proof)} ô cho thấy dấu "${evidence.style === "A" ? "." : ","}" `
            + "là dấu thập phân.");
        }
      }
      return lines;
    }

    function repairBlocked(state) {
      return pending !== null || revokePending || Boolean(state.busy) || state.refreshDeferred
        || [...receipts.values()].some(receipt => receipt.result?.status === "write_unknown");
    }

    function rowPositions(rows, result) {
      const offset = result.worksheetRowOffset;
      return rows.map(row => Number.isInteger(offset) ? row + offset + 1 : row + 1).join(", ");
    }

    function requestFor(action, table, warning) {
      const request = {action, tableId: table.tableId, warningId: warning.id};
      if (warning.sourceFindingId) request.sourceFindingId = warning.sourceFindingId;
      return request;
    }

    function latestSentRows() {
      return [...receipts.values()].filter(receipt => Number.isInteger(receipt.result?.sentRows))
        .map(receipt => receipt.result.sentRows).pop() ?? null;
    }

    async function submitRepair(request, target, expectedContext, anchor, existingKey = null, track = true) {
      const state = getState() || {};
      if (typeof repair !== "function" || pending !== null || revokePending || state.busy ||
          state.refreshDeferred || context !== expectedContext ||
          ([...receipts.values()].some(receipt => receipt.result?.status === "write_unknown") && request.action !== "recover")) return null;
      const key = existingKey || anchorKey(anchor.tableName, anchor.column);
      const previous = receipts.get(key) || {};
      const receipt = track ? {...previous, ...anchor,
        assumed: String(request.action).includes("assumed"), phase: "preparing",
        createdOnModel: previous.createdOnModel ?? context?.modelVersion} : null;
      if (receipt) receipts.set(key, receipt);
      pending = "repair";
      repairAction = request.action;
      render();
      let result;
      const previousResult = previous.result;
      try {
        result = await repair(request, phase => {
          const current = receipts.get(key);
          if (current) { current.phase = phase; render(); }
        });
        if (["normalize", "normalize-number", "normalize-variants",
             "normalize-date-assumed", "normalize-number-assumed"].includes(request.action)
            && result?.status === "write_unknown" && result.attemptId &&
            (getState() || {}).sessionId === state.sessionId) {
          if (receipt) { receipt.phase = "verifying"; render(); }
          const uncertain = result;
          try {
            const observed = await repair({...request, action: "recover", attemptId: uncertain.attemptId});
            if (observed?.refreshDeferred || observed?.remeasured === true || observed?.remeasured === false) {
              result = {...observed, attemptId: uncertain.attemptId,
                sentRows: observed.sentRows ?? uncertain.sentRows};
            }
          } catch {
            result = uncertain;
          }
        }
      } catch (error) {
        result = {status: request.action === "recover" ? "write_unknown" : "failed", message: error?.message};
      } finally {
        pending = null;
        repairAction = null;
      }
      if ((getState() || {}).sessionId !== state.sessionId) {
        render();
        return null;
      }
      result ||= {status: request.action === "recover" ? "write_unknown" : "failed"};
      if (result.status === "grant_required") {
        openAccessQuestion();
      }
      if (receipt) {
        receipt.phase = null;
        receipt.result = {...result, target, request: {...request, attemptId: result.attemptId || request.attemptId},
          sentRows: result.sentRows ?? (request.action === "recover" ? previousResult?.sentRows : undefined)};
        if (result.remeasured === true) receipt.modelVersion = result.modelVersion;
      }
      render();
      return result;
    }

    function renderDateAction(state, table, warning, target) {
      const wrap = element("div");
      wrap.className = "understand-repair-controls";
      const currentContext = context;
      let cached = dateFormatCandidates.get(warning.id);
      if (!cached || cached.context !== currentContext) {
        cached = {context: currentContext, items: [], loading: typeof dateFormatsRequest === "function"};
        dateFormatCandidates.set(warning.id, cached);
        if (cached.loading) {
          Promise.resolve()
            .then(() => dateFormatsRequest({tableId: table.tableId, warningId: warning.id}))
            .then(result => {
              if (dateFormatCandidates.get(warning.id) === cached) {
                cached.items = result?.status === "ok" && Array.isArray(result.candidates) ? result.candidates : [];
              }
            }, () => {
              if (dateFormatCandidates.get(warning.id) === cached) cached.items = [];
            })
            .then(() => { cached.loading = false; render(); });
        }
      }
      const counts = new Map((cached.items || []).map(item => [item.format, item.matches]));
      const label = element("label");
      label.appendChild(element("span", "Định dạng ngày giờ của dữ liệu chữ"));
      const select = element("select");
      select.className = "understand-date-format";
      for (const format of DATE_FORMATS) {
        const option = element("option",
          counts.has(format) ? `${format} · ${numberText(counts.get(format))} ô` : format);
        option.value = format;
        select.appendChild(option);
      }
      if (counts.has("auto")) {
        const option = element("option", `Theo từng cách viết (${numberText(counts.get("auto"))} ô)`);
        option.value = "auto";
        select.appendChild(option);
      }
      const chosen = dateFormats.get(warning.id);
      select.value = DATE_FORMATS.includes(chosen) || chosen === "auto" ? chosen : DEFAULT_DATE_FORMAT;
      const start = repairButton("AI xử lý", "understand-repair-start", () => {
        const current = getState() || {};
        if (!(DATE_FORMATS.includes(select.value) || select.value === "auto")
            || repairBlocked(current) || context !== currentContext) return;
        if (current.valueAccess !== "granted") {
          openAccessQuestion();
          render();
          const grant = get("assistant-quality-grant");
          if (typeof grant.focus === "function") grant.focus();
          return;
        }
        return submitRepair({...requestFor("normalize", table, warning), dateFormat: select.value},
          target, currentContext, {tableName: table.name, column: columnName(warning, table),
            family: "date", originalCode: warning.code, keyColumns: []});
      }, repairBlocked(state) || !select.value);
      start.setAttribute("aria-label", `AI xử lý ${target}`);
      select.disabled = repairBlocked(state);
      select.addEventListener("change", () => {
        dateFormats.set(warning.id, select.value);
        render();
      });
      label.appendChild(select);
      wrap.appendChild(label);
      if (select.value.length === DEFAULT_DATE_FORMAT.length) {
        wrap.appendChild(element("p", "Chỉ giữ ngày. Phần giờ, phút và giây sẽ được bỏ ở các ô được sửa."));
      }
      if (counts.get(select.value) === 0) {
        const best = [...counts.entries()].filter(([, matches]) => matches > 0)
          .sort((left, right) => right[1] - left[1])[0];
        if (best) wrap.appendChild(element("p",
          `Định dạng đang chọn không khớp ô nào. Định dạng khớp nhiều nhất: ${best[0]} (${numberText(best[1])} ô).`));
      }
      wrap.appendChild(start);
      return wrap;
    }

    function renderNumberAction(state, table, warning, target) {
      const wrap = element("div");
      wrap.className = "understand-repair-controls";
      const currentContext = context;
      const start = repairButton("Đổi sang số", "understand-repair-start", () => {
        if (repairBlocked(getState() || {}) || context !== currentContext) return;
        return submitRepair(requestFor("normalize-number", table, warning), target, currentContext,
          {tableName: table.name, column: columnName(warning, table), family: "number",
            originalCode: warning.code, keyColumns: []});
      }, repairBlocked(state));
      start.setAttribute("aria-label", `Đổi sang số ${target}`);
      wrap.appendChild(start);
      return wrap;
    }

    function unprovenDate(warning) {
      return ((warning.dateEvidence || {}).shapes || [])
        .some(shape => shape.order === "conflict" || shape.order === "unknown");
    }

    function renderAssumedDateAction(state, table, warning, target) {
      const wrap = element("div");
      wrap.className = "understand-repair-controls";
      const currentContext = context;
      const shapes = (warning.dateEvidence || {}).shapes || [];
      const ambiguous = shapes.reduce((sum, shape) => sum + (shape.ambiguous || 0), 0);
      const select = element("select");
      select.className = "understand-assumed-order";
      for (const [value, text] of [["DMY", "Ngày trước (25/01/2024)"],
                                   ["MDY", "Tháng trước (01/25/2024)"]]) {
        const option = element("option", `${text} · ${numberText(ambiguous)} ô mơ hồ`);
        option.value = value;
        select.appendChild(option);
      }
      select.value = "DMY";
      wrap.appendChild(select);
      const start = repairButton("Quy về mẫu này", "understand-repair-start", () => {
        if (repairBlocked(getState() || {}) || context !== currentContext) return;
        return submitRepair({...requestFor("normalize-date-assumed", table, warning),
          order: select.value}, target, currentContext,
          {tableName: table.name, column: columnName(warning, table), family: "date",
            originalCode: warning.code, keyColumns: []});
      }, repairBlocked(state));
      start.setAttribute("aria-label", `Quy về mẫu này ${target}`);
      wrap.appendChild(start);
      return wrap;
    }

    function renderAssumedNumberAction(state, table, warning, target) {
      const wrap = element("div");
      wrap.className = "understand-repair-controls";
      const currentContext = context;
      const select = element("select");
      select.className = "understand-assumed-separator";
      for (const [value, text] of [["A", "Dấu phẩy ngăn nghìn (1,250 = 1250)"],
                                   ["B", "Dấu phẩy là thập phân (1,250 = 1,25)"]]) {
        const option = element("option", text);
        option.value = value;
        select.appendChild(option);
      }
      select.value = "A";
      wrap.appendChild(select);
      const start = repairButton("Đổi sang số", "understand-repair-start", () => {
        if (repairBlocked(getState() || {}) || context !== currentContext) return;
        return submitRepair({...requestFor("normalize-number-assumed", table, warning),
          style: select.value}, target, currentContext,
          {tableName: table.name, column: columnName(warning, table), family: "number",
            originalCode: warning.code, keyColumns: []});
      }, repairBlocked(state));
      start.setAttribute("aria-label", `Đổi sang số ${target}`);
      wrap.appendChild(start);
      return wrap;
    }

    function renderVariantAction(state, table, warning, target) {
      const wrap = element("div");
      wrap.className = "understand-repair-controls";
      const currentContext = context;
      const start = repairButton("Sửa về cách viết phổ biến", "understand-repair-start", () => {
        if (repairBlocked(getState() || {}) || context !== currentContext) return;
        return submitRepair(requestFor("normalize-variants", table, warning), target, currentContext,
          {tableName: table.name, column: columnName(warning, table), family: "variants",
            originalCode: warning.code, keyColumns: []});
      }, repairBlocked(state));
      start.setAttribute("aria-label", `Sửa về cách viết phổ biến ${target}`);
      wrap.appendChild(start);
      return wrap;
    }

    const columnName = warning => warning?.column ?? "";

    function precheckText(status, reasonCode) {
      if (status === "plain_range") {
        return ["{sheet} là vùng ô thường, chưa phải Excel Table. Add-in chỉ xóa dòng trong Excel Table để giữ nguyên dữ liệu xung quanh.",
          "Chọn vùng dữ liệu trong Excel, bấm Ctrl+T (chọn “My table has headers”), rồi bấm Đo lại dữ liệu."];
      }
      if (status === "source_changed") {
        if (reasonCode === "values_changed") return ["Dữ liệu trong Excel đã thay đổi sau lần đo. Đo lại để cập nhật cảnh báo trước khi xử lý."];
        if (reasonCode === "converted_to_table") return ["Vùng này vừa được chuyển thành Excel Table. Đo lại dữ liệu để tiếp tục."];
        return ["Kết quả đo không còn khớp workbook hiện tại. Đo lại dữ liệu để tiếp tục."];
      }
      if (status === "sampled") return ["Bảng mới được đo trên một phần dữ liệu. Đo toàn bộ trước khi xử lý dòng trùng."];
      if (status === "unsupported") {
        const reason = UNSUPPORTED_REASONS[reasonCode] || UNSUPPORTED_REASONS.read_failed;
        return [`Chưa hỗ trợ xóa dòng trong vùng này: ${reason}.`];
      }
      return [];
    }

    function errorLines(error) {
      if (!error) return [];
      return typeof error === "string" ? [error] : [error.headline, error.detail].filter(Boolean);
    }

    function proposeFailure(result) {
      if (!result) return {headline: "Đang có thao tác khác. Thử lại sau khi thao tác đó xong.", detail: ""};
      if (result.status === "grant_required") return {headline: "Cần quyền đọc mẫu để dùng AI", detail: ""};
      if (result.status === "write_unknown") return {headline: "Chưa xác minh được kết quả ghi trước đó", detail: ""};
      return {headline: "Chưa lập được đề xuất xóa",
        detail: result.message || "Kết quả đo không còn khớp workbook hiện tại. Đo lại dữ liệu rồi thử lại."};
    }

    function renderPrecheckBlock(wrap, state, table, warning, target) {
      const current = precheck;
      if (!current || current.warningId !== warning.id) return false;
      if (current.status === "checking") {
        const line = element("p", "Đang kiểm tra vùng…");
        line.setAttribute("role", "status"); line.setAttribute("aria-live", "polite");
        wrap.appendChild(line);
        return true;
      }
      if (current.status !== "eligible") {
        const block = element("div");
        block.setAttribute("role", "status"); block.setAttribute("aria-live", "polite");
        const sheet = state.sheetNames?.[table.tableId] || table.name;
        for (const text of precheckText(current.status, current.reasonCode)) {
          block.appendChild(element("p", text.replace("{sheet}", sheet)));
        }
        if (pending === "remeasure") block.appendChild(element("p", "Đang đo lại…"));
        for (const line of errorLines(current.error)) block.appendChild(element("p", line));
        wrap.appendChild(block);
        const actions = element("div");
        actions.className = "understand-repair-controls";
        actions.appendChild(repairButton("Đo lại dữ liệu", "understand-remeasure", () =>
          runRemeasure(current.context), typeof remeasure !== "function"));
        if (["plain_range", "unsupported"].includes(current.status)) {
          actions.appendChild(repairButton("Hủy", "understand-repair-cancel", () => {
            precheck = null; render();
          }));
        }
        wrap.appendChild(actions);
        return true;
      }
      const block = element("div");
      block.setAttribute("role", "status"); block.setAttribute("aria-live", "polite");
      block.appendChild(element("p", `Khóa đề xuất: ${current.suggestedKey.join(" + ")}`));
      if (current.phase === "proposing") block.appendChild(element("p", "Đang lập đề xuất…"));
      for (const line of errorLines(current.error)) block.appendChild(element("p", line));
      if (current.error) {
        block.appendChild(repairButton("Đo lại dữ liệu", "understand-remeasure", () =>
          runRemeasure(current.context), typeof remeasure !== "function" || pending !== null));
      }
      const selected = current.editing ? [...current.selected] : current.suggestedKey;
      block.appendChild(element("p", keyQuestion(table.name, selected)));
      if (current.measuredUniqueColumns?.length) {
        block.appendChild(element("p", `${current.measuredUniqueColumns.join(", ")} không trùng trong lần đo này. Đó chỉ là số đo, chưa đủ để kết luận là khóa nghiệp vụ.`));
      }
      if (current.editing) {
        const choices = element("fieldset");
        choices.className = "understand-grain-choices";
        choices.appendChild(element("legend", "Chọn một hoặc nhiều cột làm khóa"));
        const columns = (table.columns || []).map(column => column.name);
        for (const name of columns) {
          const label = element("label");
          label.className = "understand-grain-choice";
          const input = element("input");
          input.type = "checkbox";
          input.className = "understand-duplicate-key";
          input.value = name;
          input.checked = current.selected.has(name);
          input.disabled = repairBlocked(state);
          input.addEventListener("change", () => {
            if (input.checked) current.selected.add(name); else current.selected.delete(name);
            render();
          });
          label.append(input, element("span", name));
          choices.appendChild(label);
        }
        block.appendChild(choices);
      }
      wrap.appendChild(block);
      const actions = element("div");
      actions.className = "understand-repair-actions";
      const blocked = repairBlocked(state) || current.phase === "proposing";
      actions.appendChild(repairButton(current.editing ? "Xác nhận khóa" : "Đúng, dùng khóa này",
        "understand-key-accept", () => {
          if (!selected.length || precheck !== current || repairBlocked(getState() || {})) return;
          rememberKey(table.name, warning.column, selected);
          acknowledgedWarnings.set(warning.id, warningRevision(warning));
          precheck = null;
          deleteReview = null;
          render();
        }, blocked || !selected.length));
      actions.appendChild(repairButton("Xác nhận khóa và xem đề xuất xóa", "understand-key-propose", () =>
        proposeKeys(state, table, warning, target, current, selected), blocked || !selected.length));
      if (!current.editing) {
        actions.appendChild(repairButton("Đổi khóa", "understand-key-edit", () => {
          forgetKey(table.name, warning.column);
          current.editing = true;
          current.selected = new Set(current.suggestedKey);
          render();
        }, blocked));
      }
      actions.appendChild(repairButton("Hủy", "understand-repair-cancel", () => {
        if (pending !== null) return;
        cancelProposalNow(current.proposal?.attemptId);
        precheck = null; deleteReview = null; render();
      }, pending !== null));
      wrap.appendChild(actions);
      return true;
    }

    async function proposeKeys(state, table, warning, target, current, keys) {
      if (!keys.length || repairBlocked(state) || precheck !== current || current.phase) return;
      const request = {...requestFor("propose-delete", table, warning), keyColumns: keys};
      const review = {warningId: warning.id, tableId: table.tableId, context: current.context,
        columns: keys, selected: new Set(keys), proposal: null};
      deleteReview = review;
      current.error = null;
      current.phase = "proposing";
      render();
      const result = await submitRepair(request, target, current.context,
        {tableName: table.name, column: columnName(warning), family: "duplicate",
          originalCode: warning.code, keyColumns: keys}, null, false);
      if (precheck !== current) return;
      current.phase = null;
      if (result && ["review_required", "needs_verification"].includes(result.status)) {
        review.proposal = result;
        rememberKey(table.name, warning.column, keys);
      } else {
        current.error = proposeFailure(result);
        deleteReview = null;
      }
      render();
    }

    function renderDeleteReview(wrap, review, state, table, warning, target) {
      const proposal = review.proposal;
      wrap.className += " understand-delete-review";
      const keys = proposal.keyColumns?.length ? proposal.keyColumns : review.columns;
      const keyText = keys.join(" + ");
      wrap.appendChild(element("p", `Khóa đã xác nhận: ${keyText}`));
      const groups = proposal.duplicateGroups || [];
      const deleteCount = Number.isInteger(proposal.deleteCount) ? proposal.deleteCount
        : groups.reduce((total, group) => total + group.removeRows.length, 0);
      wrap.appendChild(element("p", `${numberText(proposal.affectedRows ?? 0)} dòng thuộc nhóm có ${keyText} trùng`));
      wrap.appendChild(element("p", `${numberText(deleteCount)} bản sao giống hệt có thể xóa · giữ dòng đầu của mỗi bộ giống hệt`));
      wrap.appendChild(element("p", `${numberText(proposal.conflictRows ?? 0)} dòng cùng ${keyText} nhưng khác thông tin, cần xác minh`));
      if (proposal.missingKeyCount) {
        wrap.appendChild(element("p", `${numberText(proposal.missingKeyCount)} dòng thiếu khóa, cần xác minh`));
      }
      if (deleteCount > 0) {
        const shown = groups.slice(0, 10).map(group =>
          `Giữ dòng ${rowPositions([group.keepRow], proposal)}, xóa dòng ${rowPositions(group.removeRows, proposal)}.`);
        if (groups.length > 10) shown.push(`và ${numberText(groups.length - 10)} nhóm khác`);
        for (const line of shown) wrap.appendChild(element("p", line));
        const conflicts = (proposal.conflictGroups || []).flatMap(group => group.rows);
        if (conflicts.length) {
          const shownRows = rowPositions(conflicts.slice(0, 20), proposal);
          const extra = conflicts.length > 20 ? ` và ${numberText(conflicts.length - 20)} dòng khác` : "";
          wrap.appendChild(element("p", `Cần xác minh: dòng ${shownRows}${extra}`));
        }
      } else if (proposal.conflictRows || proposal.missingKeyCount) {
        wrap.appendChild(element("p", "Chưa có bản sao giống hệt để xóa. Các dòng trên cần bạn xác minh trong Excel."));
      } else {
        wrap.appendChild(element("p", "Không có dòng trùng theo khóa đã xác nhận."));
      }
      wrap.appendChild(element("p", Number.isInteger(proposal.worksheetRowOffset)
        ? "Vị trí hiển thị theo số dòng Excel." : "Vị trí hiển thị theo thứ tự dòng dữ liệu trong bảng."));
      const actions = element("div");
      actions.className = "understand-repair-actions";
      if (deleteCount > 0 && proposal.attemptId && proposal.proposalHash) {
        actions.appendChild(repairButton(`Xác nhận xóa ${numberText(deleteCount)} dòng`, "understand-delete-confirm", () => {
          if (deleteReview !== review || repairBlocked(getState() || {})) return;
          const anchor = {tableName: table.name, column: columnName(warning), family: "duplicate",
            originalCode: warning.code, keyColumns: keys};
          deleteReview = null;
          return submitRepair({...requestFor("confirm-delete", table, warning),
            attemptId: proposal.attemptId, proposalHash: proposal.proposalHash}, target, review.context, anchor);
        }, repairBlocked(state)));
      }
      actions.appendChild(repairButton("Đổi khóa", "understand-key-edit", () => {
        if (repairBlocked(getState() || {})) return;
        forgetKey(table.name, warning.column);
        cancelProposalNow(proposal.attemptId);
        review.proposal = null;
        if (precheck) { precheck.editing = true; precheck.selected = new Set(keys); }
        render();
      }, repairBlocked(state)));
      actions.appendChild(repairButton(deleteCount > 0 ? "Hủy đề xuất" : "Đóng", "understand-repair-cancel", () => {
        if (pending !== null) return;
        cancelProposalNow(proposal.attemptId);
        deleteReview = null; precheck = null; render();
      }, pending !== null));
      wrap.appendChild(actions);
    }

    function cancelProposalNow(attemptId) {
      if (attemptId && typeof cancelProposal === "function") {
        Promise.resolve(cancelProposal(attemptId)).catch(() => {});
      }
    }

    function renderDuplicateAction(state, table, warning, target) {
      const wrap = element("div");
      wrap.className = "understand-repair-controls";
      const review = deleteReview;
      const currentContext = context;
      if (review?.warningId === warning.id && review.proposal) {
        renderDeleteReview(wrap, review, state, table, warning, target);
        return wrap;
      }
      if (precheck && precheck.warningId === warning.id) {
        if (renderPrecheckBlock(wrap, state, table, warning, target)) return wrap;
      }
      const summary = warning.code === "DQ_DUPLICATE_KEY"
        ? `${numberText(warning.count)} dòng nằm trong nhóm có ${warning.column} trùng (tính cả dòng sẽ giữ).`
        : `${numberText(warning.count)} dòng trùng hoàn toàn với dòng khác.`;
      wrap.appendChild(element("p", summary));
      const start = repairButton("Xử lý dòng trùng", "understand-repair-start", async () => {
        if (repairBlocked(getState() || {}) || context !== currentContext || typeof precheckRequest !== "function") return;
        if (precheck?.warningId === warning.id) return;
        precheck = {warningId: warning.id, tableId: table.tableId, context: currentContext,
          status: "checking", suggestedKey: [], measuredUniqueColumns: [], editing: false, selected: new Set()};
        deleteReview = null;
        render();
        let result;
        try {
          result = await precheckRequest({tableId: table.tableId, warningId: warning.id});
        } catch (error) {
          result = {status: "unsupported", reasonCode: "read_failed"};
        }
        if (context !== currentContext || precheck?.warningId !== warning.id) return;
        precheck = {...precheck, ...(result || {status: "unsupported", reasonCode: "read_failed"}),
          status: result?.status || "unsupported"};
        precheck.selected = new Set(precheck.suggestedKey || []);
        const remembered = precheck.status === "eligible" ? rememberedKey(table, warning) : null;
        if (remembered) {
          await proposeKeys(getState() || {}, table, warning, target, precheck, remembered);
          return;
        }
        render();
      }, repairBlocked(state));
      wrap.appendChild(start);
      return wrap;
    }

    async function runRemeasure(expectedContext) {
      if (typeof remeasure !== "function" || pending !== null) return;
      pending = "remeasure";
      localMessage = "";
      render();
      try {
        const measured = await remeasure();
        const model = (getState() || {}).dataModel;
        if (context.sessionId === expectedContext.sessionId && model &&
            (measured || expectedContext.modelVersion !== context.modelVersion)) {
          for (const [key, receipt] of receipts) {
            if (receipt.result?.remeasured !== false) continue;
            const table = model.tables?.find(item => item.name === receipt.tableName);
            if (!table || (receipt.column && !table.columns?.some(column => column.name === receipt.column))) {
              receipts.delete(key);
              continue;
            }
            receipt.result.remeasured = true;
            receipt.modelVersion = model.dataModelHash || model;
          }
        }
        if (precheck) precheck.error = null;
        for (const receipt of receipts.values()) receipt.error = "";
      } catch {
        const message = "Chưa đo lại được dữ liệu. Thử lại.";
        localMessage = message;
        if (precheck) precheck.error = {headline: message, detail: ""};
        for (const receipt of receipts.values()) {
          if (!receipt.phase && receipt.result) receipt.error = message;
        }
      } finally {
        pending = null;
        if (context === expectedContext || context) render();
      }
    }

    function renderReceipt(row, receipt, state) {
      const block = element("div");
      block.className = "understand-repair-receipt";
      block.setAttribute("role", "status");
      block.setAttribute("aria-live", "polite");
      if (receipt.phase) {
        const phaseText = {preparing: ["duplicate", "number", "variants"].includes(receipt.family)
          || receipt.assumed ? "Đang chuẩn bị…" : "AI đang chọn quy tắc…",
          writing: "Đang ghi", verifying: "Đang kiểm tra lại"}[receipt.phase];
        block.appendChild(element("p", phaseText || "Đang xử lý cảnh báo…"));
        row.appendChild(block);
        return "running";
      }
      if (!receipt.result) { row.appendChild(block); return "empty"; }
      const outcome = repairOutcome(receipt, state.dataModel || null);
      block.appendChild(element("p", outcome.headline));
      for (const line of outcome.details) block.appendChild(element("p", line));
      row.appendChild(block);
      if (outcome.kind === "unknown" && receipt.result.request?.attemptId) {
        const key = anchorKey(receipt.tableName, receipt.column);
        block.appendChild(repairButton("Thử xác minh lại", "understand-repair-recover", () =>
          submitRepair({...receipt.result.request, action: "recover"}, receipt.result.target, context,
            {tableName: receipt.tableName, column: receipt.column, family: receipt.family,
              originalCode: receipt.originalCode, keyColumns: receipt.keyColumns || []}, key),
        Boolean((getState() || {}).busy)));
      }
      if (pending === "remeasure" && ["remeasure_required", "sampled"].includes(outcome.kind)) {
        block.appendChild(element("p", "Đang đo lại…"));
      }
      if (receipt.error) block.appendChild(element("p", receipt.error));
      if (["remeasure_required", "sampled"].includes(outcome.kind)
          || (outcome.kind === "failed" && receipt.result.code === "AF_SPEC_STALE")) {
        block.appendChild(repairButton("Đo lại dữ liệu", "understand-remeasure", () => runRemeasure(context),
          typeof remeasure !== "function" || pending !== null));
      }
      return outcome.kind;
    }

    function renderWarning(row, state, table, column, warning) {
      const kind = repairKind(warning, column, state);
      const proposal = deleteReview?.warningId === warning.id ? deleteReview.proposal : null;
      const confirmed = kind === "duplicate" ? rememberedKey(table, warning) : null;
      const candidate = receipts.get(anchorKey(table.name, warning.column ?? ""));
      const receipt = candidate?.family === kind &&
        (candidate.phase || repairOutcome(candidate, state.dataModel).kind !== "closed") ? candidate : null;
      let label = confirmed ? "Đã xác nhận khóa" : null;
      if (proposal?.deleteCount > 0) label = "Chờ duyệt xóa";
      else if (proposal?.conflictRows || proposal?.missingKeyCount) label = "Cần xác minh";
      else if (receipt?.result?.status === "write_unknown") label = "Cần đọc lại";
      else if (receipt?.result?.remeasured === false) label = "Cần đo lại";
      const badge = element("button", label || LEVEL_LABELS[warning.level] || `Mức ${warning.level}`);
      badge.type = "button";
      badge.className = `understand-badge level-${label ? 2 : warning.level}`;
      badge.setAttribute("aria-label", [badge.textContent, warning.message].filter(Boolean).join(" · "));
      badge.setAttribute("aria-expanded", String(openWarnings.has(warning.id)));
      badge.addEventListener("click", () => {
        if (openWarnings.has(warning.id)) openWarnings.delete(warning.id);
        else openWarnings.add(warning.id);
        render();
      });
      row.appendChild(badge);
      const sampled = table.measuredOn?.mode !== "full";
      const canRepair = kind && typeof repair === "function" && !sampled && !state.refreshDeferred;
      if (openWarnings.has(warning.id) || (warning.level === 1 && !canRepair)) {
        const detail = element("div");
        detail.className = "understand-warning-detail";
        if (warning.message) detail.appendChild(element("p", warning.message));
        for (const line of evidenceLines(warning, column, state)) {
          const evidence = element("p", line);
          evidence.className = "understand-warning-evidence";
          detail.appendChild(evidence);
        }
        if ((!canRepair || kind === "duplicate") && warning.fix) detail.appendChild(element("p", warning.fix));
        if (kind && sampled) detail.appendChild(element("p", "Đo toàn bộ dữ liệu trước khi sửa."));
        row.appendChild(detail);
      }
      if (canRepair || receipt) {
        const sheet = state.sheetNames?.[table.tableId] || table.name;
        const target = ["date", "number", "variants"].includes(kind)
          ? `Sheet ${sheet} · cột ${column.name}`
          : `Sheet ${sheet} · bảng ${table.name}`;
        const targetLabel = element("p", target);
        targetLabel.className = "understand-repair-target";
        row.appendChild(targetLabel);
        let outcome = null;
        if (receipt) outcome = renderReceipt(row, receipt, state);
        if (canRepair && (!receipt || outcome === "remaining" || outcome === "needs_verification")) {
          const controls = kind === "date" ? (unprovenDate(warning)
              ? renderAssumedDateAction(state, table, warning, target)
              : renderDateAction(state, table, warning, target))
            : kind === "number_unproven" ? renderAssumedNumberAction(state, table, warning, target)
            : kind === "number" ? renderNumberAction(state, table, warning, target)
            : kind === "variants" ? renderVariantAction(state, table, warning, target)
            : renderDuplicateAction(state, table, warning, target);
          row.appendChild(controls);
        }
      }
      const advice = adviceFor(state, warning);
      if (advice) row.appendChild(adviceBlock(advice));
      return Boolean(receipt);
    }

    function renderGrainFix(table) {
      const wrap = element("div");
      wrap.className = "understand-grain-fix";
      wrap.appendChild(element("p", NO_GRAIN));
      if (!fixOpen.has(table.tableId)) {
        const button = element("button", "Sửa");
        button.type = "button";
        button.className = "button button-ghost understand-grain-fix-button";
        button.addEventListener("click", () => { fixOpen.add(table.tableId); render(); });
        wrap.appendChild(button);
        return wrap;
      }
      const selected = fixSelection.get(table.tableId) || new Set();
      fixSelection.set(table.tableId, selected);
      const choices = element("div");
      choices.className = "understand-grain-choices";
      for (const column of table.columns || []) {
        const label = element("label");
        label.className = "understand-grain-choice";
        const input = document.createElement("input");
        input.type = "checkbox";
        input.className = "understand-grain-input";
        input.value = column.name;
        input.checked = selected.has(column.name);
        input.addEventListener("change", () => {
          if (input.checked) selected.add(column.name);
          else selected.delete(column.name);
        });
        label.appendChild(input);
        label.appendChild(element("span", column.name));
        choices.appendChild(label);
      }
      wrap.appendChild(choices);
      const submit = element("button", "Sửa");
      submit.type = "button";
      submit.className = "button button-primary understand-grain-fix-button";
      submit.disabled = pending === "fix";
      submit.addEventListener("click", () => submitGrain(table, selected));
      wrap.appendChild(submit);
      return wrap;
    }

    async function submitGrain(table, selected) {
      const columns = (table.columns || []).filter(column => selected.has(column.name)).map(column => column.name);
      if (!columns.length || columns.length > 3) {
        localMessage = "Chọn từ một đến ba cột khác nhau.";
        render();
        return;
      }
      pending = "fix";
      render();
      try {
        if (typeof fixGrain === "function") await fixGrain(table.tableId, columns);
        localMessage = "";
        fixOpen.delete(table.tableId);
        selected.clear();
      } catch (error) {
        localMessage = error?.message || "Chưa sửa được khóa.";
      } finally {
        pending = null;
        render();
      }
    }

    function renderDetail(table, profile) {
      const wrap = element("div");
      wrap.className = "understand-detail";
      const grid = element("table");
      grid.className = "understand-detail-table";
      const head = element("thead");
      const headRow = element("tr");
      for (const label of DETAIL_HEADERS) {
        const cell = element("th", label);
        cell.setAttribute("scope", "col");
        headRow.appendChild(cell);
      }
      head.appendChild(headRow);
      grid.appendChild(head);
      const body = element("tbody");
      const profileTable = (profile?.tables || []).find(item => item.tableId === table.tableId);
      for (const column of profileTable?.columns || []) {
        const row = element("tr");
        const values = [column.name, COLUMN_KIND_LABELS[column.kind] || column.kind,
          column.empty, column.distinct, column.min, column.max];
        for (const value of values) {
          row.appendChild(element("td", value === null || value === undefined ? "" : value));
        }
        body.appendChild(row);
      }
      grid.appendChild(body);
      wrap.appendChild(grid);
      return wrap;
    }

    function renderColumns(table, model, state) {
      const list = element("div");
      list.className = "understand-columns";
      const warningMap = new Map(warningsOfTable(model, table).map(warning => [warning.id, warning]));
      const seenWarnings = new Set();
      const renderedReceipts = new Set();
      for (const column of table.columns || []) {
        const key = anchorKey(table.name, column.name);
        const candidate = receipts.get(key);
        const receipt = candidate && (candidate.phase || repairOutcome(candidate, model).kind !== "closed") ? candidate : null;
        const row = element("div");
        row.className = "understand-column";
        row.setAttribute("data-column", `${table.name}.${column.name}`);
        const name = element("span", column.name);
        name.className = "understand-column-name";
        row.appendChild(name);
        const meta = [COLUMN_KIND_LABELS[column.kind] || column.kind];
        if (column.suggestedKind) {
          meta.push(`→ nên là ${COLUMN_KIND_LABELS[column.suggestedKind] || column.suggestedKind}`);
        }
        if (column.summary) meta.push(column.summary);
        const metaNode = element("span", meta.join(" · "));
        metaNode.className = "understand-column-meta";
        row.appendChild(metaNode);
        for (const flag of column.flags || []) {
          if (!FLAG_LABELS[flag]) continue;
          const flagNode = element("span", FLAG_LABELS[flag]);
          flagNode.className = "understand-flag";
          row.appendChild(flagNode);
        }
        for (const warningId of column.warningIds || []) {
          const warning = warningMap.get(warningId);
          if (!warning || seenWarnings.has(warningId)) continue;
          if (renderWarning(row, state, table, column, warning)) {
            renderedReceipts.add(anchorKey(table.name, warning.column ?? ""));
          }
          seenWarnings.add(warningId);
        }
        if (receipt && !renderedReceipts.has(key)) {
          renderReceipt(row, receipt, state);
          renderedReceipts.add(key);
        }
        list.appendChild(row);
      }
      for (const warning of warningMap.values()) {
        if (warning.level !== 1 || seenWarnings.has(warning.id)) continue;
        const row = element("div");
        row.className = "understand-column";
        if (renderWarning(row, state, table, null, warning)) {
          renderedReceipts.add(anchorKey(table.name, warning.column ?? ""));
        }
        list.appendChild(row);
      }
      const tableReceipt = receipts.get(anchorKey(table.name, ""));
      if (tableReceipt && repairOutcome(tableReceipt, model).kind !== "closed" &&
          !renderedReceipts.has(anchorKey(table.name, ""))) {
        const row = element("div");
        row.className = "understand-column";
        renderReceipt(row, tableReceipt, state);
        list.appendChild(row);
      }
      return list;
    }

    function grainDisplay(table, model) {
      const duplicate = warningsOfTable(model, table)
        .some(warning => ["DQ_DUPLICATE_KEY", "DQ_DUPLICATE_ROW"].includes(warning.code));
      if (table.grain?.confidence !== "user" && duplicate) return "Ước lượng từ lần đo: " + grainText(table);
      return grainText(table);
    }

    function renderCard(table, model, state, count) {
      const card = element("section");
      card.className = "understand-card level-1";
      const head = element("button");
      head.type = "button";
      head.className = "understand-card-head";
      head.setAttribute("aria-expanded", String(expanded.has(table.tableId)));
      const name = element("span", table.name);
      name.className = "understand-card-name";
      head.appendChild(name);
      const kind = element("span", KIND_LABELS[table.kind] || table.kind);
      kind.className = "understand-card-kind";
      head.appendChild(kind);
      const badge = element("span", `${LEVEL_LABELS[1]}: ${count}`);
      badge.className = "understand-card-badge level-1";
      head.appendChild(badge);
      const size = element("span", `${table.rowCount} dòng · ${table.columnCount} cột`);
      size.className = "understand-card-meta";
      head.appendChild(size);
      const grain = element("span", grainDisplay(table, model));
      grain.className = "understand-card-grain";
      head.appendChild(grain);
      head.addEventListener("click", () => {
        if (expanded.has(table.tableId)) {
          expanded.delete(table.tableId);
          if (deleteReview?.tableId === table.tableId) {
            cancelProposalNow(deleteReview.proposal?.attemptId);
            deleteReview = null;
          }
        } else expanded.add(table.tableId);
        render();
      });
      card.appendChild(head);
      if (!expanded.has(table.tableId)) return card;
      const body = element("div");
      body.className = "understand-card-body";
      if (table.grain?.confidence === "unknown" && !state.refreshDeferred) body.appendChild(renderGrainFix(table));
      const segment = element("div");
      segment.className = "understand-seg";
      const listButton = element("button", "Danh sách cột");
      listButton.type = "button";
      listButton.className = "button button-ghost understand-detail-toggle";
      listButton.setAttribute("aria-pressed", String(!detailView.has(table.tableId)));
      listButton.addEventListener("click", () => { detailView.delete(table.tableId); render(); });
      const detailButton = element("button", "Thống kê chi tiết");
      detailButton.type = "button";
      detailButton.className = "button button-ghost understand-detail-toggle";
      detailButton.setAttribute("aria-pressed", String(detailView.has(table.tableId)));
      detailButton.addEventListener("click", () => {
        detailView.add(table.tableId);
        if (deleteReview?.tableId === table.tableId) {
          cancelProposalNow(deleteReview.proposal?.attemptId);
          deleteReview = null;
        }
        render();
      });
      segment.appendChild(listButton);
      segment.appendChild(detailButton);
      body.appendChild(segment);
      body.appendChild(detailView.has(table.tableId)
        ? renderDetail(table, state.dataProfile)
        : renderColumns(table, model, state));
      card.appendChild(body);
      return card;
    }

    function renderCards(model, state, unrepresented) {
      const container = get("assistant-understand-cards");
      container.replaceChildren();
      if (!model) return;
      for (const table of model.tables || []) {
        const count = warningsOfTable(model, table).filter(warning => warning.level === 1).length
          + (unrepresented.get(table.tableId) || 0);
        if (count) container.appendChild(renderCard(table, model, state, count));
      }
    }

    function openAccessQuestion() {
      accessAsked = true;
      get("assistant-quality-settings").open = true;
    }

    function renderAi(state, model) {
      const granted = state.valueAccess === "granted";
      get("assistant-quality-settings").hidden = !model;
      get("assistant-quality-settings-label").textContent = granted
        ? "Quyền đọc mẫu của AI · Đã cấp" : "Quyền đọc mẫu của AI · Chưa cấp";
      const question = get("assistant-quality-access-question");
      question.textContent = `Đã đọc xong ${model?.counts?.tables || 0} bảng. Cho phép AI đọc một phần giá trị dữ liệu không?`;
      question.hidden = Boolean(granted || !accessAsked || state.refreshDeferred);
      const disclosure = get("assistant-quality-access-disclosure");
      disclosure.textContent = ACCESS_DESCRIPTION;
      disclosure.hidden = question.hidden;
      const grant = get("assistant-quality-grant");
      grant.textContent = "Cho phép";
      grant.hidden = question.hidden;
      grant.disabled = pending !== null || revokePending || Boolean(state.busy);
      const revoke = get("assistant-quality-revoke");
      revoke.textContent = "Thu hồi quyền";
      revoke.hidden = !granted;
      revoke.disabled = revokePending || (repairAction !== "normalize" && (pending !== null || Boolean(state.busy)));
      const ask = get("assistant-quality-ask");
      ask.textContent = "Nhờ AI giải thích";
      ask.hidden = !question.hidden || Boolean(state.refreshDeferred);
      ask.disabled = pending !== null || revokePending || Boolean(state.busy) || !model;
      const sent = get("assistant-quality-sent");
      const box = get("assistant-quality-advice");
      box.replaceChildren();
      sent.textContent = "";
      if (pending === "ask") {
        sent.hidden = true;
        box.hidden = false;
        box.appendChild(element("p", ASKING));
        return;
      }
      const advice = granted && !adviceCleared && !state.refreshDeferred ? (localAdvice || state.qualityAdvice) : null;
      const repairSentRows = granted ? latestSentRows() : null;
      const sentDetails = granted ? advice?.sent : null;
      const sentRows = Number(sentDetails?.rows) || 0;
      const sentTables = sentDetails?.tables?.length || 0;
      sent.hidden = repairSentRows === null && !sentDetails;
      if (repairSentRows !== null) sent.textContent = `Đã gửi ${repairSentRows} dòng cho lượt xử lý.`;
      else if (sentDetails) sent.textContent = `Đã gửi ${sentRows} dòng từ ${sentTables} sheet.`;
      if (advice && Array.isArray(advice.items)) {
        box.hidden = false;
        const label = element("p", AI_LABEL);
        label.className = "understand-quality-advice-label";
        box.appendChild(label);
        if (advice.summary) {
          const summary = element("p", advice.summary);
          summary.className = "understand-quality-advice-summary";
          box.appendChild(summary);
        }
        return;
      }
      if (qualityError) {
        box.hidden = false;
        box.appendChild(element("p", ADVICE_MISSING));
      } else {
        box.hidden = true;
      }
    }

    function render() {
      const state = getState() || {};
      const model = state.dataModel || null;
      const modelVersion = model?.dataModelHash || model;
      const changedSession = context && context.sessionId !== state.sessionId;
      if (changedSession) {
        receipts.clear();
        confirmedKeys.clear();
        acknowledgedWarnings.clear();
        accessAsked = false;
        get("assistant-quality-settings").open = false;
        expanded.clear();
        detailView.clear();
        openWarnings.clear();
        fixOpen.clear();
        fixSelection.clear();
        precheck = null;
      }
      if (!context || changedSession || context.modelVersion !== modelVersion) {
        if (deleteReview?.proposal?.attemptId) cancelProposalNow(deleteReview.proposal.attemptId);
        deleteReview = null;
        precheck = null;
        dateFormats.clear();
        dateFormatCandidates.clear();
        context = {sessionId: state.sessionId, modelVersion};
      }
      context.tableContentHashes = state.tableContentHashes;
      if (model) {
        if (acknowledgedWarnings.size) {
          const warnings = new Map((model.warnings || []).map(warning => [warning.id, warning]));
          for (const [id, revision] of acknowledgedWarnings) {
            const current = warnings.get(id);
            if (!current || warningRevision(current) !== revision) acknowledgedWarnings.delete(id);
          }
        }
        for (const [key, entry] of confirmedKeys) {
          const table = (model.tables || []).find(item => item.name === entry.tableName);
          if (!table || !entry.keys.every(name =>
            (table.columns || []).some(column => column.name === name))) confirmedKeys.delete(key);
        }
      }
      for (const [key, receipt] of receipts) {
        if (receipt.phase) continue;
        if (state.qualityRepairPending && receipt.result?.status === "write_unknown") continue;
        if (pending === "remeasure" && receipt.result?.remeasured === false) continue;
        if (receipt.modelVersion && receipt.modelVersion !== modelVersion) receipts.delete(key);
        else if (!receipt.modelVersion && model && receipt.createdOnModel !== undefined
                 && receipt.createdOnModel !== modelVersion) receipts.delete(key);
      }
      if (state.qualityAdvice && state.qualityAdvice !== lastAdvice) {
        lastAdvice = state.qualityAdvice;
        localAdvice = null;
        adviceCleared = false;
      }
      renderMessage(state);
      const unrepresented = model ? unrepresentedRepairs(model) : new Map();
      renderAlerts(model, unrepresented, state);
      renderCards(model, state, unrepresented);
      renderAi(state, model);
    }

    function runAi(kind, callback, advice) {
      if (pending !== null || (getState() || {}).refreshDeferred || typeof callback !== "function") return Promise.resolve();
      pending = kind;
      qualityError = false;
      render();
      return (async () => {
        let ok = false;
        let result = null;
        try {
          result = await callback();
          ok = advice ? !!(result && result.qualityAdvice) : !!result;
        } catch {
          ok = false;
        } finally {
          pending = null;
          if (advice) {
            if (ok) {
              localAdvice = result.qualityAdvice;
              adviceCleared = false;
            } else {
              qualityError = true;
            }
          }
          if (kind === "grant" && ok) accessAsked = false;
          render();
        }
      })();
    }

    async function revokeValues() {
      const state = getState() || {};
      if (revokePending || typeof revokeAccess !== "function" || state.valueAccess !== "granted" ||
          (repairAction !== "normalize" && (pending !== null || state.busy))) return;
      revokePending = true;
      render();
      try {
        if (await revokeAccess() && (getState() || {}).sessionId === state.sessionId) {
          localAdvice = null;
          adviceCleared = true;
          accessAsked = false;
        }
      } catch (error) {
        localMessage = error?.message || "Chưa thu hồi được quyền.";
      } finally {
        revokePending = false;
        render();
      }
    }

    get("assistant-quality-grant").addEventListener("click", () => runAi("grant", grantAccess, false));
    get("assistant-quality-revoke").addEventListener("click", revokeValues);
    get("assistant-quality-ask").addEventListener("click", () => {
      if (pending !== null) return;
      if ((getState() || {}).valueAccess !== "granted") {
        openAccessQuestion();
        render();
        get("assistant-quality-grant").focus?.();
        return;
      }
      return runAi("ask", askAdvice, true);
    });
    get("assistant-understand-continue").addEventListener("click", () => {
      if (typeof onContinue === "function") onContinue();
    });
    render();
    return {render, openWarning(tableId, warningId) {
      if (warningId) openWarnings.add(warningId);
      render();
    }};
  }

  const api = {mount, keyQuestion, columnLetter, repairOutcome, anchorKey};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ReqwiseAssistantUnderstand = api;
})(typeof window !== "undefined" ? window : globalThis);
