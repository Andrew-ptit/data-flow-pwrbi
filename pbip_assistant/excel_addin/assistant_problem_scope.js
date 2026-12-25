/* Problem-scope step view (feature 007, T725): the first AI call, the
 * contextual relationship questions, the manual column pairs and the related
 * warnings. Pure view: reads getState(), writes through the injected
 * callbacks; no fetch, no Office, no token. */
(function (root) {
  "use strict";
  const DISCLOSURE = "Chỉ gửi đề bài và cấu trúc: tên bảng, tên cột, kiểu, số dòng, quan hệ đã đo. Không gửi giá trị ô.";
  const FALLBACK = "Chưa xác định được bảng và cột của bài toán.";
  const SINGLE_TABLE = "Bài toán này chỉ dùng một bảng, không cần nối.";
  const ANSWERED = "Bạn đã trả lời trong phiên này — không hỏi lại.";
  const RETRY = "Chưa ghi nhận được câu trả lời. Hãy thử lại.";
  const ANALYSE_LABEL = "Phân tích đề bài";
  const LEVEL_LABELS = {1: "Cần xử lý", 2: "Có thể làm lệch số liệu", 3: "Chỉ để biết"};
  const CARD_NAMES = {card_missing_link: "Thiếu mã", card_negative: "Số âm",
    card_zero: "Giá trị 0", card_blank_number: "Ô trống", card_formula: "Cách hiểu cột"};
  const CARD_OPTIONS = {
    card_missing_link: {drop: "Bỏ khỏi phép tính", na: "Gán vào N/A",
      keep_blank: "Giữ nguyên ô trống"},
    card_negative: {include: "Tính vào (số thuần)", exclude: "Loại ra (số gộp)",
      split: "Tách thành hai chỉ số"},
    card_zero: {keep: "Là giao dịch thật, giữ",
      exclude: "Là lỗi nhập, loại khỏi phép tính"},
    card_blank_number: {ignore: "Bỏ qua khi tính", zero: "Coi là 0", drop: "Bỏ dòng"},
    card_formula: {confirm: "Đúng, không áp cột tỷ lệ lần nữa", reject: "Không đúng"},
  };
  const BLANK_NOTE = "Hai phương án đầu cho cùng một tổng; chỉ khác ở trung bình và số đếm.";
  const AI_LABEL = "AI gợi ý · số do máy đo";
  const HEAD_LABEL = "Đo trên phần đầu của bảng";
  const DECISION_LABELS = {keep: "Để nguyên", other: "Khác",
    drop_rows: "Bỏ các dòng này khỏi phép tính", keep_rows: "Giữ lại",
    snapshot_yes: "Đúng, không cộng dồn qua các ngày", snapshot_no: "Không, là sự kiện"};
  const SCOPE_REASONS = {codex_unavailable: "Chưa dùng được AI trên máy này.",
    timeout: "AI không trả lời kịp.", codex_failed: "AI gặp lỗi hoặc đang bận.",
    invalid_response: "AI trả lời không đúng khuôn.",
    no_match: "AI không chỉ ra được bảng và cột nào có trong dữ liệu.",
    too_large: "Cấu trúc dữ liệu quá lớn để gửi."};

  // One shared label table for the problem-scope cards and the record view.
  function cardOptionLabel(kind, choice, formula) {
    if (kind === "card_formula" && choice === "confirm" && formula && formula.rateColumn) {
      return `Đúng, không áp ${formula.rateColumn} lần nữa`;
    }
    return (CARD_OPTIONS[kind] || {})[choice] || choice;
  }

  function percent(rate) {
    const value = Number(rate) * 100;
    if (!Number.isFinite(value)) return "0";
    return String(Math.round(value * 10) / 10);
  }

  function mount({document, getState, analyse, answer, measure, onChange, decide, retry, chooseScope, openWarning}) {
    if (!document || typeof getState !== "function") {
      throw new Error("Bước Đề bài cần document và getState.");
    }
    const get = id => document.getElementById(id);
    const element = (tag, text) => {
      const node = document.createElement(tag);
      if (text !== undefined) node.textContent = String(text);
      return node;
    };
    const control = (text, className, handler) => {
      const node = element("button", text);
      node.type = "button";
      node.className = className;
      node.addEventListener("click", handler);
      return node;
    };
    const intents = new Map();
    const acked = new Map();
    const open = new Set();
    const refusals = new Map();
    let sequence = 0;
    let analysing = false;
    let analysed = false;
    let analysedKey = "";
    const notes = new Map();
    const selected = new Set();
    let scopeFailure = null;

    const modelKey = model => model ? `${model.snapshotHash || ""}|${model.dataModelHash || ""}` : "";

    const tablesOf = state => (state.dataModel && state.dataModel.tables) || [];
    const tableOf = (state, tableId) => tablesOf(state).find(table => table.tableId === tableId) || null;
    const nameOf = (state, tableId) => (tableOf(state, tableId) || {}).name || tableId;
    const columnsOf = (state, tableId) => ((tableOf(state, tableId) || {}).columns || []).map(column => column.name);

    function where(state, tableId) {
      const table = tableOf(state, tableId);
      const measured = (table && table.measuredOn) || {};
      return measured.mode === "head" ? `ước lượng trên ${measured.rows} dòng đầu` : "trên toàn bộ dòng";
    }

    function missingRows(state, lookup, path) {
      const table = tableOf(state, lookup.fromTable);
      const measured = (table && table.measuredOn) || {};
      const rows = Number(measured.rows ?? (table ? table.rowCount : 0)) || 0;
      const rate = Number(path.matchRate);
      if (!Number.isFinite(rate)) return rows;
      return Math.max(0, Math.round(rows - rate * rows));
    }

    function evidence(state, lookup, path, ask) {
      const pct = percent(path.matchRate);
      const scope = where(state, lookup.fromTable);
      if (ask) {
        const confidence = path.confidence === "high" ? "cao" : "trung bình";
        return `Tin cậy ${confidence} · khớp ${pct}% ${scope} (${missingRows(state, lookup, path)} dòng không tìm thấy mã) · phía đích là khóa duy nhất.`;
      }
      return (path.hops || []).length > 1
        ? `Tin cậy cao · khớp ${pct}% ${scope} (tính cho cả chuỗi) · mỗi chặng đều đi về phía khóa duy nhất nên không nhân dòng.`
        : `Tin cậy cao · khớp ${pct}% ${scope} · phía đích là khóa duy nhất.`;
    }

    function chain(state, path) {
      const relationships = (state.dataModel && state.dataModel.relationships) || [];
      const parts = [];
      for (const hop of path.hops || []) {
        const relationship = relationships.find(item => item.id === hop);
        if (!relationship) continue;
        parts.push(`${nameOf(state, relationship.fromTable)}.${(relationship.fromColumns || []).join(" + ")}`
          + ` = ${nameOf(state, relationship.toTable)}.${(relationship.toColumns || []).join(" + ")}`);
      }
      return parts.join(" → ");
    }

    function viaSentence(state, lookup, path) {
      const via = (path.via || []).map(tableId => nameOf(state, tableId));
      if (!via.length) return "";
      return `${nameOf(state, lookup.fromTable)} và ${nameOf(state, lookup.toTable)} không có cột chung, `
        + `nên mình đi qua bảng trung gian ${via.join(" và ")}.`;
    }

    function paragraph(text, className) {
      const node = element("p", text);
      node.className = className;
      return node;
    }

    function warningItems(scope, model) {
      const byId = new Map(((model && model.warnings) || []).map(warning => [warning.id, warning]));
      const items = [];
      for (const extra of scope.extraWarnings || []) {
        items.push({level: Number(extra.level) || 1, message: extra.message || "", fix: ""});
      }
      for (const id of scope.warnings || []) {
        const warning = byId.get(id);
        if (warning) items.push({level: Number(warning.level) || 3, message: warning.message || "", fix: warning.fix || ""});
      }
      return items
        .map((item, index) => ({...item, index}))
        .sort((left, right) => left.level - right.level || left.index - right.index)
        .map(({level, message, fix}) => ({level, message, fix}));
    }

    function refusalText(reason, lookup, toColumn) {
      const state = getState() || {};
      if (reason === "target_not_unique") {
        return `${nameOf(state, lookup.toTable)}.${toColumn} không phải khóa duy nhất, nối sẽ nhân dòng.`;
      }
      if (reason === "no_overlap") return "Khớp 0%, không có giá trị chung.";
      if (reason === "unmeasured") return "Chưa đo được cặp cột này trong giới hạn tính toán.";
      return RETRY;
    }

    function reasonOf(error) {
      if (!error) return null;
      const code = error.reason || error.code;
      return ["target_not_unique", "no_overlap", "unmeasured"].includes(code) ? code : null;
    }

    function answerFor(lookup) {
      const intent = intents.get(lookup.key);
      if (intent && intent.seq > (acked.get(lookup.key) || 0)) return intent.answer;
      return lookup.answer;
    }

    function submit(key, value) {
      const existing = intents.get(key);
      if (existing && JSON.stringify(existing.answer) === JSON.stringify(value)) return Promise.resolve();
      sequence += 1;
      const entry = {seq: sequence, answer: value};
      intents.set(key, entry);
      refusals.delete(key);
      open.delete(key);
      render();
      if (typeof answer !== "function") return Promise.resolve();
      return Promise.resolve(answer(key, value)).then(
        () => settle(key, entry.seq, null),
        error => settle(key, entry.seq, error));
    }

    function settle(key, seq, error) {
      const current = intents.get(key);
      if (!current || current.seq !== seq) { render(); return; }
      if (error) {
        intents.delete(key);
        // The manual picker previews the pair first; an answer error here is a
        // refusal without a usable reason, so never invent one.
        refusals.set(key, reasonOf(error) ? RETRY : (error.message || RETRY));
      } else {
        acked.set(key, seq);
      }
      render();
    }

    async function submitManual(lookup, fromColumn, toColumn) {
      if (typeof measure !== "function" || typeof answer !== "function") return;
      if (!fromColumn || !toColumn) return;
      refusals.delete(lookup.key);
      render();
      let measured = null;
      try {
        measured = await measure(lookup.fromTable, fromColumn, lookup.toTable, toColumn);
      } catch (error) {
        refusals.set(lookup.key, refusalText(reasonOf(error), lookup, toColumn));
        render();
        return;
      }
      if (!measured) {
        refusals.set(lookup.key, RETRY);
        render();
        return;
      }
      if (measured.reason) {
        refusals.set(lookup.key, refusalText(measured.reason, lookup, toColumn));
        render();
        return;
      }
      submit(lookup.key, {kind: "manual", fromColumn, toColumn});
    }

    function manualBody(state, lookup) {
      const wrap = element("div");
      wrap.className = "flow-scope-manual";
      const selects = {};
      for (const [side, tableId] of [["from", lookup.fromTable], ["to", lookup.toTable]]) {
        const label = element("label", nameOf(state, tableId));
        const select = element("select");
        select.setAttribute("aria-label", nameOf(state, tableId));
        for (const column of columnsOf(state, tableId)) {
          const option = element("option", column);
          option.value = column;
          select.appendChild(option);
        }
        label.appendChild(select);
        wrap.appendChild(label);
        selects[side] = select;
      }
      const actions = element("div");
      actions.className = "flow-scope-actions";
      actions.appendChild(control("Đúng", "button button-primary",
        () => submitManual(lookup, selects.from.value, selects.to.value)));
      actions.appendChild(control("Không cần nối", "button button-ghost",
        () => submit(lookup.key, {kind: "none"})));
      wrap.appendChild(actions);
      const refusal = refusals.get(lookup.key);
      if (refusal) wrap.appendChild(paragraph(refusal, "flow-scope-refusal"));
      return wrap;
    }

    function pathRows(state, lookup) {
      const rows = [];
      for (const path of lookup.paths || []) {
        const row = element("div");
        row.className = "flow-scope-path";
        if ((path.hops || []).length) row.appendChild(paragraph(chain(state, path), "flow-scope-chain"));
        const via = viaSentence(state, lookup, path);
        if (via) row.appendChild(paragraph(via, "flow-scope-chain"));
        row.appendChild(paragraph(evidence(state, lookup, path, false), "flow-scope-evidence"));
        row.appendChild(control("Chọn đường này", "button button-primary",
          () => submit(lookup.key, {kind: "path", pathId: path.pathId})));
        rows.push(row);
      }
      return rows;
    }

    function actionRow(labels) {
      const actions = element("div");
      actions.className = "flow-scope-actions";
      for (const [label, handler] of labels) {
        actions.appendChild(control(label, "button button-ghost", handler));
      }
      return actions;
    }

    function renderAnswered(state, lookup, value) {
      const from = nameOf(state, lookup.fromTable);
      const to = nameOf(state, lookup.toTable);
      const section = element("section");
      section.className = "flow-scope-join";
      section.setAttribute("data-key", lookup.key);
      const sentence = value.kind === "none" ? "Không cần nối."
        : value.kind === "manual" ? `Mình sẽ nối ${from}.${value.fromColumn} với ${to}.${value.toColumn}.`
          : `Mình sẽ nối ${from} với ${to}.`;
      section.appendChild(paragraph(sentence, "flow-scope-sentence"));
      let path = null;
      if (value.kind === "path") {
        path = (lookup.paths || []).find(item => item.pathId === value.pathId) || (lookup.paths || [])[0] || null;
      }
      if (path) {
        section.appendChild(paragraph(evidence(state, lookup, path, false), "flow-scope-evidence"));
        const via = viaSentence(state, lookup, path);
        if (via) section.appendChild(paragraph(via, "flow-scope-chain"));
        if ((path.hops || []).length > 1) section.appendChild(paragraph(chain(state, path), "flow-scope-chain"));
      }
      if (value.kind === "path" && value.by === "user") {
        section.appendChild(paragraph(ANSWERED, "flow-scope-answered"));
      }
      const reopen = (lookup.paths || []).length > 1 ? "Chọn đường khác" : "Sửa";
      section.appendChild(actionRow([
        [reopen, () => { open.add(lookup.key); render(); if (typeof onChange === "function") onChange(); }],
        ["Chọn cột khác", () => { open.add(lookup.key); render(); if (typeof onChange === "function") onChange(); }],
        ["Không cần nối", () => submit(lookup.key, {kind: "none"})],
      ]));
      if (open.has(lookup.key)) {
        for (const row of pathRows(state, lookup)) section.appendChild(row);
        section.appendChild(manualBody(state, lookup));
      }
      return section;
    }

    function renderAsk(state, scope, lookup) {
      const from = nameOf(state, lookup.fromTable);
      const to = nameOf(state, lookup.toTable);
      const section = element("section");
      section.className = "flow-scope-join";
      section.setAttribute("data-key", lookup.key);
      section.appendChild(paragraph(`Để ${scope.metric || scope.prompt}, mình nối ${from} với ${to}. Đúng không?`,
        "flow-scope-sentence"));
      const path = (lookup.paths || [])[0] || null;
      if (path) section.appendChild(paragraph(evidence(state, lookup, path, true), "flow-scope-evidence"));
      section.appendChild(actionRow([
        ["Đúng", () => path && submit(lookup.key, {kind: "path", pathId: path.pathId})],
        ["Sai, chọn cột khác", () => { open.add(lookup.key); render(); if (typeof onChange === "function") onChange(); }],
        ["Không cần nối", () => submit(lookup.key, {kind: "none"})],
      ]));
      if (open.has(lookup.key)) section.appendChild(manualBody(state, lookup));
      return section;
    }

    function renderChoose(state, lookup) {
      const from = nameOf(state, lookup.fromTable);
      const to = nameOf(state, lookup.toTable);
      const section = element("section");
      section.className = "flow-scope-join";
      section.setAttribute("data-key", lookup.key);
      section.appendChild(paragraph(`Có ${(lookup.paths || []).length} đường nối ${from} với ${to}, `
        + "mỗi đường cho một bảng số khác nhau.", "flow-scope-sentence"));
      for (const row of pathRows(state, lookup)) section.appendChild(row);
      section.appendChild(actionRow([
        ["Chọn cột khác", () => { open.add(lookup.key); render(); if (typeof onChange === "function") onChange(); }],
        ["Không cần nối", () => submit(lookup.key, {kind: "none"})],
      ]));
      if (open.has(lookup.key)) section.appendChild(manualBody(state, lookup));
      return section;
    }

    function renderManual(state, lookup) {
      const from = nameOf(state, lookup.fromTable);
      const to = nameOf(state, lookup.toTable);
      const section = element("section");
      section.className = "flow-scope-join";
      section.setAttribute("data-key", lookup.key);
      section.appendChild(paragraph(`Chưa tìm được quan hệ giữa ${from} và ${to}. Chọn cột để nối:`,
        "flow-scope-sentence"));
      section.appendChild(manualBody(state, lookup));
      return section;
    }

    function renderJoin(state, scope, lookup) {
      const value = answerFor(lookup);
      if (value && typeof value === "object" && typeof value.kind === "string") {
        return renderAnswered(state, lookup, value);
      }
      if (lookup.state === "choose") return renderChoose(state, lookup);
      if (lookup.state === "ask") return renderAsk(state, scope, lookup);
      return renderManual(state, lookup);
    }

    function warningOf(state, item) {
      return ((state.dataModel || {}).warnings || []).find(warning =>
        warning.tableId === item.tableId && warning.code === item.code
        && (warning.column ?? "") === (item.column ?? "")) || null;
    }

    function decisionMessage(state, item) {
      const warning = warningOf(state, item);
      return (warning && warning.message) || `${item.tableName || ""}.${item.column || ""}`;
    }

    function adviceFor(state, item) {
      if (state.valueAccess !== "granted") return null;
      const warning = warningOf(state, item);
      const advice = (state.qualityAdvice || {}).items || [];
      return advice.find(entry => entry.findingId === (warning && warning.sourceFindingId)) || null;
    }

    const isCard = item => String(item.kind || "").startsWith("card_");

    function cardTitle(item) {
      if (item.kind === "card_negative") return `Số âm trong ${item.tableName || ""}`;
      if (item.kind === "card_formula") return `Cách hiểu cột ${item.column || ""}`;
      if (item.kind === "card_zero") return `Giá trị 0 ở ${item.column || ""}`;
      if (item.kind === "card_blank_number") return `Ô trống ở ${item.column || ""}`;
      return `Thiếu mã ${item.column || ""}`;
    }

    function cardEvidence(item) {
      let text = `${item.rows} dòng`;
      for (const measure of item.measures || []) text += ` · ${measure.column}: ${measure.total}`;
      for (const overlap of item.overlaps || []) {
        text += ` · ${overlap.rows} dòng cũng thuộc thẻ ${CARD_NAMES[overlap.kind] || overlap.kind}`;
      }
      return text;
    }

    function formulaSentence(item) {
      const formula = item.formula || {};
      const factors = formula.factors || [];
      const minus = formula.minus ? ` − ${formula.minus}` : "";
      return `${formula.result} = ${factors[0]} × ${factors[1]}${minus} đúng trên `
        + `${formula.holds}/${formula.of} dòng; ${formula.rateColumn} khác 0 ở `
        + `${formula.rateNonZero} dòng và không tham gia.`;
    }

    function optionLabel(item, option) {
      return cardOptionLabel(item.kind, option.id, item.formula);
    }

    function optionEvidence(option) {
      let text = `${option.rows} dòng`;
      for (const measure of option.measures || []) text += ` · ${measure.column}: ${measure.total}`;
      if (option.nonNull !== undefined) text += ` · ${option.nonNull} ô có giá trị`;
      for (const part of option.parts || []) {
        text += ` · ${part.label === "nonNegative" ? "phần không âm" : "phần âm"}`;
        text += ` ${part.column}: ${part.total}`;
      }
      return text;
    }

    function renderCard(state, item) {
      const section = element("section");
      section.className = "flow-scope-decision flow-scope-card";
      section.setAttribute("data-key", item.key);
      section.appendChild(paragraph(cardTitle(item), "flow-scope-sentence"));
      if (item.kind === "card_formula") section.appendChild(paragraph(formulaSentence(item),
        "flow-scope-evidence"));
      section.appendChild(paragraph(cardEvidence(item), "flow-scope-evidence"));
      if (item.origin === "ai") section.appendChild(paragraph(AI_LABEL, "flow-scope-badge"));
      if (item.measuredOn === "head") section.appendChild(paragraph(HEAD_LABEL, "flow-scope-badge"));
      const actions = element("div");
      actions.className = "flow-scope-actions";
      const options = item.kind === "card_formula"
        ? (item.choices || []).filter(id => id !== "other").map(id => ({id}))
        : (item.options || []);
      for (const option of options) {
        const chosen = item.choice === option.id;
        const node = control(`${optionLabel(item, option)}${chosen ? " ✓" : ""}`,
          `button ${chosen ? "button-primary" : "button-ghost"}`, () => {
            if (typeof decide === "function") decide(item.key, option.id, null);
          });
        actions.appendChild(node);
        if (option.rows !== undefined) {
          actions.appendChild(paragraph(optionEvidence(option), "flow-scope-option"));
        }
      }
      if (item.kind === "card_blank_number") actions.appendChild(paragraph(BLANK_NOTE,
        "flow-scope-note"));
      section.appendChild(actions);
      const other = element("div");
      other.className = "flow-scope-other";
      const input = element("input");
      input.type = "text";
      input.maxLength = 300;
      input.value = notes.get(item.key) || "";
      input.setAttribute("aria-label", "Ghi chú cho lựa chọn Khác");
      input.addEventListener("input", () => notes.set(item.key, input.value));
      other.appendChild(input);
      other.appendChild(control("Khác", "button button-ghost", () => {
        if (typeof decide === "function") decide(item.key, "other",
          (notes.get(item.key) || "").slice(0, 300));
      }));
      section.appendChild(other);
      return section;
    }

    function renderDecision(state, item) {
      if (isCard(item)) return renderCard(state, item);
      const section = element("section");
      section.className = "flow-scope-decision";
      section.setAttribute("data-key", item.key);
      section.appendChild(paragraph(decisionMessage(state, item), "flow-scope-sentence"));
      const advice = adviceFor(state, item);
      if (advice) section.appendChild(paragraph(
        `AI · chưa kiểm chứng: ${advice.suggestion || advice.explanation || ""}`,
        "flow-scope-evidence"));
      const actions = element("div");
      actions.className = "flow-scope-actions";
      for (const choice of item.choices || []) {
        if (choice === "other") continue;
        const label = DECISION_LABELS[choice] || choice;
        const node = control(`${label}${item.choice === choice ? " ✓" : ""}`,
          `button ${item.choice === choice ? "button-primary" : "button-ghost"}`, () => {
            if (typeof decide === "function") decide(item.key, choice, null);
          });
        actions.appendChild(node);
      }
      section.appendChild(actions);
      const other = element("div");
      other.className = "flow-scope-other";
      const input = element("input");
      input.type = "text";
      input.maxLength = 300;
      input.value = notes.get(item.key) || "";
      input.setAttribute("aria-label", "Ghi chú cho lựa chọn Khác");
      input.addEventListener("input", () => notes.set(item.key, input.value));
      const submit = control("Khác", "button button-ghost", () => {
        if (typeof decide === "function") decide(item.key, "other", (notes.get(item.key) || "").slice(0, 300));
      });
      other.appendChild(input);
      other.appendChild(submit);
      section.appendChild(other);
      if (item.writable && ["date_proven", "date_unproven", "number_proven",
          "number_unproven", "duplicate"].includes(item.kind)) {
        section.appendChild(control("Mở cảnh báo để sửa", "button button-ghost",
          () => { if (typeof openWarning === "function") openWarning(item); }));
      }
      return section;
    }

    function renderDecisions(state, container) {
      const decisions = state.decisions || [];
      if (!decisions.length) return;
      for (const item of decisions) container.appendChild(renderDecision(state, item));
      const missing = decisions.filter(item => item.choice === null).length;
      if (missing) container.appendChild(paragraph(
        decisions.some(isCard) ? `Còn ${missing} thẻ chưa quyết.`
          : `Còn ${missing} lỗi cần quyết trước khi lập kế hoạch.`, "flow-scope-lock"));
    }

    function renderManualScope(state, container) {
      const block = element("div");
      block.className = "flow-scope-picker";
      const count = element("p");
      count.className = "flow-scope-count";
      const refresh = () => { count.textContent = `Đã chọn ${selected.size}/40 cột`; };
      for (const table of tablesOf(state)) {
        const tableLabel = element("label");
        tableLabel.className = "flow-scope-table";
        const tableInput = element("input");
        tableInput.type = "checkbox";
        tableInput.checked = [...selected].some(value => value.startsWith(table.name + " "));
        tableLabel.appendChild(tableInput);
        tableLabel.appendChild(element("span", table.name));
        block.appendChild(tableLabel);
        const columns = element("div");
        columns.className = "flow-scope-columns";
        columns.hidden = !tableInput.checked;
        tableInput.addEventListener("change", () => {
          for (const value of [...selected]) {
            if (value.startsWith(table.name + " ")) selected.delete(value);
          }
          if (tableInput.checked) selected.add(table.name + " " + table.columns[0].name);
          columns.hidden = !tableInput.checked;
          refresh();
          render();
        });
        for (const column of table.columns || []) {
          const label = element("label");
          const input = element("input");
          input.type = "checkbox";
          input.value = table.name + " " + column.name;
          input.checked = selected.has(input.value);
          input.addEventListener("change", () => {
            if (input.checked) selected.add(input.value); else selected.delete(input.value);
            refresh();
            render();
          });
          label.appendChild(input);
          label.appendChild(element("span", column.name));
          columns.appendChild(label);
        }
        block.appendChild(columns);
      }
      refresh();
      block.appendChild(count);
      const use = control("Dùng lựa chọn này", "button button-primary", () => {
        const uses = [...selected].slice(0, 40).map(value => {
          const [table, column] = value.split(" ");
          return {table, column};
        });
        if (uses.length && uses.length <= 40 && typeof chooseScope === "function") {
          chooseScope(String(state.prompt || ""), uses);
        }
      });
      use.disabled = selected.size === 0 || selected.size > 40;
      block.appendChild(use);
      container.appendChild(block);
    }

    function render() {
      const state = getState() || {};
      const disclosure = get("flow-scope-disclosure");
      if (disclosure) {
        disclosure.textContent = DISCLOSURE;
        disclosure.hidden = false;
      }
      const analyseButton = get("flow-scope-button");
      if (analyseButton) {
        analyseButton.textContent = ANALYSE_LABEL;
        analyseButton.disabled = Boolean(state.busy) || analysing || (!state.dataModel && !state.sampledAfterRepair)
          || !String(state.prompt || "").trim();
      }
      const container = get("flow-scope");
      if (!container) return;
      if (analysed && modelKey(state.dataModel) !== analysedKey) analysed = false;
      container.replaceChildren();
      const scope = state.problemScope || null;
      if (!scope) {
        if (state.postRepairOutcome) {
          const outcome = state.postRepairOutcome;
          container.appendChild(paragraph([outcome.headline, ...outcome.details].join(". "), "flow-scope-message"));
        }
        const reason = state.scopeFailure || scopeFailure;
        if (reason) {
          container.appendChild(paragraph(SCOPE_REASONS[reason] || FALLBACK, "flow-scope-message"));
          container.appendChild(control("Thử lại", "button button-ghost", () => {
            scopeFailure = null;
            if (typeof retry === "function") retry();
          }));
        } else if (analysed) {
          container.appendChild(paragraph(FALLBACK, "flow-scope-message"));
        }
        if (state.dataModel) renderManualScope(state, container);
        return;
      }
      renderDecisions(state, container);
      const items = warningItems(scope, state.dataModel);
      if (items.length) {
        const block = element("div");
        block.className = "flow-scope-warnings";
        for (const item of items) {
          const node = paragraph(`${LEVEL_LABELS[item.level] || `Mức ${item.level}`} · ${item.message}`
            + (item.fix ? ` ${item.fix}` : ""), `flow-scope-warning level-${item.level}`);
          block.appendChild(node);
        }
        container.appendChild(block);
      }
      const tableIds = new Set((scope.uses || []).map(use => use.tableId));
      if (tableIds.size <= 1) {
        container.appendChild(paragraph(SINGLE_TABLE, "flow-scope-message"));
        return;
      }
      for (const lookup of scope.joins || []) container.appendChild(renderJoin(state, scope, lookup));
    }

    async function runAnalyse() {
      if (analysing || typeof analyse !== "function") return;
      analysing = true;
      intents.clear();
      acked.clear();
      open.clear();
      refusals.clear();
      render();
      let result = null;
      try {
        result = await analyse();
      } catch {
        result = null;
      }
      analysing = false;
      // A dropped call (another flow action holds the slot) leaves the step as it
      // was; a real attempt without a scope shows the fallback sentence (UD25).
      if (result !== undefined) {
        analysed = true;
        analysedKey = modelKey((getState() || {}).dataModel);
      }
      render();
    }

    const analyseButton = get("flow-scope-button");
    if (analyseButton) analyseButton.addEventListener("click", () => runAnalyse());
    render();
    return {render};
  }

  const api = {mount, CARD_NAMES, CARD_OPTIONS, cardOptionLabel};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ReqwiseAssistantProblemScope = api;
})(typeof window !== "undefined" ? window : globalThis);
