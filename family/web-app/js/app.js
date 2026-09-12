/* ===========================================================================
 *  PauseLab - 家人端 (web 端, 9 屏对齐老人端)
 *
 *  屏:
 *  1. login       登录
 *  2. register    注册
 *  3. home        首页 - 待办列表(从 /api/v1/family/pending 拉)
 *  4. list        列表 - 历史反馈(从 /api/v1/family/history 拉)
 *  5. detail      广告详情 + 给反馈
 *  6. elder       绑定老人(由家人端反向绑定)
 *  7. me          我的 - 账号信息
 *  8. settings    设置 - 字号/主题/后端地址
 *  9. newbie      新手指引
 * =========================================================================== */

(() => {
  "use strict";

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

  const ICONS = {
    arrow_back: "←", home: "🏠", sort: "☰", person: "👤", settings: "⚙️",
    shield_person: "🛡️", account_circle: "👤", lock_open: "🔓", check_circle: "✅",
    login: "🔑", logout: "🚪", photo_camera: "📷", mic: "🎤", videocam: "🎬",
    volume_up: "🔊", chevron_right: "›", search: "🔍", inbox: "📥",
    mark_email_unread: "📧", person_add: "➕👤", diversity_4: "👥", group: "👥",
    group_off: "🚫👥", lightbulb: "💡", text_decrease: "A-", text_increase: "A+",
    file_present: "📄", history: "📋", delete: "🗑️", close: "✕", favorite: "❤",
    priority_high: "⚠️", warning: "⚠️", info: "ℹ️", error: "⚠️", share: "🔗",
    comment: "💬", thumb_up: "👍", thumb_down: "👎", email: "📧",
    family_restroom: "👪", graphic_eq: "🎵", movie: "🎬", photo_library: "🖼️",
    check: "✅", cancel: "❌", add: "➕", send: "➤", refresh: "🔄", more_vert: "⋮",
    hourglass_empty: "⏳", shield: "🛡️", edit: "✏️", save: "💾", id: "🆔",
    "": "•",
  };

  const state = {
    token: localStorage.getItem("family_token") || null,
    user: null,
    currentRoute: "login",
    pendingList: [],
    historyList: [],
    elderBindings: [],
    selectedRecord: null,
    settings: {
      fontScale: parseFloat(localStorage.getItem("family_fontScale") || "1"),
      theme: localStorage.getItem("family_theme") || "auto",
      baseUrl: localStorage.getItem("family_baseUrl") || "",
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
        state.token = null; localStorage.removeItem("family_token");
        state.currentRoute = "login"; render("screen-fade");
        throw new Error("登录已过期");
      }
      throw new Error((data && data.message) || `HTTP ${r.status}`);
    }
    return data;
  }

  // ---------- 工具 ----------
  function $(s, r = document) { return r.querySelector(s); }
  function $$(s, r = document) { return Array.from(r.querySelectorAll(s)); }
  function el(tag, attrs = {}, ...children) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") e.className = v;
      else if (k === "html") e.innerHTML = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2).toLowerCase(), v);
      else if (v === true) e.setAttribute(k, "");
      else if (v != null && v !== false) e.setAttribute(k, v);
    }
    for (const c of children.flat()) {
      if (c == null || c === false) continue;
      e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return e;
  }
  function icon(name, attrs = {}) {
    const ch = ICONS[name] || name || "•";
    return el("span", { class: "ic", ...attrs }, ch);
  }

  function applyTheme() {
    const t = state.settings.theme;
    if (t === "light") document.documentElement.setAttribute("data-theme", "light");
    else if (t === "dark") document.documentElement.setAttribute("data-theme", "dark");
    else document.documentElement.removeAttribute("data-theme");
    document.documentElement.style.fontSize = (16 * state.settings.fontScale) + "px";
  }

  // ---------- AppBar ----------
  function setupAppbar({ title, back = true, rightAction = null, hide = false }) {
    const ab = $("#appbar");
    if (hide) { ab.style.display = "none"; return; }
    ab.style.display = "flex";
    $("#appbar-title").textContent = title;
    const bb = ab.querySelector('[data-action="back"]');
    bb.style.display = back ? "flex" : "none";
    bb.onclick = () => navBack();
    const lb = ab.querySelector('[data-action="logout"]');
    lb.style.display = rightAction ? "flex" : "flex";
    lb.onclick = rightAction || (() => doLogout());
  }

  function showNavbar(s = true) { $("#navbar").style.display = s ? "flex" : "none"; }

  // ---------- Snackbar / Dialog ----------
  let snackbarTimer = null;
  function showSnackbar(text, action = null) {
    $("#snackbar-text").textContent = text;
    const ab = $("#snackbar-action");
    ab.textContent = (action && action.label) || "关闭";
    if (action && action.onClick) {
      ab.onclick = () => { hideSnackbar(); action.onClick(); };
    } else {
      ab.onclick = hideSnackbar;
    }
    $("#snackbar").classList.add("show");
    if (snackbarTimer) clearTimeout(snackbarTimer);
    snackbarTimer = setTimeout(hideSnackbar, 4000);
  }
  function hideSnackbar() { $("#snackbar").classList.remove("show"); }

  function showDialog({ title = "提示", content = "", okText = "确定", cancelText = null, onOk = null, onCancel = null }) {
    $("#dialog-title").textContent = title;
    $("#dialog-content").textContent = content;
    const ok = $("#dialog-ok"); ok.textContent = okText;
    ok.onclick = () => { hideDialog(); (onOk || (() => {}))(); };
    const cc = $("#dialog-cancel"); cc.textContent = cancelText || "取消";
    if (cancelText) {
      cc.hidden = false;
      cc.onclick = () => { hideDialog(); (onCancel || (() => {}))(); };
    } else { cc.hidden = true; cc.onclick = null; }
    $("#dialog").hidden = false;
  }
  function hideDialog() { $("#dialog").hidden = true; }

  // ---------- 路由 ----------
  const navStack = [];
  function navigate(route, params = {}, animation = "screen") {
    if (state.currentRoute !== route) navStack.push(state.currentRoute);
    state.currentRoute = route;
    state.params = params;
    render(animation);
  }
  function navBack() {
    if (navStack.length > 0) {
      state.currentRoute = navStack.pop();
      render("screen-left");
    } else {
      navigate("home", {}, "screen");
    }
  }
  function navToMain(route) {
    navStack.length = 0;
    state.currentRoute = route;
    state.params = {};
    render("screen");
  }

  function render(animation = "screen") {
    const main = $("#main"); main.innerHTML = "";
    const screens = {
      login: renderLogin, register: renderRegister,
      home: renderHome, list: renderList, me: renderMe,
      detail: renderDetail, elder: renderElderBind,
      settings: renderSettings, newbie: renderNewbie,
    };
    const fn = screens[state.currentRoute] || renderHome;
    fn(main, animation);
    if (state.currentRoute === "home") refreshPending();
    if (state.currentRoute === "list") refreshHistory();
    if (state.currentRoute === "me") refreshElderBindings();
  }

  // ============================================================
  // 1. 登录
  // ============================================================
  function renderLogin(root, anim = "screen-fade") {
    setupAppbar({ title: "PauseLab - 家人端", back: false, rightAction: null });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    wrap.appendChild(el("div", { class: "center", style: "padding: 24px 0;" },
      el("div", { class: "avatar-placeholder", style: "width:200px;height:200px;border-radius:36px;" },
        icon("family_restroom", { style: "font-size:96px;" })
      )
    ));
    const tfUid = el("input", { class: "input", type: "text", placeholder: "填写您的账号" });
    const tfPwd = el("input", { class: "input", type: "password", placeholder: "输入您的密码" });
    let uid = "", pwd = "", busy = false, err = null;
    tfUid.oninput = (e) => { uid = e.target.value; };
    tfPwd.oninput = (e) => { pwd = e.target.value; };
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "家人账户"),
      icon("account_circle", { class: "input-icon" }), tfUid));
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "密码"),
      icon("lock_open", { class: "input-icon" }), tfPwd));
    const errEl = el("p", { class: "body-m center", style: "color:var(--error); min-height:20px;" });
    wrap.appendChild(errEl);
    wrap.appendChild(el("div", { style: "padding: 16px 0; text-align:center;" },
      el("button", { class: "btn btn-filled", style: "width:300px;", onclick: doLogin },
        icon("check_circle"), "登录")));
    wrap.appendChild(el("div", { style: "text-align:center;" },
      el("button", { class: "btn btn-text", onclick: () => navigate("register", {}, "screen-bottom") },
        icon("login"), "注册")));
    root.appendChild(wrap);

    async function doLogin() {
      if (!uid || !pwd) { err = "请填写完整"; render(); return; }
      busy = true; err = null; render();
      try {
        const r = await api("POST", "/api/v1/users/login", { user_id: uid, password: pwd });
        state.token = r.data.token;
        state.user = r.data.user;
        localStorage.setItem("family_token", state.token);
        navigate("home", {}, "screen-fade");
      } catch (e) { err = e.message; busy = false; render(); }
    }
  }

  // ============================================================
  // 2. 注册
  // ============================================================
  function renderRegister(root, anim = "screen-bottom") {
    setupAppbar({ title: "用户注册页 - 家人端", back: true, rightAction: null });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    wrap.appendChild(el("div", { class: "center", style: "padding: 24px 0;" },
      el("div", { class: "avatar-placeholder", style: "width:200px;height:200px;border-radius:36px;" },
        icon("shield_person", { style: "font-size:96px;" })
      )
    ));
    wrap.appendChild(el("div", { class: "center", style: "margin-bottom: 8px;" },
      el("h2", { class: "headline-s" }, "家人注册")
    ));
    const tfUid = el("input", { class: "input", type: "text", placeholder: "填写用户账号(推荐手机号)" });
    const tfPwd = el("input", { class: "input", type: "password", placeholder: "输入您想要设置的密码" });
    let uid = "", pwd = "", busy = false, err = null;
    tfUid.oninput = (e) => { uid = e.target.value; };
    tfPwd.oninput = (e) => { pwd = e.target.value; };
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "用户注册"),
      icon("account_circle", { class: "input-icon" }), tfUid));
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "设置密码"),
      icon("lock_open", { class: "input-icon" }), tfPwd));
    const errEl = el("p", { class: "body-m center", style: "color:var(--error); min-height:20px;" });
    wrap.appendChild(errEl);
    wrap.appendChild(el("div", { style: "padding: 16px 0; text-align:center;" },
      el("button", { class: "btn btn-filled", style: "width:300px;", onclick: doRegister },
        icon("login"), "注册")));
    root.appendChild(wrap);

    async function doRegister() {
      if (!uid || !pwd) { err = "请填写账号和密码"; render(); return; }
      if (pwd.length < 4) { err = "密码至少 4 位"; render(); return; }
      busy = true; err = null; render();
      try {
        await api("POST", "/api/v1/users/register",
          { user_id: uid, password: pwd, nickname: "家人" });
        showDialog({
          title: "注册成功", content: "请登录", okText: "去登录",
          onOk: () => navigate("login", {}, "screen-fade"),
        });
      } catch (e) { err = e.message; busy = false; render(); }
    }
  }

  // ============================================================
  // 3. 首页 - 待办
  // ============================================================
  function renderHome(root, anim = "screen") {
    setupAppbar({ title: "家人端", back: false, rightAction: () => doLogout() });
    showNavbar(true);
    setActiveNav("home");
    const container = el("div", { class: "screen " + anim });
    container.appendChild(el("div", { class: "center", style: "padding: 8px 0 16px;" },
      el("h1", { class: "headline-large" }, "你好!")
    ));
    container.appendChild(el("div", { class: "center", style: "margin-bottom: 8px;" },
      el("div", { class: "avatar-placeholder" }, icon("family_restroom"))
    ));
    container.appendChild(el("div", { class: "center", style: "margin: 12px 0;" },
      el("div", { class: "headline-m" }, (state.user && state.user.nickname) || "家人")
    ));
    container.appendChild(el("div", { class: "center muted body-m", style: "margin-bottom: 16px;" },
      "用户ID:" + (state.user ? state.user.user_id : "")
    ));
    const pendingEl = el("div", { class: "list-card" });
    pendingEl.appendChild(el("div", { class: "empty" }, icon("hourglass_empty"),
      el("p", { class: "body-m", style: "margin-top: 8px;" }, "加载中...")));
    container.appendChild(el("div", { style: "padding-top: 8px;" },
      el("h3", { class: "headline-m", style: "padding: 0 8px; margin-bottom: 8px;" }, "📥 待反馈的广告")
    ));
    container.appendChild(pendingEl);
    root.appendChild(container);
  }

  function refreshPending() {
    const pendingEl = $(".list-card");
    if (!pendingEl) return;
    api("GET", "/api/v1/family/pending").then(r => {
      const list = r.data.records || [];
      state.pendingList = list;
      pendingEl.innerHTML = "";
      if (list.length === 0) {
        pendingEl.appendChild(el("div", { class: "empty" }, icon("inbox"),
          el("p", { class: "body-m", style: "margin-top: 8px;" },
            "暂无待办。老人端上传广告后会出现在这里。"),
          el("p", { class: "muted body-m", style: "margin-top: 4px;" },
            "提示:先到「我的」→「绑定老人」添加要关注的老人。")
        ));
        return;
      }
      list.forEach(rec => pendingEl.appendChild(buildPendingRow(rec)));
    }).catch(e => {
      pendingEl.innerHTML = "";
      pendingEl.appendChild(el("div", { class: "empty" }, icon("error"),
        el("p", { class: "body-m", style: "margin-top: 8px;" }, "加载失败:" + e.message)));
    });
  }

  function buildPendingRow(rec) {
    const riskIcon = rec.risk_level === 2 ? "⚠️" : (rec.risk_level === 1 ? "⚠️" : "✅");
    return el("div", { class: "list-item", onclick: () => openDetail(rec) },
      el("div", { class: "leading" }, icon("photo_library")),
      el("div", { class: "text" },
        el("div", { class: "primary" },
          (rec.elder_nickname || rec.elder_user_id) + " · " + (rec.media_name || "未命名")),
        el("div", { class: "secondary" }, (rec.text || "(无文字)").slice(0, 40) +
          ((rec.text || "").length > 40 ? "..." : ""))
      ),
      el("div", { class: "trailing" },
        el("span", { class: "ic", style: "color: var(--error);" }, riskIcon)
      )
    );
  }

  // ============================================================
  // 4. 列表 - 历史反馈
  // ============================================================
  function renderList(root, anim = "screen-right") {
    setupAppbar({ title: "反馈历史", back: false, rightAction: () => doLogout() });
    showNavbar(true);
    setActiveNav("list");
    const container = el("div", { class: "screen " + anim });
    container.appendChild(el("div", { style: "padding-top: 8px;" },
      el("h3", { class: "headline-m", style: "padding: 0 8px; margin-bottom: 8px;" }, "📋 我给过的反馈")
    ));
    const listEl = el("div", { class: "list-card" });
    listEl.appendChild(el("div", { class: "empty" }, icon("hourglass_empty"),
      el("p", { class: "body-m", style: "margin-top: 8px;" }, "加载中...")));
    container.appendChild(listEl);
    root.appendChild(container);
  }

  function refreshHistory() {
    const listEl = $(".list-card");
    if (!listEl) return;
    api("GET", "/api/v1/family/history").then(r => {
      const list = r.data.records || [];
      state.historyList = list;
      listEl.innerHTML = "";
      if (list.length === 0) {
        listEl.appendChild(el("div", { class: "empty" }, icon("history"),
          el("p", { class: "body-m", style: "margin-top: 8px;" }, "暂无反馈记录。"),
          el("p", { class: "muted body-m", style: "margin-top: 4px;" }, "在「首页」处理老人上传的广告后,这里会显示历史。")));
        return;
      }
      list.forEach(rec => {
        const decisionColor = rec.family_feedback === "approve" ? "var(--ok)" : "var(--error)";
        const decisionText = rec.family_feedback === "approve" ? "已同意" : "已提醒";
        listEl.appendChild(el("div", { class: "list-item", onclick: () => openDetail(rec) },
          el("div", { class: "leading" }, icon("person")),
          el("div", { class: "text" },
            el("div", { class: "primary" },
              (rec.elder_nickname || rec.elder_user_id) + " · " + (rec.media_name || "未命名")),
            el("div", { class: "secondary" },
              (rec.text || "(无文字)").slice(0, 30) + ((rec.text || "").length > 30 ? "..." : ""))
          ),
          el("div", { class: "trailing" },
            el("span", { class: "chip", style: "background:" + decisionColor + "; color: white;" }, decisionText)
          )
        ));
      });
    }).catch(e => {
      listEl.innerHTML = "";
      listEl.appendChild(el("div", { class: "empty" }, icon("error"),
        el("p", { class: "body-m", style: "margin-top: 8px;" }, "加载失败:" + e.message)));
    });
  }

  // ============================================================
  // 5. 详情 - 给反馈
  // ============================================================
  function renderDetail(root, anim = "screen-right") {
    setupAppbar({ title: "广告详情", back: true, rightAction: () => doLogout() });
    showNavbar(false);
    const r = state.selectedRecord || { text: "", media_name: "示例广告" };
    const container = el("div", { class: "screen " + anim });
    container.appendChild(el("div", { class: "big-card card filled" },
      el("div", { class: "cover cover-image" }, icon("file_present", { style: "font-size:80px;" })),
      el("div", { class: "body" },
        el("h3", { class: "title-m" },
          (r.elder_nickname ? r.elder_nickname + " · " : "") + (r.media_name || "广告")),
        el("p", { style: "margin-top: 12px; white-space: pre-wrap; word-break: break-word;" }, r.text || "(无文字)"),
        r.risk_tags && r.risk_tags.length
          ? el("div", { style: "margin-top: 12px;" }, ...r.risk_tags.map(t => el("span", { class: "chip" }, t)))
          : null
      )
    ));
    const commentEl = el("input", { class: "input", type: "text", placeholder: "例如:这个看上去还不错,可以买" });
    container.appendChild(el("div", { style: "padding: 24px 0;" },
      el("h3", { class: "headline-m", style: "margin-bottom: 12px;" }, "请给老人反馈:"),
      el("div", { class: "textfield" },
        el("label", { class: "label" }, "您的评论(可选)"),
        icon("comment", { class: "input-icon" }), commentEl
      ),
      el("div", { class: "row", style: "justify-content: center; padding-top: 16px; gap: 12px;" },
        el("button", { class: "btn btn-filled", style: "background: var(--ok); width: 140px;", onclick: () => doFeedback("approve") },
          icon("thumb_up"), "同意购买"),
        el("button", { class: "btn btn-filled", style: "background: var(--error); width: 140px;", onclick: () => doFeedback("reject") },
          icon("thumb_down"), "不建议")
      )
    ));
    // 朗读 FAB
    container.appendChild(el("button", {
      class: "fab standard",
      style: "right: 16px; bottom: 16px;",
      onclick: () => speak(r.text || ""),
    }, icon("volume_up")));
    root.appendChild(container);

    async function doFeedback(decision) {
      if (!r.record_id) {
        showSnackbar("此条记录缺少 record_id,无法推送反馈。");
        return;
      }
      const comment = commentEl.value || "";
      const target = r.elder_nickname || r.elder_user_id || "老人";
      const ok = confirm("确定要给 " + target + " 推送「" +
        (decision === "approve" ? "同意购买" : "不建议") + "」反馈吗?");
      if (!ok) return;
      try {
        await api("POST", "/api/v1/feedback", {
          record_id: r.record_id,
          decision: decision,
          comment: comment,
          family_user_id: state.user.user_id,
        });
        showDialog({
          title: "反馈已送达", content: "已发送到老人端。", okText: "好的",
          onOk: () => { navBack(); navToMain("list"); },
        });
      } catch (e) { showSnackbar("反馈失败:" + e.message); }
    }
  }

  function openDetail(rec) {
    state.selectedRecord = rec;
    navigate("detail", {}, "screen-right");
  }

  function speak(text) {
    if (!("speechSynthesis" in window)) { showSnackbar("浏览器不支持朗读"); return; }
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "zh-CN"; u.rate = 0.9;
    window.speechSynthesis.speak(u);
  }

  // ============================================================
  // 6. 绑定老人
  // ============================================================
  function renderElderBind(root, anim = "screen-bottom") {
    setupAppbar({ title: "绑定老人端用户", back: true, rightAction: () => doLogout() });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "老人账户ID"),
      icon("diversity_4", { class: "input-icon" }),
      el("input", { class: "input", id: "elder-uid", type: "text", placeholder: "输入老人的账号" })
    ));
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "老人账户备注"),
      icon("group", { class: "input-icon" }),
      el("input", { class: "input", id: "elder-nick", type: "text", placeholder: "例如:爸爸、妈妈" }),
      el("div", { class: "helper" }, "可以填写您对此老人的称呼")
    ));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 16px 0;" },
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: doBind },
        icon("person_add"), "绑定此老人账户")
    ));
    wrap.appendChild(el("div", { style: "padding-top: 16px; font-size: 22px; font-weight: 500;" }, "已绑定的老人"));
    const listEl = el("div", { class: "list-card" });
    wrap.appendChild(listEl);
    root.appendChild(wrap);

    function renderList() {
      listEl.innerHTML = "";
      if (state.elderBindings.length === 0) {
        listEl.appendChild(el("div", { class: "empty" }, icon("group_off"),
          el("p", { class: "body-m", style: "margin-top: 8px;" }, "暂未绑定老人。"),
          el("p", { class: "muted body-m" }, "请让老人先注册账号,再回来添加绑定。")));
        return;
      }
      state.elderBindings.forEach(b => {
        listEl.appendChild(el("div", { class: "list-item" },
          el("div", { class: "leading" }, icon("person")),
          el("div", { class: "text" },
            el("div", { class: "primary" },
              (b.nickname || b.elder_user_id) + (b.status === "pending" ? " (等待确认)" : "")),
            el("div", { class: "secondary" }, "老人ID:" + b.elder_user_id)
          ),
          el("div", { class: "trailing", onclick: () => confirmUnbind(b) },
            icon("delete")
          )
        ));
      });
    }
    renderList();

    async function doBind() {
      const uid = $("#elder-uid").value.trim();
      const nick = $("#elder-nick").value.trim() || uid;
      if (!uid) { showSnackbar("请填写老人账户ID"); return; }
      try {
        await api("POST", "/api/v1/users/me/elder",
          { elder_user_id: uid, nickname: nick });
        $("#elder-uid").value = ""; $("#elder-nick").value = "";
        await refreshElderBindings();
        renderList();
        showSnackbar("绑定成功");
      } catch (e) { showSnackbar(e.message); }
    }
    function confirmUnbind(b) {
      showDialog({
        title: "解除绑定",
        content: "确定要解除与「" + (b.nickname || b.elder_user_id) + "」的绑定吗?",
        okText: "解除", cancelText: "取消",
        onOk: async () => {
          try {
            await api("DELETE", "/api/v1/users/me/elder/" + b.binding_id);
            await refreshElderBindings();
            renderList();
            showSnackbar("已解除绑定");
          } catch (e) { showSnackbar(e.message); }
        }
      });
    }
  }

  async function refreshElderBindings() {
    if (!state.token) return;
    try {
      const r = await api("GET", "/api/v1/users/me/elder");
      state.elderBindings = r.data.bindings || [];
    } catch (e) {}
  }

  // ============================================================
  // 7. 我的
  // ============================================================
  function renderMe(root, anim = "screen-right") {
    setupAppbar({ title: "我的", back: false, rightAction: () => doLogout() });
    showNavbar(true);
    setActiveNav("me");
    const wrap = el("div", { class: "screen " + anim + " center" });
    wrap.appendChild(el("div", { style: "padding: 16px 0 8px;" },
      el("div", { class: "avatar-placeholder" }, icon("family_restroom"))
    ));
    wrap.appendChild(el("div", { style: "margin: 12px 0;" },
      el("div", { class: "headline-m" },
        "用户ID:" + (state.user ? state.user.user_id : ""))
    ));
    wrap.appendChild(el("div", { class: "muted body-m", style: "margin-bottom: 4px;" },
      "昵称:" + (state.user ? state.user.nickname : "")
    ));
    wrap.appendChild(el("div", { class: 'muted body-m', style: 'margin-bottom: 24px;' },
      "已绑定老人:" + state.elderBindings.length + " 位"
    ));
    wrap.appendChild(el("div", { style: "padding: 16px 0; display: flex; flex-direction: column; align-items: center; gap: 12px;" },
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navigate("newbie", {}, "screen-left") },
        icon("lightbulb"), "新手指引"),
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navigate("elder", {}, "screen-bottom") },
        icon("person_add"), "绑定老人端用户"),
      el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navigate("settings", {}, "screen-bottom") },
        icon("settings"), "设置"),
      el("button", {
        class: "btn btn-filled",
        style: "width: 300px; background: var(--error-container); color: var(--on-error-container);",
        onclick: () => confirmLogout(),
      }, icon("logout"), "退出登录")
    ));
    root.appendChild(wrap);

    function confirmLogout() {
      showDialog({
        title: "退出登录", content: "确定要退出登录吗?", okText: "退出", cancelText: "取消",
        onOk: () => doLogout(),
      });
    }
  }

  function doLogout() {
    state.token = null; state.user = null;
    localStorage.removeItem("family_token");
    navStack.length = 0;
    state.currentRoute = "login";
    render("screen-top");
  }

  // ============================================================
  // 8. 设置
  // ============================================================
  function renderSettings(root, anim = "screen-top") {
    setupAppbar({ title: "设置", back: true, rightAction: () => doLogout() });
    showNavbar(false);
    const wrap = el("div", { class: "screen " + anim });
    wrap.appendChild(el("div", { style: "padding-top: 8px;" },
      el("h3", { class: "headline-m", style: "padding: 8px 0;" }, "后端地址")
    ));
    const baseUrl = state.settings.baseUrl || CONFIG.API_BASE;
    const baseInput = el("input", { class: "input", type: "text", value: baseUrl, placeholder: "如 http://127.0.0.1:8000" });
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "后端 API 地址"),
      icon("search", { class: "input-icon" }), baseInput));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 8px 0 16px;" },
      el("button", { class: "btn btn-filled", style: "width: 100%;", onclick: () => {
        const v = baseInput.value.trim();
        if (!v) { showSnackbar("请输入后端地址"); return; }
        CONFIG.API_BASE = v;
        state.settings.baseUrl = v;
        localStorage.setItem("family_baseUrl", v);
        showSnackbar("已保存。下次打开自动用这个地址");
      } }, icon("save"), "保存后端地址")
    ));
    wrap.appendChild(el("h3", { class: "headline-m", style: "padding: 16px 0 8px;" }, "字体大小调整"));
    wrap.appendChild(el("div", { class: "center", style: "padding: 8px 0 16px;" },
      el("button", { class: "iconbtn", style: "border: 1px solid var(--outline);",
        onclick: () => changeFontSize(-0.1) }, icon("text_decrease")),
      el("span", { style: "margin: 0 16px; min-width: 40px; text-align: center;" },
        Math.round(state.settings.fontScale * 100) + "%"),
      el("button", { class: "iconbtn", style: "border: 1px solid var(--outline);",
        onclick: () => changeFontSize(0.1) }, icon("text_increase"))
    ));
    wrap.appendChild(el("h3", { class: "headline-m", style: "padding: 16px 0 8px;" }, "主题"));
    wrap.appendChild(el("div", { class: "row", style: "justify-content: center; padding: 8px 0;" },
      themeChip("auto", "跟随系统"),
      themeChip("light", "浅色"),
      themeChip("dark", "深色")
    ));
    wrap.appendChild(el("h3", { class: "headline-m", style: "padding: 16px 0 8px;" }, "修改用户名"));
    const nickInput = el("input", { class: "input", type: "text",
      value: state.user ? state.user.nickname : "", placeholder: "新昵称" });
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "新用户名"),
      icon("edit", { class: "input-icon" }), nickInput));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 8px 0 16px;" },
      el("button", { class: "btn btn-filled", style: "width: 100%;", onclick: doChangeNick },
        icon("check_circle"), "确认修改用户名")
    ));
    wrap.appendChild(el("h3", { class: "headline-m", style: "padding: 16px 0 8px;" }, "修改密码"));
    const oldPwdInput = el("input", { class: "input", type: "password", placeholder: "旧密码" });
    const newPwdInput = el("input", { class: "input", type: "password", placeholder: "新密码" });
    const newPwd2Input = el("input", { class: "input", type: "password", placeholder: "确认新密码" });
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "旧密码"),
      icon("lock", { class: "input-icon" }), oldPwdInput));
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "新密码"),
      icon("lock", { class: "input-icon" }), newPwdInput));
    wrap.appendChild(el("div", { class: "textfield" },
      el("label", { class: "label" }, "确认新密码"),
      icon("lock", { class: "input-icon" }), newPwd2Input));
    wrap.appendChild(el("div", { style: "text-align: center; padding: 8px 0 16px;" },
      el("button", { class: "btn btn-filled", style: "width: 100%;", onclick: doChangePwd },
        icon("check_circle"), "确认修改密码")
    ));
    root.appendChild(wrap);

    function themeChip(t, label) {
      const active = state.settings.theme === t;
      return el("button", {
        class: "btn " + (active ? "btn-filled" : "btn-outlined"),
        style: "height: 40px; min-width: 80px; padding: 0 16px; margin: 4px;",
        onclick: () => { state.settings.theme = t; localStorage.setItem("family_theme", t); applyTheme(); render("screen-fade"); },
      }, label);
    }

    async function doChangeNick() {
      const nick = nickInput.value.trim();
      if (!nick) { showSnackbar("请输入新昵称"); return; }
      try {
        await api("PATCH", "/api/v1/users/me", { nickname: nick });
        state.user.nickname = nick;
        showDialog({ title: "修改成功", content: "用户名已更新", okText: "好的" });
      } catch (e) { showSnackbar(e.message); }
    }

    async function doChangePwd() {
      const op = oldPwdInput.value, np = newPwdInput.value, np2 = newPwd2Input.value;
      if (!op || !np || !np2) { showSnackbar("请填写完整"); return; }
      if (np !== np2) { showSnackbar("两次输入的新密码不一致"); return; }
      try {
        await api("POST", "/api/v1/users/me/password", { old_password: op, new_password: np });
        showDialog({ title: "修改成功", content: "密码已更新", okText: "好的" });
        oldPwdInput.value = ""; newPwdInput.value = ""; newPwd2Input.value = "";
      } catch (e) { showSnackbar(e.message); }
    }
  }

  function changeFontSize(delta) {
    state.settings.fontScale = Math.max(0.8, Math.min(1.5, state.settings.fontScale + delta));
    localStorage.setItem("family_fontScale", state.settings.fontScale);
    applyTheme(); render("screen-fade");
  }

  // ============================================================
  // 9. 新手指引
  // ============================================================
  function renderNewbie(root, anim = "screen-left") {
    setupAppbar({ title: "新手指引", back: true, rightAction: () => doLogout() });
    showNavbar(false);
    root.appendChild(el("div", { class: "screen " + anim },
      el("h2", { class: "headline-m", style: "margin-bottom: 16px;" }, "欢迎使用 PauseLab 家人端"),
      el("div", { class: "card filled" },
        el("p", { style: "margin-bottom: 8px;" }, "1. 在「我的」→「绑定老人」添加要关注的老人账户"),
        el("p", { style: "margin-bottom: 8px;" }, "2. 老人上传广告后,「首页」会出现待办"),
        el("p", { style: "margin-bottom: 8px;" }, "3. 点开待办看完整内容,填评论"),
        el("p", { style: "margin-bottom: 8px;" }, "4. 点「同意购买」或「不建议」推反馈"),
        el("p", { style: "margin-bottom: 8px;" }, "5. 反馈记录会自动出现在「列表」"),
        el("p", { style: "margin-bottom: 8px;" }, "6. 字号、主题、后端地址在「设置」改")
      ),
      el("div", { style: "text-align: center; padding: 24px 0;" },
        el("button", { class: "btn btn-filled", style: "width: 300px;", onclick: () => navToMain("home") },
          icon("home"), "去首页看看")
      )
    ));
  }

  function setActiveNav(route) {
    $$(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.route === route));
  }

  // ---------- 启动 ----------
  async function init() {
    applyTheme();
    $$(".nav-item").forEach(b => b.addEventListener("click", () => navToMain(b.dataset.route)));
    if (state.settings.baseUrl) CONFIG.API_BASE = state.settings.baseUrl;
    if (state.token) {
      try {
        const r = await api("GET", "/api/v1/users/me");
        state.user = r.data;
        await refreshElderBindings();
        state.currentRoute = "home";
        render("screen");
      } catch (e) {
        state.token = null; localStorage.removeItem("family_token");
        state.currentRoute = "login"; render("screen-fade");
      }
    } else {
      state.currentRoute = "login"; render("screen-fade");
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
