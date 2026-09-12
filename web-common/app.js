(() => {
  "use strict";

  const ROLE = window.PAUSE_ROLE === "family" ? "family" : "elder";
  const IS_ELDER = ROLE === "elder";
  const ROLE_LABEL = IS_ELDER ? "老人端" : "家人端";
  const STORAGE_PREFIX = ROLE;

  const ICONS = {
    back: '<path d="M19 12H5m7-7-7 7 7 7"/>',
    home: '<path d="m3 10.8 9-7.3 9 7.3v9.7a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 20.5z"/><path d="M9 22V13h6v9"/>',
    list: '<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="3.5" cy="6" r="1"/><circle cx="3.5" cy="12" r="1"/><circle cx="3.5" cy="18" r="1"/>',
    user: '<circle cx="12" cy="8" r="3.5"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6 1.7 1.7 0 0 0-.4 1.1V21h-4v-.09A1.7 1.7 0 0 0 8.6 19.4a1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1 1.7 1.7 0 0 0-1.1-.4H3v-4h.09A1.7 1.7 0 0 0 4.6 8.6a1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6 1.7 1.7 0 0 0 .4-1.1V3h4v.09A1.7 1.7 0 0 0 15.4 4.6a1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.15.38.36.72.65 1 .3.28.68.42 1.1.4H21v4h-.09A1.7 1.7 0 0 0 19.4 15Z"/>',
    camera: '<path d="M4 7.5h3l1.4-2h7.2l1.4 2h3A1.5 1.5 0 0 1 21.5 9v9A1.5 1.5 0 0 1 20 19.5H4A1.5 1.5 0 0 1 2.5 18V9A1.5 1.5 0 0 1 4 7.5Z"/><circle cx="12" cy="13.2" r="3.7"/>',
    video: '<rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10 4-2v8l-4-2z"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M9 21h6"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    folder: '<path d="M3 6.5A2.5 2.5 0 0 1 5.5 4H10l2 2h6.5A2.5 2.5 0 0 1 21 8.5v8A2.5 2.5 0 0 1 18.5 19h-13A2.5 2.5 0 0 1 3 16.5z"/>',
    text: '<path d="M5 4h14M12 4v16M8 20h8"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    chevron: '<path d="m9 18 6-6-6-6"/>',
    checkCircle: '<circle cx="12" cy="12" r="9"/><path d="m8 12 2.6 2.6L16.5 9"/>',
    xCircle: '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6m0-6-6 6"/>',
    lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
    logout: '<path d="M10 5H5v14h5M14 8l4 4-4 4M18 12H9"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9" r="1.5"/><path d="m4 18 5-5 4 4 2.5-2.5L20 19"/>',
    audio: '<path d="M9 18V5l10-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="16" cy="16" r="3"/>',
    file: '<path d="M6 2.5h8l4 4V21H6z"/><path d="M14 2.5V7h4M9 13h6M9 17h6"/>',
    bell: '<path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 8.5h18C21 16 18 16 18 9Z"/><path d="M10 21h4"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    userPlus: '<circle cx="9" cy="7" r="4"/><path d="M2 21v-2a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v2M19 8v6M16 11h6"/>',
    userMinus: '<circle cx="9" cy="7" r="4"/><path d="M2 21v-2a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v2M16 11h6"/>',
    alert: '<path d="M10.3 3.8 2.2 18a2 2 0 0 0 1.8 3h16a2 2 0 0 0 1.8-3L13.7 3.8a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-5"/>',
    send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 15H6L5 6M10 11v6M14 11v6"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/>',
    save: '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2Z"/><path d="M17 21v-8H7v8M7 3v5h8"/>',
    refresh: '<path d="M20 6v5h-5"/><path d="M4 18v-5h5"/><path d="M6.1 9a7 7 0 0 1 11.6-2.6L20 11M4 13l2.3 4.6A7 7 0 0 0 17.9 15"/>',
    volume: '<path d="M11 5 6 9H3v6h3l5 4Z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>',
    volumeOff: '<path d="M11 5 6 9H3v6h3l5 4Z"/><path d="m17 9 4 6m0-6-4 6"/>',
    upload: '<path d="M12 16V4m-5 5 5-5 5 5"/><path d="M5 20h14"/>',
    download: '<path d="M12 4v12m-5-5 5 5 5-5"/><path d="M5 20h14"/>',
    key: '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l2 2M14 9l2 2"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    eye: '<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.5"/>',
    server: '<rect x="3" y="4" width="18" height="6" rx="2"/><rect x="3" y="14" width="18" height="6" rx="2"/><path d="M7 7h.01M7 17h.01"/>',
  };

  function icon(name, extraClass = "") {
    const template = document.createElement("template");
    template.innerHTML = `<svg class="icon ${extraClass}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ICONS.info}</svg>`;
    return template.content.firstElementChild;
  }

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value == null || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key === "html") node.innerHTML = value;
      else if (key === "style" && typeof value === "object") Object.assign(node.style, value);
      else if (key === "dataset" && typeof value === "object") Object.assign(node.dataset, value);
      else if (key.startsWith("on") && typeof value === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), value);
      } else if (value === true) {
        node.setAttribute(key, "");
      } else {
        node.setAttribute(key, String(value));
      }
    }
    for (const child of children.flat(Infinity)) {
      if (child == null || child === false) continue;
      node.appendChild(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function defaultApiBase() {
    try {
      if (window.PAUSE_SERVER_URL) return String(window.PAUSE_SERVER_URL).replace(/\/+$/, "");
      const url = new URL(window.location.href);
      const override = url.searchParams.get("api");
      if (override) return override.replace(/\/+$/, "");
      if (url.protocol === "http:" || url.protocol === "https:") return url.origin;
    } catch (_) {
      // Fall through to the local development server.
    }
    return "http://127.0.0.1:8000";
  }

  const state = {
    route: "login",
    params: {},
    token: localStorage.getItem(`${STORAGE_PREFIX}_token`),
    user: null,
    records: [],
    pendingRecords: [],
    bindings: [],
    notifications: [],
    messages: [],
    currentRecord: null,
    detection: null,
    online: null,
    apiBase: localStorage.getItem(`${STORAGE_PREFIX}_api_base`) || defaultApiBase(),
    fontScale: Number(localStorage.getItem(`${STORAGE_PREFIX}_font_scale`) || "1"),
    theme: localStorage.getItem(`${STORAGE_PREFIX}_theme`) || "auto",
    passwordResetRequestId: localStorage.getItem(`${STORAGE_PREFIX}_password_reset_request`) || "",
    lastPasswordResetNotice: "",
    dataSignature: "",
  };

  const stack = [];
  let pollTimer = null;
  let toastTimer = null;
  let activeModalCleanup = null;
  let speaking = false;
  let searchRecorder = null;
  let searchChunks = [];
  let passwordResetPollBusy = false;
  const dateFormatter = new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "numeric",
    day: "numeric",
  });
  const timeFormatter = new Intl.DateTimeFormat("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

  function setOnline(value) {
    state.online = value;
    document.querySelectorAll("[data-connection]").forEach((node) => {
      node.textContent = value ? "服务器已连接" : "服务器未连接";
    });
    document.querySelectorAll("[data-connection-dot]").forEach((node) => node.classList.toggle("online", value));
  }

  async function checkServerHealth() {
    try {
      const response = await fetch(`${state.apiBase}/api/v1/health`);
      const data = await response.json().catch(() => ({}));
      const ok = response.ok && Number(data.code) === 0;
      setOnline(ok);
      return ok;
    } catch (_) {
      setOnline(false);
      return false;
    }
  }

  async function api(method, path, body = null, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (state.token) headers.Authorization = `Bearer ${state.token}`;
    const init = { method, headers };
    if (body != null) {
      if (options.form || body instanceof FormData) {
        init.body = body;
      } else {
        headers["Content-Type"] = "application/json";
        init.body = JSON.stringify(body);
      }
    }
    let response;
    try {
      response = await fetch(`${state.apiBase}${path}`, init);
      setOnline(true);
    } catch (error) {
      setOnline(false);
      throw new Error(`无法连接服务器 ${state.apiBase}。请确认服务器已启动，并且两端使用同一个服务器地址。`);
    }
    let data = null;
    try {
      data = await response.json();
    } catch (_) {
      data = { code: response.status, message: `HTTP ${response.status}` };
    }
    if (!response.ok || (data && Number(data.code) !== 0)) {
      if (data && Number(data.code) === 40100) logout(false);
      throw new Error((data && data.message) || `HTTP ${response.status}`);
    }
    return data.data == null ? {} : data.data;
  }

  function mediaUrl(url) {
    if (!url) return "";
    const separator = url.includes("?") ? "&" : "?";
    return `${state.apiBase}${url}${separator}token=${encodeURIComponent(state.token || "")}`;
  }

  function formatDate(timestamp, withTime = true) {
    if (!timestamp) return "";
    const date = new Date(Number(timestamp) * 1000);
    if (Number.isNaN(date.getTime())) return "";
    const datePart = dateFormatter.format(date);
    if (!withTime) return datePart;
    return `${datePart} ${timeFormatter.format(date)}`;
  }

  function clientSummary(text) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    if (!clean) return "未识别到文字";
    const rules = [
      [/保健|治疗|神药|降压|降糖/, "推销保健品"],
      [/投资|理财|收益|返利|稳赚/, "推销投资理财"],
      [/中奖|免费领|赠品|扫码领|红包/, "诱导领取赠品"],
      [/贷款|借款|低息|额度/, "推销贷款"],
      [/旅游|旅行|康养|旅居/, "推销旅游服务"],
      [/课程|培训|学习班|网课/, "推销培训课程"],
      [/手机|家电|优惠|促销|限时抢购/, "商品促销广告"],
    ];
    for (const [pattern, title] of rules) if (pattern.test(clean)) return title;
    const sentence = clean.split(/[。！？!?]/)[0];
    return sentence.length > 16 ? `${sentence.slice(0, 16)}…` : sentence;
  }

  function recordTitle(record) {
    return record?.title || clientSummary(record?.text);
  }

  function riskLevel(record) {
    const level = Number(record?.risk_level);
    if (level === 2) return { key: "high", label: "高风险", detail: "很可能是问题广告，请先不要付款或转账。" };
    if (level === 1) return { key: "medium", label: "中风险", detail: "内容有可疑之处，建议和家人确认后再决定。" };
    if (level === 0) return { key: "low", label: "低风险", detail: "暂未发现明显问题，仍需注意个人信息和付款安全。" };
    return { key: "low", label: "未判定", detail: "未得到明确风险等级，请结合原文谨慎判断。" };
  }

  function decisionText(value) {
    if (value === "approve") return "同意购买";
    if (value === "reject") return "不建议购买";
    return "";
  }

  function mediaIcon(kind) {
    if (kind === "image") return "image";
    if (kind === "audio") return "audio";
    if (kind === "video") return "video";
    return "text";
  }

  function applyPrefs() {
    document.documentElement.style.setProperty("--font-scale", String(state.fontScale));
    document.documentElement.style.fontSize = `${16 * state.fontScale}px`;
    document.documentElement.dataset.theme = state.theme;
    if (state.theme === "dark") {
      document.documentElement.style.colorScheme = "dark";
      document.documentElement.style.setProperty("--surface", "#101715");
      document.documentElement.style.setProperty("--surface-2", "#18211f");
      document.documentElement.style.setProperty("--surface-3", "#24312e");
      document.documentElement.style.setProperty("--ink", "#eef5f3");
      document.documentElement.style.setProperty("--muted", "#aebbb7");
      document.documentElement.style.setProperty("--line", "#34423f");
      document.documentElement.style.setProperty("--brand-soft", IS_ELDER ? "#173f39" : "#1d365b");
    } else {
      document.documentElement.style.colorScheme = "light";
      document.documentElement.style.removeProperty("--surface");
      document.documentElement.style.removeProperty("--surface-2");
      document.documentElement.style.removeProperty("--surface-3");
      document.documentElement.style.removeProperty("--ink");
      document.documentElement.style.removeProperty("--muted");
      document.documentElement.style.removeProperty("--line");
      document.documentElement.style.removeProperty("--brand-soft");
      if (state.theme === "auto" && window.matchMedia("(prefers-color-scheme: dark)").matches) {
        document.documentElement.style.colorScheme = "dark";
        document.documentElement.style.setProperty("--surface", "#101715");
        document.documentElement.style.setProperty("--surface-2", "#18211f");
        document.documentElement.style.setProperty("--surface-3", "#24312e");
        document.documentElement.style.setProperty("--ink", "#eef5f3");
        document.documentElement.style.setProperty("--muted", "#aebbb7");
        document.documentElement.style.setProperty("--line", "#34423f");
      }
    }
  }

  function setupShell(title, options = {}) {
    document.title = `${title} - PauseLab ${ROLE_LABEL}`;
    const topbar = document.querySelector(".topbar");
    const back = topbar.querySelector('[data-action="back"]');
    const right = topbar.querySelector('[data-action="right"]');
    topbar.querySelector(".topbar-title").textContent = title;
    back.style.visibility = options.back ? "visible" : "hidden";
    back.disabled = !options.back;
    back.tabIndex = options.back ? 0 : -1;
    back.innerHTML = "";
    back.appendChild(icon("back"));
    back.setAttribute("aria-label", "返回");
    back.onclick = () => goBack();
    right.style.visibility = options.rightIcon ? "visible" : "hidden";
    right.disabled = !options.rightIcon;
    right.tabIndex = options.rightIcon ? 0 : -1;
    right.innerHTML = "";
    if (options.rightIcon) {
      right.appendChild(icon(options.rightIcon));
      right.setAttribute("aria-label", options.rightLabel || "操作");
      right.onclick = options.rightAction || null;
    } else {
      right.onclick = null;
    }
    const nav = document.querySelector(".bottom-nav");
    nav.hidden = !options.nav;
    document.querySelector(".main").classList.toggle("no-nav", !options.nav);
  }

  function setActiveNav(route) {
    document.querySelectorAll(".nav-button").forEach((button) => {
      button.classList.toggle("active", button.dataset.route === route);
    });
  }

  function render() {
    stopSpeech();
    const main = document.querySelector(".main");
    main.innerHTML = "";
    const screen = renderers[state.route] || renderers.home;
    const node = screen();
    if (node) main.appendChild(node);
    window.scrollTo({ top: 0, behavior: "auto" });
  }

  function calculateDataSignature() {
    return JSON.stringify({
      user: state.user,
      notifications: state.notifications,
      bindings: state.bindings,
      records: state.records,
      pendingRecords: state.pendingRecords,
      messages: state.messages,
    });
  }

  function go(route, params = {}, options = {}) {
    if (state.route !== route && !options.replace) stack.push(state.route);
    state.route = route;
    state.params = params;
    render();
    if (options.refresh !== false) refreshData({ rerender: false });
  }

  function goBack() {
    state.route = stack.pop() || "home";
    state.params = {};
    render();
  }

  function showDialog({ title = "提示", message = "", okText = "确定", cancelText = "", onOk = null, onCancel = null }) {
    const backdrop = document.getElementById("dialog");
    backdrop.querySelector("h2").textContent = title;
    backdrop.querySelector("p").textContent = message;
    const cancel = backdrop.querySelector('[data-dialog="cancel"]');
    const ok = backdrop.querySelector('[data-dialog="ok"]');
    cancel.hidden = !cancelText;
    cancel.textContent = cancelText || "取消";
    ok.textContent = okText;
    cancel.onclick = () => {
      backdrop.hidden = true;
      if (onCancel) onCancel();
    };
    ok.onclick = () => {
      backdrop.hidden = true;
      if (onOk) onOk();
    };
    backdrop.hidden = false;
  }

  function showToast(message, action = null) {
    const toast = document.getElementById("toast");
    toast.querySelector("span").textContent = message;
    const button = toast.querySelector("button");
    button.textContent = action?.label || "关闭";
    button.onclick = () => {
      toast.classList.remove("show");
      action?.onClick?.();
    };
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 4500);
  }

  function openModal(title, body, options = {}) {
    closeModal();
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    const modal = el("section", { class: "modal", role: "dialog", "aria-modal": "true" });
    const header = el("header", { class: "modal-header" },
      el("h2", { text: title }),
      el("button", { class: "icon-button", type: "button", "aria-label": "关闭", onclick: () => closeModal() }, icon("close")),
    );
    const content = el("div", { class: "modal-body" }, body);
    modal.append(header, content);
    backdrop.appendChild(modal);
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) closeModal();
    });
    document.getElementById("modalRoot").appendChild(backdrop);
    activeModalCleanup = options.cleanup || null;
    return modal;
  }

  function closeModal() {
    if (activeModalCleanup) {
      try { activeModalCleanup(); } catch (_) {}
      activeModalCleanup = null;
    }
    document.getElementById("modalRoot").innerHTML = "";
  }

  function emptyState(iconName, title, message) {
    return el("div", { class: "empty-state" },
      icon(iconName),
      el("strong", { text: title }),
      message ? el("p", { text: message }) : null,
    );
  }

  function statusStrip() {
    return el("div", { class: "status-strip" },
      el("span", { class: "status-dot" + (state.online ? " online" : ""), "data-connection-dot": true }),
      el("span", {
        "data-connection": true,
        text: state.online === null ? "正在检测服务器…" : state.online ? "服务器已连接" : "服务器未连接",
      }),
      el("span", { text: state.apiBase }),
    );
  }

  function identityPanel(onAvatar = null) {
    const avatar = el("button", {
      class: "avatar-button",
      type: "button",
      "aria-label": "更换头像",
      onclick: onAvatar || openAvatarModal,
    });
    if (state.user?.avatar_url) {
      avatar.appendChild(el("img", { src: state.user.avatar_url, alt: "", width: 96, height: 96 }));
    } else {
      avatar.appendChild(icon("user"));
    }
    avatar.appendChild(el("span", { class: "edit-mark" }, icon("edit")));
    return el("section", { class: "identity-panel" },
      avatar,
      el("div", { class: "identity-copy" },
        el("h1", { text: state.user?.nickname || "用户" }),
        el("p", { text: `${ROLE_LABEL} · ${state.user?.user_id || ""}` }),
      ),
    );
  }

  function renderLogin() {
    setupShell("登录", { nav: false });
    const account = el("input", { class: "input", type: "text", name: "account", autocomplete: "username", spellcheck: false, "aria-label": IS_ELDER ? "老人账户 ID" : "家人账户 ID", placeholder: "填写账户 ID" });
    const password = el("input", { class: "input", type: "password", name: "password", autocomplete: "current-password", "aria-label": "密码", placeholder: "输入密码" });
    const error = el("p", { class: "error-text", hidden: true });
    const submit = async () => {
      error.hidden = true;
      if (!account.value.trim() || !password.value) {
        error.textContent = "请填写账户和密码";
        error.hidden = false;
        return;
      }
      try {
        const data = await api("POST", "/api/v1/users/login", {
          user_id: account.value.trim(),
          password: password.value,
          kind: ROLE,
        });
        state.token = data.token;
        state.user = data.user;
        localStorage.setItem(`${STORAGE_PREFIX}_token`, state.token);
        await refreshData({ rerender: false });
        go("home", {}, { replace: true, refresh: false });
      } catch (requestError) {
        showDialog({ title: "登录失败", message: requestError.message, okText: "重新输入" });
      }
    };
    password.addEventListener("keydown", (event) => {
      if (event.key === "Enter") submit();
    });
    return el("div", { class: "screen stack-lg" },
      el("section", { class: "login-brand" },
        el("div", { class: "brand-mark" }, icon("shield", "icon-lg")),
        el("div", null,
          el("h1", { text: "PauseLab" }),
          el("p", { text: `${ROLE_LABEL}广告风险助手` }),
        ),
      ),
      el("div", { class: "form-card stack" },
        el("label", { class: "field" },
          el("span", { class: "field-label", text: IS_ELDER ? "老人账户" : "家人账户" }),
          el("span", { class: "input-wrap" }, icon("user"), account),
        ),
        el("label", { class: "field" },
          el("span", { class: "field-label", text: "密码" }),
          el("span", { class: "input-wrap" }, icon("lock"), password),
        ),
        error,
        el("button", { class: "button primary block", type: "button", onclick: submit }, icon("checkCircle"), "登录"),
        el("button", { class: "button text block", type: "button", onclick: () => go("passwordReset") }, "忘记密码"),
        el("button", { class: "button text block", type: "button", onclick: () => go("register") }, "注册新账户"),
      ),
      statusStrip(),
    );
  }

  function renderPasswordReset() {
    setupShell("忘记密码", { back: true, nav: false });
    const account = el("input", {
      class: "input",
      type: "text",
      name: "reset-account",
      autocomplete: "username",
      spellcheck: false,
      "aria-label": "用户ID",
      placeholder: "填写用户ID",
    });
    const nickname = el("input", {
      class: "input",
      type: "text",
      name: "reset-nickname",
      autocomplete: "nickname",
      "aria-label": "用户名",
      placeholder: "填写账户中的用户名",
    });
    const error = el("p", { class: "error-text", hidden: true });
    const status = el("div", { class: "notice-card" },
      el("div", { class: "notice-icon" }, icon("key")),
      el("div", { class: "notice-copy" },
        el("strong", { text: state.passwordResetRequestId ? "重置申请已提交" : "身份需要同时核实" }),
        el("p", {
          id: "reset-waiting-copy",
          text: state.passwordResetRequestId
            ? "服务器管理员处理完成后，此处会自动弹出“密码已重置为0000”。"
            : "用户ID和用户名必须与该账户记录一致，管理员核实后才会重置。",
        }),
      ),
    );
    const submit = async () => {
      error.hidden = true;
      if (!account.value.trim() || !nickname.value.trim()) {
        error.textContent = "请填写用户ID和用户名";
        error.hidden = false;
        return;
      }
      try {
        const data = await api("POST", "/api/v1/password-reset/request", {
          user_id: account.value.trim(),
          nickname: nickname.value.trim(),
          kind: ROLE,
        });
        state.passwordResetRequestId = data.request_id;
        localStorage.setItem(`${STORAGE_PREFIX}_password_reset_request`, data.request_id);
        render();
        showDialog({
          title: "申请已提交",
          message: "服务器管理员核实用户ID和用户名后，会把密码重置为0000。",
          okText: "知道了",
        });
      } catch (requestError) {
        error.textContent = requestError.message;
        error.hidden = false;
      }
    };
    return el("div", { class: "screen stack" },
      el("div", { class: "form-card stack" },
        el("h1", { class: "section-title", text: "申请重置密码" }),
        status,
        el("label", { class: "field" },
          el("span", { class: "field-label", text: "用户ID" }),
          el("span", { class: "input-wrap" }, icon("user"), account),
        ),
        el("label", { class: "field" },
          el("span", { class: "field-label", text: "用户名（注册时填写的昵称）" }),
          el("span", { class: "input-wrap" }, icon("shield"), nickname),
        ),
        error,
        el("button", { class: "button primary block", type: "button", onclick: submit }, icon("send"), "提交重置申请"),
        el("button", { class: "button text block", type: "button", onclick: () => go("login", {}, { replace: true }) }, "返回登录"),
      ),
    );
  }

  function renderRegister() {
    setupShell("注册", { back: true, nav: false });
    const account = el("input", { class: "input", type: "text", name: "account", autocomplete: "username", spellcheck: false, "aria-label": "账户 ID", placeholder: "推荐使用手机号" });
    const nickname = el("input", { class: "input", type: "text", name: "nickname", autocomplete: "nickname", "aria-label": "昵称", placeholder: "家人称呼或昵称（选填）" });
    const password = el("input", { class: "input", type: "password", name: "new-password", autocomplete: "new-password", "aria-label": "密码", placeholder: "至少 4 位" });
    const error = el("p", { class: "error-text", hidden: true });
    const submit = async () => {
      error.hidden = true;
      if (!account.value.trim() || password.value.length < 4) {
        error.textContent = "请填写账户，密码至少 4 位";
        error.hidden = false;
        return;
      }
      try {
        await api("POST", "/api/v1/users/register", {
          user_id: account.value.trim(),
          password: password.value,
          nickname: nickname.value.trim() || (IS_ELDER ? "老人用户" : "家人用户"),
          kind: ROLE,
        });
        showDialog({
          title: "注册成功",
          message: `账户 ID 在所有老人端和家人端中唯一。请返回登录。`,
          okText: "去登录",
          onOk: () => go("login", {}, { replace: true }),
        });
      } catch (requestError) {
        showDialog({ title: "注册失败", message: requestError.message, okText: "修改后重试" });
      }
    };
    return el("div", { class: "screen stack" },
      el("div", { class: "form-card stack" },
        el("h1", { class: "section-title", text: `${ROLE_LABEL}注册` }),
        el("label", { class: "field" },
          el("span", { class: "field-label", text: "账户 ID" }),
          el("span", { class: "input-wrap" }, icon("user"), account),
        ),
        el("label", { class: "field" },
          el("span", { class: "field-label", text: "昵称" }),
          el("span", { class: "input-wrap" }, icon("edit"), nickname),
        ),
        el("label", { class: "field" },
          el("span", { class: "field-label", text: "密码" }),
          el("span", { class: "input-wrap" }, icon("lock"), password),
        ),
        error,
        el("button", { class: "button primary block", type: "button", onclick: submit }, icon("userPlus"), "注册"),
      ),
    );
  }

  function renderHome() {
    setupShell(IS_ELDER ? "广告检测" : "家人首页", {
      nav: true,
      rightIcon: "settings",
      rightLabel: "设置",
      rightAction: () => go("settings"),
    });
    setActiveNav("home");
    if (!state.user) return el("div", { class: "skeleton" });
    const content = el("div", { class: "screen stack-lg" }, identityPanel(), statusStrip());
    if (IS_ELDER) {
      content.appendChild(renderUploadActions());
      content.appendChild(renderHomeNotice());
      content.appendChild(el("section", { class: "section" },
        el("div", { class: "section-header" },
          el("h2", { class: "section-title", text: "最近识别" }),
          el("button", { class: "button text small", type: "button", onclick: () => go("list") }, "查看全部", icon("chevron", "icon-sm")),
        ),
        renderRecordList(state.records.slice(0, 3), true),
      ));
    } else {
      content.appendChild(renderHomeNotice());
      content.appendChild(el("section", { class: "section" },
        el("div", { class: "section-header" },
          el("h2", { class: "section-title", text: "待我确认的广告" }),
          el("span", { class: "chip neutral", text: `${state.pendingRecords.length} 条` }),
        ),
        renderPendingList(),
      ));
    }
    return content;
  }

  function renderUploadActions() {
    const actions = el("section", { class: "section" },
      el("div", { class: "section-header" },
        el("h2", { class: "section-title", text: "上传广告" }),
        el("span", { class: "section-meta", text: "识别后再决定是否购买" }),
      ),
      el("div", { class: "action-grid" },
        actionTile("camera", "相机", "拍照或录像", () => openCamera(), true),
        actionTile("mic", "麦克风", "现场录音识别", () => openRecorder(), true),
        actionTile("folder", "本地文件", "图片、音频或视频", () => pickMediaFile()),
        actionTile("text", "输入文字", "直接粘贴广告内容", () => openTextInput()),
        actionTile("video", "上传视频", "选择已有的宣传视频", () => pickMediaFile("video")),
        actionTile("image", "上传图片", "选择相册或电脑图片", () => pickMediaFile("image")),
      ),
    );
    return actions;
  }

  function actionTile(iconName, title, subtitle, onclick, primary = false) {
    return el("button", { class: `action-tile${primary ? " primary" : ""}`, type: "button", onclick },
      el("span", { class: "tile-icon" }, icon(iconName)),
      el("span", null, el("strong", { text: title }), el("small", { text: subtitle })),
    );
  }

  function renderHomeNotice() {
    const unread = state.notifications.filter((item) => !item.read);
    const item = unread[0];
    if (!item) {
      return el("section", { class: "section" },
        el("div", { class: "notice-card" },
          el("div", { class: "notice-icon" }, icon("bell")),
          el("div", { class: "notice-copy" },
            el("strong", { text: "暂无新的申请或提醒" }),
            el("p", { text: "绑定申请、解绑提醒和家人反馈会显示在这里。" }),
          ),
        ),
      );
    }
    const meta = notificationMeta(item);
    const actions = el("div", { class: "notice-actions" });
    if (item.kind === "bind_request") {
      actions.append(
        el("button", {
          class: "button success small",
          type: "button",
          onclick: () => resolveBindingRequest(item, true),
        }, icon("check"), "通过"),
        el("button", {
          class: "button danger small",
          type: "button",
          onclick: () => resolveBindingRequest(item, false),
        }, icon("close"), "不通过"),
      );
    } else {
      actions.appendChild(el("button", {
        class: "button outline small",
        type: "button",
        onclick: () => {
          markNotificationRead(item.notification_id);
          if (item.payload?.record_id) openRecordById(item.payload.record_id);
        },
      }, "知道了"));
    }
    return el("section", { class: "section" },
      el("h2", { class: "section-title", text: "最新提醒" }),
      el("article", { class: `notice-card${item.kind === "bind_cancelled" ? " risk" : ""}` },
        el("div", { class: "notice-icon" }, icon(meta.icon)),
        el("div", { class: "notice-copy" },
          el("strong", { text: meta.title }),
          el("p", { text: meta.message }),
          actions,
        ),
      ),
    );
  }

  function notificationMeta(item) {
    const payload = item.payload || {};
    if (item.kind === "bind_request") {
      return {
        icon: "userPlus",
        title: `${payload.from_nickname || payload.from_user_id || "对方"} 请求绑定`,
        message: `${payload.from_user_id || ""}${payload.note ? `：${payload.note}` : " 希望与您建立绑定关系。"}`,
      };
    }
    if (item.kind === "bind_accepted") return { icon: "checkCircle", title: "绑定已通过", message: `${payload.counterpart_nickname || payload.counterpart_user_id || "对方"} 已接受申请。` };
    if (item.kind === "bind_rejected") return { icon: "xCircle", title: "绑定未通过", message: `${payload.counterpart_nickname || payload.counterpart_user_id || "对方"} 未接受申请。` };
    if (item.kind === "bind_cancelled") return { icon: "userMinus", title: "绑定关系已解除", message: `${payload.by_nickname || payload.by_user_id || "对方"} 已解除绑定。` };
    if (item.kind === "elder_uploaded") return { icon: "upload", title: `${payload.elder_nickname || payload.elder_user_id} 上传了新广告`, message: payload.summary || "点击查看识别结果。" };
    if (item.kind === "family_feedback") return { icon: "bell", title: "家人回复了广告", message: `${payload.family_nickname || "家人"}：${decisionText(payload.decision) || "已反馈"}${payload.comment ? `，${payload.comment}` : ""}` };
    if (item.kind === "password_reset") return { icon: "key", title: "密码已重置", message: "密码已重置为0000" };
    return { icon: "info", title: "新消息", message: "点击查看详情。" };
  }

  function renderPendingList() {
    if (!state.pendingRecords.length) {
      return emptyState("checkCircle", "没有待确认的广告", "老人上传广告后，会按绑定关系出现在这里。");
    }
    const list = el("div", { class: "list" });
    state.pendingRecords.forEach((record) => list.appendChild(recordRow(record, false, true)));
    return list;
  }

  function renderRecordList(records, compact = false) {
    if (!records.length) {
      return emptyState("list", "还没有识别记录", IS_ELDER ? "从上方选择相机、麦克风或本地文件开始。" : "绑定老人后，广告记录会显示在这里。");
    }
    const list = el("div", { class: "list" });
    records.forEach((record) => list.appendChild(recordRow(record, compact)));
    return list;
  }

  function recordRow(record, compact = false, pending = false) {
    const hasMessage = IS_ELDER && state.messages.some((item) => item.record_id === record.record_id);
    const leading = el("span", { class: "list-leading" });
    if (record.thumbnail_url) leading.appendChild(el("img", { src: mediaUrl(record.thumbnail_url), alt: "", width: 44, height: 44 }));
    else leading.appendChild(icon(pending ? "clock" : mediaIcon(record.media_kind)));
    if (hasMessage) leading.appendChild(el("span", { class: "unread-dot" }));
    const summary = record.title || record.summary || clientSummary(record.text);
    const ownerName = !IS_ELDER && record.elder_nickname ? `${record.elder_nickname} · ` : "";
    const detail = pending
      ? `${formatDate(record.created_at)} · ${record.text || "等待查看"}`
      : `${formatDate(record.created_at)} · ${record.text || "无文字内容"}`;
    return el("button", {
      class: "list-row",
      type: "button",
      onclick: () => openRecordById(record.record_id, record),
    },
      leading,
      el("span", { class: "list-copy" },
        el("strong", { text: ownerName + summary }),
        el("span", { text: compact ? detail.slice(0, 40) : detail.slice(0, 65) }),
      ),
      el("span", { class: "list-trailing" },
        record.risk_level === 2 ? el("span", { class: "chip danger", text: "高风险" })
          : record.risk_level === 1 ? el("span", { class: "chip warning", text: "中风险" })
            : !pending ? el("span", { class: "chip success", text: "低风险" }) : null,
        icon("chevron", "icon-sm"),
      ),
    );
  }

  function renderList() {
    setupShell(IS_ELDER ? "广告记录" : "消息与历史", {
      nav: true,
      rightIcon: "settings",
      rightLabel: "设置",
      rightAction: () => go("settings"),
    });
    setActiveNav("list");
    const search = el("input", { type: "search", name: "search", autocomplete: "off", spellcheck: false, "aria-label": "搜索广告文字", placeholder: "搜索广告文字" });
    const micButton = el("button", {
      class: "icon-button",
      type: "button",
      "aria-label": "语音搜索",
      onclick: () => toggleVoiceSearch(search, micButton),
    }, icon("mic"));
    const body = el("div", { class: "stack" });
    const update = () => {
      const query = search.value.trim().toLowerCase();
      body.innerHTML = "";
      const records = state.records.filter((record) => {
        if (!query) return true;
        return `${recordTitle(record)} ${record.text || ""} ${record.media_name || ""}`.toLowerCase().includes(query);
      });
      body.appendChild(renderNotificationList());
      body.appendChild(el("section", { class: "section" },
        el("div", { class: "section-header" },
          el("h2", { class: "section-title", text: IS_ELDER ? "广告识别记录" : "反馈历史" }),
          el("span", { class: "section-meta", text: `${records.length} 条` }),
        ),
        renderRecordList(records),
      ));
    };
    search.addEventListener("input", update);
    const screen = el("div", { class: "screen stack-lg" },
      el("div", { class: "search-bar" }, icon("search"), search, micButton),
      body,
    );
    queueMicrotask(update);
    return screen;
  }

  function renderNotificationList() {
    const notifications = state.notifications.filter((item) => !item.read);
    const section = el("section", { class: "section" },
      el("div", { class: "section-header" },
        el("h2", { class: "section-title", text: "申请与系统消息" }),
        el("span", { class: "chip neutral", text: `${notifications.length} 条` }),
      ),
    );
    if (!notifications.length) {
      section.appendChild(el("div", { class: "list" }, emptyState("checkCircle", "暂无未读消息", "新申请或解绑提醒会出现在这里。")));
      return section;
    }
    const list = el("div", { class: "list" });
    notifications.forEach((item) => {
      const meta = notificationMeta(item);
      const leading = el("span", { class: "list-leading" }, icon(meta.icon));
      leading.appendChild(el("span", { class: "unread-dot" }));
      const actions = el("span", { class: "list-trailing" });
      if (item.kind === "bind_request") {
        actions.append(
          el("button", { class: "button success small", type: "button", onclick: () => resolveBindingRequest(item, true) }, "通过"),
          el("button", { class: "button danger small", type: "button", onclick: () => resolveBindingRequest(item, false) }, "拒绝"),
        );
      } else {
        actions.appendChild(icon("chevron", "icon-sm"));
      }
      list.appendChild(el("div", { class: "list-row" },
        leading,
        el("span", { class: "list-copy" },
          el("strong", { text: meta.title }),
          el("span", { text: meta.message }),
        ),
        actions,
      ));
    });
    section.appendChild(list);
    return section;
  }

  function openRecordById(recordId, provided = null) {
    const record = provided
      || state.records.find((item) => item.record_id === recordId)
      || state.pendingRecords.find((item) => item.record_id === recordId);
    if (!record) {
      showToast("记录仍在同步，请稍后再试");
      refreshData();
      return;
    }
    state.currentRecord = record;
    go("detail");
  }

  function renderDetail() {
    const record = state.currentRecord;
    setupShell(IS_ELDER ? "识别详情" : "广告详情", { back: true, nav: false });
    if (!record) return emptyState("file", "记录不存在", "请返回列表重新选择。");
    const risk = riskLevel(record);
    const panel = el("article", { class: "result-panel" },
      el("div", { class: `result-hero ${risk.key}` },
        el("p", { class: "eyebrow", text: "检测结果" }),
        el("h2", { text: risk.label }),
        el("p", { text: risk.detail }),
      ),
      renderMediaCover(record, true),
      el("div", { class: "result-body" },
        el("h3", { text: `${recordTitle(record)} · ${formatDate(record.created_at, false)}` }),
        el("p", { class: "time", text: `${mediaLabel(record.media_kind)} · ${formatDate(record.created_at)}` }),
        record.risk_tags?.length ? el("div", { class: "tag-row" }, ...record.risk_tags.map((tag) => el("span", { class: "chip warning", text: tag }))) : null,
        el("p", { class: "result-text", text: record.text || "没有可显示的文字内容。" }),
      ),
    );
    const screen = el("div", { class: "screen stack" }, panel);
    if (record.family_feedback) {
      screen.appendChild(el("div", {
        class: "notice-card" + (record.family_feedback === "reject" ? " risk" : ""),
      },
        el("div", { class: "notice-icon" }, icon(record.family_feedback === "approve" ? "checkCircle" : "alert")),
        el("div", { class: "notice-copy" },
          el("strong", { text: `家人反馈：${decisionText(record.family_feedback)}` }),
          el("p", { text: record.family_comment || "家人没有补充说明。" }),
        ),
      ));
    }
    if (!IS_ELDER) {
      screen.appendChild(renderFeedbackForm(record));
    }
    screen.appendChild(el("button", {
      class: "speaker-button",
      type: "button",
      "aria-label": "朗读检测结果",
      onclick: () => toggleSpeech(detailSpeechText(record)),
    }, icon("volume")));
    return screen;
  }

  function renderMediaCover(record, large = false) {
    const cover = el("div", { class: "media-cover" });
    if (record.thumbnail_url) {
      cover.appendChild(el("img", {
        src: mediaUrl(record.thumbnail_url),
        alt: record.media_kind === "video" ? "视频封面" : "广告图片",
        width: 640,
        height: 360,
      }));
    } else {
      cover.appendChild(icon(mediaIcon(record.media_kind), large ? "icon-lg" : ""));
    }
    return cover;
  }

  function mediaLabel(kind) {
    if (kind === "image") return "广告图片";
    if (kind === "audio") return "广告录音";
    if (kind === "video") return "广告视频";
    return "文字广告";
  }

  function detailSpeechText(record) {
    const risk = riskLevel(record);
    return `${recordTitle(record)}。检测结果：${risk.label}。${record.text || ""}`;
  }

  function toggleSpeech(text) {
    if (!("speechSynthesis" in window)) {
      showToast("当前浏览器不支持朗读");
      return;
    }
    if (speaking) {
      stopSpeech();
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "zh-CN";
    utterance.rate = 0.88;
    utterance.onend = () => {
      speaking = false;
      syncSpeakerButtons();
    };
    speaking = true;
    syncSpeakerButtons();
    window.speechSynthesis.speak(utterance);
  }

  function stopSpeech() {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    speaking = false;
    syncSpeakerButtons();
  }

  function syncSpeakerButtons() {
    document.querySelectorAll(".speaker-button").forEach((button) => {
      button.classList.toggle("speaking", speaking);
      button.setAttribute("aria-label", speaking ? "停止朗读" : "朗读检测结果");
      button.innerHTML = "";
      button.appendChild(icon(speaking ? "volumeOff" : "volume"));
    });
  }

  function renderFeedbackForm(record) {
    const currentDecision = record.family_feedback || "";
    const comment = el("textarea", {
      class: "textarea",
      name: "comment",
      autocomplete: "off",
      "aria-label": "给老人的留言",
      placeholder: "可补充一句提醒，例如：先别付款，我帮您核实",
      text: record.family_comment || "",
    });
    const submit = async (decision) => {
      if (decision === currentDecision && comment.value.trim() === (record.family_comment || "")) {
        showToast("反馈内容没有变化");
        return;
      }
      try {
        const data = await api("POST", "/api/v1/feedback", {
          record_id: record.record_id,
          decision,
          comment: comment.value.trim(),
        });
        record.family_feedback = decision;
        record.family_comment = comment.value.trim();
        record.family_feedback_at = Date.now() / 1000;
        await refreshData({ rerender: false });
        state.currentRecord = state.records.find((item) => item.record_id === record.record_id) || record;
        showDialog({
          title: data.updated ? "反馈已更新" : "反馈已发送",
          message: data.updated
            ? "老人端原来的提醒已同步更新，不会新增重复消息。"
            : "老人端会收到您的判断和留言。",
          okText: currentDecision ? "返回详情" : "返回首页",
          onOk: () => {
            state.pendingRecords = state.pendingRecords.filter((item) => item.record_id !== record.record_id);
            if (currentDecision) render();
            else go("home", {}, { replace: true });
          },
        });
      } catch (error) {
        showDialog({ title: "发送失败", message: error.message, okText: "好" });
      }
    };
    return el("section", { class: "form-card stack" },
      el("h2", { class: "section-title", text: currentDecision ? "修改反馈" : "给老人反馈" }),
      comment,
      el("div", { class: "button-row" },
        el("button", {
          class: currentDecision === "approve" ? "button success" : "button outline",
          type: "button",
          onclick: () => submit("approve"),
        }, icon("checkCircle"), currentDecision ? "更新为同意购买" : "同意购买"),
        el("button", {
          class: currentDecision === "reject" ? "button danger" : "button outline",
          type: "button",
          onclick: () => submit("reject"),
        }, icon("alert"), currentDecision ? "更新为不建议" : "不建议"),
      ),
    );
  }

  function renderMe() {
    setupShell("我的", {
      nav: true,
      rightIcon: "settings",
      rightLabel: "设置",
      rightAction: () => go("settings"),
    });
    setActiveNav("me");
    const boundLabel = IS_ELDER ? "已绑定家人" : "已绑定老人";
    const accepted = state.bindings.filter((item) => item.status === "accepted").length;
    return el("div", { class: "screen stack-lg" },
      identityPanel(),
      el("div", { class: "metric-grid" },
        el("div", { class: "metric" }, el("span", { text: boundLabel }), el("strong", { text: String(accepted) })),
        el("div", { class: "metric" }, el("span", { text: "账户类型" }), el("strong", { style: { fontSize: "1.1rem", paddingTop: ".5rem" }, text: ROLE_LABEL })),
      ),
      el("div", { class: "stack-sm" },
        el("button", { class: "button outline block", type: "button", onclick: () => go("bindings") }, icon("users"), IS_ELDER ? "申请绑定家人" : "申请绑定老人"),
        el("button", { class: "button outline block", type: "button", onclick: () => go("newbie") }, icon("info"), "新手指引"),
        el("button", { class: "button outline block", type: "button", onclick: () => go("settings") }, icon("settings"), "设置与权限"),
        el("button", { class: "button danger block", type: "button", onclick: () => logout(true) }, icon("logout"), "退出登录"),
      ),
    );
  }

  function renderBindings() {
    setupShell(IS_ELDER ? "绑定家人" : "绑定老人", { back: true, nav: false });
    const targetId = el("input", { class: "input", type: "text", name: "target-id", autocomplete: "off", spellcheck: false, "aria-label": `对方${IS_ELDER ? "家人" : "老人"}账户 ID`, placeholder: `对方${IS_ELDER ? "家人" : "老人"}账户 ID` });
    const myNote = el("input", { class: "input", type: "text", name: "contact-note", autocomplete: "off", "aria-label": "我的备注", placeholder: `例如：${IS_ELDER ? "女儿、儿子" : "爸爸、妈妈"}` });
    const note = el("textarea", { class: "textarea", name: "request-note", autocomplete: "off", "aria-label": "申请说明", placeholder: "申请说明（选填）" });
    const submit = async () => {
      if (!targetId.value.trim()) {
        showToast(`请填写对方账户 ID`);
        return;
      }
      const path = IS_ELDER ? "/api/v1/users/me/family" : "/api/v1/users/me/elder";
      try {
        await api("POST", path, IS_ELDER
          ? { family_user_id: targetId.value.trim(), nickname: myNote.value.trim(), note: note.value.trim() }
          : { elder_user_id: targetId.value.trim(), nickname: myNote.value.trim(), note: note.value.trim() });
        targetId.value = "";
        myNote.value = "";
        note.value = "";
        await refreshData({ rerender: false });
        render();
        showToast("申请已发送，对方通过后即可互通广告");
      } catch (error) {
        showDialog({ title: "申请发送失败", message: error.message, okText: "好" });
      }
    };
    const list = el("div", { class: "list" });
    if (!state.bindings.length) {
      list.appendChild(emptyState("users", "暂无绑定关系", "只允许老人账户和家人账户互相绑定。"));
    } else {
      state.bindings.forEach((binding) => list.appendChild(bindingRow(binding)));
    }
    return el("div", { class: "screen stack-lg" },
      el("section", { class: "form-card stack" },
        el("h2", { class: "section-title", text: "发送绑定申请" }),
        el("label", { class: "field" },
          el("span", { class: "field-label", text: `对方${IS_ELDER ? "家人" : "老人"}账户 ID` }),
          el("span", { class: "input-wrap" }, icon("user"), targetId),
        ),
        el("label", { class: "field" },
          el("span", { class: "field-label", text: "我的备注" }),
          el("span", { class: "input-wrap" }, icon("edit"), myNote),
        ),
        note,
        el("button", { class: "button primary block", type: "button", onclick: submit }, icon("send"), "发送申请"),
      ),
      el("section", { class: "section" },
        el("div", { class: "section-header" }, el("h2", { class: "section-title", text: "绑定关系" })),
        list,
      ),
    );
  }

  function bindingRow(binding) {
    const counterpart = binding.counterpart_user || {};
    const pendingSuffix = binding.status === "pending"
      ? (binding.is_owner ? "（等待确认）" : "（请确认）")
      : "";
    const statusChip = binding.status === "accepted"
      ? el("span", { class: "chip success", text: "已绑定" })
      : binding.status === "pending"
        ? el("span", { class: "chip warning", text: binding.is_owner ? "等待确认" : "请确认" })
        : el("span", { class: "chip neutral", text: binding.status === "rejected" ? "已拒绝" : "已解除" });
    const actions = el("div", { class: "notice-actions" });
    if (binding.status === "pending" && !binding.is_owner) {
      actions.append(
        el("button", { class: "button success small", type: "button", onclick: () => acceptBinding(binding) }, "通过"),
        el("button", { class: "button danger small", type: "button", onclick: () => rejectBinding(binding) }, "不通过"),
      );
    }
    if (binding.status === "accepted") {
      actions.appendChild(el("button", { class: "button outline small", type: "button", onclick: () => unbind(binding) }, icon("userMinus"), "解除绑定"));
    }
    const noteParts = [];
    if (binding.my_note) noteParts.push(`我的备注：${binding.my_note}`);
    if (binding.counterpart_note_for_me) noteParts.push(`对方备注：${binding.counterpart_note_for_me}`);
    if (binding.note) noteParts.push(`申请说明：${binding.note}`);
    return el("article", { class: "list-row", style: { alignItems: "flex-start", flexWrap: "wrap" } },
      el("span", { class: "list-leading" }, icon("user")),
      el("span", { class: "list-copy" },
        el("strong", { text: `${counterpart.nickname || counterpart.user_id || "未知用户"}${pendingSuffix}` }),
        el("span", { text: `账户 ID：${counterpart.user_id || ""}` }),
        noteParts.length ? el("span", { style: { whiteSpace: "normal" }, text: noteParts.join(" · ") }) : null,
      ),
      statusChip,
      actions,
    );
  }

  function renderSettings() {
    setupShell("设置", { back: true, nav: false });
    const base = el("input", { class: "input", type: "url", name: "api-base", autocomplete: "url", inputmode: "url", "aria-label": "服务器地址", value: state.apiBase, placeholder: "http://服务器地址:8000" });
    const fontValue = el("span", { class: "value", text: `${Math.round(state.fontScale * 100)}%` });
    const updateFont = (delta) => {
      state.fontScale = Math.max(0.8, Math.min(1.5, Math.round((state.fontScale + delta) * 10) / 10));
      localStorage.setItem(`${STORAGE_PREFIX}_font_scale`, String(state.fontScale));
      applyPrefs();
      fontValue.textContent = `${Math.round(state.fontScale * 100)}%`;
    };
    const nickname = el("input", { class: "input", type: "text", name: "nickname", autocomplete: "nickname", "aria-label": "新用户名", value: state.user?.nickname || "", placeholder: "新用户名" });
    const oldPassword = el("input", { class: "input", type: "password", name: "old-password", autocomplete: "current-password", "aria-label": "旧密码", placeholder: "旧密码" });
    const newPassword = el("input", { class: "input", type: "password", name: "new-password", autocomplete: "new-password", "aria-label": "新密码", placeholder: "新密码" });
    const permissionList = el("div", { class: "stack-sm" });
    refreshPermissionStatus(permissionList);
    const testServer = async () => {
      const value = base.value.trim().replace(/\/+$/, "");
      if (!value) return showToast("请输入服务器地址");
      try {
        const response = await fetch(`${value}/api/v1/health`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        state.apiBase = value;
        localStorage.setItem(`${STORAGE_PREFIX}_api_base`, value);
        setOnline(true);
        showToast("服务器连接成功");
      } catch (error) {
        setOnline(false);
        showDialog({ title: "连接失败", message: `无法连接 ${value}。\n请确认服务器以 0.0.0.0 启动，并使用服务器电脑的局域网 IP。`, okText: "好" });
      }
    };
    const saveProfile = async (payload, successMessage) => {
      try {
        const data = await api("PATCH", "/api/v1/users/me", payload);
        state.user = { ...state.user, ...data };
        showToast(successMessage);
        render();
      } catch (error) {
        showDialog({ title: "修改失败", message: error.message, okText: "好" });
      }
    };
    const changePassword = async () => {
      if (!oldPassword.value || !newPassword.value) return showToast("请填写旧密码和新密码");
      try {
        await api("POST", "/api/v1/users/me/password", {
          old_password: oldPassword.value,
          new_password: newPassword.value,
        });
        oldPassword.value = "";
        newPassword.value = "";
        showToast("密码已修改");
      } catch (error) {
        showDialog({ title: "修改失败", message: error.message, okText: "好" });
      }
    };
    return el("div", { class: "screen stack-lg" },
      el("section", { class: "settings-group stack" },
        el("h2", { text: "服务器连接" }),
        el("span", { class: "input-wrap" }, icon("server"), base),
        el("p", { class: "helper", text: "两台设备填写同一个服务器地址即可跨设备互通。服务器电脑需用 --host 0.0.0.0 启动。" }),
        el("button", { class: "button primary block", type: "button", onclick: testServer }, icon("refresh"), "测试并保存"),
      ),
      el("section", { class: "settings-group stack" },
        el("h2", { text: "字体大小" }),
        el("div", { class: "font-stepper" },
          el("button", { class: "icon-button button outline", type: "button", "aria-label": "缩小字体", onclick: () => updateFont(-0.1), style: { fontSize: ".8rem", fontWeight: "800" }, text: "A−" }),
          fontValue,
          el("button", { class: "icon-button button outline", type: "button", "aria-label": "放大字体", onclick: () => updateFont(0.1), style: { fontSize: "1.05rem", fontWeight: "800" }, text: "A+" }),
        ),
      ),
      el("section", { class: "settings-group stack" },
        el("h2", { text: "主题" }),
        el("div", { class: "choice-row" },
          ...[["auto", "跟随系统"], ["light", "浅色"], ["dark", "深色"]].map(([value, label]) =>
            el("button", {
              class: `choice${state.theme === value ? " active" : ""}`,
              type: "button",
              onclick: () => {
                state.theme = value;
                localStorage.setItem(`${STORAGE_PREFIX}_theme`, value);
                applyPrefs();
                render();
              },
            }, label)),
        ),
      ),
      el("section", { class: "settings-group stack" },
        el("h2", { text: "权限管理" }),
        el("p", { class: "helper", text: "如果误点了“不允许”，可在这里重新请求浏览器授权。" }),
        permissionList,
        el("div", { class: "button-row" },
          el("button", { class: "button outline", type: "button", onclick: () => requestPermission("camera") }, icon("camera"), "相机权限"),
          el("button", { class: "button outline", type: "button", onclick: () => requestPermission("microphone") }, icon("mic"), "麦克风权限"),
        ),
      ),
      el("section", { class: "settings-group stack" },
        el("h2", { text: "个人资料" }),
        el("span", { class: "input-wrap" }, icon("edit"), nickname),
        el("button", { class: "button secondary block", type: "button", onclick: () => saveProfile({ nickname: nickname.value.trim() }, "用户名已更新") }, icon("save"), "保存用户名"),
        el("button", { class: "button outline block", type: "button", onclick: openAvatarModal }, icon("image"), "更换头像"),
      ),
      el("section", { class: "settings-group stack" },
        el("h2", { text: "修改密码" }),
        el("span", { class: "input-wrap" }, icon("lock"), oldPassword),
        el("span", { class: "input-wrap" }, icon("key"), newPassword),
        el("button", { class: "button secondary block", type: "button", onclick: changePassword }, icon("save"), "更新密码"),
      ),
    );
  }

  async function refreshPermissionStatus(container) {
    container.innerHTML = "";
    for (const [name, label] of [["camera", "相机"], ["microphone", "麦克风"]]) {
      let value = "未知";
      try {
        const status = await navigator.permissions?.query?.({ name });
        value = status?.state || "未知";
      } catch (_) {
        value = "需在浏览器站点设置中查看";
      }
      const chipClass = value === "granted" ? "success" : value === "denied" ? "danger" : "neutral";
      container.appendChild(el("div", { class: "row" },
        el("span", { style: { flex: "1" }, text: label }),
        el("span", { class: `chip ${chipClass}`, text: value === "granted" ? "已允许" : value === "denied" ? "已拒绝" : value }),
      ));
    }
  }

  async function requestPermission(type) {
    if (!navigator.mediaDevices?.getUserMedia) {
      showDialog({ title: "无法请求权限", message: "浏览器只允许在 HTTPS 或本机地址使用相机和麦克风。远端设备请使用 HTTPS，或从“本地文件”上传。", okText: "好" });
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia(type === "camera" ? { video: true } : { audio: true });
      stream.getTracks().forEach((track) => track.stop());
      showToast(`${type === "camera" ? "相机" : "麦克风"}权限已允许`);
      go("settings", {}, { replace: true, refresh: false });
    } catch (error) {
      showDialog({
        title: "权限未开启",
        message: "浏览器仍阻止了访问。请点击地址栏左侧的站点图标，把相机/麦克风改为“允许”，然后刷新页面。",
        okText: "知道了",
      });
    }
  }

  function renderNewbie() {
    setupShell("新手指引", { back: true, nav: false });
    const steps = IS_ELDER ? [
      ["userPlus", "先绑定家人", "在“我的”中申请绑定家人账户，对方通过后，广告会安全地传给已绑定的家人。"],
      ["camera", "相机拍照或录像", "点击相机后，页面会打开摄像头。可以拍照片，也可以切换到录像。"],
      ["mic", "现场录音", "点击麦克风后开始录音，再点停止即可识别广告录音。"],
      ["folder", "选择本地文件", "文件夹按钮可选择图片、音频或视频；也可以直接输入纯文字广告。"],
      ["shield", "查看检测结果", "风险结论会显示在详情页最上方，原图、视频封面和识别文字都会一起保存。"],
      ["volume", "需要时再朗读", "只有点击扬声器按钮才会朗读，再次点击即可停止。"],
    ] : [
      ["userPlus", "绑定老人账户", "只允许老人与家人之间绑定。申请中可以附上一段文字说明。"],
      ["bell", "处理申请", "绑定申请会出现在首页和列表里，可选择通过或不通过。"],
      ["eye", "查看广告详情", "原图、视频封面、音频类型和识别文字会一起显示。"],
      ["send", "给出反馈", "看完后可选择同意购买或不建议，并留言提醒老人。"],
      ["userMinus", "解除绑定", "任意一方都可以解除绑定，另一方会在首页和列表收到提醒。"],
    ];
    const list = el("div", { class: "list" });
    steps.forEach(([iconName, title, text], index) => {
      list.appendChild(el("div", { class: "list-row", style: { alignItems: "flex-start" } },
        el("span", { class: "list-leading" }, icon(iconName)),
        el("span", { class: "list-copy" },
          el("strong", { text: `${index + 1}. ${title}` }),
          el("span", { style: { whiteSpace: "normal", lineHeight: "1.55" }, text }),
        ),
      ));
    });
    return el("div", { class: "screen stack" }, list,
      el("button", { class: "button primary block", type: "button", onclick: () => go("home", {}, { replace: true }) }, icon("home"), "去首页"),
    );
  }

  function renderDetection() {
    setupShell("识别结果", { back: true, nav: false });
    const record = state.detection;
    if (!record) {
      return el("div", { class: "stack" },
        el("div", { class: "skeleton", style: { minHeight: "14rem" } }),
        el("p", { class: "center muted", text: "正在识别并分析风险…" }),
      );
    }
    state.currentRecord = record;
    const risk = riskLevel(record);
    return el("div", { class: "screen stack" },
      el("article", { class: "result-panel" },
        el("div", { class: `result-hero ${risk.key}` },
          el("p", { class: "eyebrow", text: "检测结果" }),
          el("h2", { text: risk.label }),
          el("p", { text: risk.detail }),
        ),
        renderMediaCover(record, true),
        el("div", { class: "result-body" },
          el("h3", { text: `${recordTitle(record)} · ${formatDate(record.created_at, false)}` }),
          el("p", { class: "time", text: `${mediaLabel(record.media_kind)} · ${formatDate(record.created_at)}` }),
          record.risk_tags?.length ? el("div", { class: "tag-row" }, ...record.risk_tags.map((tag) => el("span", { class: "chip warning", text: tag }))) : null,
          el("p", { class: "result-text", text: record.text || "没有可显示的文字内容。" }),
        ),
      ),
      el("button", { class: "button outline block", type: "button", onclick: () => go("list", {}, { replace: true }) }, icon("list"), "查看全部记录"),
      el("button", {
        class: "speaker-button",
        type: "button",
        "aria-label": "朗读检测结果",
        onclick: () => toggleSpeech(detailSpeechText(record)),
      }, icon("volume")),
    );
  }

  const renderers = {
    login: renderLogin,
    passwordReset: renderPasswordReset,
    register: renderRegister,
    home: renderHome,
    list: renderList,
    detail: renderDetail,
    me: renderMe,
    bindings: renderBindings,
    settings: renderSettings,
    newbie: renderNewbie,
    detection: renderDetection,
  };

  async function refreshData({ rerender = false } = {}) {
    if (!state.token) return;
    const requests = [
      api("GET", "/api/v1/users/me"),
      api("GET", "/api/v1/notifications"),
      api("GET", IS_ELDER ? "/api/v1/users/me/family" : "/api/v1/users/me/elder"),
      IS_ELDER ? api("GET", "/api/v1/history") : api("GET", "/api/v1/family/pending"),
      IS_ELDER ? api("GET", "/api/v1/messages").catch(() => ({ messages: [] })) : api("GET", "/api/v1/family/history"),
    ];
    try {
      const [me, notifications, bindings, records, secondary] = await Promise.all(requests);
      state.user = me;
      state.notifications = notifications.notifications || [];
      state.bindings = bindings.bindings || [];
      if (IS_ELDER) {
        state.records = records.records || [];
        state.messages = secondary.messages || [];
      } else {
        state.pendingRecords = records.records || [];
        state.records = secondary.records || [];
      }
      showPasswordResetNotification();
      const signature = calculateDataSignature();
      const changed = signature !== state.dataSignature;
      state.dataSignature = signature;
      if (changed && rerender && ["home", "list", "me"].includes(state.route)) render();
    } catch (error) {
      if (!String(error.message).includes("登录已过期") && !String(error.message).includes("登录")) {
        setOnline(false);
      }
    }
  }

  function startPolling() {
    clearInterval(pollTimer);
    pollTimer = setInterval(() => {
      if (document.hidden || document.getElementById("modalRoot").children.length || !document.getElementById("dialog").hidden) return;
      checkServerHealth();
      if (state.passwordResetRequestId) pollPasswordResetRequest();
      if (!state.token) return;
      refreshData({ rerender: ["home", "list", "me"].includes(state.route) });
    }, 4000);
  }

  function showPasswordResetNotification() {
    const notification = state.notifications.find(
      (item) => !item.read && item.kind === "password_reset",
    );
    if (!notification || state.lastPasswordResetNotice === notification.notification_id) return;
    state.lastPasswordResetNotice = notification.notification_id;
    showDialog({
      title: "密码已重置",
      message: "密码已重置为0000",
      okText: "知道了",
      onOk: () => markNotificationRead(notification.notification_id),
    });
  }

  async function pollPasswordResetRequest() {
    if (passwordResetPollBusy || !state.passwordResetRequestId) return;
    passwordResetPollBusy = true;
    try {
      const data = await api("GET", `/api/v1/password-reset/status/${encodeURIComponent(state.passwordResetRequestId)}`);
      if (data.status === "completed") {
        const requestId = state.passwordResetRequestId;
        state.passwordResetRequestId = "";
        localStorage.removeItem(`${STORAGE_PREFIX}_password_reset_request`);
        state.lastPasswordResetNotice = `request:${requestId}`;
        showDialog({
          title: "密码已重置",
          message: "密码已重置为0000",
          okText: "去登录",
          onOk: () => go("login", {}, { replace: true }),
        });
      } else if (state.route === "passwordReset") {
        const waiting = document.getElementById("reset-waiting-copy");
        if (waiting) waiting.textContent = "申请正在等待服务器管理员处理…";
      }
    } catch (_) {
      // Keep polling; the server may be temporarily unreachable.
    } finally {
      passwordResetPollBusy = false;
    }
  }

  async function markNotificationRead(notificationId) {
    const item = state.notifications.find((notification) => notification.notification_id === notificationId);
    if (item) item.read = true;
    try {
      await api("POST", `/api/v1/notifications/${notificationId}/read`);
    } catch (_) {}
  }

  async function resolveBindingRequest(notification, accepted) {
    try {
      await api("POST", `/api/v1/notifications/${notification.notification_id}/resolve`, { accepted });
      await refreshData({ rerender: false });
      render();
      showToast(accepted ? "已通过绑定申请" : "已拒绝绑定申请");
    } catch (error) {
      showDialog({ title: "处理失败", message: error.message, okText: "好" });
    }
  }

  async function acceptBinding(binding) {
    try {
      await api("POST", `/api/v1/users/me/family/${binding.binding_id}/accept`);
      await refreshData({ rerender: false });
      render();
      showToast("绑定已通过");
    } catch (error) {
      showDialog({ title: "处理失败", message: error.message, okText: "好" });
    }
  }

  async function rejectBinding(binding) {
    try {
      await api("POST", `/api/v1/users/me/family/${binding.binding_id}/reject`);
      await refreshData({ rerender: false });
      render();
      showToast("已拒绝绑定申请");
    } catch (error) {
      showDialog({ title: "处理失败", message: error.message, okText: "好" });
    }
  }

  function unbind(binding) {
    const counterpart = binding.counterpart_user || {};
    showDialog({
      title: "解除绑定",
      message: `确定解除与「${counterpart.nickname || counterpart.user_id || "对方"}」的绑定吗？解除后双方都会收到提醒。`,
      okText: "解除",
      cancelText: "取消",
      onOk: async () => {
        try {
          await api("DELETE", `${IS_ELDER ? "/api/v1/users/me/family" : "/api/v1/users/me/elder"}/${binding.binding_id}`);
          await refreshData({ rerender: false });
          render();
          showToast("绑定关系已解除");
        } catch (error) {
          showDialog({ title: "解除失败", message: error.message, okText: "好" });
        }
      },
    });
  }

  function pickMediaFile(kind = "all") {
    const input = document.createElement("input");
    input.type = "file";
    input.className = "file-input-hidden";
    input.accept = kind === "image" ? "image/*" : kind === "video" ? "video/*" : "image/*,audio/*,video/*";
    input.onchange = async () => {
      const file = input.files?.[0];
      input.remove();
      if (!file) return;
      if (kind === "video" || file.type.startsWith("video/")) {
        const thumbnail = await createVideoThumbnail(file).catch(() => null);
        await detectFile(file, "video", thumbnail);
      } else if (file.type.startsWith("audio/")) {
        await detectFile(file, "audio");
      } else {
        await detectFile(file, "image");
      }
    };
    document.body.appendChild(input);
    input.click();
  }

  async function detectFile(file, hint, thumbnail = null) {
    state.route = "detection";
    state.detection = null;
    stack.push("home");
    render();
    const form = new FormData();
    form.append("file", file, file.name);
    form.append("media_hint", hint);
    if (thumbnail) form.append("thumbnail", thumbnail, thumbnail.name);
    try {
      const record = await api("POST", "/api/v1/detect", form, { form: true });
      state.detection = record;
      await refreshData({ rerender: false });
      render();
    } catch (error) {
      showDialog({
        title: "识别失败",
        message: error.message,
        okText: "返回首页",
        onOk: () => go("home", {}, { replace: true }),
      });
    }
  }

  function openTextInput() {
    const text = el("textarea", { class: "textarea", name: "ad-text", autocomplete: "off", "aria-label": "广告文字", style: { minHeight: "12rem" }, placeholder: "粘贴或输入广告里的完整文字" });
    const submit = async () => {
      if (!text.value.trim()) return showToast("请输入文字内容");
      closeModal();
      state.route = "detection";
      state.detection = null;
      stack.push("home");
      render();
      try {
        const record = await api("POST", "/api/v1/detect/text", { text: text.value.trim() });
        state.detection = record;
        await refreshData({ rerender: false });
        render();
      } catch (error) {
        showDialog({ title: "识别失败", message: error.message, okText: "返回首页", onOk: () => go("home", {}, { replace: true }) });
      }
    };
    openModal("输入文字广告", el("div", { class: "stack" },
      text,
      el("button", { class: "button primary block", type: "button", onclick: submit }, icon("send"), "开始识别"),
    ));
  }

  async function openCamera() {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      showCameraFallback();
      return;
    }
    const preview = el("video", { class: "camera-preview", autoplay: true, muted: true, playsinline: true });
    const status = el("p", { class: "helper center", text: "正在打开摄像头…" });
    const photoButton = el("button", { class: "button primary", type: "button" }, icon("camera"), "拍照");
    const videoButton = el("button", { class: "button danger", type: "button" }, icon("video"), "开始录像");
    let stream = null;
    let recorder = null;
    let chunks = [];
    let recording = false;
    let cancelled = false;
    const stopTracks = () => stream?.getTracks().forEach((track) => track.stop());
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: true,
      });
      preview.srcObject = stream;
      status.textContent = "可以拍照，也可以录像";
    } catch (error) {
      showCameraFallback();
      return;
    }
    const capturePhoto = async () => {
      const canvas = document.createElement("canvas");
      canvas.width = preview.videoWidth || 1280;
      canvas.height = preview.videoHeight || 720;
      canvas.getContext("2d").drawImage(preview, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
      closeModal();
      stopTracks();
      await detectFile(new File([blob], `现场照片_${Date.now()}.jpg`, { type: "image/jpeg" }), "image");
    };
    const captureVideoFrame = () => {
      try {
        const canvas = document.createElement("canvas");
        canvas.width = preview.videoWidth || 1280;
        canvas.height = preview.videoHeight || 720;
        canvas.getContext("2d").drawImage(preview, 0, 0, canvas.width, canvas.height);
        return new Promise((resolve) => canvas.toBlob((blob) => {
          resolve(blob ? new File([blob], `录像封面_${Date.now()}.jpg`, { type: "image/jpeg" }) : null);
        }, "image/jpeg", 0.84));
      } catch (_) {
        return Promise.resolve(null);
      }
    };
    const toggleVideo = async () => {
      if (!recording) {
        chunks = [];
        const mime = MediaRecorder.isTypeSupported("video/webm;codecs=vp9,opus")
          ? "video/webm;codecs=vp9,opus"
          : MediaRecorder.isTypeSupported("video/webm;codecs=vp8,opus")
            ? "video/webm;codecs=vp8,opus"
            : "";
        recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
        recorder.ondataavailable = (event) => {
          if (event.data.size) chunks.push(event.data);
        };
        recorder.start(500);
        recording = true;
        videoButton.className = "button danger";
        videoButton.innerHTML = "";
        videoButton.append(icon("stop"), document.createTextNode("停止并识别"));
        photoButton.disabled = true;
        status.textContent = "正在录像，点“停止并识别”结束";
      } else {
        const thumbnail = await captureVideoFrame();
        videoButton.disabled = true;
        recorder.onstop = async () => {
          if (cancelled) return;
          const blob = new Blob(chunks, { type: recorder.mimeType || "video/webm" });
          closeModal();
          stopTracks();
          await detectFile(new File([blob], `现场录像_${Date.now()}.webm`, { type: blob.type }), "video", thumbnail);
        };
        recorder.stop();
      }
    };
    photoButton.onclick = capturePhoto;
    videoButton.onclick = toggleVideo;
    openModal("拍照或录像", el("div", { class: "stack" },
      preview,
      status,
      el("div", { class: "button-row" }, photoButton, videoButton),
    ), {
      cleanup: () => {
        cancelled = true;
        if (recorder?.state === "recording") recorder.stop();
        stopTracks();
      },
    });
  }

  function showCameraFallback() {
    showDialog({
      title: "无法打开相机",
      message: "浏览器需要 HTTPS 或本机地址才能直接调用相机。可以从“本地文件”上传照片或视频。",
      okText: "选择本地文件",
      cancelText: "取消",
      onOk: () => pickMediaFile(),
    });
  }

  async function openRecorder() {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      showDialog({
        title: "无法打开麦克风",
        message: "浏览器需要 HTTPS 或本机地址才能直接录音。也可以从“本地文件”上传音频。",
        okText: "选择本地音频",
        cancelText: "取消",
        onOk: () => pickMediaFile("audio"),
      });
      return;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (error) {
      showDialog({ title: "麦克风权限未开启", message: "请允许浏览器使用麦克风，或在设置中重新授权。", okText: "好" });
      return;
    }
    const chunks = [];
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "";
    const recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
    const startedAt = Date.now();
    const timer = el("p", { class: "timer", text: "00:00" });
    const tick = setInterval(() => {
      const seconds = Math.floor((Date.now() - startedAt) / 1000);
      timer.textContent = `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
    }, 250);
    const stopButton = el("button", { class: "button danger", type: "button" }, icon("stop"), "停止并识别");
    stopButton.onclick = () => recorder.stop();
    recorder.ondataavailable = (event) => {
      if (event.data.size) chunks.push(event.data);
    };
    recorder.onstop = async () => {
      clearInterval(tick);
      closeModal();
      stream.getTracks().forEach((track) => track.stop());
      const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
      await detectFile(new File([blob], `现场录音_${Date.now()}.webm`, { type: blob.type }), "audio");
    };
    recorder.start(500);
    openModal("正在录音", el("div", { class: "recording-panel" },
      el("div", { class: "pulse-disc" }, icon("mic", "icon-lg")),
      el("h3", { text: "请把广告声音靠近设备" }),
      timer,
      stopButton,
    ), {
      cleanup: () => {
        clearInterval(tick);
        if (recorder.state === "recording") {
          recorder.onstop = null;
          recorder.stop();
        }
        stream.getTracks().forEach((track) => track.stop());
      },
    });
  }

  async function createVideoThumbnail(file) {
    const url = URL.createObjectURL(file);
    const video = document.createElement("video");
    video.preload = "metadata";
    video.muted = true;
    video.playsInline = true;
    video.src = url;
    await new Promise((resolve, reject) => {
      video.onloadeddata = resolve;
      video.onerror = reject;
    });
    try {
      video.currentTime = Math.min(0.2, (video.duration || 1) / 10);
      await new Promise((resolve) => { video.onseeked = resolve; });
    } catch (_) {}
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
    URL.revokeObjectURL(url);
    if (!blob) throw new Error("无法生成视频封面");
    return new File([blob], `视频封面_${Date.now()}.jpg`, { type: "image/jpeg" });
  }

  function openAvatarModal() {
    const choose = (camera = false) => {
      const input = document.createElement("input");
      input.type = "file";
      input.className = "file-input-hidden";
      input.accept = "image/*";
      if (camera) input.capture = "environment";
      input.onchange = async () => {
        const file = input.files?.[0];
        input.remove();
        if (!file) return;
        if (file.size > 2 * 1024 * 1024) return showToast("头像文件不能超过 2MB");
        const dataUrl = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result);
          reader.onerror = reject;
          reader.readAsDataURL(file);
        });
        try {
          const data = await api("PATCH", "/api/v1/users/me", { avatar_url: dataUrl });
          state.user.avatar_url = data.avatar_url;
          closeModal();
          render();
          showToast("头像已更新");
        } catch (error) {
          showDialog({ title: "上传失败", message: error.message, okText: "好" });
        }
      };
      document.body.appendChild(input);
      input.click();
    };
    const actions = el("div", { class: "button-row" },
      el("button", { class: "button primary", type: "button", onclick: () => choose(true) }, icon("camera"), "拍照"),
      el("button", { class: "button outline", type: "button", onclick: () => choose(false) }, icon("image"), "选择图片"),
    );
    const body = el("div", { class: "stack" },
      actions,
      state.user?.avatar_url ? el("button", {
        class: "button danger block",
        type: "button",
        onclick: async () => {
          try {
            await api("PATCH", "/api/v1/users/me", { avatar_url: null });
            state.user.avatar_url = null;
            closeModal();
            render();
          } catch (error) {
            showToast(error.message);
          }
        },
      }, icon("trash"), "移除头像") : null,
    );
    openModal("更换头像", body);
  }

  async function toggleVoiceSearch(input, button) {
    if (button.classList.contains("recording")) {
      searchRecorder?.stop?.();
      searchRecorder = null;
      button.classList.remove("recording");
      button.innerHTML = "";
      button.appendChild(icon("mic"));
      return;
    }
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (Recognition) {
      const recognition = new Recognition();
      recognition.lang = "zh-CN";
      recognition.interimResults = false;
      recognition.continuous = false;
      searchRecorder = recognition;
      button.classList.add("recording");
      button.innerHTML = "";
      button.appendChild(icon("stop"));
      recognition.onresult = (event) => {
        input.value = event.results[0][0].transcript || "";
        input.dispatchEvent(new Event("input"));
      };
      recognition.onerror = (event) => showToast(`语音输入失败：${event.error}`);
      recognition.onend = () => {
        button.classList.remove("recording");
        button.innerHTML = "";
        button.appendChild(icon("mic"));
        searchRecorder = null;
      };
      recognition.start();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      showToast("当前浏览器不支持语音搜索");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      searchChunks = [];
      const recorder = new MediaRecorder(stream);
      searchRecorder = recorder;
      recorder.ondataavailable = (event) => searchChunks.push(event.data);
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        button.classList.remove("recording");
        button.innerHTML = "";
        button.appendChild(icon("mic"));
        showToast("浏览器不支持语音转文字，请使用键盘搜索");
      };
      recorder.start();
      button.classList.add("recording");
      button.innerHTML = "";
      button.appendChild(icon("stop"));
      setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, 4500);
    } catch (_) {
      showToast("麦克风权限未开启");
    }
  }

  function logout(confirm) {
    const perform = () => {
      state.token = null;
      state.user = null;
      localStorage.removeItem(`${STORAGE_PREFIX}_token`);
      stack.length = 0;
      state.route = "login";
      render();
    };
    if (!confirm) return perform();
    showDialog({
      title: "退出登录",
      message: "确定退出当前账户吗？",
      okText: "退出",
      cancelText: "取消",
      onOk: perform,
    });
  }

  async function init() {
    applyPrefs();
    await checkServerHealth();
    document.querySelectorAll(".nav-button").forEach((button) => {
      const wrap = button.querySelector(".icon-wrap");
      if (wrap && !wrap.firstChild) {
        wrap.appendChild(icon(button.dataset.route === "home" ? "home" : button.dataset.route === "list" ? "list" : "user"));
      }
      button.onclick = () => go(button.dataset.route, {}, { replace: true });
    });
    if (state.token) {
      try {
        await refreshData({ rerender: false });
        if (!state.user || state.user.kind !== ROLE) {
          logout(false);
          return;
        }
        state.route = "home";
      } catch (_) {
        state.route = "login";
      }
    }
    render();
    if (state.passwordResetRequestId) pollPasswordResetRequest();
    startPolling();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
