// Confirm before destructive actions
document.querySelectorAll("[data-confirm]").forEach(b =>
  b.addEventListener("click", e => { if (!confirm(b.dataset.confirm)) e.preventDefault(); }));
// Live search on the Items page
const q = document.getElementById("search");
if (q) q.addEventListener("input", () => {
  const t = q.value.toLowerCase();
  document.querySelectorAll("#items-table tbody tr").forEach(r => r.hidden = !r.textContent.toLowerCase().includes(t));
});

// Items page: Reserve uses whatever is typed in the filter bar right now (no need to press Check availability)
const filters = document.getElementById("filters");
if (filters) {
  filters.querySelectorAll("select").forEach(box => box.addEventListener("change", () => filters.submit()));
  document.querySelectorAll(".reserve-form").forEach(form => form.addEventListener("submit", () => {
    form.elements.borrow_date.value = filters.elements.date.value;
    form.elements.slot.value = filters.elements.slot.value;
    form.elements.return_date.value = filters.elements.return_date.value;
  }));
}

// Admin availability page: open or close every time at once
document.querySelectorAll("[data-set-all]").forEach(button => button.addEventListener("click", () =>
  document.querySelectorAll("input[name=open]").forEach(box => box.checked = button.dataset.setAll === "1")));

// Dashboards: live tracker numbers + month calendar, refreshed every 5 seconds
const live = document.querySelector("[data-live-url]");
if (live) {
  const calendar = document.getElementById("calendar"), dayBox = document.getElementById("cal-day");
  const pad = n => String(n).padStart(2, "0");
  // Build local calendar keys explicitly; locale date formatting varies by browser.
  const dateKey = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const state = { events: [], month: new Date(), selected: dateKey(new Date()) };

  function drawDay() {
    dayBox.replaceChildren();
    const list = state.events.filter(e => e.date === state.selected);
    const title = document.createElement("b");
    title.textContent = state.selected;
    dayBox.append(title);
    if (!list.length) { const none = document.createElement("p"); none.className = "muted"; none.textContent = "Nothing scheduled."; dayBox.append(none); }
    list.forEach(e => {
      const row = document.createElement("div"); row.className = "cal-event";
      const left = document.createElement("span"); left.textContent = `${e.time} · ${e.title}`;
      const right = document.createElement("small"); right.textContent = `${e.who} · ${e.status}`;
      row.append(left, right); dayBox.append(row);
    });
  }
  function drawCalendar() {
    const y = state.month.getFullYear(), m = state.month.getMonth(), today = dateKey(new Date());
    document.getElementById("cal-title").textContent = state.month.toLocaleString("en", { month: "long", year: "numeric" });
    let html = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map(d => `<div class="cal-h">${d}</div>`).join("");
    html += "<div></div>".repeat(new Date(y, m, 1).getDay());
    for (let d = 1; d <= new Date(y, m + 1, 0).getDate(); d++) {
      const key = `${y}-${pad(m + 1)}-${pad(d)}`, n = state.events.filter(e => e.date === key).length;
      html += `<button type="button" class="cal-day ${n ? "has" : ""} ${key === today ? "today" : ""} ${key === state.selected ? "sel" : ""}" data-day="${key}">${d}${n ? `<i>${n}</i>` : ""}</button>`;
    }
    calendar.innerHTML = html;
    drawDay();
  }
  calendar.addEventListener("click", e => { const b = e.target.closest("[data-day]"); if (b) { state.selected = b.dataset.day; drawCalendar(); } });
  live.querySelectorAll("[data-cal]").forEach(b => b.addEventListener("click", () => { state.month.setMonth(state.month.getMonth() + Number(b.dataset.cal), 1); drawCalendar(); }));

  async function refresh() {
    try {
      const response = await fetch(live.dataset.liveUrl, {
        headers: { Accept: "application/json" },
        cache: "no-store",
        credentials: "same-origin"
      });
      // Flask redirects expired sessions to the shared login page. Move the
      // whole page there instead of leaving stale dashboard data on screen.
      if (response.redirected) { window.location.assign(response.url); return; }
      if (!response.ok) throw new Error(`Live tracker returned ${response.status}`);
      if (!response.headers.get("content-type")?.includes("application/json")) {
        throw new Error("Live tracker did not return JSON");
      }
      const data = await response.json();
      if (!data.stats || !Array.isArray(data.events) || typeof data.now !== "string") {
        throw new Error("Live tracker response is incomplete");
      }
      live.querySelectorAll("[data-stat]").forEach(el => el.textContent = data.stats[el.dataset.stat] ?? "–");
      state.events = data.events;
      document.getElementById("live-clock").textContent = "updated " + data.now.slice(11);
      drawCalendar();
    } catch (error) { document.getElementById("live-clock").textContent = "reconnecting…"; }
  }
  refresh();
  setInterval(refresh, 5000);
}