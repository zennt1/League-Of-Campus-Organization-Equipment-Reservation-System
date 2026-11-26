// Confirm before destructive actions
document.querySelectorAll("[data-confirm]").forEach(b =>
  b.addEventListener("click", e => { if (!confirm(b.dataset.confirm)) e.preventDefault(); }));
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
      const clockMatch = data.now.match(/T?(\d{2}):(\d{2})/);
      if (clockMatch) {
        const hour24 = Number(clockMatch[1]), minute = clockMatch[2];
        const hour12 = hour24 % 12 || 12;
        document.getElementById("live-clock").textContent =
          `Updated ${hour12}:${minute} ${hour24 >= 12 ? "PM" : "AM"}`;
      } else {
        document.getElementById("live-clock").textContent = "Updated recently";
      }
      drawCalendar();
    } catch (error) { document.getElementById("live-clock").textContent = "reconnecting…"; }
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
      if (button.dataset.itemImage) { photo.src = button.dataset.itemImage; photo.hidden = false; photoPlaceholder.hidden = true; }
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
      if (button.dataset.image) { photo.src = button.dataset.image; photo.hidden = false; photoPlaceholder.hidden = true; removePhoto.hidden = false; }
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
      if (button.dataset.itemImage) { reservationPhoto.src = button.dataset.itemImage; reservationPhoto.hidden = false; reservationPhotoPlaceholder.hidden = true; }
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
