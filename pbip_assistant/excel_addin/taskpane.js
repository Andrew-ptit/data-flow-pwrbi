/* Boot: event binding, coordinator session and startup. */
"use strict";
function bindEvents() {
  bindFlowEvents();
  byId("tab-assistant-button").addEventListener("click", () => switchTab("assistant"));
  byId("tab-pq-button").addEventListener("click", () => switchTab("pq"));
  byId("pq-propose-button").addEventListener("click", proposePQ);
  byId("pq-preview-button").addEventListener("click", previewPQ);
  byId("pq-apply-source-button").addEventListener("click", applyPQPreviewToSource);
  byId("pq-code").addEventListener("input", invalidatePQPreview);
  byId("pq2-mode-button").addEventListener("click", () => switchPQMode("typed"));
  byId("pq-advanced-mode-button").addEventListener("click", () => switchPQMode("advanced"));
  byId("pq2-plan-button").addEventListener("click", createTypedPlan);
  byId("pq2-preview-button").addEventListener("click", previewTypedPlan);
  byId("pq2-approve-button").addEventListener("click", approveAndApplyTyped);
  byId("pq2-cancel-preview-button").addEventListener("click", cancelProblemPreview);
  byId("pq2-diagnostic-confirm").addEventListener("click", confirmTypedStepDiagnostic);
  byId("pq2-diagnostic-cancel").addEventListener("click", cancelTypedStepDiagnostic);
  byId("pq2-add-step").addEventListener("click", () => openTypedEditor());
  byId("pq2-editor-cancel").addEventListener("click", () => setHidden("pq2-editor", true));
  byId("pq2-editor-save").addEventListener("click", saveTypedEditor);
  byId("pq2-operation").addEventListener("change", renderTypedParameterFields);
  byId("pq2-inputs").addEventListener("change", renderTypedParameterFields);
  byId("pq2-prompt").addEventListener("input", () => {
    invalidateTypedPlan("Typed request changed. Create a new plan.");
    updatePQButtons();
  });
  byId("pq2-correction-submit").addEventListener("click", submitTypedCorrection);
  byId("pq2-correction-prompt").addEventListener("input", updatePQButtons);
  byId("pq2-correction-prompt").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.ctrlKey && !event.altKey && !event.metaKey && !event.shiftKey && !event.isComposing && !event.repeat && !byId("pq2-correction-submit").disabled) {
      event.preventDefault();
      byId("pq2-correction-submit").click();
    }
  });
  byId("pq2-prompt").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.ctrlKey && !event.altKey && !event.metaKey && !event.shiftKey && !event.isComposing && !event.repeat && !byId("pq2-plan-button").disabled) {
      event.preventDefault();
      byId("pq2-plan-button").click();
    }
  });
  byId("pq-prompt").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.ctrlKey && !event.altKey && !event.metaKey && !event.shiftKey && !event.isComposing && !event.repeat && !byId("pq-propose-button").disabled) {
      event.preventDefault();
      byId("pq-propose-button").click();
    }
  });
  byId("refresh-button").addEventListener("click", async () => {
    if (window.ReqwiseAssistantEntryUI?.state().busy || state.flow.busy || state.flow.qualityRepairRefreshing) return;
    await refreshWorkbook();
    if (state.problemChainSupported) await hydrateProblemChain();
  });
  byId("prompt").addEventListener("input", updatePromptCount);
  bindFlowPromptShortcut();
  byId("pqpc-history-toggle")?.addEventListener("click", () => {
    setProblemChainHistoryExpanded(!state.problemChainHistoryExpanded);
  });
  byId("pqpc-clear-history")?.addEventListener("click", async () => {
    if (state.busy || !state.problemChainDocument || !state.problemChainDocument.revisions?.length) return;
    const count = state.problemChainDocument.revisions.length;
    const confirmed = await requestPQConfirmation(state.workbook?.name || "workbook", {
      title: "Xóa sạch toàn bộ lịch sử Problem Chain?",
      detail: `Thao tác này sẽ xóa toàn bộ ${count} revision và nhánh khỏi workbook. Workbook sẽ trở về trạng thái chưa có Problem Chain. Hãy Save workbook sau khi xóa để lưu lại.`,
      continueLabel: "Xóa sạch lịch sử",
    });
    if (!confirmed) return;
    await clearProblemChainHistory();
  });
  byId("pqpc-new-problem")?.addEventListener("click", () => {
    openProblemBranchEditor(state.problemChainDocument ? "newRoot" : "new");
  });
  byId("pq2-revision-info")?.addEventListener("click", () => {
    const panel = byId("pq2-info-panel");
    if (!panel) return;
    const isHidden = panel.hidden;
    panel.hidden = !isHidden;
    byId("pq2-revision-info")?.setAttribute("aria-expanded", String(!isHidden));
  });
  byId("pqpc-create-button").addEventListener("click", createProblemContinuation);
  byId("pqpc-branch-submit").addEventListener("click", submitProblemBranchDraft);
  byId("pqpc-branch-cancel").addEventListener("click", closeProblemBranchEditor);
  byId("pqpc-branch-prompt").addEventListener("input", handleProblemPromptInput);
  byId("pqpc-branch-prompt").addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || !event.ctrlKey || event.altKey || event.metaKey || event.shiftKey || event.isComposing || event.repeat) return;
    event.preventDefault();
    submitProblemBranchDraft();
  });
  byId("pqpc-source-changed").addEventListener("change", markProblemSourceChanged);
  byId("pqpc-prompt").addEventListener("input", updateProblemChainButtons);
  byId("pqpc-prompt").addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || !event.ctrlKey || event.altKey || event.metaKey || event.shiftKey || event.isComposing || event.repeat) return;
    const button = byId("pqpc-create-button");
    if (button.disabled) return;
    event.preventDefault();
    button.click();
  });
  document.addEventListener("click", (event) => {
    if (!event.target?.closest?.(".menu")) {
      document.querySelectorAll?.(".menu-pop").forEach((pop) => {
        pop.hidden = true;
      });
    }
  });
  updatePromptCount();
  switchPQMode("typed");
  updatePQButtons();
}

function closeCoordinatorSession() {
  if (!state.token) return;
  if (typeof state.preparationDetach === "function") {
    try {
      const detaching = state.preparationDetach();
      if (detaching) { Promise.resolve(detaching).catch(() => {}); return; }
    } catch { return; }
  }
  try {
    fetch("/api/session/close", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Local-Token": state.token},
      body: "{}",
      keepalive: true,
    }).catch(() => {});
  } catch {
    // Page teardown is best-effort; never block Excel from closing the pane.
  }
}

let startupInProgress = false;
async function connectTaskpane() {
  if (startupInProgress) return;
  startupInProgress = true;
  const reconnect = byId("assistant-reconnect");
  if (reconnect) { reconnect.disabled = true; reconnect.hidden = true; }
  for (const id of ["assistant-choose-folder", "assistant-choose-workbook"]) byId(id).disabled = true;
  byId("assistant-source-message").textContent = "Đang kết nối với Excel…";
  clearError();
  try {
    await bootstrap();
  if (!window.Office) {
    throw Object.assign(new Error("Trang này phải được mở từ Excel task pane, không phải browser thường."), {code: "OFFICE_NOT_READY"});
  }
  const info = await Office.onReady();
    if (info.host !== Office.HostType.Excel) {
      throw Object.assign(new Error("Add-in hiện không chạy trong Excel."), {code: "OFFICE_NOT_READY"});
    }
    state.officeReady = true;
    if (!state.preparationReadCapability || !window.ReqwisePreparation || !window.ReqwisePreparationRuntime
        || !window.ReqwisePreparationBridge || !window.ReqwiseAssistantEntry || !window.ReqwiseAssistantBrowser) {
      throw Object.assign(new Error("Chưa tải đủ bộ hỗ trợ trợ lý. Bấm Kết nối lại; nếu vẫn lỗi, mở lại panel."), {code: "ASSISTANT_STARTUP_FAILED"});
    }
    byId("assistant-source-message").textContent = "";
    if (state.preparationReadCapability && window.ReqwisePreparation && window.ReqwisePreparationRuntime) {
      const preparationPost = async (action, fields) => {
          const response = await fetch("/api/preparation/" + action, {method: "POST",
            headers: {"Content-Type": "application/json", "X-Local-Token": state.token},
            body: JSON.stringify({schemaVersion: 1, action, ...fields}), keepalive: action === "detach"});
          const result = await response.json();
          if (!response.ok) {
            const code = result.error?.code;
            const detail = code === "INVALID_REQUEST" ? "Không thể đọc lựa chọn hiện tại. Hãy chọn lại nguồn dữ liệu."
              : code === "DP_SOURCE_STALE" ? "Nguồn đã thay đổi hoặc không đọc được. Hãy chọn lại."
              : result.error?.detail || result.detail || "Không thể xử lý chuẩn bị dữ liệu.";
            const failure = Object.assign(new Error(detail), {
              code, path: result.error?.path, detail: result.error?.detail,
            });
            if (code === "INVALID_REQUEST") {
              console.error("Preparation request rejected", {
                action, code, path: failure.path, detail: failure.detail,
              });
            }
            throw failure;
          }
          return result;
        };
      let preparation = null, bridge = null, browser = null;
      const updatePreparation = value => preparation?.acceptState(value);
      const unavailable = () => { throw flowFailure("DP_UNSUPPORTED_PRESERVATION", "Bộ hỗ trợ chuẩn bị dữ liệu chưa được cập nhật. Hãy mở lại panel."); };
      preparation = window.ReqwisePreparation.mount({document, environment: window,
        runtime: window.ReqwisePreparationRuntime, post: preparationPost, deferOpen: !!window.ReqwiseAssistantEntry,
        scanWorkbook: options => bridge ? bridge.scanWorkbook(options) : unavailable(),

        onDirty: () => { window.ReqwiseAssistantEntryUI?.invalidate(); flowInvalidateSourceAuthority(state.flow); renderFlow(); },
        onBusy: value => window.ReqwiseAssistantEntryUI?.setBusy(value)});
      if (window.ReqwisePreparationBridge && preparation) {
        bridge = window.ReqwisePreparationBridge.create({post: preparationPost, runtime: window.ReqwisePreparationRuntime,
          backupEnabled: state.preparationBackupEnabled,
          pickedFolderBrowse: state.preparationPickedFolderBrowse,
          environment: window, getState: () => preparation.wizard.state, setState: updatePreparation});
        state.preparationDetach = () => preparation.wizard.state ? bridge.detach() : null;
      }
      state.largeFlow = null;
      if (state.largeDataV1 && window.ReqwiseLargeFlow && bridge) {
        const ldPanel = byId("ld-panel");
        if (ldPanel) {
          const showSource = () => {
            ldPanel.hidden = true;
            const source = byId("flow-source-section");
            if (source) source.hidden = false;
            const nav = document.querySelector?.("nav.assistant-journey");
            if (nav) nav.hidden = false;
            window.ReqwiseAssistantEntryUI?.addSource?.();
          };
          state.largeFlow = window.ReqwiseLargeFlow.mount({document, environment: window, api,
            bridge, runtime: window.ReqwisePreparationRuntime, panel: ldPanel, onExit: showSource});
        }
      }
      if (window.ReqwiseAssistantEntry && preparation) {
        const measureWithFallback = async (onProgress = () => {}, {reuseBinding = false} = {}) => {
          const entry = window.ReqwiseAssistantEntryUI;
          const binding = flowBinding();
          const ownsBusy = !entry.state().busy;
          if (ownsBusy) entry.setBusy(true);
          try {
            const review = await bridge.businessSourcesFromScan();
            flowAssertCurrent(binding);
            const flow = binding.flow;
            const sameSource = reuseBinding && flow.preparationReview?.observedHash === review.observedHash;
            if (sameSource && !["ingested", "understood"].includes(flow.stage)) {
              onProgress("Đang đối chiếu dữ liệu với lần đọc trước…");
              await review.validate();
              flowAssertCurrent(binding);
              clearError();
              return {modelView: flow.modelView, measuredOn: flow.measuredOn};
            }
            const measure = async (mode, useCurrent = false) => {
              const handoff = useCurrent ? {} : await preparationBusinessHandoff(review, mode, {rebind: mode === "compute"});
              const result = await flowUnderstandForAssistant({quietMeasurementLimit: true});
              return {...handoff, ...result, modelView: state.flow.modelView,
                measuredOn: state.flow.measuredOn || result.modelView?.measuredOn || "full"};
            };
            const mode = sameSource ? flow.mode : "compute";
            const sampleLimit = error => flowFailure(error.code,
              "Chưa đo được cấu trúc kể cả trên mẫu. Hãy về Nguồn và chọn ít bảng hơn.");
            let result;
            try {
              onProgress(mode === "discover" ? "Đang đo lại cấu trúc trên mẫu…" : "Đang đo cấu trúc dữ liệu…");
              result = await measure(mode, sameSource);
            } catch (error) {
              if (!flowIsMeasurementLimit(error)) throw error;
              if (mode === "discover") throw sampleLimit(error);
              flowAssertCurrent(binding);
              onProgress("Nguồn vượt giới hạn đo toàn bộ. Đang đo cấu trúc trên mẫu…");
              try { result = await measure("discover"); }
              catch (fallbackError) {
                if (!flowIsMeasurementLimit(fallbackError)) throw fallbackError;
                throw sampleLimit(fallbackError);
              }
            }
            clearError();
            return result;
          } finally {
            if (ownsBusy) entry.setBusy(false);
            renderFlow();
          }
        };
        const refreshWorkbookData = async (onProgress = () => {}, options) => {
          const binding = flowBinding();
          onProgress("Đang đọc lại dữ liệu trong Excel…");
          const workbook = await readWorkbook();
          flowAssertCurrent(binding);
          if (workbookIdentity(workbook) !== binding.workbook) {
            throw flowFailure("AF_SPEC_STALE", "Workbook đã đổi. Hãy về Nguồn và chọn lại dữ liệu.");
          }
          state.workbook = workbook;
          const scan = await bridge.scanWorkbook({onProgress});
          flowAssertCurrent(binding);
          const hasData = Boolean((scan?.state || scan)?.sources?.length);
          if (hasData) window.ReqwiseAssistantEntryUI.setWorkbookSummary({...workbook, hasData});
          return measureWithFallback(onProgress, options);
        };
        const refreshAfterRepair = async (onProgress, {sampleRows}) => {
          if (!sampleRows) return refreshWorkbookData(onProgress);
          const binding = flowBinding();
          const selections = binding.flow.workbookSelections;
          const keys = new Set(selections.map(source => JSON.stringify([source.sheet, source.sheet, false])));
          const sheetIds = new Map(selections.map(source => [source.sheet, source.qualityNative?.sheetId]));
          onProgress(`Đang đọc tối đa ${sampleRows} dòng lấy ngẫu nhiên mỗi sheet…`);
          await preparationBusinessHandoff(null, "discover",
            {repairSample: {keys, sheetIds, limit: sampleRows, workbookName: state.workbook?.name}});
          flowAssertCurrent(binding);
          onProgress("Đang kiểm tra cấu trúc dữ liệu trên mẫu…");
          const result = await flowUnderstandForAssistant({repairSample: true});
          flowAssertCurrent(binding);
          if (!result.modelView) throw flowFailure("AF_UNDERSTAND_FAILED", "Chưa đo được cấu trúc trên mẫu.");
          window.ReqwiseAssistantEntryUI.setWorkbookSummary({...state.workbook, hasData: true});
          clearError();
          return result;
        };
        const canShowProblem = () => {
          const flow = state.flow;
          return Boolean((flow.modelView && flow.understand)
            && !flow.busy && !flow.qualityRepairInFlight
            && !flow.qualityRepairPending && !flow.qualityRepairRefreshing && !flow.remeasureRequired);
        };
        window.ReqwiseAssistantEntryUI = window.ReqwiseAssistantEntry.mount({document,
          onBrowse: async options => {
            if (state.folderImportV1 === true) return options?.reopen ? browser?.reopen() : browser?.open();
            if (!state.largeFlow) return;
            try {
              const picked = await bridge.pickRoot();
              if (!picked || picked.cancelled) return;
              const source = byId("flow-source-section");
              if (source) source.hidden = true;
              const nav = document.querySelector?.("nav.assistant-journey");
              if (nav) nav.hidden = true;
              return state.largeFlow.open({rootName: picked.rootName || "thư mục đã chọn"});
            } catch (error) {
              const msg = byId("assistant-source-message");
              if (msg) msg.textContent = error?.message || "Không mở được thư mục. Hãy thử lại.";
            }
          },
          // Scan every worksheet; a blank active sheet does not exclude data on other sheets.
          selectWorkbook: async () => { state.workbook = await readWorkbook(); return true; },
          restartSession: () => bridge ? bridge.restart() : unavailable(),
          canRestartAfterPartial: state.preparationBackupEnabled === false,
          folderEnabled: state.folderImportV1 === true || Boolean(state.largeFlow),
          scanWorkbook: options => bridge ? bridge.scanWorkbook(options) : unavailable(),
          onUnderstand: measureWithFallback,
          canShowProblem,
          showProblem: async onProgress => {
            if (!canShowProblem()) {
              throw flowFailure("AF_STAGE_INVALID", "Đo cấu trúc dữ liệu trước khi sang Đề bài.");
            }
            const flow = state.flow;
            renderFlow();
            try {
              if (!flow.postRepairSample) await refreshWorkbookData(onProgress, {reuseBinding: true});
            }
            catch (error) {
              if (state.flow === flow) {
                flowInvalidateSourceAuthority(flow);
                renderFlow();
              }
              throw error;
            }
          },
          invalidateBusiness: () => { flowInvalidateSourceAuthority(state.flow); renderFlow(); },
          onBusyChange: busy => { byId("refresh-button").disabled = busy || state.busy; },
          onStepChange: step => { state.preparationJourneyStep = step; renderFlow(); }});
        if (window.ReqwiseAssistantUnderstand) {
          state.understandView = window.ReqwiseAssistantUnderstand.mount({document,
            getState: () => ({dataModel: state.flow.dataModel, dataProfile: state.flow.dataProfile,
              valueAccess: state.flow.valueAccess, qualityAdvice: state.flow.qualityAdvice,
              busy: state.flow.busy || window.ReqwiseAssistantEntryUI.state().busy,
              measuredOn: state.flow.measuredOn, sessionId: state.sessionId,
              qualityRepairPending: state.flow.qualityRepairPending,
              tableContentHashes: Object.fromEntries((state.flow.snapshot?.tables || [])
                .filter(table => table.contentHash).map(table => [table.name, table.contentHash])),
              sheetNames: Object.fromEntries((state.flow.dataModel?.tables || []).map(table => [table.tableId,
                state.flow.workbookSelections.find(source => source.name === table.name)?.sheet || table.name])),
              message: ""}),
            repair: async (request, onPhase) => {
              const entry = window.ReqwiseAssistantEntryUI;
              const binding = flowBinding();
              const result = await flowQualityRepair(request, async options => {
                entry.setBusy(true);
                try { return await refreshAfterRepair(entry.setUnderstandProgress, options); }
                finally {
                  entry.setUnderstandProgress(null);
                  entry.setBusy(false);
                }
              }, onPhase);
              if (state.flow === binding.flow && state.sessionId === binding.session &&
                  binding.flow.postRepairSample && result.remeasured === true &&
                  ["verified", "partial_expected"].includes(result.status)) {
                if (result.unresolved > 0) {
                  binding.flow.postRepairOutcome = window.ReqwiseAssistantUnderstand.repairOutcome({family: "date", result}, null);
                }
                entry.openMeasuredProblem();
              }
              return result;
            },
            precheck: request => flowQualityPrecheck(request),
            dateFormats: request => flowQualityDateFormats(request),
            cancelProposal: attemptId => flowQualityRepairCancel(attemptId),
            remeasure: async () => {
              if (state.flow.busy || state.flow.qualityRepairInFlight) return null;
              const result = await refreshWorkbookData();
              state.flow.remeasureRequired = false;
              if (state.flow.qualityRepairPending) {
                state.flow.qualityRepairPending = false;
                state.flow.qualityRepairAttempt = null;
              }
              renderFlow();
              return result;
            },
            fixGrain: async (tableId, columns) => {
              const result = await flowFixGrain(tableId, columns);
              if (!result) throw flowActionError || flowFailure("AF_GRAIN_NOT_UNIQUE", "Chưa sửa được khóa.");
              return result;
            },
            grantAccess: () => flowSetValueAccess(true),
            revokeAccess: () => flowSetValueAccess(false),
            askAdvice: () => flowQualityAdvice()});
        }
        if (window.ReqwiseAssistantProblemScope) {
          state.problemScopeView = window.ReqwiseAssistantProblemScope.mount({document,
            getState: () => ({problemScope: state.flow.problemScope, dataModel: state.flow.dataModel,
              busy: state.flow.busy, sampledAfterRepair: state.flow.postRepairSample,
              postRepairOutcome: state.flow.postRepairOutcome,
              decisions: state.flow.decisions || [], scopeFailure: state.flow.scopeFailure || null,
              valueAccess: state.flow.valueAccess, qualityAdvice: state.flow.qualityAdvice,
              prompt: (byId("prompt")?.value || "").trim()}),
            analyse: async () => {
              const prompt = (byId("prompt")?.value || "").trim();
              if (!prompt) return;
              if (state.flow.postRepairSample) {
                const binding = flowBinding();
                const report = byId("flow-scope-progress");
                report.hidden = false;
                try {
                  await refreshWorkbookData(message => { report.textContent = message?.message || message; });
                  flowAssertCurrent(binding);
                  if ((byId("prompt")?.value || "").trim() !== prompt) return;
                } catch (error) {
                  if (state.flow === binding.flow) {
                    flowInvalidateSourceAuthority(binding.flow);
                    binding.flow.postRepairSample = true;
                    showError(error.code || "OFFICE_READ_FAILED", error.message);
                  }
                  return null;
                } finally {
                  report.hidden = true;
                }
              }
              return flowProblemScope(prompt);
            },
            answer: (key, answer) => flowRelationshipAnswer(key, answer),
            measure: (fromTable, fromColumn, toTable, toColumn) =>
              flowRelationshipMeasure(fromTable, fromColumn, toTable, toColumn),
            decide: (key, choice, note) => flowDecision(key, choice, note),
            retry: () => flowProblemScope((byId("prompt")?.value || "").trim()),
            chooseScope: (prompt, uses) => flowManualScope(prompt, uses),
            openWarning: item => {
              state.preparationJourneyStep = "understand";
              state.understandView?.openWarning?.(item.tableId, item.warningId);
              renderFlow();
            },
            onChange: () => renderFlow()});
        }
        if (window.ReqwiseAssistantBrowser && bridge) {
          browser = window.ReqwiseAssistantBrowser.create({document, bridge,
            onImportProgress: message => window.ReqwiseAssistantEntryUI.setSourceProgress(message),
            onImported: async receipt => {
              state.workbook = await readWorkbook();
              return window.ReqwiseAssistantEntryUI?.imported(receipt);
            }});
        }
      }
    }
    await refreshWorkbook();
    if (flowCapabilityAvailable()) {
      await flowLoadState();
    }
    await hydrateProblemChain();
    const workbookHasData = [...(state.workbook?.tables || []), ...(state.workbook?.sheets || [])]
      .some(source => (source.totalRows ?? source.rows?.length ?? 0) > 0);
    if (workbookHasData && window.ReqwiseAssistantEntryUI?.readSource) {
      try {
        await window.ReqwiseAssistantEntryUI.readSource({advance: true, automatic: true});
      } catch (error) {
        showError(error.code || "OFFICE_READ_FAILED", error.message);
      }
    }
  } catch (error) {
    byId("assistant-source-message").textContent = error.message || "Chưa khởi tạo được trợ lý. Bấm Kết nối lại để thử lại.";
    byId("assistant-workbook-summary").textContent = "Workbook · Chưa kết nối";
    for (const id of ["assistant-choose-folder", "assistant-choose-workbook"]) byId(id).disabled = true;
    if (reconnect) reconnect.hidden = false;
    showError(error.code || "ASSISTANT_STARTUP_FAILED", error.message);
  } finally {
    startupInProgress = false;
    if (reconnect) reconnect.disabled = false;
  }
}

async function start() {
  bindEvents();
  byId("assistant-reconnect")?.addEventListener("click", connectTaskpane);
  await connectTaskpane();
}

document.addEventListener("DOMContentLoaded", start);
if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("pagehide", closeCoordinatorSession);
}
