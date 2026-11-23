// Login, sign-up and forgot-password pages: live checks, password eye, strength meter, lock countdown.
// These checks are only a convenience. The server checks everything again.
(() => {
  const rules = {
    student_id: v => !v ? "Student ID is required" : !/^[A-Za-z0-9-]{4,20}$/.test(v) ? "Use 4 to 20 letters, numbers or dashes" : "",
    name: v => !v ? "Full name is required" : v.length < 2 ? "Enter your full name" : "",
    email: v => !v ? "Email is required" : !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) ? "Enter a valid email, like name@csucc.edu.ph" : "",
    section: v => v ? "" : "Program or grade is required",
    password: v => !v ? "Password is required" : v.length < 8 ? "Use at least 8 characters" : !/[a-zA-Z]/.test(v) || !/\d/.test(v) ? "Include at least one letter and one number" : "",
    security_question: v => v ? "" : "Choose a security question",
    security_answer: v => !v ? "Answer is required" : v.length < 2 ? "Answer is too short" : "",
  };
  rules.new_password = rules.password;
  const labels = ["", "Weak", "Fair", "Good", "Strong"];

  const setError = (el, message) => {
    const group = el.closest(".input-group");
    group.querySelector(".error-msg").textContent = message;
    group.classList.toggle("invalid", !!message);
    group.classList.toggle("valid", !message && el.value !== "");
    return !message;
  };

  const check = (form, el) => {
    const v = el.type === "password" ? el.value : el.value.trim();
    if (form.dataset.mode === "login") return setError(el, v ? "" : el.name === "password" ? "Enter your password" : "Enter your ID or email");
    if (el.name === "confirm") {
      const original = (form.elements.new_password || form.elements.password).value;
      return setError(el, !v ? "Please confirm your password" : v !== original ? "Passwords do not match" : "");
    }
    return setError(el, rules[el.name] ? rules[el.name](v) : "");
  };

  const score = v => {
    let s = 0;
    if (v.length >= 8) s++;
    if (/[a-z]/.test(v) && /[A-Z]/.test(v)) s++;
    if (/\d/.test(v)) s++;
    if (/[^a-zA-Z0-9]/.test(v) || v.length >= 12) s++;
    return Math.max(s, v ? 1 : 0);
  };

  document.querySelectorAll("form.auth-form").forEach(form => {
    const fields = Array.from(form.elements).filter(el => el.name && (el.tagName === "INPUT" || el.tagName === "SELECT"));

    fields.forEach(el => {
      el.addEventListener(el.tagName === "SELECT" ? "change" : "blur", () => check(form, el));
      el.addEventListener("input", () => {
        if (el.closest(".input-group").classList.contains("invalid")) check(form, el);
        if (el.name === "password" || el.name === "new_password") {
          const meter = form.querySelector(".strength");
          if (meter) {
            const level = score(el.value);
            meter.classList.toggle("show", !!el.value);
            meter.dataset.level = level;
            meter.querySelector("em").textContent = labels[level];
          }
          if (form.elements.confirm && form.elements.confirm.value) check(form, form.elements.confirm);
        }
      });
    });

    form.querySelectorAll(".eye").forEach(btn => btn.addEventListener("click", () => {
      const input = btn.parentElement.querySelector("input");
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.querySelector("i").className = show ? "bx bx-hide" : "bx bx-show";
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      input.focus();
    }));

    form.addEventListener("submit", e => {
      const bad = fields.filter(el => !check(form, el));
      if (bad.length) { e.preventDefault(); bad[0].focus(); }
    });

    // locked account: disable the button and count down
    let left = Number(form.dataset.lock || 0);
    const note = form.querySelector(".lock-note"), button = form.querySelector(".submit-btn");
    if (left > 0 && note && button) {
      const spot = note.querySelector("[data-countdown]");
      const text = s => { const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return h ? `${h} h ${m} min` : m ? `${m} min ${s % 60} s` : `${s} s`; };
      button.disabled = true;
      const timer = setInterval(() => {
        left--;
        if (left <= 0) { clearInterval(timer); note.hidden = true; button.disabled = false; return; }
        spot.textContent = text(left);
      }, 1000);
    }
  });
})();
