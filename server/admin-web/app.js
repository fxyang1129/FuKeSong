(() => {
  "use strict";

  const apiBase = window.location.origin;
  const state = { stats: null, users: [], passwordResets: [], bindings: [], records: [] };
  const $ = (selector) => document.querySelector(selector);

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value == null || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on") && typeof value === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), value);
      } else if (key === "style" && typeof value === "object") {
        Object.assign(node.style, value);
      }
      else node.setAttribute(key, String(value));
    }
    children.flat().filter((child) => child != null && child !== false).forEach((child) => {
      node.appendChild(child instanceof Node ? child : document.createTextNode(String(child)));
    });
    return node;
  }

  async function api(path, options = {}) {
    const init = { method: options.method || "GET", headers: {} };
    if (options.body) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(options.body);
    }
    const response = await fetch(`${apiBase}${path}`, init);
    let data;
    try {
      data = await response.json();
    } catch (_) {
      data = { code: response.status, message: `HTTP ${response.status}` };
    }
    if (!response.ok || Number(data.code) !== 0) {
      throw new Error(data.message || `HTTP ${response.status}`);
    }
    return data.data;
  }

  function date(value) {
    if (!value) return "-";
    return new Date(Number(value) * 1000).toLocaleString("zh-CN", { hour12: false });
  }

  function kindText(kind) {
    return kind === "elder" ? "老人" : kind === "family" ? "家人" : "未知";
  }

  function riskText(level) {
    return Number(level) === 2 ? "高风险" : Number(level) === 1 ? "中风险" : Number(level) === 0 ? "低风险" : "未判定";
  }

  function riskClass(level) {
    return Number(level) === 2 ? "high" : Number(level) === 1 ? "medium" : "low";
  }

  function renderMetrics() {
    const stats = state.stats || {};
    const items = [
      ["老人账户", stats.users?.elder || 0],
      ["家人账户", stats.users?.family || 0],
      ["已绑定关系", stats.bindings?.accepted || 0],
      ["待处理申请", stats.bindings?.pending || 0],
      ["疑似广告记录", stats.records?.total || 0],
      ["高风险广告", stats.records?.high_risk || 0],
      ["中风险广告", stats.records?.medium_risk || 0],
      ["待处理密码重置", stats.password_resets?.pending || 0],
      ["未读通知", stats.notifications_unread || 0],
    ];
    $('#metrics').replaceChildren(...items.map(([label, value]) =>
      el("article", { class: "admin-metric" }, el("span", { text: label }), el("strong", { text: String(value) }))
    ));
  }

  function renderUsers() {
    const query = $('#userSearch').value.trim().toLowerCase();
    const kind = $('#userKind').value;
    const users = state.users.filter((user) =>
      (!kind || user.kind === kind)
      && (!query || `${user.user_id} ${user.nickname}`.toLowerCase().includes(query))
    );
    const body = $('#usersBody');
    if (!users.length) {
      body.replaceChildren(el("tr", {}, el("td", { class: "empty-cell", colspan: "5", text: "没有匹配的用户" })));
      return;
    }
    body.replaceChildren(...users.map((user) => el("tr", {},
      el("td", { text: user.user_id }),
      el("td", { text: user.nickname || "-" }),
      el("td", {}, el("span", { class: `admin-chip ${user.kind}`, text: kindText(user.kind) })),
      el("td", { text: user.avatar_url ? "已设置" : "未设置" }),
      el("td", { text: date(user.created_at) }),
      el("td", {}, el("button", {
        class: "button outline small",
        type: "button",
        text: user.kind === "elder" ? "转为家人" : "转为老人",
        onclick: () => changeKind(user),
      })),
    )));
  }

  async function changeKind(user) {
    const nextKind = user.kind === "elder" ? "family" : "elder";
    const ok = window.confirm(
      `确定把账户「${user.user_id}」转换为${kindText(nextKind)}账户吗？\n`
      + "转换后，该账户现有的待处理和已生效绑定会自动解除，并通知对方。"
    );
    if (!ok) return;
    try {
      const data = await api(`/api/v1/admin/users/${encodeURIComponent(user.user_id)}`, {
        method: "PATCH",
        body: { kind: nextKind },
      });
      await load();
      const cancelled = data.cancelled_bindings?.length || 0;
      window.alert(
        `账户「${user.user_id}」已转换为${kindText(nextKind)}账户。`
        + (cancelled ? `\n已自动解除 ${cancelled} 条冲突绑定并通知对方。` : "")
      );
    } catch (error) {
      window.alert(`转换失败：${error.message}`);
    }
  }

  function renderPasswordResets() {
    const body = $('#passwordResetsBody');
    if (!state.passwordResets.length) {
      body.replaceChildren(el("tr", {}, el("td", { class: "empty-cell", colspan: "7", text: "暂无密码重置申请" })));
      return;
    }
    body.replaceChildren(...state.passwordResets.map((request) => el("tr", {},
      el("td", { text: request.user_id }),
      el("td", { text: request.submitted_nickname || "-" }),
      el("td", { text: request.actual_nickname || "-" }),
      el("td", {}, el("span", { class: `admin-chip ${request.kind}`, text: kindText(request.kind) })),
      el("td", {}, el("span", {
        class: `admin-chip ${request.status === "completed" ? "accepted" : request.verified ? "pending" : "rejected"}`,
        text: request.status === "completed" ? "已重置" : request.verified ? "待重置" : "核实失败",
      })),
      el("td", { text: date(request.created_at) }),
      el("td", {}, request.status === "pending" && request.verified
        ? el("button", {
          class: "button primary small",
          type: "button",
          text: "重置为0000",
          onclick: () => resetPassword(request),
        })
        : el("span", { class: "muted", text: request.resolved_at ? date(request.resolved_at) : "-" })),
    )));
  }

  async function resetPassword(request) {
    const ok = window.confirm(
      `确定把账户「${request.user_id}」的密码重置为 0000 吗？\n`
      + `提交用户名：${request.submitted_nickname}\n账户用户名：${request.actual_nickname}`
    );
    if (!ok) return;
    try {
      await api(`/api/v1/admin/password-resets/${encodeURIComponent(request.request_id)}/reset`, {
        method: "POST",
      });
      await load();
      window.alert("密码已重置为0000");
    } catch (error) {
      window.alert(`重置失败：${error.message}`);
    }
  }

  function renderBindings() {
    const body = $('#bindingsBody');
    if (!state.bindings.length) {
      body.replaceChildren(el("tr", {}, el("td", { class: "empty-cell", colspan: "6", text: "暂无绑定关系" })));
      return;
    }
    body.replaceChildren(...state.bindings.map((binding) => el("tr", {},
      el("td", { text: `${kindText(binding.owner_kind)} ↔ ${kindText(binding.counterpart_kind)}` }),
      el("td", { text: binding.owner_user_id }),
      el("td", { text: binding.counterpart_user_id }),
      el("td", { class: "wrap", text: binding.note || "-" }),
      el("td", {}, el("span", { class: `admin-chip ${binding.status}`, text: binding.status })),
      el("td", { text: date(binding.resolved_at || binding.created_at) }),
    )));
  }

  function renderRecords() {
    const filter = $('#riskFilter').value;
    const records = state.records
      .filter((record) => filter === "" || String(record.risk_level) === filter)
      .sort((a, b) => (b.risk_level || 0) - (a.risk_level || 0) || b.created_at - a.created_at);
    const body = $('#recordsBody');
    if (!records.length) {
      body.replaceChildren(el("tr", {}, el("td", { class: "empty-cell", colspan: "6", text: "暂无检测记录" })));
      return;
    }
    body.replaceChildren(...records.map((record) => el("tr", {},
      el("td", { text: record.title || "-" }),
      el("td", { text: `${record.user_nickname || record.user_id} (${record.user_id})` }),
      el("td", { text: record.media_kind || "-" }),
      el("td", {}, el("span", { class: `admin-chip ${riskClass(record.risk_level)}`, text: riskText(record.risk_level) })),
      el("td", { class: "wrap", text: record.text || "-" }),
      el("td", { text: date(record.created_at) }),
    )));
  }

  async function load() {
    $('#connection').textContent = "连接中";
    $('.connection-pill').classList.remove("online");
    try {
      const [stats, users, passwordResets, bindings, records] = await Promise.all([
        api("/api/v1/admin/stats"),
        api("/api/v1/admin/users"),
        api("/api/v1/admin/password-resets"),
        api("/api/v1/admin/bindings"),
        api("/api/v1/admin/records"),
      ]);
      state.stats = stats;
      state.users = users.users || [];
      state.passwordResets = passwordResets.requests || [];
      state.bindings = bindings.bindings || [];
      state.records = records.records || [];
      renderMetrics();
      renderUsers();
      renderPasswordResets();
      renderBindings();
      renderRecords();
      $('#connection').textContent = "服务器在线";
      $('.connection-pill').classList.add("online");
    } catch (error) {
      $('#connection').textContent = error.message;
      $('.connection-pill').classList.remove("online");
    }
  }

  $('#refresh').onclick = load;
  $('#userSearch').oninput = renderUsers;
  $('#userKind').onchange = renderUsers;
  $('#riskFilter').onchange = renderRecords;
  load();
  setInterval(load, 10000);
})();
