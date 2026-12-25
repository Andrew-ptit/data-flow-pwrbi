/* One assistant journey: 1. Nguồn → 2. Hiểu dữ liệu → 3. Đề bài (feature 004).
 * A verified source enables the understand step; the understand step being
 * ready (a modelView exists) is the gate to Đề bài. */
(function (root) {
  "use strict";
  function mount({document, selectWorkbook, scanWorkbook, onUnderstand, showProblem = () => {},
    canShowProblem = () => true, invalidateBusiness = () => {},
    onStepChange = () => {}, onBusyChange = () => {}, restartSession, canRestartAfterPartial = false, onBrowse, onImported = () => {},
    folderEnabled = true}) {
    const get = id => document.getElementById(id);
    const externalBrowser = typeof onBrowse === "function";
    const canMeasure = typeof onUnderstand === "function";
    let step = "source", busy = false, canUnderstand = false, understandReady = false, blocked = false, scanFailed = false;
    let measureFailed = false;
    let renderedStep = null, canRestart = false, browsing = false, preferFolder = false;
    let sourceProgressMessage = "";
    const progress = value => {
      const message = typeof value === "string" ? value : value?.message || "Đang xử lý…";
      if (!browsing) get("assistant-source-message").textContent = message;
      get("assistant-understand-message").textContent = message;
    };
    function setSourceProgress(message) {
      get("assistant-source-progress").hidden = !message;
      const status = get("assistant-source-message");
      if (message) {
        sourceProgressMessage = typeof message === "string" ? message : message.message;
        status.textContent = sourceProgressMessage;
      } else {
        if (status.textContent === sourceProgressMessage) status.textContent = "";
        sourceProgressMessage = "";
      }
    }
    function setUnderstandProgress(message) {
      const status = get("assistant-understand-status");
      status.textContent = typeof message === "string" ? message : message?.message || "";
      status.hidden = !message;
      get("assistant-understand-progress").hidden = !message;
    }
    function setWorkbookSummary(value) {
      get("assistant-workbook-summary").textContent = `${value?.name || "Workbook"} · ${value?.hasData ? "Có dữ liệu trong workbook" : "Chưa có dữ liệu"}`;
    }
    function openMeasuredProblem() {
      if (step !== "understand" || !problemReady()) return;
      step = "problem";
      progress("");
      render();
    }
    const element = (tag, text) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; return node; };
    const problemReady = () => understandReady && !busy && !blocked && canShowProblem();
    function updateProblemNavigation() {
      const ready = problemReady();
      get("assistant-step-problem").disabled = !ready;
      get("assistant-understand-continue").disabled = !ready || !canMeasure;
    }
    function render() {
      onBusyChange(busy);
      document.body?.classList?.toggle?.("assistant-source-entry", step === "source");
      get("assistant-source-choice").hidden = step !== "source";
      get("assistant-source-feedback").hidden = step === "problem";
      get("assistant-understand-section").hidden = step !== "understand";
      get("assistant-understand-retry").hidden = !measureFailed || step !== "understand";
      get("assistant-step-source").disabled = busy;
      get("assistant-step-understand").disabled = busy || !canUnderstand || blocked;
      updateProblemNavigation();
      for (const id of ["assistant-choose-workbook", "assistant-add-source"]) get(id).disabled = busy || blocked || browsing;
      get("assistant-choose-folder").disabled = busy || blocked || browsing || !folderEnabled;
      if (step === "source" && !folderEnabled)
        get("assistant-source-message").textContent = "Bản coordinator này chưa hỗ trợ đọc dữ liệu từ thư mục. Hãy cập nhật coordinator.";
      get("assistant-add-source").hidden = step === "source";
      get("assistant-retry-scan").hidden = !scanFailed;
      get("assistant-retry-scan").disabled = busy || blocked;
      get("assistant-new-session").hidden = !canRestart;
      get("assistant-new-session").disabled = busy || blocked && !canRestartAfterPartial;
      get("assistant-understand-back").disabled = busy;
      get("assistant-understand-retry").disabled = busy || blocked;
      get("flow-source-title").textContent = step === "source" ? "Bạn muốn lấy dữ liệu từ đâu?"
        : step === "understand" ? "Dữ liệu của bạn trông như thế nào?" : "Đề bài";
      get("assistant-step-source").setAttribute("aria-current", step === "source" ? "step" : "false");
      get("assistant-step-understand").setAttribute("aria-current", step === "understand" ? "step" : "false");
      get("assistant-step-problem").setAttribute("aria-current", step === "problem" ? "step" : "false");
      if (renderedStep !== step) { renderedStep = step; onStepChange(step); }
    }
    async function run(action) {
      if (busy || blocked) return;
      busy = true; progress("Đang xử lý…"); render();
      try { await action(); }
      catch (error) {
        canRestart = typeof restartSession === "function" && (["DP_POINT_EXPIRED", "DP_RESTORE_CONFLICT", "DP_BINDING_REQUIRED", "DP_SOURCE_STALE", "DP_REVIEW_STALE"].includes(error.code)
          || canRestartAfterPartial && error.code === "DP_PARTIAL_UNKNOWN");
        if (error.code === "DP_PARTIAL_UNKNOWN" || error.status === "partial_unknown") { blocked = true; canUnderstand = false; understandReady = false; }
        const message = error.code === "DP_NO_TABULAR_SOURCES"
          ? "Không tìm thấy dữ liệu dạng bảng trong workbook. Hãy thêm dữ liệu rồi thử lại."
          : error.message || "Không thể hoàn tất.";
        progress(`${message}${blocked ? (canRestartAfterPartial
          ? " Kiểm tra các sheet hiện có rồi bắt đầu phiên mới; không đọc lại tự động."
          : " Thao tác có thể đã ghi một phần. Kiểm tra workbook và trạng thái phục hồi; không đọc lại tự động.") : ""}`);
      }
      finally { busy = false; render(); }
    }
    function dirty() {
      canUnderstand = false; understandReady = false; measureFailed = false;
      invalidateBusiness();
    }
    async function scan(report) {
      report("Đang đọc lại nguồn…");
      const result = await scanWorkbook({onProgress: report});
      const state = result?.state || result;
      if (!state?.sourceHash || !state.sources?.length) throw new Error("Chưa xác minh được dữ liệu trên toàn bộ sheet. Hãy kiểm tra rồi đọc lại nguồn.");
      canUnderstand = true; scanFailed = false;
      report(`Đã đọc lại ${state.sources.length} nguồn. Đang đo cấu trúc dữ liệu…`);
      return state;
    }
    async function measure() {
      if (!canMeasure || !canUnderstand) return;
      progress("Đang đo cấu trúc dữ liệu…");
      setSourceProgress("Đang đo cấu trúc dữ liệu…");
      try {
        const result = await onUnderstand(progress);
        if (!result?.modelView) throw new Error("Chưa đo được cấu trúc dữ liệu. Hãy đọc lại nguồn.");
        understandReady = true; measureFailed = false;
        progress("");
        return result;
      } catch (error) {
        understandReady = false; measureFailed = true;
        if (error.code !== "AF_UNDERSTAND_LIMIT" && error.code !== "REQUEST_LIMIT") {
          progress(`${error.message || "Chưa đo được cấu trúc dữ liệu."} Bấm Đo lại hoặc Về Nguồn.`);
        }
        throw error;
      } finally {
        setSourceProgress(null);
      }
    }
    async function readSource({advance = false, automatic = false} = {}) {
      const superseded = () => automatic && preferFolder;
      if (superseded()) return;
      try {
        const showScan = step === "understand" ? setUnderstandProgress : setSourceProgress;
        const report = message => { if (!superseded()) showScan(message); };
        report("Đang quét các sheet trong workbook…");
        try { await scan(report); }
        catch (error) {
          if (superseded()) return;
          canUnderstand = false; scanFailed = true; render(); throw error;
        }
        render();
        if (advance && canUnderstand && !superseded()) {
          invalidateBusiness();
          try { await measure(); step = "understand"; }
          catch (error) { step = "understand"; render(); throw error; }
          render();
        }
      } finally {
        if (!superseded()) {
          setSourceProgress(null);
          setUnderstandProgress(null);
        }
      }
    }
    get("assistant-new-session").addEventListener("click", () => {
      if (canRestartAfterPartial && canRestart && !busy) blocked = false;
      return run(async () => {
        if (!canRestart || typeof restartSession !== "function") return;
        await restartSession();
        canUnderstand = false; understandReady = false; scanFailed = false; canRestart = false;
        measureFailed = false; step = "source";
        invalidateBusiness(); progress("Đã bắt đầu phiên mới. Chọn nguồn để tiếp tục.");
      });
    });
    async function browseSource(options) {
      if (busy || blocked || browsing || !externalBrowser || !folderEnabled) return;
      preferFolder = true; browsing = true; render();
      setSourceProgress(null);
      try { await onBrowse(options); }
      finally { browsing = false; render(); }
    }
    get("assistant-choose-folder").addEventListener("click", () => browseSource());
    get("assistant-choose-workbook").addEventListener("click", () => run(async () => {
      if (selectWorkbook && !await selectWorkbook()) { progress("Workbook chưa có dữ liệu phù hợp để đọc. Hãy thêm dữ liệu rồi thử lại."); return; }
      await readSource({advance: true});
    }));
    get("assistant-retry-scan").addEventListener("click", () => run(() => readSource({advance: true})));
    function addSource() { if (!busy && !blocked) { step = "source"; render(); } }
    get("assistant-add-source").addEventListener("click", () => {
      if (busy || blocked) return;
      addSource();
      return browseSource({reopen: true});
    });
    get("assistant-step-source").addEventListener("click", addSource);
    get("assistant-step-understand").addEventListener("click", () => {
      if (busy || !canUnderstand || blocked) return;
      return run(async () => {
        try { await measure(); step = "understand"; }
        catch (error) { step = "understand"; render(); throw error; }
      });
    });
    get("assistant-step-problem").addEventListener("click", () => stepToProblem());
    get("assistant-understand-continue").addEventListener("click", () => stepToProblem());
    get("assistant-understand-retry").addEventListener("click", () => run(() => readSource({advance: true})));
    get("assistant-understand-back").addEventListener("click", () => {
      if (busy || blocked) return;
      step = "source"; measureFailed = false; render();
    });
    function stepToProblem() {
      if (step === "problem" || !problemReady()) return;
      return run(async () => {
        step = "understand";
        progress("");
        setUnderstandProgress("Đang đọc lại dữ liệu trong Excel…");
        render();
        try {
          await showProblem(setUnderstandProgress);
          step = "problem";
          progress("");
        } catch (error) {
          understandReady = false;
          measureFailed = true;
          throw error;
        } finally {
          setUnderstandProgress(null);
        }
      });
    }
    render();
    return {addSource, state: () => ({step, busy, blocked, canUnderstand, understandReady, scanFailed, measureFailed}),
      setBusy(value) { busy = Boolean(value); render(); },
      invalidate: dirty,
      imported() { dirty(); return run(() => readSource({advance: true})); },
      readSource,
      stepToProblem,
      openMeasuredProblem,
      setSourceProgress,
      setUnderstandProgress,
      updateProblemNavigation,
      setWorkbookSummary,
      updateWorkbook(value) {
        step = "source"; canUnderstand = false; understandReady = false; scanFailed = false; blocked = false;
        measureFailed = false;
        setWorkbookSummary(value);
        render();
      }};
  }
  const api = {mount};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ReqwiseAssistantEntry = api;
})(typeof window !== "undefined" ? window : globalThis);
