const $ = (s) => document.querySelector(s),
  root = $("#root"),
  hash = location.hash.slice(1),
  admin = hash.startsWith("admin=") ? hash.slice(6) : "",
  esc = (s) =>
    String(s ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll('"', "&quot;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;"),
  ic = (k) => (Object.hasOwn(icons, k) ? icons[k] : icons.zap);
history.replaceState(null, "", "/");
let code = admin ? "" : hash,
  ws,
  d,
  s,
  panel,
  page = 0,
  tab = 0,
  sel = 0,
  drag,
  stats = {},
  toastTimer,
  awake,
  clock = {},
  until = 0;
const language = () =>
  (d || panel)?.lang ||
  localStorage.language ||
  navigator.language.split("-")[0];
const t = (a) =>
  Object.hasOwn(messages, a)
    ? (messages[a][locales.indexOf(language())] ?? a)
    : a;
const btn = (a, k, label = "", cls = "") =>
  `<button data-a="${a}" class="${cls}" title="${esc(label || k)}">${ic(k)}${esc(label)}</button>`;
const input = (id, value, type = "text") =>
  `<input id="${id}" type="${type}" value="${esc(value)}">`;
const select = (id, arr, val) =>
  `<select id="${id}">${arr.map(([k, label]) => `<option value="${esc(k)}" ${val == k ? "selected" : ""}>${esc(label)}</option>`).join("")}</select>`;
function toast(str) {
  $("#toast").textContent = str;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("#toast").textContent = ""), 3500);
}
function send(op, data = {}) {
  if (ws.readyState === 1) ws.send(JSON.stringify({ op, ...data }));
  else toast("Offline");
}
const profile = () => d.profiles[d.active],
  grid = () => (admin ? profile() : panel).pages[page],
  save = () => send("save", { deck: d }),
  brand = '<strong><img src="/logo.svg">Deckly</strong>';
function connect() {
  ws = new WebSocket("ws://" + location.host + "/ws");
  ws.onopen = () =>
    send(
      "hello",
      admin ? { admin } : code ? { code } : { secret: localStorage.secret },
    );
  ws.onmessage = (e) => {
    let m = JSON.parse(e.data);
    if (m.error)
      return toast(
        t(
          "Check the action and its parameters",
          "Проверьте действие и параметры",
        ) +
          " · " +
          m.error,
      );
    if (m.denied) {
      ws.onclose = null;
      root.innerHTML =
        "<center>" + brand + t("Scan a new QR code on your PC.") + "</center>";
      return;
    }
    if (m.pin) {
      code = "";
      root.innerHTML =
        "<center>" +
        brand +
        t("Confirm on your PC") +
        "<h1>" +
        m.pin +
        "</h1></center>";
      return;
    }
    if (m.secret) localStorage.secret = m.secret;
    if (m.stats) {
      stats = m.stats;
      update();
      return;
    }
    let pending =
      m.status &&
      JSON.stringify(m.status.pending) !== JSON.stringify(s?.pending);
    if (m.status) {
      s = m.status;
      until = Date.now() + 1000 * s.ttl;
    }
    if (m.deck) d = m.deck;
    if (m.panel) {
      if (panel?.profile !== m.panel.profile) page = 0;
      panel = m.panel;
      clock = {};
    }
    if (pending || m.deck || m.panel || tab === 0 || tab === 3) render();
  };
  ws.onclose = () => {
    root.innerHTML = "<center>" + brand + t("Reconnecting") + " …</center>";
    setTimeout(connect, 1800);
  };
}
function devices() {
  return (
    Object.entries(s.devices)
      .map(
        ([id, label]) =>
          `<article>${ic("smartphone")}<div>${esc(label)}<small>${s.online.includes(id) ? t("Connected", "Подключено") : t("Offline", "Не в сети")} · ${id.slice(0, 6)}</small></div>${btn("revoke:" + id, "x", t("Revoke", "Отозвать"))}</article>`,
      )
      .join("") ||
    `<center>${ic("smartphone")}${t("No trusted devices yet", "Пока нет доверенных устройств")}</center>`
  );
}
function dashboard() {
  return `<div class="dash"><section class="pair"><h2>${ic("smartphone")}${t("Pair a phone", "Подключение телефона")}</h2><p>${t("Connect to the same Wi-Fi and scan with your camera.", "Подключитесь к той же сети Wi-Fi и наведите камеру.")}</p>${s.ip === "127.0.0.1" ? t("Select a LAN address in Settings", "Выберите адрес сети в настройках") : `<img class="qr" src="data:image/png;base64,${s.qr}">`}<small id="ttl"></small>${btn("refresh", "refresh-cw", t("New code", "Новый код"))}</section><div><section><h2>${ic("radio")}${t("Local server", "Локальный сервер")}</h2><article>${ic("wifi")}${s.ip} · ${s.port}<em>● ${t("Online", "В сети")}</em></article><div class="metrics"><div>${ic("smartphone")}${s.online.filter((x) => x !== "admin").length}<small>${t("Connected", "Подключено")}</small></div><div>${ic("zap")}${s.count}<small>${t("Actions", "Действий")}</small></div><div data-stat="cpu"></div><div data-stat="ram"></div></div></section><section><h2>${ic("smartphone")}${t("Trusted devices", "Доверенные устройства")}</h2>${devices()}</section></div></div><section class="strip"><h2>${ic("grid-2x2")}${esc(t(profile().name))}${btn("tab:1", "chevron-right", t("Deck Editor"))}</h2><div>${grid()
    .buttons.filter(Boolean)
    .slice(0, 8)
    .map(
      (b) =>
        `<div style="--col:${b.color}">${ic(b.icon)}<span>${esc(b.customName ? b.name : t(b.name))}</span></div>`,
    )
    .join("")}</div></section>`;
}
function tiles() {
  let g = grid();
  return `<div class="grid" style="--c:${g.cols};--r:${g.rows}">${Array.from(
    { length: g.cols * g.rows },
    (_, i) => {
      let b = g.buttons[i];
      return `<button data-i="${i}" draggable="${!!admin && !!b}" class="tile ${b?.kind === "pad" ? "pad" : ""} ${!b ? "empty" : ""} ${admin && i === sel ? "chosen" : ""}" style="--col:${b?.color || "#737588"};${b?.size === 2 && g.cols > 1 ? "grid-column:span 2" : ""}">${b ? `${/^data:image\/(png|gif|svg\+xml);base64,/.test(b.icon) ? '<img src="' + esc(b.icon) + '">' : ic(b.icon)}<span>${esc(b.customName ? b.name : t(b.name))}</span>${["cpu", "ram", "gpu", "temp", "watch", "timer"].includes(b.kind) ? '<b data-value="' + i + '"></b>' : ""}` : admin ? ic("plus") : ""}</button>`;
    },
  ).join("")}</div>`;
}
function kinds() {
  return Object.entries({
    play: t("Play / Pause", "Пуск / Пауза"),
    next: t("Next", "Следующий"),
    previous: t("Previous", "Предыдущий"),
    louder: t("Volume +", "Громкость +"),
    quieter: t("Volume −", "Громкость −"),
    mute: t("Mute", "Без звука"),
    mic: t("Microphone", "Микрофон"),
    switch: t("Switch window", "Смена окна"),
    screenshot: t("Screenshot", "Снимок экрана"),
    open: t("Open path", "Открыть путь"),
    website: t("Website", "Сайт"),
    hotkey: t("Hotkey", "Горячие клавиши"),
    "app+": t("App volume +", "Громкость приложения +"),
    "app-": t("App volume −", "Громкость приложения −"),
    folder: t("Go to page", "Переход на страницу"),
    sequence: t("Sequence", "Последовательность"),
    watch: t("Stopwatch", "Секундомер"),
    timer: t("Timer", "Таймер"),
    pad: t("Touchpad", "Тачпад"),
    cpu: "CPU",
    ram: "RAM",
    gpu: "GPU",
    temp: "CPU °C",
    StartRecord: "OBS · " + t("Record", "Запись"),
    StopRecord: "OBS · " + t("Stop", "Стоп"),
    SaveReplayBuffer: "OBS · Replay",
    StartReplayBuffer: "OBS · Replay ON",
    StopReplayBuffer: "OBS · Replay OFF",
  });
}
let custom = "";
function editor() {
  let g = grid(),
    b = g.buttons[sel] || {
      kind: "play",
      icon: "play",
      name: "",
      arg: "",
      color: "#e1e4e7",
      size: 1,
    };
  custom = b.icon.startsWith("data:") ? b.icon : "";
  let nums = Array.from({ length: 8 }, (_, i) => [i + 1, i + 1]);
  return `<div class="editor"><section><div class="row">${select(
    "page",
    profile().pages.map((g, i) => [i, i + 1 + " · " + t(g.name)]),
    page,
  )}${btn("addpage", "plus")}<label>${t("Rows", "Строки")}${select("rows", nums, g.rows)}</label><label>${t("Columns", "Столбцы")}${select("cols", nums, g.cols)}</label></div>${tiles()}<small>${t("Drag keys to rearrange · Changes sync on save", "Перетащите для перестановки · Синхронизация при сохранении")}</small></section><section class="form"><h2>${t("Key", "Кнопка")} ${sel + 1}</h2><label>${t("Label", "Название")}${input("name", b.name)}</label><label>${t("Action", "Действие")}${select("kind", kinds(), b.kind)}</label><label id="params"><small id="hint"></small><textarea id="arg">${esc(b.arg)}</textarea></label><div class="row"><label>${t("Color", "Цвет")}${input("color", b.color, "color")}</label><label>${t("Width", "Ширина")}${select(
    "size",
    [
      [1, "1×"],
      [2, "2×"],
    ],
    b.size,
  )}</label><label class="upload">${ic("upload")} PNG / SVG / GIF<input type="file" id="file" accept=".png,.svg,.gif" hidden></label></div><div class="picker">${Object.keys(
    icons,
  )
    .sort()
    .map((k) => btn("icon:" + k, k, "", b.icon === k ? "active" : ""))
    .join(
      "",
    )}</div><div class="row">${btn("apply", "check", t("Save key", "Сохранить"), "primary")}${btn("clear", "trash-2")}</div></section></div>`;
}
function profiles() {
  return `<section>${d.profiles.map((p, i) => `<article>${ic("layers")}<div>${esc(t(p.name))}<small>${esc(p.exe || t("Manual", "Вручную"))}</small></div>${btn("choose:" + i, "check", i === d.active ? t("Active", "Активен") : t("Select", "Выбрать"), i === d.active ? "active" : "")}</article>`).join("")}<div class="row">${btn("create", "plus", t("New profile", "Новый профиль"))}${btn("export", "download", t("Export", "Экспорт"))}<label class="upload">${ic("upload")}${t("Import JSON", "Импорт JSON")}<input hidden type="file" id="import" accept=".json"></label></div></section><section><h2>${t("Active profile", "Активный профиль")}</h2><div class="row"><label>${t("Name", "Название")}${input("pname", profile().name)}</label><label>${t("Auto-switch for process", "Автовыбор для процесса")}${input("exe", profile().exe)}</label>${btn("rename", "check", t("Save", "Сохранить"))}</div></section>`;
}
function settings() {
  return `<section><h2>${t("Preferences", "Параметры")}</h2><div class="row">${select(
    "lang",
    [
      ["en", "English (US)"],
      ["uk", "Українська"],
      ["es", "Español"],
      ["pt-BR", "Português (BR)"],
      ["zh-CN", "简体中文"],
      ["ru", "Русский"],
    ],
    d.lang,
  )}${select(
    "mode",
    [
      ["dark", t("Dark")],
      ["light", t("Light")],
    ],
    d.mode || "dark",
  )}<label>${t("Refresh interval", "Интервал обновления")}${select(
    "interval",
    [1, 3, 10].map((i) => [i, i + " s"]),
    d.interval,
  )}</label></div><p>${btn("startup", "power", t("Launch at login", "Автозагрузка") + " · " + (s.startup ? "ON" : "OFF"))}</p></section><section><h2>${t("Connection · restart to apply", "Сеть · после перезапуска")}</h2><div class="row">${select(
    "ip",
    [...s.ips, "127.0.0.1"].map((i) => [i, i]),
    s.ip,
  )}${input("port", s.port, "number")}${btn("network", "check", t("Save", "Сохранить"))}</div><p>${t("Use only on trusted private Wi-Fi. HTTP traffic is unencrypted.", "Только для доверенной сети Wi-Fi. HTTP-трафик не шифруется.")}</p></section><section><h2>${ic("smartphone")}${t("Trusted devices", "Доверенные устройства")}</h2>${devices()}</section>`;
}
function render() {
  document.body.className =
    (admin ? "desktop" : "mobile") +
    " " +
    "graphite" +
    " " +
    ((d || panel).mode || "dark");
  document.documentElement.lang = localStorage.language = (d || panel).lang;
  $("meta[name=theme-color]").content =
    (d || panel).mode === "light" ? "#f4f5f6" : "#111213";
  if (page >= (admin ? profile() : panel).pages.length) page = 0;
  if (!admin) {
    root.innerHTML = `<header>${brand}<em>● ${esc(t(panel.profile))}</em>${btn("awake", awake ? "sun" : "moon")}</header>${tiles()}<footer>${btn("prev", "chevron-left")}${esc(t(grid().name))} · ${page + 1} / ${panel.pages.length}${btn("next", "chevron-right")}</footer>`;
    update();
    return;
  }
  let names = [
    t("Dashboard", "Обзор"),
    t("Deck Editor", "Редактор"),
    t("Profiles", "Профили"),
    t("Settings", "Настройки"),
  ];
  root.innerHTML = `<aside>${brand}<nav>${names.map((n, i) => btn("tab:" + i, ["layout-dashboard", "grid-2x2", "layers", "settings"][i], n, i === tab ? "active" : "")).join("")}</nav><div class="server">${ic("radio")}<div>${t("Online")}<small>${s.ip}</small></div></div><small>Deckly · v0.1.0</small></aside><div class="content"><header><h1>${names[tab]}</h1>${btn("mode", d.mode === "light" ? "moon" : "sun")}${select(
    "profile",
    d.profiles.map((p, i) => [i, t(p.name)]),
    d.active,
  )}</header>${Object.entries(s.pending)
    .map(
      ([pin, ip]) =>
        `<article class="pending">${t("Verify code", "Сверьте код")} <b>${pin}</b> · ${ip}${btn("approve:" + pin, "check", t("Allow", "Разрешить"), "primary")}${btn("deny:" + pin, "x")}</article>`,
    )
    .join("")}${[dashboard, editor, profiles, settings][tab]()}</div>`;
  if (tab === 1) hint();
  update();
}
function hint() {
  let h = {
    hotkey: "Ctrl+Shift+S",
    open: "C:\\Windows\\explorer.exe",
    website: "https://…",
    timer: t("Seconds", "Секунды"),
    folder: t("Page number", "Номер страницы"),
    sequence: "play ↵ hotkey Ctrl+C",
    "app+": "chrome.exe",
    "app-": "chrome.exe",
  }[$("#kind").value];
  $("#params").hidden = !h;
  $("#hint").textContent = h || "";
}
function update() {
  if ($("#ttl"))
    $("#ttl").textContent =
      t("Expires in ", "Срок действия ") +
      Math.max(0, Math.ceil((until - Date.now()) / 1000)) +
      " s";
  document.querySelectorAll("[data-stat]").forEach((el) => {
    let k = el.dataset.stat;
    el.style.setProperty("--level", (stats[k] || 0) + "%");
    el.innerHTML =
      ic(k === "cpu" ? "cpu" : "memory-stick") +
      (stats[k] ?? "–") +
      "%<small>" +
      k.toUpperCase() +
      "</small>";
  });
  document.querySelectorAll("[data-value]").forEach((el) => {
    let i = el.dataset.value,
      b = grid().buttons[i],
      start = clock[page + "-" + i],
      elapsed = start ? Math.floor((Date.now() - start) / 1000) : 0,
      n = b.kind === "timer" ? Math.max(0, +b.arg - elapsed) : elapsed;
    el.textContent = ["ram", "cpu", "gpu", "temp"].includes(b.kind)
      ? (stats[b.kind] ?? "–") + (b.kind === "temp" ? "°C" : "%")
      : Math.floor(n / 60) + ":" + String(n % 60).padStart(2, "0");
  });
}
setInterval(update, 1000);
const val = (id) => $("#" + id).value;
root.onchange = async (e) => {
  let id = e.target.id,
    v = e.target.value;
  if (id === "kind") {
    hint();
    return;
  }
  if (id === "file") {
    let f = e.target.files[0];
    if (!f || f.size > 300000) return toast("Max 300 KB");
    let reader = new FileReader();
    reader.onload = () => {
      custom = reader.result;
      $(".picker .active")?.classList.remove("active");
      toast("OK");
    };
    reader.readAsDataURL(f);
    return;
  }
  if (id === "import") {
    try {
      let obj = JSON.parse(await e.target.files[0].text());
      if (
        confirm(
          t(
            "Replace all profiles? Only load trusted files.",
            "Заменить профили? Загружайте только доверенные файлы.",
          ),
        )
      )
        send("save", { deck: obj });
    } catch {
      toast("JSON error");
    }
    return;
  }
  if (id === "profile") {
    d.active = +v;
    page = sel = 0;
  } else if (id === "page") {
    page = +v;
    sel = 0;
    render();
    return;
  } else if (["lang", "mode", "theme", "interval"].includes(id))
    d[id] = id === "interval" ? +v : v;
  else if (["rows", "cols"].includes(id)) {
    grid()[id] = +v;
    sel = 0;
  } else return;
  save();
};
root.onclick = (e) => {
  let el = e.target.closest("button");
  if (!el) return;
  if (el.dataset.i !== undefined) {
    let i = +el.dataset.i,
      b = grid().buttons[i];
    if (admin) {
      sel = i;
      render();
      return;
    }
    if (!b || b.kind === "pad") return;
    navigator.vibrate?.(16);
    if (b.kind === "folder") {
      page = +b.arg - 1;
      render();
    } else if (["timer", "watch"].includes(b.kind)) {
      let k = page + "-" + i;
      clock[k] = clock[k] ? 0 : Date.now();
      update();
    } else if (!["cpu", "ram", "gpu", "temp"].includes(b.kind))
      send("press", { page, index: i, revision: panel.revision });
    return;
  }
  let [op, id] = el.dataset.a.split(":");
  switch (op) {
    case "tab":
      tab = +id;
      render();
      break;
    case "refresh":
    case "approve":
    case "deny":
    case "revoke":
      send(op, { id });
      break;
    case "mode":
      d.mode = d.mode === "light" ? "dark" : "light";
      save();
      break;
    case "startup":
      send(op, { enable: !s.startup });
      break;
    case "network":
      send(op, { ip: val("ip"), port: +val("port") });
      toast(t("Restart Deckly", "Перезапустите Deckly"));
      break;
    case "addpage":
      profile().pages.push({
        name: t("Page") + " " + (profile().pages.length + 1),
        rows: 3,
        cols: 4,
        buttons: [],
      });
      page = profile().pages.length - 1;
      sel = 0;
      save();
      break;
    case "create":
      d.profiles.push({
        name: t("New profile", "Новый профиль"),
        exe: "",
        pages: [{ name: "Main", cols: 4, rows: 3, buttons: [] }],
      });
      id = d.profiles.length - 1;
    case "choose":
      d.active = +id;
      page = sel = 0;
      save();
      break;
    case "rename":
      profile().name = val("pname");
      profile().exe = val("exe");
      save();
      break;
    case "export": {
      let a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }),
      );
      a.download = "deckly-profiles.json";
      a.click();
      break;
    }
    case "icon":
      custom = "";
      $(".picker .active")?.classList.remove("active");
      el.classList.add("active");
      break;
    case "clear":
      grid().buttons[sel] = null;
      save();
      break;
    case "apply": {
      let g = structuredClone(d);
      g.profiles[d.active].pages[page].buttons[sel] = {
        name: val("name") || val("kind"),
        customName:
          val("name") !== grid().buttons[sel]?.name ||
          !!grid().buttons[sel]?.customName,
        kind: val("kind"),
        arg: val("arg"),
        icon: custom || $(".picker .active")?.dataset.a.split(":")[1] || "zap",
        color: val("color"),
        size: +val("size"),
      };
      send("save", { deck: g });
      break;
    }
    case "next":
    case "prev":
      turn(op === "next" ? 1 : -1);
      break;
    case "awake":
      if (awake) {
        awake.release();
        awake = null;
        render();
      } else
        navigator.wakeLock
          ?.request("screen")
          .then((x) => {
            awake = x;
            render();
          })
          .catch(() => toast("Unavailable")) ||
          toast(t("Wake Lock unavailable", "Функция недоступна"));
      break;
  }
};
function turn(n) {
  page = (page + n + panel.pages.length) % panel.pages.length;
  render();
}
root.ondragstart = (e) => (drag = +e.target.closest("[data-i]")?.dataset.i);
root.ondragover = (e) => e.preventDefault();
root.ondrop = (e) => {
  e.preventDefault();
  let i = +e.target.closest("[data-i]")?.dataset.i;
  if (admin && Number.isInteger(i) && Number.isInteger(drag)) {
    let a = grid().buttons;
    [a[i], a[drag]] = [a[drag], a[i]];
    sel = i;
    save();
  }
};
let start,
  pad,
  lastMove = 0;
root.onpointerdown = (e) => {
  if (admin || !panel) return;
  let i = +e.target.closest("[data-i]")?.dataset.i;
  start = [e.clientX, e.clientY];
  pad =
    grid().buttons[i]?.kind === "pad"
      ? { index: i, page, revision: panel.revision }
      : null;
  if (pad) root.setPointerCapture(e.pointerId);
};
root.onpointermove = (e) => {
  if (pad && Date.now() - lastMove > 20) {
    lastMove = Date.now();
    let x = e.clientX - start[0],
      y = e.clientY - start[1];
    if (x || y) {
      send("move", { ...pad, x: x * 2, y: y * 2 });
      start = [e.clientX, e.clientY];
      pad.moved = true;
    }
  }
};
root.onpointerup = (e) => {
  if (!start) return;
  if (pad) {
    if (!pad.moved) send("tap", pad);
  } else if (Math.abs(e.clientX - start[0]) > 60)
    turn(e.clientX < start[0] ? 1 : -1);
  pad = start = null;
};
root.onpointercancel = () => (pad = start = null);
connect();
