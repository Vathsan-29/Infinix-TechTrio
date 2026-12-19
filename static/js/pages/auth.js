/** Auth pages: Login, Register (with live password checklist), Email OTP Verification (6 boxes + paste + countdown), Forgot Password. */
import { post, get } from "../api.js";
import { t, getLang } from "../i18n.js";
import { state } from "../state.js";
import { $, $$, esc, ico, logoImg, toast, field, val, passwordFieldHtml, bindPasswordChecklist } from "../ui.js";

const BRAND = "Fund MyFuture";
const TAGLINE = "From Financial Hurdles to Future Builders.";
let resendTimer = null;

function stopResendTimer() {
  if (resendTimer) {
    clearInterval(resendTimer);
    resendTimer = null;
  }
}

function authShell(heading, sub, activeTab, formHtml) {
  document.title = `${heading} — ${BRAND}`;
  const showTabs = activeTab !== "verify";
  const tabsHtml = showTabs ? `
    <div class="tabs" role="tablist">
      <a href="#/login" role="tab" aria-selected="${activeTab === "login"}" class="${activeTab === "login" ? "on" : ""}">${esc(t("Sign in"))}</a>
      <a href="#/register" role="tab" aria-selected="${activeTab === "register"}" class="${activeTab === "register" ? "on" : ""}">${esc(t("Register"))}</a>
      <a href="#/forgot" role="tab" aria-selected="${activeTab === "forgot"}" class="${activeTab === "forgot" ? "on" : ""}">${esc(t("Forgot password"))}</a>
    </div>` : "";

  $("#app").innerHTML = `<div class="auth-wrap">
    <section class="auth-art">
      <div class="logo-card">${logoImg()}</div>
      <div class="glass">
        <h1>From Financial Hurdles<span>to Future Builders.</span></h1>
        <p>Build your profile once. ${BRAND} matches you with scholarships you qualify for, guides your required documents, and tracks every application until the decision.</p>
        <div class="pills"><span>Eligibility check</span><span>What-If simulator</span><span>Application tracking</span></div>
      </div>
      <p class="tag">${BRAND} &middot; Scholarship eligibility and application management</p>
    </section>
    <section class="auth-form">
      <div class="auth card">
        <div class="spread">
          <h2>${esc(heading)}</h2>
          <button type="button" class="btn sm" data-act="togglelang">${getLang() === "ta" ? "English" : "தமிழ்"}</button>
        </div>
        <p class="sub">${esc(sub)}</p>
        ${tabsHtml}
        ${formHtml}
      </div>
      <p class="auth-foot"><b>${BRAND}</b> &middot; ${TAGLINE}</p>
    </section>
  </div>`;
}

function showErr(id, msg) {
  const el = document.getElementById(id);
  if (!el) return;
  if (msg) {
    el.textContent = msg;
    el.classList.remove("hidden");
  } else {
    el.textContent = "";
    el.classList.add("hidden");
  }
}

export async function loadUser() {
  try {
    state.user = await get("/api/me");
  } catch {
    state.user = null;
  }
}

export function renderAuthPage(mode, onAuthed) {
  stopResendTimer();
  if (mode === "verify") return renderVerifyPage();
  if (mode === "forgot") return renderForgotPage();
  const isReg = mode === "register";

  authShell(
    isReg ? "Create your account" : "Welcome back",
    isReg ? "Start matching with scholarships in minutes." : "Sign in to see your matches and applications.",
    isReg ? "register" : "login",
    `<form id="authform" novalidate>
      ${isReg ? field("a_name", "Full name", "", "text", 'autocomplete="name"') : ""}
      ${field("a_email", "Email address", state.pendingVerifyEmail || "", "email", 'autocomplete="email"')}
      ${passwordFieldHtml("a_pw", "Password", { showChecklist: isReg, autocomplete: isReg ? "new-password" : "current-password" })}
      ${isReg ? passwordFieldHtml("a_pw2", "Confirm password", { showChecklist: false, autocomplete: "new-password" }) : ""}
      <div id="autherr" class="alert a-bad hidden mt-sm" role="alert"></div>
      <button type="submit" class="btn p btn-block mt-md">${isReg ? "Create account" : esc(t("Sign in"))}</button>
    </form>`
  );

  if (isReg) bindPasswordChecklist("a_pw");

  $("#authform").addEventListener("submit", async e => {
    e.preventDefault();
    showErr("autherr", "");
    const email = val("a_email");
    const pw = ($("#a_pw") || {}).value || "";
    try {
      if (isReg) {
        const pw2 = ($("#a_pw2") || {}).value || "";
        if (pw !== pw2) throw new Error("Passwords do not match");
        const res = await post("/api/register", { name: val("a_name"), email, password: pw });
        state.pendingVerifyEmail = res.email || email;
        toast("Verification code sent to your email.");
        location.hash = "#/verify";
        return;
      }
      await post("/api/login", { email, password: pw });
      await onAuthed();
    } catch (err) {
      if (err.data && err.data.code === "email_not_verified") {
        state.pendingVerifyEmail = err.data.email || email;
        toast("Please verify your email before signing in.", true);
        location.hash = "#/verify";
        return;
      }
      showErr("autherr", err.message);
    }
  });
}

function renderVerifyPage() {
  const email = state.pendingVerifyEmail || "";
  authShell(
    t("Verify email"),
    email ? `Enter the 6-digit code sent to ${email}.` : "Enter your email and 6-digit verification code.",
    "verify",
    `<form id="verifyForm" novalidate>
      <div id="v_email_row" class="${email ? "hidden" : ""}">
        ${field("v_email", "Email address", email, "email", 'autocomplete="email"')}
      </div>
      ${email ? `<div class="verify-email-bar"><span>${esc(email)}</span><button type="button" class="link-btn" id="v_edit_email">Edit email</button></div>` : ""}
      <label for="otp_0">6-digit verification code</label>
      <div class="otp-row" id="otp_boxes">
        ${[0, 1, 2, 3, 4, 5].map(i => `<input id="otp_${i}" class="otp-box" type="text" inputmode="numeric" maxlength="1" aria-label="Digit ${i + 1}" autocomplete="one-time-code">`).join("")}
      </div>
      <div id="verr" class="alert a-bad hidden mt-sm" role="alert"></div>
      <button type="submit" class="btn p btn-block mt-md">Verify &amp; continue</button>
      <div class="spread mt-sm">
        <button type="button" class="link-btn" id="v_resend">Resend code</button>
        <a href="#/login" class="muted">Back to sign in</a>
      </div>
    </form>`
  );

  const boxes = $$(".otp-box");
  const getCode = () => boxes.map(b => b.value.trim()).join("");

  boxes.forEach((box, idx) => {
    box.addEventListener("input", () => {
      box.value = box.value.replace(/\D/g, "").slice(0, 1);
      if (box.value && idx < boxes.length - 1) boxes[idx + 1].focus();
    });
    box.addEventListener("keydown", e => {
      if (e.key === "Backspace" && !box.value && idx > 0) {
        boxes[idx - 1].focus();
      }
    });
    box.addEventListener("paste", e => {
      const text = (e.clipboardData || window.clipboardData).getData("text").replace(/\D/g, "").slice(0, 6);
      if (!text) return;
      e.preventDefault();
      [...text].forEach((ch, i) => { if (boxes[i]) boxes[i].value = ch; });
      const next = Math.min(text.length, boxes.length - 1);
      boxes[next].focus();
    });
  });
  if (boxes[0]) boxes[0].focus();

  const editBtn = $("#v_edit_email");
  if (editBtn) {
    editBtn.addEventListener("click", () => {
      $("#v_email_row").classList.remove("hidden");
      editBtn.parentElement.classList.add("hidden");
      const inp = $("#v_email");
      if (inp) inp.focus();
    });
  }

  let cooldown = 60;
  const resendBtn = $("#v_resend");
  const startCooldown = secs => {
    stopResendTimer();
    cooldown = secs;
    resendBtn.disabled = true;
    resendBtn.textContent = `Resend code (${cooldown}s)`;
    resendTimer = setInterval(() => {
      cooldown -= 1;
      if (cooldown <= 0) {
        stopResendTimer();
        resendBtn.disabled = false;
        resendBtn.textContent = "Resend code";
      } else {
        resendBtn.textContent = `Resend code (${cooldown}s)`;
      }
    }, 1000);
  };
  startCooldown(60);

  resendBtn.addEventListener("click", async () => {
    showErr("verr", "");
    const targetEmail = val("v_email") || state.pendingVerifyEmail;
    if (!targetEmail) {
      showErr("verr", "Please enter your email address first.");
      return;
    }
    try {
      const res = await post("/api/verify-email/request", { email: targetEmail });
      state.pendingVerifyEmail = targetEmail;
      toast(res.message);
      startCooldown(res.cooldown_seconds || 60);
    } catch (err) {
      showErr("verr", err.message);
      if (err.data && err.data.retry_after) startCooldown(Math.min(err.data.retry_after, 120));
    }
  });

  $("#verifyForm").addEventListener("submit", async e => {
    e.preventDefault();
    showErr("verr", "");
    const targetEmail = val("v_email") || state.pendingVerifyEmail;
    const code = getCode();
    if (!targetEmail) return showErr("verr", "Email address is required.");
    if (code.length !== 6) return showErr("verr", "Enter all 6 digits of the verification code.");
    try {
      const res = await post("/api/verify-email/confirm", { email: targetEmail, code });
      stopResendTimer();
      state.pendingVerifyEmail = targetEmail;
      toast(res.message || "Email verified! Please sign in.");
      location.hash = "#/login";
    } catch (err) {
      showErr("verr", err.message);
    }
  });
}

function renderForgotPage() {
  authShell(
    t("Forgot password"),
    "Reset your password using a 6-digit recovery code sent to your email.",
    "forgot",
    `<form id="forgotReqForm" novalidate>
      ${field("f_email", "Registered email", "", "email", 'autocomplete="email"')}
      <div id="autherr" class="alert a-bad hidden mt-sm" role="alert"></div>
      <div id="f_sent_note" class="alert a-info hidden mt-sm" role="status"></div>
      <button type="submit" class="btn p btn-block mt-md">Send 6-digit reset code</button>
    </form>
    <form id="forgotResetForm" class="hidden form-divider mt-md" novalidate>
      ${field("f_code", "6-digit reset code", "", "text", 'inputmode="numeric" maxlength="6" autocomplete="one-time-code"')}
      ${passwordFieldHtml("f_pw", "New password", { showChecklist: true })}
      ${passwordFieldHtml("f_pw2", "Confirm new password", { showChecklist: false })}
      <div id="reseterr" class="alert a-bad hidden mt-sm" role="alert"></div>
      <button type="submit" class="btn ok btn-block mt-md">Reset password</button>
    </form>`
  );

  bindPasswordChecklist("f_pw");

  $("#forgotReqForm").addEventListener("submit", async e => {
    e.preventDefault();
    showErr("autherr", "");
    try {
      const res = await post("/api/forgot-password/request", { email: val("f_email") });
      const note = $("#f_sent_note");
      note.textContent = res.message;
      note.classList.remove("hidden");
      $("#forgotResetForm").classList.remove("hidden");
      toast(res.message);
    } catch (err) {
      showErr("autherr", err.message);
    }
  });

  $("#forgotResetForm").addEventListener("submit", async e => {
    e.preventDefault();
    showErr("reseterr", "");
    try {
      const pw = $("#f_pw").value;
      if (pw !== $("#f_pw2").value) throw new Error("Passwords do not match");
      await post("/api/forgot-password/reset", {
        email: val("f_email"), code: val("f_code"), new_password: pw,
      });
      toast("Password reset successful! Sign in with your new password.");
      location.hash = "#/login";
    } catch (err) {
      showErr("reseterr", err.message);
    }
  });
}

export function openChangePasswordModal() {
  import("../ui.js").then(({ openModal, closeModal }) => {
    openModal(`
      <div class="spread">
        <h2 id="modal-title">${ico("lock")} ${esc(t("Change password"))}</h2>
        <button type="button" class="btn sm" data-act="closemodal">${esc(t("Close"))}</button>
      </div>
      <form id="cpForm" novalidate>
        ${passwordFieldHtml("cp_cur", "Current password", { showChecklist: false, autocomplete: "current-password" })}
        ${passwordFieldHtml("cp_new", "New password", { showChecklist: true, autocomplete: "new-password" })}
        ${passwordFieldHtml("cp_cnf", "Confirm new password", { showChecklist: false, autocomplete: "new-password" })}
        <div id="cp_err" class="alert a-bad hidden mt-sm" role="alert"></div>
        <div class="row mt-md">
          <button type="submit" class="btn p">Update password</button>
          <button type="button" class="btn" data-act="closemodal">${esc(t("Cancel"))}</button>
        </div>
      </form>
    `, false, t("Change password"));
    bindPasswordChecklist("cp_new");
    $("#cpForm").addEventListener("submit", async e => {
      e.preventDefault();
      showErr("cp_err", "");
      try {
        await post("/api/change-password", {
          current_password: $("#cp_cur").value,
          new_password: $("#cp_new").value,
          confirm_password: $("#cp_cnf").value,
        });
        closeModal();
        toast("Password updated successfully");
      } catch (err) {
        showErr("cp_err", err.message);
      }
    });
  });
}
