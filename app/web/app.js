"use strict";

const API_BASE = "/api/v1";
const PAGE_SIZE = 10;
const TOKEN_KEYS = {
  access: "rpps.access_token",
  refresh: "rpps.refresh_token",
  userId: "rpps.user_id",
  role: "rpps.user_role",
};
const VALID_STATUSES = [
  "pendente",
  "em_revisao",
  "validado",
  "inconsistente",
  "recenseado",
];
const STATUS_LABELS = {
  pendente: "Pendente",
  em_revisao: "Em revisão",
  validado: "Validado",
  inconsistente: "Inconsistente",
  recenseado: "Recenseado",
};
const PHOTO_ANGLES = [
  ["front", "Frontal"],
  ["left_profile", "Perfil esquerdo"],
  ["right_profile", "Perfil direito"],
];
const CATEGORY_LABELS = {
  ativo: "Ativo",
  aposentado: "Aposentado",
  pensionista: "Pensionista",
};

const elements = {
  authView: document.querySelector("#auth-view"),
  dashboardView: document.querySelector("#dashboard-view"),
  accountBar: document.querySelector("#account-bar"),
  accountLabel: document.querySelector("#account-label"),
  authHeading: document.querySelector("#auth-heading"),
  authSubtitle: document.querySelector("#auth-subtitle"),
  loginTab: document.querySelector("#login-tab"),
  registerTab: document.querySelector("#register-tab"),
  loginForm: document.querySelector("#login-form"),
  registerForm: document.querySelector("#register-form"),
  authMessage: document.querySelector("#auth-message"),
  authModeToggle: document.querySelector("#auth-mode-toggle"),
  forgotPassword: document.querySelector("#forgot-password"),
  loginPassword: document.querySelector("#login-password"),
  togglePassword: document.querySelector("#toggle-password"),
  dashboardMessage: document.querySelector("#dashboard-message"),
  insuredMessage: document.querySelector("#insured-message"),
  routeTitle: document.querySelector("#route-title"),
  routeKicker: document.querySelector("#route-kicker"),
  userAvatar: document.querySelector("#user-avatar"),
  globalSearchForm: document.querySelector("#global-search-form"),
  globalSearch: document.querySelector("#global-search"),
  dashboardPage: document.querySelector("#dashboard-page"),
  insuredPage: document.querySelector("#insured-page"),
  detailPage: document.querySelector("#detail-page"),
  documentsPage: document.querySelector("#documents-page"),
  documentMessage: document.querySelector("#document-message"),
  documentTotal: document.querySelector("#document-total"),
  documentPending: document.querySelector("#document-pending"),
  documentValidated: document.querySelector("#document-validated"),
  documentRejected: document.querySelector("#document-rejected"),
  documentExpired: document.querySelector("#document-expired"),
  documentSearch: document.querySelector("#document-search"),
  documentStatusFilter: document.querySelector("#document-status-filter"),
  documentSearchButton: document.querySelector("#document-search-button"),
  documentRefresh: document.querySelector("#document-refresh"),
  documentList: document.querySelector("#global-documents-list"),
  documentEmpty: document.querySelector("#global-documents-empty"),
  documentPageLabel: document.querySelector("#document-page-label"),
  documentPageCounter: document.querySelector("#document-page-counter"),
  documentPreviousPage: document.querySelector("#document-previous-page"),
  documentNextPage: document.querySelector("#document-next-page"),
  manageDocumentParameters: document.querySelector("#manage-document-parameters"),
  parameterDialog: document.querySelector("#document-parameter-dialog"),
  parameterForm: document.querySelector("#document-parameter-form"),
  parameterMessage: document.querySelector("#document-parameter-message"),
  parameterOrganization: document.querySelector("#parameter-organization"),
  recordOrganization: document.querySelector("#record-organization"),
  kpiList: document.querySelector("#kpi-list"),
  entitySummary: document.querySelector("#entity-summary"),
  dashboardEmpty: document.querySelector("#dashboard-empty"),
  dashboardPagination: document.querySelector("#dashboard-pagination"),
  dashboardPageLabel: document.querySelector("#dashboard-page-label"),
  insuredList: document.querySelector("#insured-list"),
  insuredEmpty: document.querySelector("#insured-empty"),
  detailContent: document.querySelector("#detail-content"),
  toggleFilters: document.querySelector("#toggle-filters"),
  advancedFilters: document.querySelector("#advanced-filters"),
  exportReport: document.querySelector("#export-report"),
  dashboardRefresh: document.querySelector("#dashboard-refresh"),
  filterForm: document.querySelector("#filter-form"),
  filterSearch: document.querySelector("#search-query"),
  recordTotal: document.querySelector("#record-total"),
  pageLabel: document.querySelector("#page-label"),
  previousPage: document.querySelector("#previous-page"),
  nextPage: document.querySelector("#next-page"),
  newRecordButton: document.querySelector("#new-record-button"),
  logoutButton: document.querySelector("#logout-button"),
  recordDialog: document.querySelector("#record-dialog"),
  recordForm: document.querySelector("#record-form"),
  recordMessage: document.querySelector("#record-message"),
  saveRecord: document.querySelector("#save-record"),
  toast: document.querySelector("#toast"),
};

let pageOffset = 0;
let currentUser = null;
let refreshInProgress = null;
let toastTimeout = null;
let currentRoute = routeFromLocation();
let currentRecords = [];
let currentRecord = null;
let editingRecordId = null;
let loginSubmitting = false;
let documentPageOffset = 0;
let parameterEditId = null;
let organizationsCache = [];
const photoObjectUrls = new Map();

function token(key) {
  return sessionStorage.getItem(TOKEN_KEYS[key]);
}

function clearSession() {
  Object.values(TOKEN_KEYS).forEach((key) => sessionStorage.removeItem(key));
  currentUser = null;
}

function saveSession(data) {
  sessionStorage.setItem(TOKEN_KEYS.access, data.access_token);
  sessionStorage.setItem(TOKEN_KEYS.refresh, data.refresh_token);
  sessionStorage.setItem(TOKEN_KEYS.userId, String(data.user_id));
  sessionStorage.setItem(TOKEN_KEYS.role, data.role);
}

function setMessage(element, message, kind = "error") {
  element.textContent = message;
  element.classList.toggle("success", kind === "success");
  element.classList.toggle("info", kind === "info");
}

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.classList.add("visible");
  window.clearTimeout(toastTimeout);
  toastTimeout = window.setTimeout(
    () => elements.toast.classList.remove("visible"),
    3200,
  );
}

function showAuth() {
  elements.authView.hidden = false;
  elements.dashboardView.hidden = true;
  elements.accountBar.hidden = true;
}

function showDashboard() {
  elements.authView.hidden = true;
  elements.dashboardView.hidden = false;
  elements.accountBar.hidden = false;
  const displayName = currentUser?.name || `Usuário ${currentUser?.id ?? ""}`;
  elements.accountLabel.textContent = `${displayName} · ${currentUser?.role ?? ""}`;
  elements.userAvatar.textContent = displayName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toLocaleUpperCase("pt-BR"))
    .join("");
  elements.newRecordButton.hidden = !["recenseador", "gestor"].includes(
    currentUser?.role,
  );
}

async function responseError(response, includeRetryAfter = false) {
  let message = `Falha na solicitação (${response.status}).`;
  try {
    const payload = await response.json();
    if (typeof payload.detail === "string") {
      message = payload.detail;
    } else if (Array.isArray(payload.detail)) {
      message = payload.detail.map((item) => item.msg).filter(Boolean).join(" ");
    }
  } catch {
    // Usa a mensagem genérica quando a resposta não contém JSON.
  }
  if (includeRetryAfter && response.status === 429) {
    const retryAfter = response.headers.get("Retry-After");
    if (retryAfter) {
      return `${message} Aguarde ${retryAfter} segundo(s) antes de tentar novamente.`;
    }
  }
  return message;
}

async function refreshAccessToken() {
  if (refreshInProgress) return refreshInProgress;
  const refreshToken = token("refresh");
  const userId = token("userId");
  if (!refreshToken || !userId) return false;

  refreshInProgress = (async () => {
    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: Number(userId),
          refresh_token: refreshToken,
        }),
        cache: "no-store",
      });
      if (!response.ok) {
        clearSession();
        return false;
      }
      saveSession(await response.json());
      return true;
    } catch {
      return false;
    } finally {
      refreshInProgress = null;
    }
  })();
  return refreshInProgress;
}

async function apiRequest(path, options = {}, canRefresh = true) {
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");
  if (options.body !== undefined) headers.set("Content-Type", "application/json");
  if (token("access")) headers.set("Authorization", `Bearer ${token("access")}`);

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new Error("Não foi possível conectar à API. Verifique a conexão e tente novamente.");
  }

  const mayRefresh = !path.startsWith("/auth/") || path === "/auth/logout";
  if (response.status === 401 && canRefresh && mayRefresh) {
    if (await refreshAccessToken()) return apiRequest(path, options, false);
    clearSession();
    showAuth();
    throw new Error("Sua sessão expirou. Entre novamente.");
  }
  if (!response.ok) {
    throw new Error(
      await responseError(response, path === "/auth/login"),
    );
  }
  if (response.status === 204) return null;
  return response.json();
}

async function apiFileRequest(path, options = {}, canRefresh = true) {
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json, application/octet-stream");
  if (token("access")) headers.set("Authorization", `Bearer ${token("access")}`);

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new Error("Não foi possível conectar à API. Verifique a conexão e tente novamente.");
  }

  const mayRefresh = !path.startsWith("/auth/");
  if (response.status === 401 && canRefresh && mayRefresh) {
    if (await refreshAccessToken()) return apiFileRequest(path, options, false);
    clearSession();
    showAuth();
    throw new Error("Sua sessão expirou. Entre novamente.");
  }
  if (!response.ok) throw new Error(await responseError(response));
  return response;
}

async function sha256Hex(file) {
  const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
  return Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
}

async function loadOrganizations() {
  const result = await apiRequest("/organizations?limit=100&offset=0");
  organizationsCache = result.items;
  const filterEntity = document.querySelector("#filter-entity");
  const filterValue = filterEntity.value;
  filterEntity.replaceChildren(new Option("Todos", ""));
  elements.recordOrganization.replaceChildren(new Option("Não informado", ""));
  elements.parameterOrganization.replaceChildren(
    new Option("Todos os órgãos", ""),
  );
  organizationsCache.forEach((organization) => {
    const label = `${organization.name} (${organization.code})`;
    filterEntity.add(new Option(label, String(organization.id)));
    elements.recordOrganization.add(new Option(label, String(organization.id)));
    elements.parameterOrganization.add(new Option(label, String(organization.id)));
  });
  filterEntity.value = filterValue;
}

async function loadCurrentUser() {
  currentUser = await apiRequest("/users/me");
  showDashboard();
  elements.manageDocumentParameters.hidden = currentUser.role !== "gestor";
  try {
    await loadOrganizations();
  } catch {
    organizationsCache = [];
  }
  pageOffset = 0;
  await loadRecords();
}

function useTab(tabName) {
  const loginSelected = tabName === "login";
  elements.loginForm.hidden = !loginSelected;
  elements.registerForm.hidden = loginSelected;
  elements.loginTab.classList.toggle("active", loginSelected);
  elements.registerTab.classList.toggle("active", !loginSelected);
  elements.loginTab.setAttribute("aria-selected", String(loginSelected));
  elements.registerTab.setAttribute("aria-selected", String(!loginSelected));
  elements.authHeading.textContent = loginSelected ? "Acesse sua conta" : "Crie seu acesso";
  elements.authSubtitle.textContent = loginSelected
    ? "Entre com seu usuário e senha para continuar."
    : "Informe seus dados para criar um acesso ao sistema.";
  elements.authMessage.textContent = "";
  elements.authMessage.classList.remove("success", "info");
  elements.authModeToggle.textContent = loginSelected
    ? "Primeiro acesso? Criar conta"
    : "Já tem uma conta? Acessar";
  elements.loginPassword.type = "password";
  elements.togglePassword.textContent = "Mostrar";
  elements.togglePassword.setAttribute("aria-label", "Mostrar senha");
  elements.togglePassword.setAttribute("aria-pressed", "false");
}

async function submitLogin(event) {
  event.preventDefault();
  if (loginSubmitting) return;
  loginSubmitting = true;
  const form = new FormData(elements.loginForm);
  const submitButton = elements.loginForm.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  submitButton.classList.add("is-loading");
  submitButton.setAttribute("aria-busy", "true");
  setMessage(elements.authMessage, "Validando acesso…", "success");
  try {
    const result = await apiRequest(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify(loginPayload(
          String(form.get("user_id") || "").trim(),
          String(form.get("password") || ""),
        )),
      },
      false,
    );
    saveSession(result);
    elements.loginForm.reset();
    await loadCurrentUser();
  } catch (error) {
    setMessage(elements.authMessage, error.message);
  } finally {
    submitButton.disabled = false;
    submitButton.classList.remove("is-loading");
    submitButton.removeAttribute("aria-busy");
    loginSubmitting = false;
  }
}

function loginPayload(identifier, password) {
  if (/^\d+$/.test(identifier)) {
    return { user_id: Number(identifier), password };
  }
  return { email: identifier, password };
}

async function submitRegistration(event) {
  event.preventDefault();
  const form = new FormData(elements.registerForm);
  const submitButton = elements.registerForm.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  setMessage(elements.authMessage, "Criando sua conta…", "success");
  try {
    const result = await apiRequest(
      "/auth/register",
      {
        method: "POST",
        body: JSON.stringify({
          name: String(form.get("name")).trim(),
          email: String(form.get("email")).trim(),
          password: form.get("password"),
        }),
      },
      false,
    );
    saveSession(result);
    elements.registerForm.reset();
    await loadCurrentUser();
    showToast(`Conta criada. Seu identificador é ${result.user_id}.`);
  } catch (error) {
    setMessage(elements.authMessage, error.message);
  } finally {
    submitButton.disabled = false;
  }
}

function routeFromLocation() {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  if (path === "/segurados") return { name: "insured" };
  if (path === "/documentos") return { name: "documents" };
  const detailMatch = path.match(/^\/segurados\/(\d+)$/);
  if (detailMatch) return { name: "detail", id: Number(detailMatch[1]) };
  return { name: "dashboard" };
}

function routePath(route) {
  if (route.name === "insured") return "/segurados";
  if (route.name === "documents") return "/documentos";
  if (route.name === "detail") return `/segurados/${route.id}`;
  return "/dashboard";
}

function setRouteMessage(element, message, kind = "error") {
  element.textContent = message;
  element.classList.toggle("success", kind === "success");
  element.classList.toggle("loading", kind === "loading");
}

function createTextElement(tagName, className, value) {
  const element = document.createElement(tagName);
  if (className) element.className = className;
  element.textContent = String(value ?? "—");
  return element;
}

function organizationName(organizationId) {
  const organization = organizationsCache.find(
    (item) => item.id === organizationId,
  );
  return organization ? organization.name : "Não informado";
}

function selectedFilters() {
  const form = new FormData(elements.filterForm);
  return {
    q: String(form.get("q") || "").trim(),
    category: String(form.get("category") || ""),
    status: String(form.get("status") || ""),
    organization_id: String(form.get("organization_id") || ""),
  };
}

function renderRouteHeader() {
  const titles = {
    dashboard: ["VISÃO GERAL", "Dashboard", "dashboard"],
    insured: ["BASE CADASTRAL", "Segurados", "segurados"],
    detail: ["BASE CADASTRAL", "Detalhes do segurado", "segurados"],
    documents: ["ARQUIVO CADASTRAL", "Documentos", "documentos"],
  };
  const [kicker, title, navKey] = titles[currentRoute.name] || titles.dashboard;
  elements.routeKicker.textContent = kicker;
  elements.routeTitle.textContent = title;
  document.querySelectorAll("[data-nav]").forEach((link) => {
    const active = link.dataset.nav === navKey;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  elements.globalSearchForm.hidden = currentRoute.name === "documents";
}

function navigateTo(path, replace = false) {
  if (replace) window.history.replaceState({}, "", path);
  else window.history.pushState({}, "", path);
  currentRoute = routeFromLocation();
  renderRouteHeader();
  if (currentRoute.name === "insured" || currentRoute.name === "dashboard") {
    pageOffset = currentRoute.name === "insured" ? pageOffset : 0;
  }
  void loadRecords();
}

function renderKpi(label, value, note, variant = "") {
  const card = document.createElement("article");
  card.className = `kpi-card ${variant}`.trim();
  const header = document.createElement("div");
  header.className = "kpi-card-header";
  header.append(
    createTextElement("span", "kpi-label", label),
    createTextElement("span", "kpi-mark", "—"),
  );
  card.append(
    header,
    createTextElement("strong", "kpi-value", value),
    createTextElement("span", "kpi-note", note),
  );
  return card;
}

function renderNumericPagination(container, currentPage, pageCount, onPage) {
  container.replaceChildren();
  for (let page = 1; page <= pageCount; page += 1) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `page-number${page === currentPage ? " active" : ""}`;
    button.textContent = String(page);
    button.setAttribute("aria-label", `Página ${page}`);
    button.setAttribute("aria-current", page === currentPage ? "page" : "false");
    button.addEventListener("click", () => onPage(page));
    container.append(button);
  }
}

async function loadDashboard() {
  setRouteMessage(elements.dashboardMessage, "Carregando indicadores…", "loading");
  elements.entitySummary.replaceChildren();
  elements.dashboardEmpty.hidden = true;
  try {
    const statuses = [
      "pendente",
      "em_revisao",
      "validado",
      "inconsistente",
      "recenseado",
    ];
    const [allRecords, ...statusPages] = await Promise.all([
      apiRequest("/censo?limit=1&offset=0"),
      ...statuses.map((status) =>
        apiRequest(`/censo?limit=1&offset=0&status=${status}`),
      ),
    ]);
    const counts = Object.fromEntries(
      statuses.map((status, index) => [status, statusPages[index].total]),
    );
    const total = allRecords.total;
    const recenseados = counts.recenseado;

    elements.kpiList.replaceChildren(
      renderKpi("Total de segurados", total, "Registros no censo", "kpi-navy"),
      renderKpi("Recenseados", recenseados, "Checklist RPPS concluído", "kpi-blue"),
      renderKpi("Higienizados", "—", "Não disponível na API", "kpi-gray"),
      renderKpi("Abandonados", "—", "Não disponível na API", "kpi-gray"),
      renderKpi("Pendentes", counts.pendente, "Aguardando recenseamento", "kpi-amber"),
      renderKpi("Validados", counts.validado, "Cadastro validado", "kpi-green"),
    );

    if (total === 0) {
      elements.dashboardEmpty.hidden = false;
    } else {
      const row = document.createElement("tr");
      row.append(
        createTextElement("td", "entity-name", "Entidade não informada"),
        createTextElement("td", "", "Não informado"),
        createTextElement("td", "", total),
        createTextElement("td", "", counts.pendente),
        createTextElement("td", "", counts.em_revisao),
        createTextElement("td", "", counts.validado),
      );
      const progressCell = document.createElement("td");
      progressCell.append(createTextElement("span", "unavailable-value", "Meta não informada"));
      row.append(
        progressCell,
        createTextElement("td", "", "—"),
        createTextElement("td", "", "—"),
        createTextElement("td", "trend-unavailable", "—"),
      );
      elements.entitySummary.append(row);
    }
    elements.dashboardPageLabel.textContent = "Página 1 de 1";
    renderNumericPagination(elements.dashboardPagination, 1, 1, () => {});
    setRouteMessage(elements.dashboardMessage, "");
  } catch (error) {
    setRouteMessage(elements.dashboardMessage, error.message);
    elements.dashboardEmpty.hidden = false;
  }
}

function makeDetailField(label, value) {
  const field = document.createElement("div");
  field.className = "detail-field";
  field.append(
    createTextElement("span", "detail-label", label),
    createTextElement("strong", "detail-value", value || "Não informado"),
  );
  return field;
}

function makeDetailSection(title, completion, fields) {
  const section = document.createElement("section");
  section.className = "panel detail-section";
  const heading = document.createElement("div");
  heading.className = "detail-section-heading";
  heading.append(
    createTextElement("h3", "", title),
    createTextElement("span", "completeness-badge", completion),
  );
  const grid = document.createElement("div");
  grid.className = "detail-fields";
  fields.forEach((field) => grid.append(makeDetailField(field[0], field[1])));
  section.append(heading, grid);
  return section;
}

function renderPhotoCapture(record) {
  const section = document.createElement("section");
  section.className = "panel face-photo-panel";
  const heading = document.createElement("div");
  heading.className = "section-heading";
  heading.append(
    createTextElement("div", "photo-panel-title", "Captura / Biometria facial"),
    createTextElement("span", "muted", "JPEG, PNG ou WebP · até 10 MiB por foto"),
  );
  const grid = document.createElement("div");
  grid.className = "face-photo-grid";
  for (const [angle, label] of PHOTO_ANGLES) {
    const slot = document.createElement("article");
    slot.className = "face-photo-slot";
    slot.dataset.angle = angle;
    slot.append(createTextElement("h4", "", label));
    const preview = document.createElement("div");
    preview.className = "face-photo-preview";
    preview.append(createTextElement("span", "photo-placeholder", "Foto não enviada"));
    slot.append(preview);

    const status = createTextElement("p", "photo-slot-status", "Aguardando captura");
    const input = document.createElement("input");
    input.type = "file";
    input.accept = "image/jpeg,image/png,image/webp";
    input.capture = "user";
    input.hidden = true;
    input.addEventListener("change", () => {
      const file = input.files?.[0];
      if (file) void uploadFacePhoto(record.id, angle, file, slot, input);
    });
    const choose = document.createElement("button");
    choose.type = "button";
    choose.className = "button button-secondary";
    choose.textContent = "Capturar / selecionar";
    choose.disabled = !["recenseador", "gestor"].includes(currentUser?.role);
    choose.addEventListener("click", () => input.click());
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "button button-quiet photo-remove";
    remove.textContent = "Remover";
    remove.hidden = !["recenseador", "gestor"].includes(currentUser?.role);
    remove.addEventListener("click", async () => {
      remove.disabled = true;
      try {
        await apiRequest(`/censo/${record.id}/photos/${angle}`, {
          method: "DELETE",
        });
        showToast("Foto removida e ação auditada.");
        void loadPhotoSlots(record.id, grid);
        void loadChecklistIndicator(record.id);
      } catch (error) {
        status.textContent = error.message;
      } finally {
        remove.disabled = false;
      }
    });
    const actions = document.createElement("div");
    actions.className = "photo-slot-actions";
    actions.append(choose, remove);
    slot.append(status, input, actions);
    grid.append(slot);
  }
  section.append(heading, grid);
  void loadPhotoSlots(record.id, grid);
  return section;
}

async function loadPhotoSlots(recordId, container) {
  try {
    const result = await apiRequest(
      `/censo/${recordId}/photos?limit=100&offset=0`,
    );
    const byAngle = new Map(result.items.map((photo) => [photo.angle, photo]));
    for (const [angle] of PHOTO_ANGLES) {
      const slot = container.querySelector(`[data-angle="${angle}"]`);
      if (!slot) continue;
      const preview = slot.querySelector(".face-photo-preview");
      const status = slot.querySelector(".photo-slot-status");
      const photo = byAngle.get(angle);
      if (!photo) {
        preview.replaceChildren(
          createTextElement("span", "photo-placeholder", "Foto não enviada"),
        );
        status.textContent = "Aguardando captura";
        slot.querySelector(".photo-remove").hidden = true;
        continue;
      }
      const key = `${recordId}:${angle}`;
      const previousUrl = photoObjectUrls.get(key);
      if (previousUrl) URL.revokeObjectURL(previousUrl);
      const response = await apiFileRequest(
        `/censo/${recordId}/photos/${angle}/content`,
      );
      const objectUrl = URL.createObjectURL(await response.blob());
      photoObjectUrls.set(key, objectUrl);
      const image = document.createElement("img");
      image.src = objectUrl;
      image.alt = `Foto ${angle}`;
      image.loading = "lazy";
      preview.replaceChildren(image);
      status.textContent = `Enviada · ${new Date(photo.created_at).toLocaleString("pt-BR")}`;
      slot.querySelector(".photo-remove").hidden = false;
    }
  } catch (error) {
    container.querySelectorAll(".photo-slot-status").forEach((item) => {
      item.textContent = error.message;
    });
  }
}

async function uploadFacePhoto(recordId, angle, file, slot, input) {
  const status = slot.querySelector(".photo-slot-status");
  const choose = slot.querySelector(".photo-slot-actions .button-secondary");
  if (file.size > 10 * 1024 * 1024) {
    status.textContent = "O arquivo excede o limite de 10 MiB.";
    input.value = "";
    return;
  }
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
    status.textContent = "Selecione uma foto JPEG, PNG ou WebP.";
    input.value = "";
    return;
  }
  choose.disabled = true;
  status.textContent = "Enviando e verificando integridade…";
  try {
    const checksum = await sha256Hex(file);
    const body = new FormData();
    body.append("file", file);
    const response = await apiFileRequest(
      `/censo/${recordId}/photos/${slot.dataset.angle}`,
      {
        method: "PUT",
        headers: { "X-Content-SHA256": checksum },
        body,
      },
    );
    await response.json();
    status.textContent = "Foto protegida e registrada na trilha de auditoria.";
    showToast("Foto enviada com sucesso.");
    await loadPhotoSlots(recordId, slot.parentElement);
    void loadChecklistIndicator(recordId);
  } catch (error) {
    status.textContent = error.message;
  } finally {
    choose.disabled = false;
    input.value = "";
  }
}

function renderRecordDocuments(record) {
  const section = document.createElement("section");
  section.className = "panel record-documents-panel";
  section.append(
    createTextElement("h3", "record-documents-title", "Checklist documental RPPS"),
    createTextElement("p", "muted", "Envie os documentos exigidos para este órgão e categoria."),
  );
  const checklist = document.createElement("div");
  checklist.className = "record-checklist";
  const uploads = document.createElement("div");
  uploads.className = "document-upload-list";
  const submitted = document.createElement("div");
  submitted.className = "submitted-document-list";
  submitted.append(createTextElement("p", "muted", "Carregando documentos enviados…"));
  section.append(checklist, uploads, submitted);
  void loadRecordDocuments(record, checklist, uploads, submitted);
  return section;
}

async function loadRecordDocuments(record, checklist, uploads, submitted) {
  const query = new URLSearchParams({ limit: "100", offset: "0" });
  if (record.organization_id) query.set("organization_id", String(record.organization_id));
  if (record.category) query.set("category", record.category);
  try {
    const [summary, documentPage, parameterPage] = await Promise.all([
      apiRequest(`/censo/${record.id}/checklist`),
      apiRequest(`/censo/${record.id}/documents?limit=100&offset=0`),
      apiRequest(`/document-parameters?${query.toString()}`),
    ]);
    checklist.replaceChildren();
    if (summary.documents.length === 0) {
      checklist.append(
        createTextElement(
          "p",
          "muted",
          "Nenhum parâmetro documental foi configurado para este escopo.",
        ),
      );
    }
    const parameters = new Map(parameterPage.items.map((item) => [item.id, item]));
    summary.documents.forEach((item) => {
      const row = document.createElement("article");
      row.className = `checklist-item${item.has_critical_pending ? " is-pending" : " is-complete"}`;
      row.append(
        createTextElement("strong", "", item.label),
        createTextElement(
          "span",
          "",
          `${item.valid_count}/${item.minimum_count} válidos · ${item.pending_count} em análise · ${item.expired_count} expirados`,
        ),
      );
      if (item.has_critical_pending) {
        row.append(createTextElement("span", "status-pill pendente", "Pendência"));
      } else {
        row.append(createTextElement("span", "status-pill validado", "Conforme"));
      }
      checklist.append(row);

      const parameter = parameters.get(item.parameter_id);
      if (
        parameter &&
        ["recenseador", "gestor"].includes(currentUser?.role)
      ) {
        const label = document.createElement("label");
        label.className = "document-upload-control";
        label.append(
          createTextElement("span", "", `Enviar ${parameter.label}`),
        );
        const input = document.createElement("input");
        input.type = "file";
        input.accept = parameter.allowed_mime_types.join(",");
        input.addEventListener("change", () => {
          const file = input.files?.[0];
          if (file) void uploadCensoDocument(record.id, parameter, file, label, input);
        });
        label.append(input);
        uploads.append(label);
      }
    });
    if (summary.requires_triple_photo) {
      const angles = summary.missing_photo_angles.length
        ? `Faltam fotos: ${summary.missing_photo_angles.join(", ")}.`
        : "As três fotos exigidas foram enviadas.";
      checklist.prepend(
        createTextElement(
          "p",
          summary.missing_photo_angles.length ? "message" : "message success",
          angles,
        ),
      );
    }
    renderSubmittedDocuments(record.id, documentPage.items, parameters, submitted);
  } catch (error) {
    checklist.replaceChildren(createTextElement("p", "message", error.message));
    uploads.replaceChildren();
    submitted.replaceChildren();
  }
}

async function uploadCensoDocument(recordId, parameter, file, label, input) {
  const statusText = createTextElement("span", "muted", "Enviando documento…");
  label.append(statusText);
  const allowedTypes = parameter.allowed_mime_types;
  if (!allowedTypes.includes(file.type)) {
    statusText.textContent = "O tipo do arquivo não é permitido para este documento.";
    input.value = "";
    return;
  }
  if (file.size > 25 * 1024 * 1024) {
    statusText.textContent = "O arquivo excede o limite de 25 MiB.";
    input.value = "";
    return;
  }
  try {
    const checksum = await sha256Hex(file);
    const body = new FormData();
    body.append("file", file);
    const response = await apiFileRequest(
      `/censo/${recordId}/documents/${parameter.id}`,
      {
        method: "POST",
        headers: { "X-Content-SHA256": checksum },
        body,
      },
    );
    await response.json();
    statusText.textContent = "Documento enviado para validação.";
    showToast("Documento enviado e auditado.");
    await loadRecordDetail(recordId, "documents");
    void loadChecklistIndicator(recordId);
  } catch (error) {
    statusText.textContent = error.message;
  } finally {
    input.value = "";
  }
}

function renderSubmittedDocuments(recordId, documents, parameters, container) {
  container.replaceChildren(createTextElement("h4", "", "Documentos enviados"));
  if (documents.length === 0) {
    container.append(createTextElement("p", "muted", "Nenhum documento enviado."));
    return;
  }
  documents.forEach((item) => {
    const row = document.createElement("article");
    row.className = "submitted-document";
    const parameter = parameters.get(item.parameter_id);
    const metadata = document.createElement("div");
    metadata.append(
      createTextElement("strong", "", parameter?.label || `Documento #${item.id}`),
      createTextElement(
        "span",
        "muted",
        `${STATUS_LABELS[item.status] || item.status} · ${new Date(item.created_at).toLocaleDateString("pt-BR")}`,
      ),
    );
    row.append(metadata);
    const download = document.createElement("button");
    download.type = "button";
    download.className = "button button-secondary";
    download.textContent = "Baixar";
    download.addEventListener("click", () => void downloadDocument(recordId, item.id));
    row.append(download);
    if (currentUser?.role === "gestor") {
      const statusSelect = document.createElement("select");
      statusSelect.setAttribute("aria-label", `Validar documento ${item.id}`);
      statusSelect.append(new Option("Alterar status", ""));
      statusSelect.append(new Option("Validado", "validado"));
      statusSelect.append(new Option("Rejeitado", "rejeitado"));
      statusSelect.addEventListener("change", async () => {
        if (!statusSelect.value) return;
        try {
          await apiRequest(`/documents/${item.id}`, {
            method: "PATCH",
            body: JSON.stringify({ status: statusSelect.value }),
          });
          showToast("Validação documental registrada.");
          await loadRecordDetail(recordId, "documents");
        } catch (error) {
          showToast(error.message);
          statusSelect.value = "";
        }
      });
      row.append(statusSelect);
    }
    container.append(row);
  });
}

async function downloadDocument(recordId, documentId) {
  try {
    const response = await apiFileRequest(
      `/censo/${recordId}/documents/${documentId}/content`,
    );
    const objectUrl = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = `documento-${documentId}`;
    link.click();
    URL.revokeObjectURL(objectUrl);
  } catch (error) {
    showToast(error.message);
  }
}

async function loadChecklistIndicator(recordId) {
  const indicator = document.querySelector("#record-compliance-indicator");
  if (!indicator || currentRecord?.id !== recordId) return;
  try {
    const checklist = await apiRequest(`/censo/${recordId}/checklist`);
    indicator.textContent = checklist.has_critical_pending
      ? "Checklist RPPS: com pendências"
      : "Checklist RPPS: conforme";
    indicator.className = `status-pill ${checklist.has_critical_pending ? "pendente" : "validado"}`;
  } catch (error) {
    indicator.textContent = `Checklist indisponível: ${error.message}`;
    indicator.className = "status-pill inconsistente";
  }
}

function formatParameterScope(parameter) {
  const organization = parameter.organization_id
    ? organizationName(parameter.organization_id)
    : "Todos os órgãos";
  const category = parameter.category
    ? CATEGORY_LABELS[parameter.category]
    : "Todas as categorias";
  return `${organization} · ${category}`;
}

function resetParameterEditor() {
  parameterEditId = null;
  elements.parameterForm.reset();
  elements.parameterForm.querySelector("#parameter-form-heading").textContent =
    "Novo parâmetro";
  elements.parameterForm.querySelector("#save-document-parameter").textContent =
    "Salvar parâmetro";
  elements.parameterMessage.textContent = "";
}

function fillParameterEditor(parameter) {
  parameterEditId = parameter.id;
  elements.parameterForm.elements.label.value = parameter.label;
  elements.parameterForm.elements.document_type.value = parameter.document_type;
  elements.parameterOrganization.value = parameter.organization_id
    ? String(parameter.organization_id)
    : "";
  elements.parameterForm.elements.category.value = parameter.category || "";
  elements.parameterForm.elements.allowed_mime_types.value =
    parameter.allowed_mime_types.join(", ");
  elements.parameterForm.elements.minimum_count.value = String(
    parameter.minimum_count,
  );
  elements.parameterForm.elements.validity_days.value =
    parameter.validity_days ?? "";
  elements.parameterForm.elements.required.checked = parameter.required;
  elements.parameterForm.elements.requires_triple_photo.checked =
    parameter.requires_triple_photo;
  elements.parameterForm.querySelector("#parameter-form-heading").textContent =
    `Editando: ${parameter.label}`;
  elements.parameterForm.querySelector("#save-document-parameter").textContent =
    "Salvar alterações";
  elements.parameterMessage.textContent = "";
  elements.parameterForm.elements.label.focus();
}

async function loadDocumentParametersDialog() {
  const list = document.querySelector("#document-parameter-list");
  list.replaceChildren(createTextElement("p", "muted", "Carregando parâmetros…"));
  try {
    const result = await apiRequest("/document-parameters?limit=100&offset=0");
    list.replaceChildren();
    if (result.items.length === 0) {
      list.append(
        createTextElement(
          "p",
          "muted",
          "Ainda não há parâmetros. Use “Novo parâmetro” para cadastrar o primeiro.",
        ),
      );
      return;
    }
    result.items.forEach((parameter) => {
      const row = document.createElement("article");
      row.className = "parameter-list-item";
      const details = document.createElement("div");
      details.append(
        createTextElement("strong", "", parameter.label),
        createTextElement("span", "muted", parameter.document_type),
        createTextElement("span", "muted", formatParameterScope(parameter)),
        createTextElement(
          "span",
          "muted",
          `${parameter.required ? "Obrigatório" : "Opcional"} · mínimo ${parameter.minimum_count} · ${parameter.allowed_mime_types.join(", ")}`,
        ),
      );
      row.append(details);
      const actions = document.createElement("div");
      actions.className = "parameter-list-actions";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.className = "button button-secondary";
      edit.textContent = "Editar";
      edit.addEventListener("click", () => fillParameterEditor(parameter));
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "button button-quiet";
      remove.textContent = "Excluir";
      remove.addEventListener("click", () => {
        void deleteDocumentParameter(parameter);
      });
      actions.append(edit, remove);
      row.append(actions);
      list.append(row);
    });
  } catch (error) {
    list.replaceChildren(createTextElement("p", "message", error.message));
  }
}

async function deleteDocumentParameter(parameter) {
  if (!window.confirm(`Excluir o parâmetro “${parameter.label}”?`)) return;
  try {
    await apiRequest(`/document-parameters/${parameter.id}`, {
      method: "DELETE",
    });
    resetParameterEditor();
    await loadDocumentParametersDialog();
    showToast("Parâmetro documental excluído.");
    if (currentRoute.name === "documents") void loadDocumentsPage();
  } catch (error) {
    setMessage(elements.parameterMessage, error.message);
  }
}

async function saveDocumentParameter(event) {
  event.preventDefault();
  const form = elements.parameterForm.elements;
  const payload = {
    label: form.label.value.trim(),
    document_type: form.document_type.value.trim(),
    organization_id: form.organization_id.value
      ? Number(form.organization_id.value)
      : null,
    category: form.category.value || null,
    allowed_mime_types: form.allowed_mime_types.value
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean),
    minimum_count: Number(form.minimum_count.value),
    validity_days: form.validity_days.value
      ? Number(form.validity_days.value)
      : null,
    required: form.required.checked,
    requires_triple_photo: form.requires_triple_photo.checked,
  };
  const saveButton = document.querySelector("#save-document-parameter");
  saveButton.disabled = true;
  setMessage(elements.parameterMessage, "Salvando configuração…", "success");
  try {
    const updating = parameterEditId !== null;
    await apiRequest(
      updating
        ? `/document-parameters/${parameterEditId}`
        : "/document-parameters",
      {
        method: updating ? "PATCH" : "POST",
        body: JSON.stringify(payload),
      },
    );
    resetParameterEditor();
    await loadDocumentParametersDialog();
    showToast(
      updating ? "Parâmetro documental atualizado." : "Parâmetro documental criado.",
    );
    if (currentRoute.name === "documents") void loadDocumentsPage();
  } catch (error) {
    setMessage(elements.parameterMessage, error.message);
  } finally {
    saveButton.disabled = false;
  }
}

async function loadDocumentsPage() {
  setRouteMessage(elements.documentMessage, "Carregando documentos…", "loading");
  elements.documentList.replaceChildren();
  elements.documentEmpty.hidden = true;
  const query = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(documentPageOffset),
  });
  const statusFilter = elements.documentStatusFilter.value;
  const search = elements.documentSearch.value.trim();
  if (statusFilter) query.set("status", statusFilter);
  if (search) query.set("q", search);
  try {
    const [summary, page, parameters] = await Promise.all([
      apiRequest("/documents/summary"),
      apiRequest(`/documents?${query.toString()}`),
      apiRequest("/document-parameters?limit=100&offset=0"),
    ]);
    elements.documentTotal.textContent = String(summary.total);
    elements.documentPending.textContent = String(summary.pending);
    elements.documentValidated.textContent = String(summary.validated);
    elements.documentRejected.textContent = String(summary.rejected);
    elements.documentExpired.textContent = String(summary.expired);
    const parameterLabels = new Map(
      parameters.items.map((item) => [item.id, item.label]),
    );
    page.items.forEach((item) => {
      const row = document.createElement("article");
      row.className = "global-document-row";
      const details = document.createElement("div");
      details.append(
        createTextElement(
          "strong",
          "",
          parameterLabels.get(item.parameter_id) || `Documento #${item.id}`,
        ),
        createTextElement(
          "span",
          "muted",
          `Segurado #${item.record_id} · ${item.mime_type} · ${new Date(item.created_at).toLocaleString("pt-BR")}`,
        ),
      );
      const status = createTextElement(
        "span",
        `status-pill ${item.status}`,
        item.status === "validado"
          ? "Validado"
          : item.status === "rejeitado"
            ? "Rejeitado"
            : "Pendente",
      );
      row.append(details, status);
      const actions = document.createElement("div");
      actions.className = "document-row-actions";
      const download = document.createElement("button");
      download.type = "button";
      download.className = "button button-secondary";
      download.textContent = "Baixar";
      download.addEventListener("click", () => {
        void downloadDocument(item.record_id, item.id);
      });
      actions.append(download);
      if (currentUser?.role === "gestor") {
        const review = document.createElement("select");
        review.setAttribute("aria-label", `Validar documento ${item.id}`);
        review.append(new Option("Alterar status", ""));
        review.append(new Option("Validado", "validado"));
        review.append(new Option("Rejeitado", "rejeitado"));
        review.addEventListener("change", async () => {
          if (!review.value) return;
          try {
            await apiRequest(`/documents/${item.id}`, {
              method: "PATCH",
              body: JSON.stringify({ status: review.value }),
            });
            showToast("Validação documental registrada.");
            void loadDocumentsPage();
          } catch (error) {
            showToast(error.message);
            review.value = "";
          }
        });
        actions.append(review);
      }
      row.append(actions);
      elements.documentList.append(row);
    });
    elements.documentEmpty.hidden = page.items.length > 0;
    const pageCount = Math.max(1, Math.ceil(page.total / PAGE_SIZE));
    const currentPage = Math.floor(documentPageOffset / PAGE_SIZE) + 1;
    elements.documentPageLabel.textContent = `${page.total} documento(s)`;
    elements.documentPageCounter.textContent = `Página ${currentPage} de ${pageCount}`;
    elements.documentPreviousPage.disabled = currentPage <= 1;
    elements.documentNextPage.disabled = currentPage >= pageCount;
    setRouteMessage(elements.documentMessage, "");
  } catch (error) {
    elements.documentEmpty.hidden = false;
    setRouteMessage(elements.documentMessage, error.message);
  }
}

function renderDetailTab(record, tabName) {
  const panel = document.createElement("div");
  panel.className = "detail-tab-panel";
  if (tabName === "information") {
    const personalFields = [
      ["Nome completo", record.name || "Não fornecido pela API"],
      ["CPF", record.cpf],
      ["Idade", "Não fornecida pela API"],
    ];
    const functionalFields = [
      ["Matrícula", record.matricula],
      ["Categoria", CATEGORY_LABELS[record.category] || record.category],
      ["Cargo / vínculo", record.vinculo],
      ["Situação no censo", STATUS_LABELS[record.status] || record.status],
      ["Termo de veracidade", record.truthfulness_term_signed ? "Assinado" : "Pendente"],
    ];
    const personalCount = personalFields.filter(([, value]) =>
      value && !String(value).startsWith("Não fornecido"),
    ).length;
    const functionalCount = functionalFields.filter(([, value]) =>
      value && !String(value).startsWith("Não fornecido"),
    ).length;
    panel.append(
      makeDetailSection("Dados Pessoais", `${personalCount}/${personalFields.length} preenchidos`, personalFields),
      makeDetailSection("Dados Funcionais", `${functionalCount}/${functionalFields.length} preenchidos`, functionalFields),
    );
  } else if (tabName === "documents") {
    panel.append(renderPhotoCapture(record), renderRecordDocuments(record));
  } else {
    const descriptions = {
      addresses: ["Endereços & Contatos", "A API atual não disponibiliza endereços ou contatos."],
      dependents: ["Dependentes", "A API atual não disponibiliza dados de dependentes."],
    };
    const [title, description] = descriptions[tabName];
    const empty = document.createElement("div");
    empty.className = "empty-state panel empty-panel detail-empty";
    empty.append(
      createTextElement("strong", "", `${title} indisponíveis`),
      createTextElement("span", "", description),
    );
    panel.append(empty);
  }
  return panel;
}

function renderRecordDetail(record, selectedTab = "information") {
  currentRecord = record;
  for (const [key, objectUrl] of photoObjectUrls) {
    if (key.startsWith(`${record.id}:`)) {
      URL.revokeObjectURL(objectUrl);
      photoObjectUrls.delete(key);
    }
  }
  elements.detailContent.replaceChildren();
  const back = document.createElement("button");
  back.type = "button";
  back.className = "back-link";
  back.textContent = "Voltar para a lista";
  back.addEventListener("click", () => navigateTo("/segurados"));

  const summary = document.createElement("section");
  summary.className = "panel detail-summary";
  const avatar = createTextElement("span", "detail-avatar", "S");
  const identity = document.createElement("div");
  identity.className = "detail-identity";
  identity.append(
    createTextElement("h2", "", record.name || `Segurado #${record.id}`),
    createTextElement("span", "muted", `CPF ${record.cpf}`),
  );
  const badges = document.createElement("div");
  badges.className = "detail-badges";
  badges.append(
    createTextElement("span", "status-pill", CATEGORY_LABELS[record.category] || record.category),
    createTextElement("span", `status-pill ${record.status}`, STATUS_LABELS[record.status] || record.status),
  );
  const identityBlock = document.createElement("div");
  identityBlock.className = "detail-identity-block";
  identityBlock.append(avatar, identity, badges);
  const meta = document.createElement("div");
  meta.className = "detail-summary-meta";
  const enrollment = document.createElement("label");
  enrollment.className = "enrollment-select";
  enrollment.append(createTextElement("span", "", "Matrícula"));
  const enrollmentValue = document.createElement("select");
  enrollmentValue.disabled = true;
  const option = document.createElement("option");
  option.textContent = record.matricula;
  enrollmentValue.append(option);
  enrollment.append(enrollmentValue);
  meta.append(
    enrollment,
    makeDetailField("Órgão", organizationName(record.organization_id)),
    makeDetailField("Status no censo", STATUS_LABELS[record.status] || record.status),
    makeDetailField("Endereço / cargo", record.vinculo),
  );
  const complianceIndicator = createTextElement(
    "span",
    "status-pill",
    "Checklist RPPS: carregando",
  );
  complianceIndicator.id = "record-compliance-indicator";
  meta.append(complianceIndicator);
  summary.append(identityBlock, meta);

  const toolbar = document.createElement("div");
  toolbar.className = "detail-toolbar";
  const tabs = document.createElement("div");
  tabs.className = "detail-tabs";
  const tabNames = [
    ["information", "Informações"],
    ["addresses", "Endereços & Contatos"],
    ["dependents", "Dependentes"],
    ["documents", "Documentos"],
  ];
  tabNames.forEach(([key, label]) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `detail-tab${key === selectedTab ? " active" : ""}`;
    button.textContent = label;
    button.setAttribute("aria-selected", String(key === selectedTab));
    button.addEventListener("click", () => renderRecordDetail(record, key));
    tabs.append(button);
  });
  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "button button-primary";
  edit.textContent = "Editar cadastro";
  edit.hidden = !["recenseador", "gestor"].includes(currentUser?.role);
  edit.addEventListener("click", () => openRecordDialog(record));
  toolbar.append(tabs, edit);
  elements.detailContent.append(back, summary, toolbar, renderDetailTab(record, selectedTab));
  void loadChecklistIndicator(record.id);
}

async function loadRecordDetail(recordId, selectedTab = "information") {
  elements.detailContent.replaceChildren(
    createTextElement("p", "loading-state", "Carregando dados do segurado…"),
  );
  try {
    const record = await apiRequest(`/censo/${recordId}`);
    renderRecordDetail(record, selectedTab);
  } catch (error) {
    const state = document.createElement("div");
    state.className = "empty-state panel empty-panel";
    state.append(
      createTextElement("strong", "", "Não foi possível carregar o segurado"),
      createTextElement("span", "", error.message),
    );
    elements.detailContent.replaceChildren(state);
  }
}

function renderStatusControl(record) {
  const select = document.createElement("select");
  select.className = "status-select";
  select.setAttribute("aria-label", `Status do segurado ${record.id}`);
  VALID_STATUSES.forEach((status) => {
    const option = document.createElement("option");
    option.value = status;
    option.textContent = STATUS_LABELS[status];
    option.selected = status === record.status;
    select.append(option);
  });
  select.addEventListener("change", () => updateStatus(record.id, select.value));
  return select;
}

function renderInsuredCard(record) {
  const card = document.createElement("article");
  card.className = "panel insured-card";
  const top = document.createElement("div");
  top.className = "insured-card-top";
  const initials = createTextElement("span", "insured-avatar", "S");
  const identity = document.createElement("div");
  identity.className = "insured-identity";
  identity.append(
    createTextElement("h3", "", record.name || `Segurado #${record.id}`),
    createTextElement("span", "muted", `Matrícula ${record.matricula}`),
  );
  const status = createTextElement(
    "span",
    `status-pill ${record.status}`,
    STATUS_LABELS[record.status] || record.status,
  );
  const open = document.createElement("button");
  open.type = "button";
  open.className = "button button-secondary detail-action";
  open.textContent = "Ver detalhes";
  open.addEventListener("click", () => navigateTo(`/segurados/${record.id}`));
  top.append(initials, identity, status, open);

  const fields = document.createElement("div");
  fields.className = "insured-card-fields";
  [
    ["CPF", record.cpf],
    ["Categoria", CATEGORY_LABELS[record.category] || record.category],
    ["Cargo / vínculo", record.vinculo],
    ["Órgão", organizationName(record.organization_id)],
    ["Idade", "Não informada pela API"],
    ["Vínculos / dependentes", "Não informado pela API"],
  ].forEach(([label, value]) => {
    const field = document.createElement("div");
    field.className = "insured-field";
    field.append(
      createTextElement("span", "", label),
      createTextElement("strong", "", value),
    );
    fields.append(field);
  });

  const bottom = document.createElement("div");
  bottom.className = "insured-card-bottom";
  bottom.append(
    createTextElement("span", "muted", `Situação funcional: ${record.status}`),
    createTextElement(
      "span",
      "muted",
      record.truthfulness_term_signed ? "Termo assinado" : "Termo pendente",
    ),
  );
  if (["recenseador", "gestor"].includes(currentUser?.role)) {
    const control = renderStatusControl(record);
    bottom.append(control);
  }
  card.append(top, fields, bottom);
  return card;
}

function renderListPagination(total) {
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const currentPage = Math.floor(pageOffset / PAGE_SIZE) + 1;
  elements.pageLabel.textContent = `Página ${currentPage} de ${pageCount}`;
  elements.previousPage.disabled = currentPage <= 1;
  elements.nextPage.disabled = currentPage >= pageCount;
}

async function loadInsured() {
  const filters = selectedFilters();
  const query = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(pageOffset),
  });
  for (const [key, value] of Object.entries(filters)) {
    if (value) query.set(key, value);
  }
  elements.insuredList.replaceChildren();
  elements.insuredEmpty.hidden = true;
  setRouteMessage(elements.insuredMessage, "Carregando segurados…", "loading");
  if (filters.organization_id) query.set("organization_id", filters.organization_id);
  try {
    const result = await apiRequest(`/censo?${query.toString()}`);
    currentRecords = result.items;
    elements.recordTotal.textContent = `${result.total} segurados`;
    result.items.forEach((record) => elements.insuredList.append(renderInsuredCard(record)));
    elements.insuredEmpty.hidden = result.items.length > 0;
    renderListPagination(result.total);
    setRouteMessage(elements.insuredMessage, "");
  } catch (error) {
    elements.recordTotal.textContent = "— segurados";
    elements.insuredEmpty.hidden = false;
    setRouteMessage(elements.insuredMessage, error.message);
    elements.previousPage.disabled = true;
    elements.nextPage.disabled = true;
  }
}

async function loadRecords() {
  renderRouteHeader();
  elements.dashboardPage.hidden = currentRoute.name !== "dashboard";
  elements.insuredPage.hidden = currentRoute.name !== "insured";
  elements.detailPage.hidden = currentRoute.name !== "detail";
  elements.documentsPage.hidden = currentRoute.name !== "documents";
  if (currentRoute.name === "dashboard") return loadDashboard();
  if (currentRoute.name === "insured") return loadInsured();
  if (currentRoute.name === "detail") return loadRecordDetail(currentRoute.id);
  if (currentRoute.name === "documents") return loadDocumentsPage();
  currentRecord = null;
}

async function updateStatus(recordId, newStatus) {
  try {
    await apiRequest(`/censo/${recordId}`, {
      method: "PATCH",
      body: JSON.stringify({ status: newStatus }),
    });
    showToast("Status atualizado e registrado para auditoria.");
    await loadRecords();
  } catch (error) {
    showToast(error.message);
    await loadRecords();
  }
}

function openRecordDialog(record = null) {
  editingRecordId = record?.id ?? null;
  elements.recordForm.reset();
  elements.recordMessage.textContent = "";
  elements.recordDialog.querySelector("h2").textContent = record
    ? "Editar segurado"
    : "Novo segurado";
  elements.saveRecord.textContent = record ? "Salvar alterações" : "Salvar registro";
  if (record) {
    elements.recordOrganization.value = record.organization_id
      ? String(record.organization_id)
      : "";
    elements.recordForm.elements.matricula.value = record.matricula;
    elements.recordForm.elements.cpf.value = record.cpf;
    elements.recordForm.elements.category.value = record.category;
    elements.recordForm.elements.vinculo.value = record.vinculo;
    elements.recordForm.elements.truthfulness_term_signed.checked =
      record.truthfulness_term_signed;
  }
  elements.recordDialog.showModal();
}

async function saveRecord(event) {
  event.preventDefault();
  const form = new FormData(elements.recordForm);
  elements.saveRecord.disabled = true;
  setMessage(elements.recordMessage, "Salvando registro…", "success");
  const payload = {
    organization_id: form.get("organization_id")
      ? Number(form.get("organization_id"))
      : null,
    matricula: String(form.get("matricula")).trim(),
    cpf: String(form.get("cpf")).trim(),
    category: form.get("category"),
    vinculo: String(form.get("vinculo")).trim(),
    truthfulness_term_signed: form.get("truthfulness_term_signed") === "on",
  };
  try {
    const updating = editingRecordId !== null;
    await apiRequest(updating ? `/censo/${editingRecordId}` : "/censo", {
      method: updating ? "PATCH" : "POST",
      body: JSON.stringify(payload),
    });
    elements.recordForm.reset();
    elements.recordDialog.close();
    const changedId = editingRecordId;
    editingRecordId = null;
    if (changedId && currentRoute.name === "detail") {
      await loadRecordDetail(changedId);
    } else {
      pageOffset = 0;
      await loadRecords();
    }
    showToast(updating ? "Cadastro atualizado e auditado." : "Segurado criado e auditado.");
  } catch (error) {
    setMessage(elements.recordMessage, error.message);
  } finally {
    elements.saveRecord.disabled = false;
  }
}

function exportCurrentReport() {
  const rows = [
    ["ID", "Matrícula", "CPF", "Categoria", "Vínculo", "Status", "Termo"],
    ...currentRecords.map((record) => [
      record.id,
      record.matricula,
      record.cpf,
      CATEGORY_LABELS[record.category] || record.category,
      record.vinculo,
      STATUS_LABELS[record.status] || record.status,
      record.truthfulness_term_signed ? "Assinado" : "Pendente",
    ]),
  ];
  const csv = rows
    .map((row) =>
      row
        .map((value) => `"${String(value ?? "").replaceAll('"', '""')}"`)
        .join(";"),
    )
    .join("\r\n");
  const url = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "relatorio-segurados.csv";
  link.click();
  URL.revokeObjectURL(url);
}

async function logout() {
  try {
    await apiRequest("/auth/logout", { method: "POST" });
  } catch {
    // A sessão local precisa ser limpa mesmo se a API estiver indisponível.
  } finally {
    clearSession();
    showAuth();
    useTab("login");
    showToast("Sessão encerrada.");
  }
}

elements.loginTab.addEventListener("click", () => useTab("login"));
elements.registerTab.addEventListener("click", () => useTab("register"));
elements.authModeToggle.addEventListener("click", () => {
  useTab(elements.registerForm.hidden ? "register" : "login");
});
elements.forgotPassword.addEventListener("click", (event) => {
  event.preventDefault();
  setMessage(
    elements.authMessage,
    "Para redefinir sua senha, solicite apoio ao administrador do sistema.",
    "info",
  );
});
elements.togglePassword.addEventListener("click", () => {
  const revealPassword = elements.loginPassword.type === "password";
  elements.loginPassword.type = revealPassword ? "text" : "password";
  elements.togglePassword.textContent = revealPassword ? "Ocultar" : "Mostrar";
  elements.togglePassword.setAttribute(
    "aria-label",
    revealPassword ? "Ocultar senha" : "Mostrar senha",
  );
  elements.togglePassword.setAttribute("aria-pressed", String(revealPassword));
});
elements.loginForm.addEventListener("submit", submitLogin);
elements.registerForm.addEventListener("submit", submitRegistration);
document.querySelectorAll("[data-route]").forEach((link) => {
  link.addEventListener("click", (event) => {
    event.preventDefault();
    navigateTo(link.dataset.route);
  });
});
window.addEventListener("popstate", () => {
  currentRoute = routeFromLocation();
  void loadRecords();
});
elements.globalSearchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  elements.filterSearch.value = elements.globalSearch.value.trim();
  navigateTo("/segurados");
});
elements.filterForm.addEventListener("submit", (event) => {
  event.preventDefault();
  pageOffset = 0;
  void loadRecords();
});
elements.toggleFilters.addEventListener("click", () => {
  const expanded = elements.toggleFilters.getAttribute("aria-expanded") === "true";
  elements.toggleFilters.setAttribute("aria-expanded", String(!expanded));
  elements.advancedFilters.hidden = expanded;
  elements.toggleFilters.textContent = expanded ? "Mostrar filtros" : "Ocultar filtros";
});
elements.previousPage.addEventListener("click", () => {
  pageOffset = Math.max(0, pageOffset - PAGE_SIZE);
  void loadRecords();
});
elements.nextPage.addEventListener("click", () => {
  pageOffset += PAGE_SIZE;
  void loadRecords();
});
elements.newRecordButton.addEventListener("click", () => openRecordDialog());
elements.exportReport.addEventListener("click", exportCurrentReport);
elements.dashboardRefresh.addEventListener("click", () => void loadRecords());
elements.documentRefresh.addEventListener("click", () => void loadDocumentsPage());
elements.documentSearchButton.addEventListener("click", () => {
  documentPageOffset = 0;
  void loadDocumentsPage();
});
elements.documentSearch.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    documentPageOffset = 0;
    void loadDocumentsPage();
  }
});
elements.documentStatusFilter.addEventListener("change", () => {
  documentPageOffset = 0;
  void loadDocumentsPage();
});
elements.documentPreviousPage.addEventListener("click", () => {
  documentPageOffset = Math.max(0, documentPageOffset - PAGE_SIZE);
  void loadDocumentsPage();
});
elements.documentNextPage.addEventListener("click", () => {
  documentPageOffset += PAGE_SIZE;
  void loadDocumentsPage();
});
elements.manageDocumentParameters.addEventListener("click", () => {
  resetParameterEditor();
  elements.parameterDialog.showModal();
  void loadDocumentParametersDialog();
});
document.querySelector("#new-document-parameter").addEventListener("click", () => {
  resetParameterEditor();
  document.querySelector("#parameter-label").focus();
});
document.querySelector("#close-document-parameter-dialog").addEventListener(
  "click",
  () => elements.parameterDialog.close(),
);
document.querySelector("#cancel-document-parameter").addEventListener(
  "click",
  () => {
    resetParameterEditor();
    elements.parameterDialog.close();
  },
);
elements.parameterDialog.addEventListener("close", resetParameterEditor);
elements.parameterForm.addEventListener("submit", saveDocumentParameter);
document.querySelector("#close-dialog").addEventListener("click", () => elements.recordDialog.close());
document.querySelector("#cancel-record").addEventListener("click", () => elements.recordDialog.close());
elements.recordDialog.addEventListener("close", () => {
  editingRecordId = null;
});
elements.recordForm.addEventListener("submit", saveRecord);
elements.logoutButton.addEventListener("click", () => void logout());

async function initialize() {
  if (!token("access")) {
    showAuth();
    return;
  }
  try {
    await loadCurrentUser();
  } catch {
    if (token("refresh") && await refreshAccessToken()) {
      try {
        await loadCurrentUser();
        return;
      } catch {
        clearSession();
      }
    } else {
      clearSession();
    }
    showAuth();
  }
}

void initialize();
