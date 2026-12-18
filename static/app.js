const $ = (s) => document.querySelector(s),
  modal = $("dialog");
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icon = (i) =>
  `<svg class="icon" aria-hidden="true"><use href="/icons.svg#${i}"/></svg>`;
const btn = (a, t, c = "", title = "") =>
  `<button type="button" class="${c}" data-a="${a}" ${title ? `aria-label="${title}" title="${title}"` : ""}>${t}</button>`;
const time = (m) =>
  String(Math.floor(m / 60)).padStart(2, "0") +
  ":" +
  String(m % 60).padStart(2, "0");
const date = (v, w = false) =>
  new Date(v + "T12:00:00").toLocaleDateString("ru-RU", {
    day: "numeric",
    month: "long",
    weekday: w ? "short" : undefined,
  });
const poster = (f) =>
  `<div class="poster" style="background-position:${(f.poster % 3) * 50}% ${Math.floor(f.poster / 3) * 50}%"></div>`;
const pages = {
  home: "Расписание",
  films: "Фильмы",
  halls: "Площадки",
  tickets: "Мои билеты",
  shows: "Показы",
  staff: "Киномеханики",
};
const statusText = {
  draft: "Не размещён",
  off: "Отменён",
  live: "В расписании",
};
let data,
  admin,
  page = "home",
  day,
  hall = 0,
  grid = false,
  preview,
  pending,
  timeout;
function toast(text) {
  clearTimeout(timeout);
  $("#toast").textContent = text;
  timeout = setTimeout(() => ($("#toast").textContent = ""), 3500);
}
async function request(action, p = {}) {
  const res = await fetch(
    "/api/" + action,
    action === "state"
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Kino": "1" },
          body: JSON.stringify(p),
        },
  );
  const json = await res.json();
  if (!res.ok) throw Error(json.error);
  return json;
}
async function refresh() {
  data = await request("state");
  admin = data.user?.role === "admin";
  if (
    (!admin && ["staff", "shows"].includes(page)) ||
    (admin && page === "tickets")
  )
    page = "home";
  render();
}
function render() {
  let u = data.user;
  $("#bar").innerHTML =
    `<a href="#home" data-a="nav:home" class="brand"><img src="/mark.svg" alt="">Киносмена</a>
 <nav>${Object.entries(pages)
   .filter(([k]) => (admin ? k !== "tickets" : !["shows", "staff"].includes(k)))
   .map(([k, v]) =>
     btn(
       "nav:" + k,
       (k === "tickets" ? icon("ticket") : "") + v,
       k === page ? "active" : "",
     ),
   )
   .join("")}</nav>
 ${u ? btn("account", icon("user") + esc(u.name), "black account") : btn("login", icon("log-in") + "Войти", "black")}`;
  const days = [...new Set(schedule(data.shows).map((s) => s.day))];
  if (!days.includes(day)) day = days[0];
  const range = days.length
    ? date(days[0]) +
      (days.length > 1 ? " — " + date(days.at(-1)) : "") +
      " " +
      days.at(-1).slice(0, 4)
    : "";
  $("#hero").innerHTML =
    `<div class="wrap hero"><div class="eyebrow">Кинофестиваль <span>•</span> Москва</div><h1>${pages[page]}</h1>
 <div class="dates">${icon("calendar-days")}${range || "Даты уточняются"}</div></div>`;
  let content = "";
  if (page === "home") {
    window.controls = function () {
      return `<div class="toolbar"><div class="days">${days.map((d) => btn("day:" + d, date(d) + " <small>" + date(d, true).split(",")[0] + "</small>", day === d ? "chosen" : "")).join("")}</div>
 <div class="controls"><div class="filter">${icon("map-pin")}<select id="hall" aria-label="Площадка"><option value="0">Все площадки</option>${options(data.halls, hall)}</select>${icon("chevron-down")}</div>
 <div class="toggle">${btn("list", icon("list"), !grid ? "selected" : "", "Список")}${btn("grid", icon("layout-grid"), grid ? "selected" : "", "Сетка")}</div></div></div>`;
    };
    content = schedulePage(data.shows, day, hall);
  } else if (page === "tickets")
    content = listing(
      schedule(data.shows).filter((s) => s.mine),
      true,
    );
  else {
    const rows =
      page === "shows"
        ? [...data.shows].sort(
            (a, b) =>
              a.status.localeCompare(b.status) ||
              a.day.localeCompare(b.day) ||
              a.start - b.start,
          )
        : Object.values(data[page]);
    if (admin)
      content = `<div class="tools">${btn("new", icon("plus") + "Добавить", "black")}${page === "shows" ? btn("plan", icon("wand-sparkles") + "Составить расписание", "red") : ""}</div>`;
    content +=
      page === "shows"
        ? rows.map((s) => row(s, true)).join("")
        : `<div class="tiles">${rows.map((r) => tile(r)).join("")}</div>`;
  }
  $("#content").innerHTML = content;
}
function listing(rows, withDate = false) {
  return rows.length
    ? `<div class="${grid ? "cards" : ""}">${rows.map((s) => row(s, withDate)).join("")}</div>`
    : `<p class="empty">${page === "tickets" ? "Пока нет билетов. Выберите сеанс в расписании." : "На эту дату показов нет."}</p>`;
}
function row(s, withDate) {
  const f = data.films[s.film],
    live = s.status === "live",
    full = s.taken >= s.seats;
  return `<article class="row"><div class="when">${withDate ? "<small>" + date(s.day) + "</small>" : ""}<strong>${live ? time(s.start) : "—"}</strong><small>${live ? "до " + time(s.start + s.duration) : statusText[s.status]}</small></div>
 ${poster(f)}
 <div class="title">${btn("detail:" + s.id, esc(f.name), "name")}<small>${esc(f.genre)} <b>·</b> ${s.duration} мин</small></div>
 <div class="place">${live ? `<span><i class="dot c${s.hall % 4}"></i>${esc(data.halls[s.hall].name)}</span><small>${f.format}${admin ? " · " + esc(data.staff[s.operator].name) : ""}</small>` : esc(s.reason || "Показ отменён")}</div>
 <div class="seats">${live ? icon("users") + (full ? "Нет мест" : s.seats - s.taken + " из " + s.seats) : ""}</div>
 ${admin ? btn("edit:shows:" + s.id, icon("pencil") + "Изменить", "outline action") : btn("detail:" + s.id, s.mine ? icon("check") + "Мой билет" : full ? "Подробнее" : "Записаться", s.mine ? "booked action" : "outline action")}
 </article>`;
}
function tile(r) {
  const film = page === "films";
  const count = data.shows.filter(
    (s) =>
      s.status === "live" &&
      s[film ? "film" : page === "staff" ? "operator" : "hall"] === r.id,
  ).length;
  return `<article class="tile">${film ? poster(r) : icon(page === "staff" ? "user" : "projector")}<h3>${esc(r.name)}</h3>
 <small>${film ? esc(r.genre) + " · " + r.length + " мин · " + r.format : (r.capacity ? r.capacity + " мест · " + r.format + " · " : "") + (r.enabled ? time(r.opens) + "–" + time(r.closes) : "Недоступно")}</small>
 <div class="tools">${btn("related:" + r.id, "Сеансы (" + count + ") " + icon("arrow-right"), "outline")}${admin ? btn("edit:" + page + ":" + r.id, icon("pencil"), "outline", "Изменить") : ""}</div></article>`;
}
function show(title, html, wide = false) {
  modal.className = wide ? "wide" : "";
  modal.innerHTML =
    btn("close", icon("x"), "close", "Закрыть") +
    `<h2>${esc(title)}</h2>${html}<div role="alert" id="error"></div>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function detail(s) {
  const f = data.films[s.film];
  show(
    f.name,
    `<div class="info">${poster(f)}<div>${esc(f.genre)} · ${f.format}<p>${date(s.day)}, ${s.start == null ? statusText[s.status] : time(s.start) + "–" + time(s.start + s.duration)}</p>${esc(data.halls[s.hall]?.name)}</div></div>
 <p>Фильм · ${f.length} мин ${s.extra ? " + программа · " + s.extra + " мин" : ""}</p>
 <p>${esc(s.note)}</p><p>${esc(s.reason)}</p>
 ${admin ? btn("edit:shows:" + s.id, "Изменить показ", "black") : s.mine ? btn("cancel:" + s.id, "Отменить запись", "outline") : s.seats > s.taken ? btn("book:" + s.id, "Записаться бесплатно", "red") : "Все места заняты"}`,
  );
}
function auth(register = false) {
  show(
    register ? "Регистрация" : "Вход",
    `<form id="auth" data-mode="${register ? "register" : "login"}">
 ${register ? input("name", "Имя", "text", "") : ""}
 ${input("email", "Электронная почта", "email", "")}
 <label>Пароль<input required type="password" minlength="8" maxlength="128" name="password" placeholder="Не менее 8 символов"></label>
 <button class="red">${register ? "Создать аккаунт" : "Войти"}</button>
 ${btn(register ? "login" : "register", register ? "Уже есть аккаунт" : "Зарегистрироваться", "outline")}</form>
 ${register ? "" : `<p>Демонстрационный вход</p><div class="tools">${btn("demo:guest", "Зритель", "outline")}${btn("demo:admin", "Организатор", "outline")}</div>`}`,
  );
}
function input(k, label, type, v, params = "") {
  return `<label>${label}<input name="${k}" required type="${type}" value="${esc(type === "time" ? time(v) : v)}" ${params}></label>`;
}
function options(rows, v) {
  return Object.values(rows)
    .map(
      (r) =>
        `<option value="${esc(r.id)}" ${r.id === v ? "selected" : ""}>${esc(r.name)}</option>`,
    )
    .join("");
}
function select(k, label, rows, v) {
  return `<label>${label}<select name="${k}" required>${options(rows, v)}</select></label>`;
}
function edit(table, r = {}) {
  const film = table === "films",
    event = table === "shows";
  let fields = event
    ? select("film", "Копия фильма", data.films, r.film) +
      input("day", "Дата", "date", r.day ?? day ?? "2027-06-18") +
      input("seats", "Лимит мест", "number", r.seats ?? 50, 'min="1"') +
      input("extra", "Доп. время, мин", "number", r.extra ?? 0, 'min="0"') +
      `<label class="span">Программа<textarea name="note" maxlength="400">${esc(r.note)}</textarea></label>`
    : input("name", table === "staff" ? "Имя" : "Название", "text", r.name);
  if (table === "halls")
    fields += input(
      "capacity",
      "Вместимость",
      "number",
      r.capacity ?? 60,
      'min="1"',
    );
  if (film || table === "halls")
    fields += select(
      "format",
      "Формат",
      ["DCP", "35 мм", "IMAX"].map((id) => ({ id, name: id })),
      r.format,
    );
  if (film) {
    fields +=
      input("genre", "Жанр", "text", r.genre) +
      input(
        "length",
        "Длительность, мин",
        "number",
        r.length ?? 90,
        'min="1"',
      ) +
      select(
        "poster",
        "Кадр",
        Array.from({ length: 9 }, (_, id) => ({ id, name: "№ " + (id + 1) })),
        r.poster,
      );
  } else {
    fields +=
      input(
        "opens",
        event ? "Не ранее" : "Начало работы",
        "time",
        r.opens ?? 600,
      ) +
      input(
        "closes",
        event ? "Завершить до" : "Конец работы",
        "time",
        r.closes ?? 1380,
      );
    if (event) {
      fields +=
        select(
          "status",
          "Статус",
          Object.entries(statusText).map(([id, name]) => ({ id, name })),
          r.status ?? "draft",
        ) +
        `<div class="span pair" id="slot">${input("start", "Начало", "time", r.start ?? 600)}${select("hall", "Площадка", data.halls, r.hall)}${select("operator", "Киномеханик", data.staff, r.operator)}</div><small class="span" id="warning">При отмене все билеты на показ аннулируются.</small>`;
    } else
      fields += select(
        "enabled",
        "Доступность",
        [
          { id: 1, name: "Доступно" },
          { id: 0, name: "Недоступно" },
        ],
        r.enabled ?? 1,
      );
  }
  show(
    (r.id ? "Изменить" : "Добавить") + " · " + pages[table],
    `<form id="edit" class="pair" data-table="${table}" data-id="${r.id ?? ""}">${fields}<button class="red span">Сохранить</button></form>`,
    true,
  );
  if (event) {
    const status = $("[name=status]");
    status.onchange = () => {
      $("#slot").hidden = status.value !== "live";
      $("#warning").hidden = status.value !== "off";
    };
    status.onchange();
  }
}
function result(p) {
  const diff = p.baseline - p.quality;
  show(
    p.missing.length ? "Частичное расписание" : "Полное расписание",
    `<p>Размещено <b>${p.rows.length} из ${p.total}</b> · закреплено по билетам ${p.fixed}</p>
 <p>Нарушений ${Object.values(p.errors).reduce((a, b) => a + b, 0)} · базовый алгоритм разместил ${p.baseCount}</p>
 <p>Лишние места в залах · ${p.baseline} → <b>${p.quality}</b> (${diff > 0 ? "−" : diff < 0 ? "+" : ""}${Math.abs(diff)})</p>
 ${p.missing.map((s) => `<p class="warning">${date(s.day)} · ${esc(data.films[s.film].name)}<br>${esc(s.reason)}</p>`).join("")}
 <details><summary>Посмотреть сеансы</summary>${schedule(p.rows)
   .map(
     (s) =>
       `<p>${date(s.day)} · ${time(s.start)} · ${esc(data.films[s.film].name)} · ${esc(data.halls[s.hall].name)} · ${esc(data.staff[s.operator].name)}</p>`,
   )
   .join("")}</details>
 <p>Сеансы без билетов могут переместиться. Неразмещённые показы останутся в черновиках.</p>
 ${btn("apply", "Применить расписание", "red")}`,
    true,
  );
}
async function mutate(action, p, message) {
  await request(action, p);
  modal.close();
  await refresh();
  toast(message);
}
async function loggedIn(mode, p) {
  await request(mode, p);
  modal.close();
  await refresh();
  if (pending && !admin) {
    const s = data.shows.find((s) => s.id === pending);
    if (s) detail(s);
  }
  pending = null;
}
function fail(e) {
  if (modal.open) {
    $("#error").textContent = e.message;
    $("#error").scrollIntoView({ block: "nearest" });
  } else toast(e.message);
}
document.addEventListener("click", async (e) => {
  const target = e.target.closest("[data-a]");
  if (!target) return;
  e.preventDefault();
  const [a, v, id] = target.dataset.a.split(":");
  try {
    switch (a) {
      case "close":
        modal.close();
        pending = null;
        return;
      case "nav":
        if (v === "tickets" && !data.user) return auth();
        page = v;
        grid = false;
        hall = 0;
        await refresh();
        return;
      case "grid":
      case "list":
        grid = a === "grid";
        break;
      case "day":
        day = v;
        break;
      case "new":
        return edit(page);
      case "edit":
        return edit(
          v,
          Object.values(data[v]).find((x) => x.id === +id),
        );
      case "detail":
        return detail(data.shows.find((x) => x.id === +v));
      case "related": {
        const rows = schedule(data.shows).filter(
          (s) =>
            s[
              page === "films" ? "film" : page === "halls" ? "hall" : "operator"
            ] === +v,
        );
        return show(
          data[page][v].name,
          rows.length
            ? rows
                .map((s) =>
                  btn(
                    "detail:" + s.id,
                    `${date(s.day)}, ${time(s.start)} · ${esc(data.films[s.film].name)} ${icon("chevron-right")}`,
                    "session",
                  ),
                )
                .join("")
            : "Нет показов",
        );
      }
      case "login":
        return auth();
      case "register":
        return auth(true);
      case "demo":
        await loggedIn("login", {
          email: v + "@kino.test",
          password: v === "admin" ? "CinemaAdmin27" : "CinemaGuest27",
        });
        return;
      case "account":
        return show(
          data.user.name,
          `<p>${admin ? "Организатор" : "Зритель"} · ${esc(data.user.email)}</p>${btn("logout", "Выйти", "black")}`,
        );
      case "logout":
        page = "home";
        pending = null;
        await mutate(a, {}, "Вы вышли из аккаунта");
        return;
      case "book":
      case "cancel":
        if (!data.user) {
          pending = +v;
          return auth();
        }
        await mutate(
          a,
          { id: +v },
          a === "book" ? "Билет добавлен в «Мои билеты»" : "Запись отменена",
        );
        return;
      case "plan":
        preview = await request("preview");
        return result(preview);
      case "apply":
        await mutate(a, { token: preview.token }, "Расписание обновлено");
        return;
    }
    render();
  } catch (err) {
    fail(err);
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "hall") {
    hall = +e.target.value;
    render();
  }
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    p = Object.fromEntries(new FormData(form));
  try {
    if (form.id === "auth") await loggedIn(form.dataset.mode, p);
    else {
      for (const el of form.elements) {
        const k = el.name;
        if (el.type === "time") {
          const [h, m] = el.value.split(":");
          p[k] = +h * 60 + Number(m);
        } else if (
          el.type === "number" ||
          (el.tagName === "SELECT" && !["format", "status"].includes(k))
        )
          p[k] = Number(p[k]);
      }
      p.table = form.dataset.table;
      if (form.dataset.id) p.id = +form.dataset.id;
      await mutate("save", p, "Изменения сохранены");
    }
  } catch (err) {
    fail(err);
  }
});
window.addEventListener("focus", () => {
  if (!modal.open) refresh().catch(fail);
});
refresh().catch(fail);
