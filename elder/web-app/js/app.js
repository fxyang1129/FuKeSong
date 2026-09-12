/* ===========================================================================
 *  PauseLab 广告检测 - 老人端
 *  后端 API: D:\FuKeSong\elder\OCR_v2\ocr_service.py
 *  端点: /api/v1/users/*, /api/v1/users/me/family/*, /api/v1/history/*,
 *        /api/v1/messages, /api/v1/notifications, /api/v1/detect, /api/v1/admin/*
 *  注意:同一账号只能登录对应端(注册时 kind 决定)
 * =========================================================================== */
(() => {
  "use strict";

  const SVG = {
    back: '<svg class="ic" viewBox="0 0 24 24"><path d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z"/></svg>',
    settings: '<svg class="ic" viewBox="0 0 24 24"><path d="M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58c.18-.14.23-.41.12-.61l-1.92-3.32c-.12-.22-.37-.29-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54c-.04-.24-.24-.41-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94 0 .31.02.64.07.94l-2.03 1.58c-.18.14-.23.41-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.03-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z"/></svg>',
    home: '<svg class="ic" viewBox="0 0 24 24"><path d="M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z"/></svg>',
    list: '<svg class="ic" viewBox="0 0 24 24"><path d="M3 13h2v-2H3v2zm0 4h2v-2H3v2zm0-8h2V7H3v2zm4 4h14v-2H7v2zm0 4h14v-2H7v2zM7 7v2h14V7H7z"/></svg>',
    person: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>',
    camera: '<svg class="ic" viewBox="0 0 24 24"><path d="M9.4 10.5l4.77-8.26C13.47 2.09 12.75 2 12 2c-2.4 0-4.6.85-6.32 2.25l3.66 6.35.06-.1zM21.54 9c-.92-2.92-3.15-5.26-6-6.34L11.88 9h9.66zm.26 1H7.93l9.21 16 4.66-8.06c.5-.87.79-1.86.79-2.94 0-1.42-.43-2.71-1.12-3.77-.66-1.04-1.65-1.94-2.79-2.23zM1.21 9.82C1.08 10.36 1 10.94 1 11.55c0 1.07.3 2.05.79 2.94l4.66 8.06L15.07 10.5H1.21z"/><circle cx="12" cy="13" r="2.5"/></svg>',
    mic: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3zm5-3c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92z"/></svg>',
    videocam: '<svg class="ic" viewBox="0 0 24 24"><path d="M17 10.5V7c0-.55-.45-1-1-1H4c-.55 0-1 .45-1 1v10c0 .55.45 1 1 1h12c.55 0 1-.45 1-1v-3.5l4 4v-11l-4 4z"/></svg>',
    folder: '<svg class="ic" viewBox="0 0 24 24"><path d="M20 6h-8l-2-2H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2z"/></svg>',
    search: '<svg class="ic" viewBox="0 0 24 24"><path d="M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z"/></svg>',
    chevron_right: '<svg class="ic" viewBox="0 0 24 24"><path d="M10 6L8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z"/></svg>',
    add_circle: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm5 11h-4v4h-2v-4H7v-2h4V7h2v4h4v2z"/></svg>',
    check_circle: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>',
    logout: '<svg class="ic" viewBox="0 0 24 24"><path d="M17 7l-1.41 1.41L18.17 11H8v2h10.17l-2.58 2.58L17 17l5-5zM4 5h8V3H4c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h8v-2H4V5z"/></svg>',
    lightbulb: '<svg class="ic" viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7zM12 4c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3z"/></svg>',
    text_decrease: '<svg class="ic" viewBox="0 0 24 24"><path d="M.99 19h2.42l1.27-3.11h4.84l1.27 3.11h2.42L8.23 5h-2.1L.99 19zm5.71-5l1.69-4.15L9.5 14H6.7zm15.3-1h-6v2h6v-2z"/></svg>',
    text_increase: '<svg class="ic" viewBox="0 0 24 24"><path d="M.99 19h2.42l1.27-3.11h4.84l1.27 3.11h2.42L8.23 5h-2.1L.99 19zm5.71-5l1.69-4.15L9.5 14H6.7zm9.4-1h-3v-3h-2v3h-3v2h3v3h2v-3h3v-2z"/></svg>',
    inbox: '<svg class="ic" viewBox="0 0 24 24"><path d="M19 3H4.99c-1.11 0-1.98.9-1.98 2L3 19c0 1.1.88 2 1.99 2H19c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 12h-4c0 1.66-1.35 3-3 3s-3-1.34-3-3H4.99V5H19v10z"/></svg>',
    volume_up: '<svg class="ic" viewBox="0 0 24 24"><path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z"/></svg>',
    lock: '<svg class="ic" viewBox="0 0 24 24"><path d="M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zm-6 9c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2zm3.1-9H8.9V6c0-1.71 1.39-3.1 3.1-3.1 1.71 0 3.1 1.39 3.1 3.1v2z"/></svg>',
    person_add: '<svg class="ic" viewBox="0 0 24 24"><path d="M15 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm-9-2V7H4v3H1v2h3v3h2v-3h3v-2H6zm9 4c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>',
    edit: '<svg class="ic" viewBox="0 0 24 24"><path d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04c.39-.39.39-1.02 0-1.41l-2.34-2.34c-.39-.39-1.02-.39-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z"/></svg>',
    save: '<svg class="ic" viewBox="0 0 24 24"><path d="M17 3H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V7l-4-4zm-5 16c-1.66 0-3-1.34-3-3s1.34-3 3-3 3 1.34 3 3-1.34 3-3 3zm3-10H5V5h10v4z"/></svg>',
    close: '<svg class="ic" viewBox="0 0 24 24"><path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/></svg>',
    refresh: '<svg class="ic" viewBox="0 0 24 24"><path d="M17.65 6.35C16.2 4.9 14.21 4 12 4c-4.42 0-7.99 3.58-7.99 8s3.57 8 7.99 8c3.73 0 6.84-2.55 7.73-6h-2.08c-.82 2.33-3.04 4-5.65 4-3.31 0-6-2.69-6-6s2.69-6 6-6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35z"/></svg>',
    info: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z"/></svg>',
    check: '<svg class="ic" viewBox="0 0 24 24"><path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/></svg>',
    warning: '<svg class="ic" viewBox="0 0 24 24"><path d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/></svg>',
    error: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm5 13.59L15.59 17 12 13.41 8.41 17 7 15.59 10.59 12 7 8.41 8.41 7 12 10.59 15.59 13 17 8.41 21.59 19 18.59 19 17z"/></svg>',
    hourglass: '<svg class="ic" viewBox="0 0 24 24"><path d="M6 2v6h.01L6 8.01 10 12l-4 4 .01.01V16h-.01L6 16.01V22h12v-5.99h-.01L18 16l-4-4 4-3.99h.01V2H6zm10 14.5V20H8v-3.5l4-4 4 4zm0-9V4H8v3.5l4 4-4 4z"/></svg>',
    send: '<svg class="ic" viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>',
    shield: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4z"/></svg>',
  };

  const CONFIG = {
    API_BASE: (() => {
      try {
        const u = new URL(window.location.href);
        const ov = u.searchParams.get("api");
        if (ov) return ov.replace(/\/+$/, "");
        const proto = u.protocol;
        const origin = window.location.origin;
        if (proto === "file:" || !origin || origin === "null" || origin.startsWith("file:")) {
          return "http://127.0.0.1:8000";
        }
        if (proto === "http:" || proto === "https:") return origin;
      } catch (e) {}
      return "http://127.0.0.1:8000";
    })(),
  };

  const state = {
    token: localStorage.getItem("elder_token") || null,
    user: null,                  // {user_id, kind, nickname, avatar_url}
    history: [],                 // DetectionRecord[]
    pendingMsgs: [],             // 家人端推送的反馈
    bindings: [],                // 家人绑定
    pendingNotifications: [],    // 未读通知
    notifications: [],           // 所有通知
    currentDetection: null,      // DetectResult
    selectedRecord: null,
    settings: {
      fontScale: parseFloat(localStorage.getItem("elder_fontScale") || "1"),
      theme: localStorage.getItem("elder_theme") || "auto",
      baseUrl: localStorage.getItem("elder_baseUrl") || "",
    },
  };

  // ---------- API ----------
  async function api(method, path, body, headers = {}, isForm = false) {
    const url = `${CONFIG.API_BASE}${path}`;
    const opts = { method, headers: { ...headers } };
    if (state.token) opts.headers["Authorization"] = `Bearer ${state.token}`;
    if (body) {
      if (isForm) opts.body = body;
      else { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    }
    const r = await fetch(url, opts);
    let data;
    try { data = await r.json(); } catch { data = { code: r.status, message: "网络错误" }; }
    if (!r.ok || (data && data.code && data.code !== 0)) {
      if (data && data.code === 40100) {
        state.token = null; localStorage.removeItem("elder_token");
        state.currentRoute = "login"; render("screen-fade");
        throw new Error("登录已过期");
      }
      const msg = (data && data.message) || "HTTP " + r.status;
      const err = new Error(msg);
      err.code = data && data.code;
      err.data = data;
      throw err;
    }
    return data;
  }

  // ---------- DOM 工具 ----------
  function $(s, r = document) { return r.querySelector(s); }
  function $$(s, r = document) { return Array.from(r.querySelectorAll(s)); }
  function el(tag, attrs = {}, ...children) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") e.className = v;
      else if (k === "html") e.innerHTML = v;
      else if (k === "on" && typeof v === "function") e.addEventListener(k.slice(2).toLowerCase(), v);
      else if (k === "style" && typeof v === "object") Object.assign(e.style, v);
      else if (v === true) e.setAttribute(k, "");
      else if (v != null && v !== false) e.setAttribute(k, v);
    }
    for (const c of children.flat()) {
      if (c == null || c === false) continue;
      e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return e;
  }
  function ic(name) { const span = el("span"); span.innerHTML = SVG[name] || ""; return span.firstChild; }

  function applyTheme() {
    const t = state.settings.theme;
    if (t === "light") document.documentElement.setAttribute("data-theme", "light");
    else if (t === "dark") document.documentElement.setAttribute("data-theme", "dark");
    else document.documentElement.removeAttribute("data-theme");
    document.documentElement.style.setProperty("--font-scale", state.settings.fontScale);
  }
  // ---------- AppBar / NavBar / Snack / Dialog ----------
  function setupAppbar({ title, back = true, hide = false, rightAction = null }) {
    const ab = $("#appbar");
    if (hide) { ab.style.display = "none"; return; }
    ab.style.display = "flex";
    $("#appbar-title").textContent = title;
    const bb = ab.querySelector('[data-action="back"]');
    bb.style.display = back ? "flex" : "none";
    bb.onclick = () => navBack();
    const rb = ab.querySelector('[data-action="appbar-right"]');
    if (rightAction) { rb.style.display = "flex"; rb.onclick = rightAction; }
    else { rb.style.display = "none"; rb.onclick = null; }
  }

  function showNavbar(s = true) { $("#navbar").style.display = s ? "flex" : "none"; }

  let snackbarTimer = null;
  function showSnackbar(text, action = null) {
    $("#snackbar-text").textContent = text;
    const ab = $("#snackbar-action");
    if (action && action.label) {
      ab.textContent = action.label; ab.onclick = () => { hideSnackbar(); action.onClick && action.onClick(); };
    } else { ab.textContent = "关闭"; ab.onclick = hideSnackbar; }
    $("#snackbar").classList.add("show");
    if (snackbarTimer) clearTimeout(snackbarTimer);
    snackbarTimer = setTimeout(hideSnackbar, 4000);
  }
  function hideSnackbar() { $("#snackbar").classList.remove("show"); }

  function showDialog(opts) {
    const { title = "提示", content = "", okText = "确定", cancelText = null, onOk = null, onCancel = null } = opts;
    $("#dialog-title").textContent = title;
    $("#dialog-content").textContent = content;
    const ok = $("#dialog-ok"); ok.textContent = okText;
    ok.onclick = () => { hideDialog(); onOk && onOk(); };
    const cc = $("#dialog-cancel"); cc.textContent = cancelText || "取消";
    if (cancelText) { cc.hidden = false; cc.onclick = () => { hideDialog(); onCancel && onCancel(); }; }
    else { cc.hidden = true; cc.onclick = null; }
    $("#dialog").hidden = false;
  }
  function hideDialog() { $("#dialog").hidden = true; }

  function pickFile(accept, capture, onPicked) {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = accept;
    if (capture) input.capture = capture;
    input.className = "file-input-hidden";
    input.onchange = () => {
      const f = input.files && input.files[0];
      if (f) onPicked(f);
      input.remove();
    };
    document.body.appendChild(input); input.click();
  }

  // ---------- 路由 ----------
  const navStack = [];
  function navigate(route, params = {}, animation = "screen") {
    if (state.currentRoute !== route) navStack.push(state.currentRoute);
    state.currentRoute = route; state.params = params;
    render(animation);
  }
  function navBack() {
    if (navStack.length > 0) { state.currentRoute = navStack.pop(); render("screen-left"); }
    else navigate("home", {}, "screen");
  }
  function navToMain(route) {
    navStack.length = 0; state.currentRoute = route; state.params = {}; render("screen");
  }

  function render(animation = "screen") {
    const main = $("#main"); main.innerHTML = "";
    const screens = {
      login: renderLogin, register: renderRegister,
      home: renderHome, list: renderList, me: renderMe,
      detail: renderDetail, family: renderFamilyBinding,
      settings: renderSettings, newbie: renderNewbie,
    };
    const fn = screens[state.currentRoute] || renderHome;
    fn(main, animation);
    if (state.currentRoute === "home") refreshHomeData();
    if (state.currentRoute === "list") refreshHistory();
  }

  // ---------- 1. 登录 ----------
  function renderLogin(root, anim = "screen-fade") {
    setupAppbar({ title: "PauseLab 广告检测 - 老人端", back: false });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    wrap.appendChild(el("div", { class: "center", style: "padding: 24px 0;" },
      el("div", { class: "avatar" }, ic("shield"))
    ));
    const tfUid = el("input", { class: "input", type: "text", placeholder: "填写用户账号" });
    const tfPwd = el("input", { class: "input", type: "password", placeholder: "输入密码" });
    let uid = "", pwd = "", busy = false;
    tfUid.oninput = (e) => { uid = e.target.value; };
    tfPwd.oninput = (e) => { pwd = e.target.value; };
    tfUid.addEventListener("keydown", (e) => { if (e.key === "Enter") tfPwd.focus(); });
    tfPwd.addEventListener("keydown", (e) => { if (e.key === "Enter") doLogin(); });
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "用户"), ic("person", { class: "input-icon" }), tfUid));
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "密码"), ic("lock", { class: "input-icon" }), tfPwd));
    wrap.appendChild(el("div", { style: "padding: 16px 0; display: flex; flex-direction: column; gap: 8px; align-items: center;" },
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: doLogin }, ic("check_circle"), "登录"),
      el("button", { class: "btn btn-text", onclick: () => navigate("register", {}, "screen-fade") }, ic("person_add"), "新用户注册"),
    ));
    root.appendChild(wrap);
    async function doLogin() {
      if (!uid || !pwd) { showSnackbar("请填写账号和密码"); return; }
      busy = true;
      try {
        const r = await api("POST", "/api/v1/users/login", { user_id: uid, password: pwd });
        if (r.data.kind !== "elder") {
          showDialog({ title: "账号类型不匹配", content: "此账号(" + uid + ")是" + (r.data.kind === "family" ? "家人" : "未知") + "账号,请到对应的网页登录。", okText: "知道了" });
          return;
        }
        state.token = r.data.token;
        state.user = r.data.user;
        localStorage.setItem("elder_token", state.token);
        await loadUser();
        navigate("home", {}, "screen-fade");
      } catch (e) {
        showDialog({ title: "登录失败", content: e.message, okText: "重试" });
      } finally { busy = false; }
    }
  }

  // ---------- 2. 注册 ----------
  function renderRegister(root, anim = "screen-fade") {
    setupAppbar({ title: "用户注册页 - 老人端", back: true });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    wrap.appendChild(el("div", { class: "center", style: "padding: 16px 0;" },
      el("div", { class: "avatar" }, ic("shield"))
    ));
    wrap.appendChild(el("div", { class: "center", style: "margin-bottom: 16px;" },
      el("h2", { class: "headline-s" }, "老人注册")));
    const tfUid = el("input", { class: "input", type: "text", placeholder: "填写用户账号(推荐手机号)" });
    const tfPwd = el("input", { class: "input", type: "password", placeholder: "输入您想要设置的密码" });
    const tfNick = el("input", { class: "input", type: "text", placeholder: "昵称(选填)" });
    let uid = "", pwd = "", nick = "";
    tfUid.oninput = (e) => { uid = e.target.value; };
    tfPwd.oninput = (e) => { pwd = e.target.value; };
    tfNick.oninput = (e) => { nick = e.target.value; };
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "用户账号"), ic("person", { class: "input-icon" }), tfUid));
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "设置密码"), ic("lock", { class: "input-icon" }), tfPwd));
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "昵称(选填)"), ic("person_add", { class: "input-icon" }), tfNick));
    wrap.appendChild(el("div", { style: "padding: 16px 0; text-align: center;" },
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: doRegister }, ic("person_add"), "注册")));
    root.appendChild(wrap);

    async function doRegister() {
      if (!uid || !pwd) { showSnackbar("请填写账号和密码"); return; }
      if (pwd.length < 4) { showSnackbar("密码至少 4 位"); return; }
      try {
        await api("POST", "/api/v1/users/register", {
          user_id: uid, password: pwd, kind: "elder", nickname: nick || ("老人用户_" + uid)
        });
        showDialog({
          title: "注册成功", content: "请使用新账号登录", okText: "去登录",
          onOk: () => navigate("login", {}, "screen-fade"),
        });
      } catch (e) {
        showDialog({ title: "注册失败", content: e.message, okText: "重试" });
      }
    }
  }

  // ---------- 加载用户数据 ----------
  async function loadUser() {
    if (!state.token) return;
    try {
      const me = await api("GET", "/api/v1/users/me");
      state.user = me.data;
    } catch (e) {}
  }

  async function refreshHomeData() {
    if (!state.token) return;
    try {
      const [h, n, c, f] = await Promise.all([
        api("GET", "/api/v1/history"),
        api("GET", "/api/v1/notifications/unread-count"),
        api("GET", "/api/v1/messages").catch(() => ({ data: { messages: [] } })),
        api("GET", "/api/v1/users/me/family").catch(() => ({ data: { bindings: [] } })),
      ]);
      state.history = h.data.records || [];
      const unread = n.data.count || 0;
      state.pendingMsgs = c.data.messages || [];
      state.bindings = f.data.bindings || [];
      // 渲染横幅
      renderPendingPopup();
    } catch (e) {}
  }

  async function refreshHistory() {
    if (!state.token) return;
    try {
      const r = await api("GET", "/api/v1/history");
      state.history = r.data.records || [];
    } catch (e) {}
  }

  // ---------- 3. 首页 ----------
  function renderHome(root, anim = "screen") {
    setupAppbar({
      title: "PauseLab 广告检测 - 老人端",
      back: false,
      rightAction: () => navigate("settings", {}, "screen-top"),
    });
    showNavbar(true);
    setActiveNav("home");
    const greeting = greetingByHour();
    const nickname = (state.user && state.user.nickname) || "老人";
    const avatarUrl = state.user && state.user.avatar_url;

    const wrap = el("div", { class: "screen " + anim });
    wrap.appendChild(el("div", { class: "center", style: "padding-top: 16px;" },
      el("div", { class: "headline-large" }, greeting)
    ));
    wrap.appendChild(el("div", { class: "center", style: "margin-top: 16px;" },
      el("div", { class: "avatar", onclick: showAvatarModal },
        avatarUrl
          ? el("img", { src: avatarUrl, style: "width:100%; height:100%; object-fit:cover;" })
          : ic("person"),
        el("div", { class: "avatar-hint" }, "换头像")
      )
    ));
    wrap.appendChild(el("div", { class: "center", style: "margin-top: 12px;" },
      el("div", { class: "headline-m" }, nickname)
    ));
    wrap.appendChild(el("div", { class: "center", style: "margin-top: 8px; color: var(--on-surface-variant); font-size: 14px;" },
      state.user ? "用户ID:" + state.user.user_id : ""
    ));
    // 大尺寸 FAB 区(底部)
    wrap.appendChild(el("div", { class: "spacer-32" }));
    wrap.appendChild(el("div", { class: "center", style: "color: var(--on-surface-variant); font-size: 14px; margin-bottom: 12px;" },
      "选择要识别的文件"));
    const fabRow = el("div", { class: "fab-row" });
    // 相机(拍照/录像,移动端 capture="environment")
    var camDiv = document.createElement('div');
    camDiv.innerHTML = SVG.camera + '<div style="font-size:12px;margin-top:4px;text-align:center;">拍照/录像</div>';
    fabRow.appendChild(el('button', { class: 'fab fab-large', onclick: () => pickFile('image/*', 'environment', doDetect) }, camDiv));
    var micDiv = document.createElement('div');
    micDiv.innerHTML = SVG.mic + '<div style="font-size:12px;margin-top:4px;text-align:center;">录音</div>';
    fabRow.appendChild(el('button', { class: 'fab fab-large', onclick: () => pickFile('audio/*', 'microphone', doDetect) }, micDiv));
    wrap.appendChild(fabRow);
    // 文件夹按钮(选本地任意文件)
    var folderBtn = document.createElement("button");
    folderBtn.className = "btn btn-tonal";
    folderBtn.style.minWidth = "240px";
    folderBtn.innerHTML = SVG.folder + " 选取本地文件";
    folderBtn.onclick = () => pickFile("image/*,audio/*,video/*", null, doDetect);
    var folderWrap = document.createElement("div");
    folderWrap.style.textAlign = "center";
    folderWrap.style.marginTop = "8px";
    folderWrap.appendChild(folderBtn);
    wrap.appendChild(folderWrap);
    // 横幅(家人反馈 / 绑定通知)在底部
    wrap.appendChild(el("div", { id: "home-banner-slot" }));
    root.appendChild(wrap);
    // 触发横幅渲染
    renderPendingPopup();
  }

  function renderPendingPopup() {
    const slot = $("#home-banner-slot");
    if (!slot) return;
    slot.innerHTML = "";
    // 取最新一条未读通知
    if (state.pendingMsgs.length > 0) {
      const m = state.pendingMsgs[0];
      const kindLabel = ({
        bind_request: "绑定申请", bind_accepted: "绑定已通过", bind_rejected: "绑定被拒绝",
        bind_cancelled: "绑定已解除", elder_uploaded: "老人有新广告", family_feedback: "家人反馈"
      })[m.kind] || m.kind;
      slot.appendChild(el("div", { class: "notif-popup", onclick: () => openDetail(m.record_id || "") },
        ic("info"), el("div", { class: "text" },
          el("div", { class: "title" }, kindLabel),
          el("div", { class: "desc" }, (m.family_comment || m.media_name || "").slice(0, 30))
        )
      ));
      setTimeout(() => slot.lastChild.classList.remove("hidden"), 50);
    } else {
      slot.appendChild(el("div", { class: "notif-popup hidden" }));
    }
  }

  function greetingByHour() {
    const h = new Date().getHours();
    if (h < 6) return "夜深了";
    if (h < 11) return "早上好!";
    if (h < 13) return "中午好!";
    if (h < 18) return "下午好!";
    return "晚上好!";
  }

  // 上传 + 跳转检测页
  async function doDetect(file) {
    if (!state.token) { navigate("login", {}, "screen-fade"); return; }
    navigate("detection", {}, "screen-top");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const r = await fetch(CONFIG.API_BASE + "/api/v1/detect", {
        method: "POST",
        headers: { "Authorization": "Bearer " + state.token },
        body: fd,
      });
      const data = await r.json();
      if (!r.ok || data.code !== 0) {
        showSnackbar("检测失败:" + (data.message || r.status));
        navigate("home", {}, "screen-fade");
        return;
      }
      state.currentDetection = data.data;
      await refreshHistory();
      render("screen-fade");
      // 朗读
      setTimeout(() => speakResult(data.data), 800);
    } catch (e) {
      showSnackbar("网络错误:" + e.message);
      navigate("home", {}, "screen-fade");
    }
  }

  function speakResult(r) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const text = (r.text || "").slice(0, 80) + ". 风险等级:" + riskName(r.risk_level);
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "zh-CN"; u.rate = 0.9;
    window.speechSynthesis.speak(u);
  }

  function riskName(r) {
    if (r === 2) return "高风险,可能是问题广告";
    if (r === 1) return "中风险,请谨慎";
    if (r === 0) return "低风险";
    return "未识别为广告";
  }
  // ---------- 4. 列表 ----------
  function renderList(root, anim = "screen-right") {
    setupAppbar({ title: "历史记录", back: false,
      rightAction: () => navigate("settings", {}, "screen-top") });
    showNavbar(true);
    setActiveNav("list");
    const container = el("div", { class: "screen " + anim });

    // 搜索栏(右侧 mic 图标=语音搜索,实际上只 focus 输入框)
    const sb = el("div", { class: "searchbar" });
    sb.appendChild(ic("search"));
    const input = el("input", { type: "text", placeholder: "搜索" });
    sb.appendChild(input);
    const micBtn = el("div", { class: "searchbar-icon", title: "语音搜索",
      onclick: () => { input.focus(); showSnackbar("请用键盘输入搜索词"); } });
    micBtn.appendChild(ic("mic"));
    sb.appendChild(micBtn);
    container.appendChild(sb);

    input.addEventListener("input", () => renderListBody(container, input.value.trim().toLowerCase()));
    renderListBody(container, "");
    root.appendChild(container);
  }

  function renderListBody(container, q) {
    let old = container.querySelector(".list-card");
    if (!old) {
      old = el("div", { class: "list-card" });
      container.appendChild(old);
    }
    old.innerHTML = "";
    const items = (state.history || []).filter(r => {
      if (!q) return true;
      return (r.text || "").toLowerCase().includes(q) || (r.title || "").toLowerCase().includes(q);
    });
    if (items.length === 0) {
      old.appendChild(el("div", { class: "empty" },
        ic("inbox"),
        el("p", { class: "body-m" }, state.history.length === 0 ? "还没有识别记录,先去首页拍一张试试" : "没有匹配的结果")));
      return;
    }
    items.forEach(rec => {
      const hasFb = rec.family_feedback != null;
      const unread = (state.pendingMsgs || []).some(m => m.record_id === rec.record_id);
      const leading = el("div", { class: "leading" },
        hasFb ? ic("person") : ic(rec.media_kind === "audio" ? "mic" : rec.media_kind === "video" ? "videocam" : "camera")
      );
      if (unread) leading.appendChild(el("div", { class: "badge" }, "1"));
      const titleText = rec.title || rec.text?.slice(0, 16) || rec.media_name || "未命名";
      const subText = rec.text ? rec.text.slice(0, 30) + (rec.text.length > 30 ? "..." : "") : "(无文字)";
      old.appendChild(el("div", { class: "list-item", onclick: () => openDetail(rec.record_id) },
        leading,
        el("div", { class: "text" },
          el("div", { class: "primary" }, titleText),
          el("div", { class: "secondary" }, subText)
        ),
        el("div", { class: "trailing" },
          hasFb
            ? el("span", { class: "chip " + (rec.family_feedback === "approve" ? "success" : "error") },
                rec.family_feedback === "approve" ? "已同意" : "已提醒")
            : null,
          ic("chevron_right")
        )
      ));
    });
  }

  function openDetail(record_id) {
    const rec = state.history.find(r => r.record_id === record_id);
    if (!rec) return;
    state.selectedRecord = rec;
    navigate("detail", { record_id }, "screen-right");
    // 标已读
    api("POST", "/api/v1/messages/pop", {}).catch(() => {});
  }

  // ---------- 5. 详情 ----------
  function renderDetail(root, anim = "screen-right") {
    const r = state.selectedRecord;
    setupAppbar({ title: (r && r.title) || "广告详情", back: true });
    showNavbar(false);
    const container = el("div", { class: "screen " + anim });
    const card = el("div", { class: "card big-card" });
    card.appendChild(el("div", { class: "cover" }, ic("file_present")));
    const body = el("div", { class: "body" });
    body.appendChild(el("h3", null, (r && r.title) || r.media_name || "广告"));
    const meta = el("div", { class: "meta" });
    if (r) {
      const dt = r.created_at ? new Date(r.created_at * 1000) : null;
      const metaText = (r.media_kind || "?") + " · " +
        (dt ? dt.toLocaleDateString("zh-CN") : "") + " · " +
        (dt ? dt.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" }) : "");
      meta.textContent = metaText;
    }
    body.appendChild(meta);
    body.appendChild(el("p", null, (r && r.text) || "(无文字)"));
    if (r && r.is_ad != null) {
      const riskColor = r.risk_level === 2 ? "risk-high" : r.risk_level === 1 ? "risk-medium" : "risk-low";
      body.appendChild(el("div", { style: "margin: 12px 0; display: flex; align-items: center; gap: 8px;" },
        el("span", { class: "kpi " + riskColor }, riskName(r.risk_level)),
        el("span", { class: "muted body-m" }, r.is_ad ? "已识别为广告" : "未识别为广告")
      ));
    }
    if (r && r.risk_tags && r.risk_tags.length) {
      const tagBox = el("div", { style: "margin-top: 8px;" });
      r.risk_tags.forEach(t => tagBox.appendChild(el("span", { class: "chip" }, t)));
      body.appendChild(tagBox);
    }
    if (r && r.family_feedback) {
      const fbBox = el("div", { style: "margin-top: 16px; padding: 12px; border-radius: 12px; background:" + (r.family_feedback === "approve" ? "var(--ok-bg)" : "var(--error-container)") + ";" },
        el("div", { style: "display: flex; gap: 8px; align-items: flex-start;" },
          ic(r.family_feedback === "approve" ? "check_circle" : "warning"),
          el("div", null,
            el("div", { style: "font-weight: 500;" },
              "家人反馈:" + (r.family_feedback === "approve" ? "同意购买" : "不建议购买")),
            r.family_comment ? el("div", { style: "color: var(--on-surface-variant); margin-top: 4px;" }, "\"" + r.family_comment + "\"") : null
          )
        )
      );
      body.appendChild(fbBox);
    }
    card.appendChild(body);
    container.appendChild(card);
    container.appendChild(el("button", {
      class: "fab fab-large",
      style: "right: 16px; bottom: 96px;",
      onclick: () => {
        if (!r) return;
        const txt = (r.text || "").slice(0, 100) + ". 风险等级:" + riskName(r.risk_level);
        window.speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(txt);
        u.lang = "zh-CN"; u.rate = 0.9;
        window.speechSynthesis.speak(u);
      }
    }, ic("volume_up")));
    root.appendChild(container);
  }

  // ---------- 6. 我的 ----------
  function renderMe(root, anim = "screen-right") {
    setupAppbar({ title: "我的", back: false,
      rightAction: () => navigate("settings", {}, "screen-top") });
    showNavbar(true);
    setActiveNav("me");
    const wrap = el("div", { class: "screen " + anim });
    const avatarUrl = state.user && state.user.avatar_url;
    wrap.appendChild(el("div", { class: "center", style: "padding-top: 16px;" },
      el("div", { class: "avatar", onclick: showAvatarModal },
        avatarUrl ? el("img", { src: avatarUrl, style: "width:100%;height:100%;object-fit:cover;" }) : ic("person"),
        el("div", { class: "avatar-hint" }, "换头像")
      )
    ));
    wrap.appendChild(el("div", { class: "center", style: "margin-top: 12px;" },
      el("h3", { class: "headline-s" }, state.user ? state.user.nickname : "")));
    wrap.appendChild(el("div", { class: "center", style: "color: var(--on-surface-variant); margin-top: 4px;" },
      state.user ? ("用户ID:" + state.user.user_id + " (" + (state.user.kind === "elder" ? "老人端" : state.user.kind) + ")") : ""));
    wrap.appendChild(el("div", { class: "spacer-16" }));
    wrap.appendChild(el("div", { style: "padding: 0 16px; display: flex; flex-direction: column; gap: 12px;" },
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navigate("newbie", {}, "screen-left") },
        ic("lightbulb"), "新手指引"),
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navigate("family", {}, "screen-bottom") },
        ic("person_add"), "绑定家人端用户"),
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navigate("settings", {}, "screen-bottom") },
        ic("settings"), "设置"),
      el("button", { class: "btn btn-danger", style: "width: 300px;", onclick: doLogout },
        ic("logout"), "退出登录"),
    ));
    root.appendChild(wrap);
  }

  function doLogout() {
    showDialog({
      title: "退出登录", content: "确定要退出登录吗?", okText: "退出", cancelText: "取消",
      onOk: () => {
        state.token = null; state.user = null;
        localStorage.removeItem("elder_token");
        navStack.length = 0; state.currentRoute = "login"; render("screen-top");
      },
    });
  }

  // ---------- 7. 绑定家人 ----------
  function renderFamilyBinding(root, anim = "screen-bottom") {
    setupAppbar({ title: "绑定家人端用户", back: true });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    const tfUid = el("input", { class: "input", type: "text", placeholder: "家人账户ID" });
    const tfNick = el("input", { class: "input", type: "text", placeholder: "备注(称呼,如女儿/儿子)" });
    const tfNote = el("textarea", { class: "input", rows: 2, placeholder: "申请说明(可选)" });
    Object.assign(tfNote.style, { height: "auto", minHeight: "60px", paddingTop: "12px", paddingBottom: "12px" });
    let uid = "", nick = "", note = "";
    tfUid.oninput = (e) => { uid = e.target.value; };
    tfNick.oninput = (e) => { nick = e.target.value; };
    tfNote.oninput = (e) => { note = e.target.value; };
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "家人账户ID"), ic("diversity4", { class: "input-icon" }), tfUid));
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "备注(称呼)"), ic("group", { class: "input-icon" }), tfNick));
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "申请说明"), ic("edit", { class: "input-icon" }), tfNote));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 16px 0;" },
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: doBind }, ic("person_add"), "发送绑定申请")));
    wrap.appendChild(el("h3", { class: "headline-s", style: "padding: 8px 0; margin-top: 16px;" }, "已绑定的家人"));
    const listEl = el("div", { class: "list-card" });
    wrap.appendChild(listEl);
    root.appendChild(wrap);

    function renderList() {
      listEl.innerHTML = "";
      if (state.bindings.length === 0) {
        listEl.appendChild(el("div", { class: "empty" },
          ic("shield"), el("p", { class: "body-m" }, "暂未绑定家人。请让家人先在家人端注册账号,再回来添加。")));
        return;
      }
      state.bindings.forEach(b => {
        const nick = b.nickname || b.counterpart_user_id;
        let statusBadge;
        if (b.status === "pending") statusBadge = el("span", { class: "chip warning" }, "等待确认");
        else if (b.status === "accepted") statusBadge = el("span", { class: "chip success" }, "已通过");
        else if (b.status === "rejected") statusBadge = el("span", { class: "chip error" }, "已拒绝");
        else if (b.status === "cancelled") statusBadge = el("span", { class: "chip" }, "已解除");
        var row = document.createElement("div");
        row.className = "list-item";
        var leading = document.createElement("div");
        leading.className = "leading";
        leading.appendChild(ic("person"));
        row.appendChild(leading);
        var textDiv = document.createElement("div");
        textDiv.className = "text";
        var primary = document.createElement("div");
        primary.className = "primary";
        primary.textContent = nick;
        textDiv.appendChild(primary);
        var secondary = document.createElement("div");
        secondary.className = "secondary";
        secondary.textContent = b.note ? ("申请说明:" + b.note.slice(0, 30)) : "(无申请说明)";
        textDiv.appendChild(secondary);
        row.appendChild(textDiv);
        var trailing = document.createElement("div");
        trailing.className = "trailing";
        trailing.appendChild(statusBadge);
        row.appendChild(trailing);
        // 若已通过,显示解绑按钮
        if (b.status === "accepted") {
          const unbindBtn = el("button", { class: "iconbtn", onclick: () => doUnbind(b) },
            ic("close"));
          row.querySelector(".trailing").appendChild(unbindBtn);
        }
        listEl.appendChild(row);
      });
    }
    renderList();

    async function doBind() {
      if (!uid) { showSnackbar("请填写家人账户ID"); return; }
      try {
        await api("POST", "/api/v1/users/me/family", {
          family_user_id: uid, nickname: nick || uid, note: note
        });
        showDialog({ title: "申请已发送", content: "对方在首页和列表会看到申请。等待对方通过。", okText: "好的" });
        await refreshFamily();
        renderList();
        tfUid.value = ""; tfNick.value = ""; tfNote.value = "";
      } catch (e) { showDialog({ title: "发送失败", content: e.message, okText: "好" }); }
    }

    async function doUnbind(b) {
      showDialog({
        title: "解除绑定", content: "确定要解除与「" + (b.nickname || b.counterpart_user_id) + "」的绑定吗?对方会收到通知。",
        okText: "解除", cancelText: "取消",
        onOk: async () => {
          try {
            await api("DELETE", "/api/v1/users/me/family/" + b.binding_id);
            await refreshFamily();
            renderList();
            showSnackbar("已解除绑定");
          } catch (e) { showSnackbar(e.message); }
        },
      });
    }
  }

  async function refreshFamily() {
    if (!state.token) return;
    try {
      const r = await api("GET", "/api/v1/users/me/family");
      state.bindings = r.data.bindings || [];
    } catch (e) {}
  }

  // ---------- 8. 设置 ----------
  function renderSettings(root, anim = "screen-top") {
    setupAppbar({ title: "设置", back: true });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    // 后端地址
    wrap.appendChild(el("h3", { class: "headline-s", style: "padding: 8px 0;" }, "后端地址"));
    const baseUrl = state.settings.baseUrl || CONFIG.API_BASE;
    const baseInput = el("input", { class: "input", type: "text", value: baseUrl, placeholder: "如 http://127.0.0.1:8000" });
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "后端 API 地址"), ic("search", { class: "input-icon" }), baseInput));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 8px 0 16px;" },
      el("button", { class: "btn btn-filled", style: "width: 100%;", onclick: () => {
        const v = baseInput.value.trim();
        if (!v) return showSnackbar("请输入后端地址");
        CONFIG.API_BASE = v;
        state.settings.baseUrl = v;
        localStorage.setItem("elder_baseUrl", v);
        showSnackbar("已保存。下次打开自动用这个地址");
      } }, ic("save"), "保存后端地址")));
    // 字号调整
    wrap.appendChild(el("h3", { class: "headline-s", style: "padding: 16px 0 8px;" }, "字体大小调整"));
    const fsRow = el("div", { class: "row", style: "justify-content: center; padding: 12px 0;" });
    fsRow.appendChild(el("button", { class: "iconbtn", style: "border: 1px solid var(--outline);", onclick: () => changeFontSize(-0.1) }, ic("text_decrease")));
    fsRow.appendChild(el("span", { id: "font-size-display", style: "margin: 0 16px; min-width: 60px; text-align: center; font-size: 18px;" },
      Math.round(state.settings.fontScale * 100) + "%"));
    fsRow.appendChild(el("button", { class: "iconbtn", style: "border: 1px solid var(--outline);", onclick: () => changeFontSize(0.1) }, ic("text_increase")));
    wrap.appendChild(fsRow);
    // 主题
    wrap.appendChild(el("h3", { class: "headline-s", style: "padding: 16px 0 8px;" }, "主题"));
    const themeRow = el("div", { class: "row", style: "justify-content: center; gap: 8px; padding: 8px 0;" });
    [["auto", "跟随系统"], ["light", "浅色"], ["dark", "深色"]].forEach(([k, label]) => {
      const active = state.settings.theme === k;
      themeRow.appendChild(el("button", {
        class: "btn " + (active ? "btn-filled" : "btn-outlined"),
        style: "height: 40px; min-width: 80px; padding: 0 16px;",
        onclick: () => { state.settings.theme = k; localStorage.setItem("elder_theme", k); applyTheme(); render("screen-fade"); }
      }, label));
    });
    wrap.appendChild(themeRow);
    // 修改用户名
    wrap.appendChild(el("h3", { class: "headline-s", style: "padding: 16px 0 8px;" }, "修改用户名"));
    const nickInput = el("input", { class: "input", type: "text", value: state.user ? state.user.nickname : "", placeholder: "新用户名" });
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "新用户名"), ic("edit", { class: "input-icon" }), nickInput));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 8px 0 16px;" },
      el("button", { class: "btn btn-filled", style: "width: 100%;", onclick: doChangeNick }, ic("check_circle"), "确认修改用户名")));
    // 修改密码
    wrap.appendChild(el("h3", { class: "headline-s", style: "padding: 16px 0 8px;" }, "修改密码"));
    const oldPwd = el("input", { class: "input", type: "password", placeholder: "旧密码" });
    const newPwd = el("input", { class: "input", type: "password", placeholder: "新密码" });
    const newPwd2 = el("input", { class: "input", type: "password", placeholder: "确认新密码" });
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "旧密码"), ic("lock", { class: "input-icon" }), oldPwd));
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "新密码"), ic("lock", { class: "input-icon" }), newPwd));
    wrap.appendChild(el("div", { class: "textfield" }, el("label", { class: "label" }, "确认新密码"), ic("lock", { class: "input-icon" }), newPwd2));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 8px 0 16px;" },
      el("button", { class: "btn btn-filled", style: "width: 100%;", onclick: doChangePwd }, ic("check_circle"), "确认修改密码")));
    root.appendChild(wrap);

    function changeFontSize(d) {
      state.settings.fontScale = Math.max(0.8, Math.min(1.5, state.settings.fontScale + d));
      localStorage.setItem("elder_fontScale", state.settings.fontScale);
      applyTheme();
      render("screen-fade");
    }

    async function doChangeNick() {
      const n = nickInput.value.trim();
      if (!n) { showSnackbar("请输入新用户名"); return; }
      try {
        await api("PATCH", "/api/v1/users/me", { nickname: n });
        state.user.nickname = n;
        showDialog({ title: "修改成功", content: "用户名已更新", okText: "好的" });
      } catch (e) { showSnackbar("修改失败:" + e.message); }
    }

    async function doChangePwd() {
      const op = oldPwd.value, np = newPwd.value, np2 = newPwd2.value;
      if (!op || !np || !np2) { showSnackbar("请填写完整"); return; }
      if (np !== np2) { showSnackbar("两次输入的新密码不一致"); return; }
      try {
        await api("POST", "/api/v1/users/me/password", { old_password: op, new_password: np });
        showDialog({ title: "修改成功", content: "密码已更新", okText: "好的" });
        oldPwd.value = ""; newPwd.value = ""; newPwd2.value = "";
      } catch (e) { showSnackbar("修改失败:" + e.message); }
    }
  }

  function setActiveNav(route) {
    $$(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.route === route));
  }

  // ---------- 头像更换模态框 ----------
  function showAvatarModal() {
    const modal = el("div", { class: "avatar-modal hidden", onclick: (e) => {
      if (e.target === modal) closeAvatarModal();
    } });
    const content = el("div", { class: "avatar-modal-content" });
    const avatarUrl = state.user && state.user.avatar_url;
    content.appendChild(el("div", { style: "display: flex; justify-content: center;" },
      el("div", { class: "avatar", style: "width: 96px; height: 96px;" },
        avatarUrl
          ? el("img", { src: avatarUrl, style: "width:100%;height:100%;object-fit:cover;border-radius:24px;" })
          : ic("person"))));
    content.appendChild(el("div", { class: "body-m center", style: "color: var(--on-surface-variant); margin-top: 8px;" }, "选择图片替换头像"));
    content.appendChild(el("div", { class: "avatar-actions" },
      el("button", { class: "btn btn-tonal", onclick: () => pickFile("image/*", "environment", uploadAvatar) },
        ic("photo_camera"), "拍照"),
      el("button", { class: "btn btn-tonal", onclick: () => pickFile("image/*", null, uploadAvatar) },
        ic("folder"), "选图"),
      state.user && state.user.avatar_url
        ? el("button", { class: "btn btn-outlined", onclick: removeAvatar }, ic("close"), "移除")
        : null
    ));
    content.appendChild(el("div", { style: "margin-top: 8px;" },
      el("button", { class: "btn btn-text", onclick: closeAvatarModal }, "取消")));
    modal.appendChild(content);
    document.body.appendChild(modal);
    requestAnimationFrame(() => modal.classList.remove("hidden"));

    function closeAvatarModal() { modal.remove(); }

    async function uploadAvatar(file) {
      if (file.size > 2 * 1024 * 1024) {
        showSnackbar("头像文件不能超过 2MB");
        return;
      }
      // 转 dataURL 上传
      const reader = new FileReader();
      reader.onload = async () => {
        const dataUrl = reader.result;
        try {
          await api("PATCH", "/api/v1/users/me", { avatar_url: dataUrl });
          state.user.avatar_url = dataUrl;
          localStorage.setItem("elder_user_cache", JSON.stringify(state.user));
          showSnackbar("头像已更新");
          closeAvatarModal();
          render("screen-fade");
        } catch (e) { showSnackbar("上传失败:" + e.message); }
      };
      reader.readAsDataURL(file);
    }

    async function removeAvatar() {
      try {
        await api("PATCH", "/api/v1/users/me", { avatar_url: null });
        state.user.avatar_url = null;
        showSnackbar("头像已移除");
        closeAvatarModal();
        render("screen-fade");
      } catch (e) { showSnackbar("移除失败:" + e.message); }
    }
  }

  // ---------- 9. 新手指引 ----------
  function renderNewbie(root, anim = "screen-left") {
    setupAppbar({ title: "新手指引", back: true });
    showNavbar(false);
    root.appendChild(el("div", { class: "screen " + anim },
      el("h2", { class: "headline-m", style: "margin-bottom: 16px;" }, "欢迎使用 PauseLab")),
      el("div", { class: "card filled" },
        el("p", { style: "margin-bottom: 8px;" }, "1. 在「我的」→「绑定家人」添加要关注的家人账户"),
        el("p", { style: "margin-bottom: 8px;" }, "2. 家人通过后,他们在家人端会看到您上传的广告"),
        el("p", { style: "margin-bottom: 8px;" }, "3. 在首页点击相机按钮:移动端打开摄像头拍照/录像,电脑端打开本地文件"),
        el("p", { style: "margin-bottom: 8px;" }, "4. 在首页点击麦克风按钮:移动端打开录音,电脑端选音频文件"),
        el("p", { style: "margin-bottom: 8px;" }, "5. 文件夹按钮:任意文件(图片/音频/视频)"),
        el("p", { style: "margin-bottom: 8px;" }, "6. 识别后,系统自动判定广告风险等级"),
        el("p", { style: "margin-bottom: 8px;" }, "7. 点击 🔊 朗读按钮可听风险提示"),
        el("p", { style: "margin-bottom: 8px;" }, "8. 家人反馈后,首页底部出现消息提示"),
        el("p", { style: "margin-bottom: 8px;" }, "9. 在「列表」查看所有历史记录"),
        el("p", { style: "margin-bottom: 8px;" }, "10. 在「我的」→「设置」调整字体大小/主题/修改密码"),
      ),
      el("div", { style: "text-align: center; padding: 24px 0;" },
        el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navToMain("home") },
          ic("home"), "去首页看看"))
    ));
  }

  // ---------- 检测页 ----------
  function renderDetection(root, anim = "screen-top") {
    setupAppbar({ title: "广告识别检测页", back: true });
    showNavbar(false);
    const r = state.currentDetection;
    const loading = !r;
    const card = el("div", { class: "card big-card" });
    card.appendChild(el("div", { class: "cover" }, ic("file_present")));
    const body = el("div", { class: "body" });
    body.appendChild(el("h3", null, r ? (r.title || r.media_name || "广告") : "正在识别…"));
    body.appendChild(el("div", { class: "meta" }, r ? ((r.media_kind || "") + " · " + (r.created_at ? new Date(r.created_at * 1000).toLocaleString("zh-CN") : "")) : ""));
    body.appendChild(el("p", null, r ? (r.text || "(无文字)") : ""));
    if (loading) {
      body.appendChild(el("div", { class: "center", style: "padding: 32px 0;" },
        el("div", { class: "loading" }),
        el("p", { class: "body-m", style: "margin-top: 16px;" }, "正在分析广告风险…")));
    } else {
      const riskColor = r.risk_level === 2 ? "risk-high" : r.risk_level === 1 ? "risk-medium" : "risk-low";
      body.appendChild(el("div", { style: "margin: 12px 0; display: flex; gap: 8px; align-items: center;" },
        el("span", { class: "kpi " + riskColor }, riskName(r.risk_level)),
        el("span", { class: "muted body-m" }, r.is_ad ? "已识别为广告" : "未识别")
      ));
      if (r.risk_tags && r.risk_tags.length) {
        const tags = el("div", { style: "margin-top: 8px;" });
        r.risk_tags.forEach(t => tags.appendChild(el("span", { class: "chip" }, t)));
        body.appendChild(tags);
      }
    }
    card.appendChild(body);
    const container = el("div", { class: "screen " + anim });
    container.appendChild(card);
    container.appendChild(el("button", {
      class: "fab fab-large",
      style: "right: 16px; bottom: 96px;",
      onclick: () => {
        if (!r) return;
        const u = new SpeechSynthesisUtterance((r.text || "").slice(0, 100) + ". 风险等级:" + riskName(r.risk_level));
        u.lang = "zh-CN"; u.rate = 0.9;
        window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
      }
    }, ic("volume_up")));
    root.appendChild(container);
  }

  // ---------- 启动 ----------
  async function init() {
    applyTheme();
    $$(".nav-item").forEach(b => b.addEventListener("click", () => navToMain(b.dataset.route)));
    // 顶部右侧 icon 切换
    const ab = $("#appbar").querySelector('[data-action="appbar-right"]');
    ab.innerHTML = SVG.settings;
    if (state.settings.baseUrl) CONFIG.API_BASE = state.settings.baseUrl;
    if (state.token) {
      try {
        await loadUser();
        await refreshFamily();
        if (!state.user || state.user.kind !== "elder") {
          // 非 elder 账号,强制回登录
          state.token = null; state.user = null;
          localStorage.removeItem("elder_token");
          state.currentRoute = "login"; render("screen-fade");
          return;
        }
        await refreshHomeData();
        state.currentRoute = "home"; render("screen");
      } catch (e) {
        state.token = null; state.user = null;
        localStorage.removeItem("elder_token");
        state.currentRoute = "login"; render("screen-fade");
      }
    } else {
      state.currentRoute = "login"; render("screen-fade");
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
