// Show/hide password fields on the Change Password page.
(() => {
  document.addEventListener("click", event => {
    const button = event.target.closest(".password-toggle");
    if (!button) return;
    const field = button.closest(".password-field");
    const input = field && field.querySelector("input");
    if (!input) return;
    const showing = input.type === "password";
    input.type = showing ? "text" : "password";
    button.setAttribute("aria-pressed", String(showing));
    button.setAttribute("aria-label", `${showing ? "Hide" : "Show"} ${button.dataset.passwordLabel || "password"}`);
    button.textContent = showing ? "🙈" : "👁";
  });
})();

// Application-styled confirmation modal for actions marked with data-confirm.
(() => {
  const dialog = document.getElementById("action-confirm-dialog");
  if (!dialog) return;
  const message = dialog.querySelector("[data-confirm-message]");
  const title = dialog.querySelector("[data-confirm-title]");
  const confirmButton = dialog.querySelector("[data-confirm-accept]");
  const cancelButton = dialog.querySelector("[data-confirm-cancel]");
  let pending = null;

  function close() {
    if (dialog.open) dialog.close();
    pending = null;
  }

  document.addEventListener("click", event => {
    const trigger = event.target.closest("[data-confirm]");
    if (!trigger || trigger.dataset.confirmApproved === "1") return;
    event.preventDefault();
    event.stopImmediatePropagation();

    const prompt = trigger.dataset.confirm || "Are you sure you want to continue?";
    const danger = trigger.dataset.confirmTone === "danger" ||
      /delete|remove|reject|block|cancel|log out|set .* back/i.test(prompt);
    pending = {
      trigger,
      form: trigger.form || trigger.closest("form"),
      href: trigger.tagName === "A" ? trigger.href : null
    };
    title.textContent = trigger.dataset.confirmTitle || (danger ? "Please confirm this action" : "Confirm action");
    message.textContent = prompt;
    confirmButton.textContent = trigger.dataset.confirmLabel || (danger ? "Confirm" : "Continue");
    confirmButton.classList.toggle("danger", danger);
    dialog.showModal();
    cancelButton.focus();
  });

  cancelButton.addEventListener("click", close);
  confirmButton.addEventListener("click", () => {
    const action = pending;
    if (!action) return close();
    dialog.close();
    pending = null;
    if (action.form && action.trigger.isConnected) {
      // requestSubmit preserves formaction, formmethod, and the clicked button's value.
      action.form.requestSubmit(action.trigger);
    } else if (action.href) {
      window.location.assign(action.href);
    }
  });
  dialog.addEventListener("close", () => { pending = null; });
})();
// Live search on the Items page
const q = document.getElementById("search");
if (q) q.addEventListener("input", () => {
  const t = q.value.toLowerCase();
  document.querySelectorAll("#equipment-table tbody tr").forEach(r => r.hidden = !r.textContent.toLowerCase().includes(t));
});

// Equipment category filtering applies immediately when the selection changes.
const filters = document.getElementById("filters");
if (filters) {
  const category = filters.querySelector('select[name="category"]');
  if (category) category.addEventListener("change", () => filters.submit());
}

// Admin availability page: open or close every time at once
document.querySelectorAll("[data-set-all]").forEach(button => button.addEventListener("click", () =>
  document.querySelectorAll("input[name=open]").forEach(box => box.checked = button.dataset.setAll === "1")));

// If a saved image URL is broken, show one neutral placeholder instead of a broken image.
function installImageFallback(img) {
  img.addEventListener("error", () => {
    img.hidden = true;
    const sibling = img.parentElement?.querySelector(".equipment-placeholder, .equipment-mini-placeholder");
    if (sibling) { sibling.hidden = false; return; }
    const fallback = document.createElement("span");
    fallback.className = img.classList.contains("equipment-mini-thumb") ? "equipment-mini-placeholder" : "equipment-placeholder";
    fallback.textContent = "No photo";
    img.replaceWith(fallback);
  }, { once: true });
}
document.querySelectorAll(".equipment-thumb, .equipment-mini-thumb, .equipment-preview, .checkout-equipment-photo img").forEach(installImageFallback);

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
      // Show the refreshed local time only; the word "Updated" is intentionally omitted.
      const timeNode = document.getElementById("cal-time");
      if (timeNode) {
        const refreshedAt = new Date(data.now.replace(" ", "T"));
        timeNode.textContent = Number.isNaN(refreshedAt.getTime())
          ? "" : refreshedAt.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
      }
      drawCalendar();
    } catch (error) {
      // Retain the last successfully loaded calendar data if a refresh fails.
    }
  }
  refresh();
  setInterval(refresh, 5000);
}
// Checkout-style reservation dialog on the student equipment page.
const reserveDialog = document.getElementById("reserve-dialog");
if (reserveDialog) {
  const reserveForm = document.getElementById("reserve-dialog-form");
  const summary = document.getElementById("reserve-item-summary");
  const closeDialog = () => reserveDialog.close();

  document.querySelectorAll(".open-reserve").forEach(button => {
    button.addEventListener("click", () => {
      reserveForm.action = button.dataset.reserveUrl;
      summary.textContent = `${button.dataset.itemName} · ${button.dataset.itemStock} available`;
      const photo = document.getElementById("reserve-item-photo");
      const photoPlaceholder = document.getElementById("reserve-item-photo-placeholder");
      if (button.dataset.itemImage) { installImageFallback(photo); photo.src = button.dataset.itemImage; photo.hidden = false; photoPlaceholder.hidden = true; }
      else { photo.removeAttribute("src"); photo.hidden = true; photoPlaceholder.hidden = false; }
      reserveForm.elements.quantity.max = button.dataset.itemStock;
      reserveForm.elements.quantity.value = "1";
      reserveDialog.showModal();
    });
  });

  document.getElementById("close-reserve").addEventListener("click", closeDialog);
  document.getElementById("cancel-reserve").addEventListener("click", closeDialog);
  reserveDialog.addEventListener("click", event => {
    if (event.target === reserveDialog) closeDialog();
  });
}

// Admin equipment editor: use a confirmation modal, matching the student reservation dialog pattern.
const equipmentEditDialog = document.getElementById("equipment-edit-dialog");
if (equipmentEditDialog) {
  const equipmentEditForm = document.getElementById("equipment-edit-form");
  const equipmentEditSummary = document.getElementById("equipment-edit-summary");
  const closeEquipmentEdit = () => equipmentEditDialog.close();

  document.querySelectorAll(".open-equipment-edit").forEach(button => {
    button.addEventListener("click", () => {
      equipmentEditForm.action = button.dataset.editUrl;
      const photo = document.getElementById("equipment-edit-photo");
      const photoPlaceholder = document.getElementById("equipment-edit-photo-placeholder");
      const removePhoto = document.getElementById("remove-equipment-photo");
      removePhoto.formAction = button.dataset.removeImageUrl;
      if (button.dataset.image) { installImageFallback(photo); photo.src = button.dataset.image; photo.hidden = false; photoPlaceholder.hidden = true; removePhoto.hidden = false; }
      else { photo.removeAttribute("src"); photo.hidden = true; photoPlaceholder.hidden = false; removePhoto.hidden = true; }
      equipmentEditForm.elements.image.value = "";
      equipmentEditForm.elements.name.value = button.dataset.name;
      equipmentEditForm.elements.category.value = button.dataset.category;
      equipmentEditForm.elements.total.value = button.dataset.total;
      equipmentEditForm.elements.price.value = button.dataset.price;
      equipmentEditForm.elements.condition.value = button.dataset.condition;
      equipmentEditSummary.textContent = `Editing ${button.dataset.name}`;
      equipmentEditDialog.showModal();
    });
  });

  equipmentEditForm.elements.image.addEventListener("change", () => {
    const file = equipmentEditForm.elements.image.files[0];
    if (!file) return;
    const photo = document.getElementById("equipment-edit-photo");
    const placeholder = document.getElementById("equipment-edit-photo-placeholder");
    installImageFallback(photo);
    photo.src = URL.createObjectURL(file);
    photo.hidden = false;
    placeholder.hidden = true;
  });

  document.getElementById("close-equipment-edit").addEventListener("click", closeEquipmentEdit);
  document.getElementById("cancel-equipment-edit").addEventListener("click", closeEquipmentEdit);
  equipmentEditDialog.addEventListener("click", event => {
    if (event.target === equipmentEditDialog) closeEquipmentEdit();
  });
}

// Admin reservation editor: show borrowed-item details and return controls in a modal.
const reservationEditDialog = document.getElementById("reservation-edit-dialog");
if (reservationEditDialog) {
  const reservationEditForm = document.getElementById("reservation-edit-form");
  const closeReservationEdit = () => reservationEditDialog.close();
  document.querySelectorAll(".open-reservation-edit").forEach(button => {
    button.addEventListener("click", () => {
      reservationEditForm.action = button.dataset.editUrl;
      const reservationPhoto = document.getElementById("reservation-edit-photo");
      const reservationPhotoPlaceholder = document.getElementById("reservation-edit-photo-placeholder");
      if (button.dataset.itemImage) { installImageFallback(reservationPhoto); reservationPhoto.src = button.dataset.itemImage; reservationPhoto.hidden = false; reservationPhotoPlaceholder.hidden = true; }
      else { reservationPhoto.removeAttribute("src"); reservationPhoto.hidden = true; reservationPhotoPlaceholder.hidden = false; }
      document.getElementById("reservation-edit-student").value = button.dataset.student;
      document.getElementById("reservation-edit-item").value = button.dataset.item;
      document.getElementById("reservation-edit-quantity").value = button.dataset.quantity;
      document.getElementById("reservation-edit-pickup").value = button.dataset.borrowDate;
      document.getElementById("reservation-edit-slot").value = button.dataset.slot;
      document.getElementById("reservation-edit-return-by").value = button.dataset.returnBy;
      reservationEditForm.elements.status.value = "returned";
      reservationEditForm.elements.note.value = "";
      reservationEditDialog.showModal();
    });
  });
  document.getElementById("close-reservation-edit").addEventListener("click", closeReservationEdit);
  document.getElementById("cancel-reservation-edit").addEventListener("click", closeReservationEdit);
  reservationEditDialog.addEventListener("click", event => {
    if (event.target === reservationEditDialog) closeReservationEdit();
  });
}

// Keep all native date controls within the four-digit-year range and reject
// malformed values before submitting; server-side validators enforce this too.
document.querySelectorAll('input[type="date"]').forEach(input => {
  input.max = input.max || "9999-12-31";
  input.addEventListener("change", () => {
    if (input.value && !/^\d{4}-\d{2}-\d{2}$/.test(input.value)) {
      input.setCustomValidity("Please enter a date with a four-digit year.");
    } else {
      input.setCustomValidity("");
    }
  });
  input.addEventListener("input", () => input.setCustomValidity(""));
});

// Stage 3D-3: render data-driven pie and line charts without an external library.
(() => {
  // Category colors are keyed by meaning, never by array position. Adding or
  // reordering equipment conditions therefore cannot change existing colors.
  const categoryColors = {
    // Equipment conditions: healthy = green, fair = amber, repair needed = red.
    good: "#087443", fair: "#e3a008", "needs repair": "#d65a4a",
    damaged: "#d65a4a", lost: "#64748b", unknown: "#7b8794",
    available: "#087443", "reserved / out": "#3478b9", pending: "#e3a008",
    approved: "#3478b9", borrowed: "#8b5fbf", returned: "#087443",
    rejected: "#d97706", cancelled: "#7b8794", "not available": "#7b8794"
  };
  function colorFor(label) {
    // Collapse all whitespace so equivalent labels resolve to the same key.
    const key = String(label).trim().toLowerCase().replace(/\s+/g, " ");
    // Unknown categories use a neutral color instead of inheriting a color
    // based on their position or changing the meaning of existing colors.
    return categoryColors[key] || "#7b8794";
  }
  const ns = "http://www.w3.org/2000/svg";
  const svgNode = (name, attrs = {}) => {
    const node = document.createElementNS(ns, name);
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
    return node;
  };
  const number = value => Number.isFinite(Number(value)) ? Math.max(0, Number(value)) : 0;

  function renderPie(host, labels, values) {
    const entries = labels.map((label, index) => ({
      label: String(label),
      value: number(values[index] ?? 0)
    })).filter(entry => entry.value > 0);
    const total = entries.reduce((sum, entry) => sum + entry.value, 0);
    const wrap = document.createElement("div"); wrap.className = "pie-chart-layout";
    const svg = svgNode("svg", { viewBox: "0 0 180 180", role: "img", "aria-label": "Pie chart" });
    const circumference = 2 * Math.PI * 58;
    let offset = 0;
    if (total > 0) {
      entries.forEach(entry => {
        const length = entry.value / total * circumference;
        // Leave a small transparent separator between slices. Without this,
        // adjacent segments can visually bleed together at their shared edge
        // (especially when small/odd-count slices are rasterized).
        const separator = Math.min(2.5, length * 0.25);
        const visibleLength = Math.max(0, length - separator);
        svg.append(svgNode("circle", {
          cx: 90, cy: 90, r: 58, fill: "none",
          stroke: colorFor(entry.label), "stroke-width": 30,
          "stroke-linecap": "butt",
          "stroke-dasharray": `${visibleLength} ${circumference - visibleLength}`,
          "stroke-dashoffset": -offset,
          transform: "rotate(-90 90 90)"
        }));
        // Advance by the full slice length so the separator belongs to the
        // boundary, not to the next category's colored segment.
        offset += length;
      });
    } else {
      svg.append(svgNode("circle", { cx: 90, cy: 90, r: 58, fill: "none", stroke: "#e8eeea", "stroke-width": 30 }));
    }
    const center = svgNode("text", { x: 90, y: 86, "text-anchor": "middle", class: "pie-total" });
    center.textContent = String(total); svg.append(center);
    const centerLabel = svgNode("text", { x: 90, y: 103, "text-anchor": "middle", class: "pie-total-label" });
    centerLabel.textContent = total ? "Total" : "No data"; svg.append(centerLabel);
    wrap.append(svg);

    const legend = document.createElement("ul"); legend.className = "chart-legend";
    entries.forEach(entry => {
      const li = document.createElement("li");
      const key = document.createElement("span"); key.className = "legend-key"; key.style.backgroundColor = colorFor(entry.label);
      const name = document.createElement("span"); name.className = "legend-name"; name.textContent = entry.label;
      const value = document.createElement("b"); value.textContent = String(entry.value);
      li.append(key, name, value); legend.append(li);
    });
    if (entries.length) wrap.append(legend);
    host.append(wrap);
  }

  function renderLine(host, labels, values) {
    const width = 640, height = 230, left = 42, right = 18, top = 18, bottom = 48;
    const plotWidth = width - left - right, plotHeight = height - top - bottom;
    const max = Math.max(1, ...values), points = values.map((value, index) => ({
      x: left + (values.length <= 1 ? plotWidth / 2 : index * plotWidth / (values.length - 1)),
      y: top + plotHeight - value / max * plotHeight
    }));
    const svg = svgNode("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Line chart" });
    for (let step = 0; step <= 4; step++) {
      const y = top + step * plotHeight / 4;
      svg.append(svgNode("line", { x1: left, y1: y, x2: width - right, y2: y, class: "chart-gridline" }));
      const tick = svgNode("text", { x: left - 9, y: y + 4, "text-anchor": "end", class: "chart-axis-label" });
      tick.textContent = String(Math.round(max * (4 - step) / 4)); svg.append(tick);
    }
    if (points.length > 1) svg.append(svgNode("polyline", { points: points.map(point => `${point.x},${point.y}`).join(" "), class: "chart-line" }));
    points.forEach((point, index) => {
      svg.append(svgNode("circle", { cx: point.x, cy: point.y, r: 4.5, class: "chart-point" }));
      const label = svgNode("text", { x: point.x, y: height - 20, "text-anchor": "middle", class: "chart-axis-label" });
      label.textContent = String(labels[index] ?? ""); svg.append(label);
      const count = svgNode("text", { x: point.x, y: point.y - 10, "text-anchor": "middle", class: "chart-value-label" });
      count.textContent = String(values[index]); svg.append(count);
    });
    if (!points.length) { const empty = svgNode("text", { x: width / 2, y: height / 2, "text-anchor": "middle", class: "chart-axis-label" }); empty.textContent = "No reservation data"; svg.append(empty); }
    host.append(svg);
  }

  document.querySelectorAll(".data-chart[data-chart-data]").forEach(host => {
    try {
      const data = JSON.parse(host.dataset.chartData);
      const labels = Array.isArray(data.labels) ? data.labels : [];
      const values = Array.isArray(data.values) ? data.values.map(number) : [];
      if (host.dataset.chartType === "pie") renderPie(host, labels, values);
      else if (host.dataset.chartType === "line") renderLine(host, labels, values);
    } catch (error) {
      const message = document.createElement("p"); message.className = "empty"; message.textContent = "Chart data could not be displayed."; host.append(message);
    }
  });
})();
