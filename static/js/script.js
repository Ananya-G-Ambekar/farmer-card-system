/* ══════════════════════════════════════════════
   FRUIT Farmer Card System — script.js
══════════════════════════════════════════════ */

// ── Auto-dismiss flash messages ─────────────────
document.querySelectorAll(".flash-msg").forEach(el => {
  el.addEventListener("click", () => el.remove());
  setTimeout(() => el.style.animation = "slideIn .3s ease reverse", 3500);
  setTimeout(() => el.remove(), 3800);
});

// ── Photo upload zone preview ────────────────────
const zone    = document.querySelector(".photo-upload-zone");
const fileInp = document.getElementById("photo-input");
const preview = document.getElementById("upload-preview");

if (zone && fileInp) {
  zone.addEventListener("click", () => fileInp.click());

  zone.addEventListener("dragover", e => {
    e.preventDefault();
    zone.style.background = "#E8F5E9";
    zone.style.borderColor = "#4CAF50";
  });

  zone.addEventListener("dragleave", () => {
    zone.style.background = "";
    zone.style.borderColor = "";
  });

  zone.addEventListener("drop", e => {
    e.preventDefault();
    zone.style.background = "";
    zone.style.borderColor = "";
    const f = e.dataTransfer.files[0];
    if (f) {
      fileInp.files = e.dataTransfer.files;
      showPreview(f);
    }
  });

  fileInp.addEventListener("change", () => {
    const f = fileInp.files[0];
    if (f) showPreview(f);
  });

  function showPreview(file) {
    const reader = new FileReader();
    reader.onload = ev => {
      if (preview) {
        preview.src = ev.target.result;
        preview.style.display = "block";
      }
      // update zone text
      const zoneText = zone.querySelector(".zone-text");
      if (zoneText) zoneText.textContent = file.name;
    };
    reader.readAsDataURL(file);
  }
}

// ── Confirm delete ─────────────────────────────────
document.querySelectorAll(".delete-form").forEach(form => {
  form.addEventListener("submit", e => {
    e.preventDefault();
    if (confirm("Delete this farmer? This cannot be undone.")) form.submit();
  });
});

// ── Aadhaar validation (client-side hint) ────────────────
const aadhaarInput = document.getElementById("aadhaar");
if (aadhaarInput) {
  aadhaarInput.addEventListener("input", () => {
    aadhaarInput.value = aadhaarInput.value.replace(/\D/g, "").slice(0, 12);
    const fb = document.getElementById("aadhaar-feedback");
    if (fb) {
      if (aadhaarInput.value.length > 0 && aadhaarInput.value.length < 12) {
        fb.textContent = `${12 - aadhaarInput.value.length} more digit(s) needed`;
        fb.style.display = "block";
        aadhaarInput.classList.add("is-invalid");
      } else {
        fb.style.display = "none";
        aadhaarInput.classList.remove("is-invalid");
      }
    }
  });
}

// ── Phone validation (client-side hint) ──────────────
const phoneInput = document.getElementById("contact");
if (phoneInput) {
  phoneInput.addEventListener("input", () => {
    phoneInput.value = phoneInput.value.replace(/\D/g, "").slice(0, 10);
    const fb = document.getElementById("contact-feedback");
    if (fb) {
      if (phoneInput.value.length > 0 && phoneInput.value.length < 10) {
        fb.textContent = `${10 - phoneInput.value.length} more digit(s) needed`;
        fb.style.display = "block";
        phoneInput.classList.add("is-invalid");
      } else {
        fb.style.display = "none";
        phoneInput.classList.remove("is-invalid");
      }
    }
  });
}

// ── Inline card preview refresh on form change ──────
const cardForm = document.getElementById("farmer-form");
if (cardForm) {
  let debounceTimer;
  cardForm.querySelectorAll("input, select, textarea").forEach(el => {
    el.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(refreshCardPreview, 600);
    });
  });
}

function refreshCardPreview() {
  // Only works on the edit/view page where the image src is an API endpoint
  const frontImg = document.getElementById("front-preview-img");
  const backImg  = document.getElementById("back-preview-img");
  if (!frontImg || !backImg) return;
  const farmerId = frontImg.dataset.farmerId;
  if (!farmerId) return;
  // bust cache
  const ts = Date.now();
  frontImg.src = `/api/card-image/${farmerId}/front?t=${ts}`;
  backImg.src  = `/api/card-image/${farmerId}/back?t=${ts}`;
}

// ── Search form: submit on Enter in nav search ────────
const navSearch = document.getElementById("nav-search-input");
if (navSearch) {
  navSearch.addEventListener("keydown", e => {
    if (e.key === "Enter") {
      const q = navSearch.value.trim();
      if (q) window.location.href = `/search?q=${encodeURIComponent(q)}`;
    }
  });
}

// ── Print helper ─────────────────────────────────────
function triggerPrint() { window.print(); }
