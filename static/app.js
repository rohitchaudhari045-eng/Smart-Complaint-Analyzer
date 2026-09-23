/**
 * Smart Complaint Analyzer — Main Application JavaScript
 * Handles: Dark Mode, Notifications, Live AI Triage, Animated Counters,
 *          Modals, FAQ, Dropzone, Navbar, Canvas Particles
 */

// ============================================================
//  1. DARK / LIGHT MODE
// ============================================================
(function initTheme() {
  const saved = localStorage.getItem("sca_theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
})();

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme");
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("sca_theme", next);
  document.querySelectorAll(".theme-toggle").forEach((btn) => {
    btn.innerHTML = next === "dark" ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const theme = document.documentElement.getAttribute("data-theme") || "light";
  document.querySelectorAll(".theme-toggle").forEach((btn) => {
    btn.innerHTML = theme === "dark" ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
    btn.addEventListener("click", toggleTheme);
  });
});


// ============================================================
//  2. FLASH MESSAGE AUTO-DISMISS
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".flash-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      const msg = btn.closest(".flash-msg");
      if (msg) { msg.style.opacity = "0"; setTimeout(() => msg.remove(), 300); }
    });
  });
  setTimeout(() => {
    document.querySelectorAll(".flash-msg").forEach((m) => {
      m.style.transition = "opacity 0.4s ease";
      m.style.opacity = "0";
      setTimeout(() => m.remove(), 400);
    });
  }, 6000);
});


// ============================================================
//  3. NAVBAR SCROLL EFFECT
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  const navbar = document.querySelector(".navbar");
  if (!navbar) return;
  const check = () => {
    if (window.scrollY > 50) navbar.classList.add("scrolled");
    else navbar.classList.remove("scrolled");
  };
  window.addEventListener("scroll", check);
  check();
});


// ============================================================
//  4. ANIMATED COUNTERS (Intersection Observer)
// ============================================================
function animateCounter(el, target, duration = 1800) {
  const start = performance.now();
  const isDecimal = target % 1 !== 0;

  function step(now) {
    const progress = Math.min((now - start) / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 4);
    const current = eased * target;
    el.textContent = isDecimal ? current.toFixed(1) : Math.floor(current).toLocaleString();
    if (progress < 1) requestAnimationFrame(step);
    else el.textContent = isDecimal ? target.toFixed(1) : target.toLocaleString();
  }
  requestAnimationFrame(step);
}

document.addEventListener("DOMContentLoaded", () => {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting && !entry.target.dataset.animated) {
        entry.target.dataset.animated = "1";
        const target = parseFloat(entry.target.dataset.target || entry.target.textContent.replace(/[^0-9.]/g, "") || 0);
        animateCounter(entry.target, target);
      }
    });
  }, { threshold: 0.4 });

  document.querySelectorAll("[data-counter]").forEach((el) => observer.observe(el));
});


// ============================================================
//  5. FAQ ACCORDION
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".faq-question").forEach((q) => {
    q.addEventListener("click", () => {
      const item = q.closest(".faq-item");
      const answer = item.querySelector(".faq-answer");
      const isActive = item.classList.contains("active");

      // Close all
      document.querySelectorAll(".faq-item").forEach((i) => {
        i.classList.remove("active");
        const a = i.querySelector(".faq-answer");
        if (a) a.style.maxHeight = "0";
      });

      // Open clicked
      if (!isActive) {
        item.classList.add("active");
        if (answer) answer.style.maxHeight = answer.scrollHeight + "px";
      }
    });
  });
});


// ============================================================
//  6. NOTIFICATION CENTER
// ============================================================
let notifPolling = null;

function initNotifications() {
  const btn = document.getElementById("notifBtn");
  const dropdown = document.getElementById("notifDropdown");
  if (!btn || !dropdown) return;

  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    dropdown.classList.toggle("visible");
    if (dropdown.classList.contains("visible")) {
      fetchNotifications();
      markNotifRead();
    }
  });

  document.addEventListener("click", (e) => {
    if (!btn.contains(e.target) && !dropdown.contains(e.target)) {
      dropdown.classList.remove("visible");
    }
  });

  // Poll every 45s
  notifPolling = setInterval(fetchNotificationsCount, 45000);
  fetchNotificationsCount();
}

async function fetchNotifications() {
  try {
    const res = await fetch("/api/notifications");
    const data = await res.json();
    renderNotifications(data.notifications || []);
    updateNotifBadge(data.unread_count || 0);
  } catch (e) {}
}

async function fetchNotificationsCount() {
  try {
    const res = await fetch("/api/notifications");
    const data = await res.json();
    updateNotifBadge(data.unread_count || 0);
  } catch (e) {}
}

async function markNotifRead() {
  try {
    await fetch("/api/notifications/read", { method: "POST" });
    updateNotifBadge(0);
  } catch (e) {}
}

function updateNotifBadge(count) {
  document.querySelectorAll(".notif-badge").forEach((b) => {
    b.textContent = count > 0 ? (count > 99 ? "99+" : count) : "";
    b.style.display = count > 0 ? "flex" : "none";
  });
}

function renderNotifications(items) {
  const list = document.getElementById("notifList");
  if (!list) return;
  if (!items.length) {
    list.innerHTML = '<div class="notif-empty"><i class="fas fa-bell-slash" style="font-size:1.8rem;margin-bottom:8px;display:block;"></i>No new notifications</div>';
    return;
  }
  list.innerHTML = items.slice(0, 6).map((n) => `
    <div class="notif-item ${n.is_read ? '' : 'unread'}">
      <div class="notif-title">${escHtml(n.title)}</div>
      <div class="notif-msg">${escHtml(n.message.slice(0, 80))}${n.message.length > 80 ? '…' : ''}</div>
      <div class="notif-time"><i class="fas fa-clock"></i> ${formatAge(n.created_at)}</div>
    </div>
  `).join("");
}

document.addEventListener("DOMContentLoaded", initNotifications);


// ============================================================
//  7. LIVE AI TRIAGE (Complaint Input → Real-Time Classification)
// ============================================================
let aiDebounceTimer = null;

function initLiveAITriage() {
  const textarea = document.getElementById("complaint_text");
  const resultPanel = document.getElementById("aiResultPanel");
  if (!textarea || !resultPanel) return;

  textarea.addEventListener("input", () => {
    clearTimeout(aiDebounceTimer);
    const text = textarea.value.trim();
    if (text.length < 20) {
      resultPanel.style.display = "none";
      return;
    }
    aiDebounceTimer = setTimeout(() => fetchAIClassification(text), 550);
  });
}

async function fetchAIClassification(text) {
  const panel = document.getElementById("aiResultPanel");
  if (!panel) return;

  panel.style.display = "block";
  panel.innerHTML = `
    <div class="ai-result-card" style="display:flex;align-items:center;gap:12px;justify-content:center;padding:18px;">
      <div class="spinner"></div>
      <span style="color:rgba(255,255,255,0.6);font-size:0.85rem;">AI engine classifying…</span>
    </div>`;

  try {
    const res = await fetch("/api/classify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await res.json();
    if (data.status === "ok") renderAIResult(data);
  } catch (e) {
    panel.innerHTML = '';
    panel.style.display = "none";
  }
}

function renderAIResult(data) {
  const panel = document.getElementById("aiResultPanel");
  if (!panel) return;

  const pColor = { High: "#EF4444", Medium: "#F59E0B", Low: "#10B981" };
  const pBg = { High: "rgba(239,68,68,0.12)", Medium: "rgba(245,158,11,0.12)", Low: "rgba(16,185,129,0.12)" };
  const conf = data.confidence || 0;
  const keywords = (data.keywords || []).slice(0, 5);

  panel.style.display = "block";
  panel.innerHTML = `
    <div class="ai-result-card">
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:16px;">
        <i class="fas fa-robot" style="color:var(--gold);"></i>
        <span style="color:rgba(255,255,255,0.7);font-size:0.75rem;text-transform:uppercase;letter-spacing:0.06em;">AI Triage Classification</span>
        <span style="margin-left:auto;" class="live-badge"><span class="dot"></span>Live</span>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;margin-bottom:14px;">
        <div>
          <div class="label">Category</div>
          <div class="value gold" style="font-size:1rem;">${escHtml(data.category)}</div>
        </div>
        <div>
          <div class="label">Priority</div>
          <div class="value" style="color:${pColor[data.priority] || '#fff'};font-size:1rem;">${data.priority}</div>
        </div>
        <div>
          <div class="label">Confidence</div>
          <div class="value gold" style="font-size:1rem;">${conf}%</div>
        </div>
      </div>
      <div style="margin-bottom:10px;">
        <div class="ai-confidence-bar"><div class="ai-confidence-fill" style="width:${conf}%"></div></div>
      </div>
      <div style="margin-bottom:12px;">
        <div class="label" style="margin-bottom:6px;">Assigned Department</div>
        <div class="value" style="font-size:0.85rem;">${escHtml(data.department)}</div>
      </div>
      <div style="margin-bottom:12px;">
        <div class="label" style="margin-bottom:6px;">Key Terms Detected</div>
        <div class="ai-tags">${keywords.map(k => `<span class="ai-tag"><i class="fas fa-tag" style="font-size:0.65rem;"></i>${escHtml(k)}</span>`).join("")}</div>
      </div>
      ${data.safety_override ? `<div style="background:rgba(239,68,68,0.15);border:1px solid rgba(239,68,68,0.3);border-radius:8px;padding:10px 12px;font-size:0.78rem;color:#FCA5A5;"><i class="fas fa-shield-alt"></i> <strong>Safety Override Active</strong> — This case will be escalated immediately to Campus Security & Safety Cell.</div>` : ''}
      <div style="margin-top:12px;padding-top:12px;border-top:1px solid rgba(255,255,255,0.07);font-size:0.75rem;color:rgba(255,255,255,0.4);">
        Estimated SLA: ${data.estimated_days} day(s) | ${escHtml(data.estimated_resolution)}
      </div>
    </div>`;

  // Update hidden form fields if they exist
  const catField = document.getElementById("ai_category");
  const prioField = document.getElementById("ai_priority");
  const deptField = document.getElementById("ai_department");
  if (catField) catField.value = data.category;
  if (prioField) prioField.value = data.priority;
  if (deptField) deptField.value = data.department;
}

document.addEventListener("DOMContentLoaded", initLiveAITriage);


// ============================================================
//  8. SIDEBAR TOGGLE (Mobile)
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  const toggleBtn = document.getElementById("sidebarToggle");
  const sidebar = document.querySelector(".sidebar");
  const overlay = document.querySelector(".sidebar-overlay");

  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      if (overlay) overlay.classList.toggle("visible");
    });
  }

  if (overlay) {
    overlay.addEventListener("click", () => {
      sidebar.classList.remove("open");
      overlay.classList.remove("visible");
    });
  }
});


// ============================================================
//  9. TAB SYSTEM
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-tab-target]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tabTarget;
      const container = btn.closest("[data-tabs-container]") || document;

      container.querySelectorAll("[data-tab-target]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");

      const panels = container.querySelectorAll("[data-tab]");
      panels.forEach((p) => {
        p.classList.toggle("active", p.dataset.tab === target);
      });
    });
  });
});


// ============================================================
//  10. MODAL SYSTEM
// ============================================================
function openModal(id) {
  const overlay = document.getElementById(id);
  if (overlay) {
    overlay.classList.add("visible");
    document.body.style.overflow = "hidden";
  }
}

function closeModal(id) {
  const overlay = document.getElementById(id);
  if (overlay) {
    overlay.classList.remove("visible");
    document.body.style.overflow = "";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-modal-open]").forEach((btn) => {
    btn.addEventListener("click", () => openModal(btn.dataset.modalOpen));
  });
  document.querySelectorAll("[data-modal-close]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.modalClose));
  });
  document.querySelectorAll(".modal-overlay").forEach((overlay) => {
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) closeModal(overlay.id);
    });
  });
});


// ============================================================
//  11. ATTACHMENT DROPZONE
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  const dz = document.getElementById("dropzone");
  const fileInput = document.getElementById("attachment");
  const dzText = document.getElementById("dzText");

  if (!dz || !fileInput) return;

  dz.addEventListener("click", () => fileInput.click());
  dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    const file = e.dataTransfer.files[0];
    if (file) { fileInput.files = e.dataTransfer.files; updateDzText(file); }
  });

  fileInput.addEventListener("change", () => {
    if (fileInput.files[0]) updateDzText(fileInput.files[0]);
  });

  function updateDzText(file) {
    if (dzText) {
      const icon = '<i class="fas fa-check-circle" style="color:#10B981;"></i>';
      dzText.innerHTML = `${icon} <strong>${escHtml(file.name)}</strong> <span style="color:var(--text-muted);">(${(file.size / 1024).toFixed(1)} KB)</span>`;
    }
  }
});


// ============================================================
//  12. CANVAS PARTICLE ANIMATION (Login Page)
// ============================================================
function initParticleCanvas(canvasId) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  let W = canvas.parentElement.offsetWidth;
  let H = canvas.parentElement.offsetHeight;
  canvas.width = W;
  canvas.height = H;

  const particles = Array.from({ length: 60 }, () => ({
    x: Math.random() * W,
    y: Math.random() * H,
    r: Math.random() * 2 + 0.5,
    vx: (Math.random() - 0.5) * 0.4,
    vy: (Math.random() - 0.5) * 0.4,
    a: Math.random() * 0.5 + 0.2,
  }));

  function draw() {
    ctx.clearRect(0, 0, W, H);
    particles.forEach((p) => {
      p.x += p.vx;
      p.y += p.vy;
      if (p.x < 0 || p.x > W) p.vx *= -1;
      if (p.y < 0 || p.y > H) p.vy *= -1;

      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(244,196,48,${p.a})`;
      ctx.fill();
    });

    // Connect nearby particles
    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const dx = particles[i].x - particles[j].x;
        const dy = particles[i].y - particles[j].y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 100) {
          ctx.beginPath();
          ctx.moveTo(particles[i].x, particles[i].y);
          ctx.lineTo(particles[j].x, particles[j].y);
          ctx.strokeStyle = `rgba(244,196,48,${0.06 * (1 - dist / 100)})`;
          ctx.lineWidth = 0.8;
          ctx.stroke();
        }
      }
    }

    requestAnimationFrame(draw);
  }

  draw();
  window.addEventListener("resize", () => {
    W = canvas.parentElement.offsetWidth;
    H = canvas.parentElement.offsetHeight;
    canvas.width = W;
    canvas.height = H;
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initParticleCanvas("authCanvas");
});


function togglePassword(inputId, btn) {
  const input = typeof inputId === "string" ? document.getElementById(inputId) : inputId;
  if (!input) return;
  const isPass = input.type === "password";
  input.type = isPass ? "text" : "password";
  if (btn) {
    const icon = btn.querySelector("i");
    if (icon) {
      icon.className = isPass ? "fas fa-eye-slash" : "fas fa-eye";
    } else {
      btn.textContent = isPass ? "🙈" : "👁️";
    }
  }
}
window.togglePassword = togglePassword;

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".eye-toggle").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.target;
      const input = targetId ? document.getElementById(targetId) : btn.previousElementSibling;
      togglePassword(input, btn);
    });
  });
});


// ============================================================
//  14. PASSWORD STRENGTH METER
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  const pwInput = document.getElementById("password");
  const fill = document.getElementById("strengthFill");
  const label = document.getElementById("strengthLabel");
  if (!pwInput || !fill) return;

  pwInput.addEventListener("input", () => {
    const val = pwInput.value;
    let strength = 0;
    if (val.length >= 8) strength++;
    if (/[A-Z]/.test(val)) strength++;
    if (/[0-9]/.test(val)) strength++;
    if (/[^A-Za-z0-9]/.test(val)) strength++;

    fill.className = "strength-fill";
    if (label) label.className = "strength-label";
    if (val.length === 0) { fill.style.width = "0"; return; }
    if (strength <= 1) {
      fill.classList.add("weak"); fill.style.width = "30%";
      if (label) { label.classList.add("weak"); label.textContent = "Weak password"; }
    } else if (strength <= 2) {
      fill.classList.add("fair"); fill.style.width = "60%";
      if (label) { label.classList.add("fair"); label.textContent = "Fair password"; }
    } else {
      fill.classList.add("strong"); fill.style.width = "100%";
      if (label) { label.classList.add("strong"); label.textContent = "Strong password"; }
    }
  });
});


// ============================================================
//  15. SEARCH FILTERING (Client-Side Instant Search)
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  const searchInput = document.getElementById("clientSearch");
  if (!searchInput) return;

  const target = searchInput.dataset.searchTarget || ".searchable-row";

  searchInput.addEventListener("input", () => {
    const q = searchInput.value.toLowerCase().trim();
    document.querySelectorAll(target).forEach((row) => {
      const text = row.textContent.toLowerCase();
      row.style.display = !q || text.includes(q) ? "" : "none";
    });
  });
});


// ============================================================
//  16. TICKET TRACK MODAL TRIGGER
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  const tracked = document.getElementById("trackedData");
  if (tracked) {
    const data = JSON.parse(tracked.textContent || "null");
    if (data) {
      setTimeout(() => openModal("trackModal"), 200);
    }
  }

  const aiData = document.getElementById("aiTicketData");
  if (aiData) {
    const data = JSON.parse(aiData.textContent || "null");
    if (data && data.ticket_id) {
      setTimeout(() => openModal("submitSuccessModal"), 300);
    }
  }
});


// ============================================================
//  17. TOAST NOTIFICATION
// ============================================================
function showToast(message, type = "info", duration = 4000) {
  let stack = document.querySelector(".toast-stack");
  if (!stack) {
    stack = document.createElement("div");
    stack.className = "toast-stack";
    document.body.appendChild(stack);
  }

  const iconMap = { success: "check-circle", error: "times-circle", info: "info-circle", warning: "exclamation-triangle" };
  const colorMap = { success: "#10B981", error: "#EF4444", info: "var(--gold)", warning: "#F59E0B" };

  const toast = document.createElement("div");
  toast.className = "toast-item";
  toast.innerHTML = `
    <i class="fas fa-${iconMap[type]}" style="color:${colorMap[type]};font-size:1rem;flex-shrink:0;"></i>
    <span style="flex:1;font-size:0.875rem;">${escHtml(message)}</span>
    <button onclick="this.parentElement.remove()" style="background:none;border:none;cursor:pointer;color:var(--text-muted);margin-left:8px;font-size:0.85rem;">✕</button>
  `;
  stack.appendChild(toast);
  setTimeout(() => { toast.style.opacity = "0"; toast.style.transform = "translateX(20px)"; setTimeout(() => toast.remove(), 300); }, duration);
}


// ============================================================
//  18. ROLE TABS (Login Page)
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".role-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".role-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");

      const role = tab.dataset.role;
      const rolePrefInput = document.getElementById("role_pref");
      if (rolePrefInput) rolePrefInput.value = role;

      // Update heading
      const heading = document.getElementById("authHeading");
      if (heading) {
        heading.textContent = role === "admin" ? "Admin Login" : "Student Login";
      }
    });
  });

  // If URL has role=admin param
  const params = new URLSearchParams(window.location.search);
  if (params.get("role") === "admin") {
    const adminTab = document.querySelector('[data-role="admin"]');
    if (adminTab) adminTab.click();
  }
});


// ============================================================
//  19. AOS INIT (Scroll Animations)
// ============================================================
document.addEventListener("DOMContentLoaded", () => {
  if (typeof AOS !== "undefined") {
    AOS.init({ duration: 700, once: true, easing: "ease-out-quart", offset: 60 });
  }
});


// ============================================================
//  20. UTILITY HELPERS
// ============================================================
function escHtml(str) {
  if (!str) return "";
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function formatAge(dateStr) {
  if (!dateStr) return "";
  const date = new Date(dateStr.replace(" ", "T"));
  const diff = (Date.now() - date.getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}
