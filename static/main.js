/**
 * Smart Complaint Analyzer — Shared Platform Client Logic (main.js)
 * Flash dismissals, demo account helpers, and notification center.
 */

document.addEventListener("DOMContentLoaded", () => {
  // 1. Auto-dismiss flash messages
  const flashes = document.querySelectorAll(".flash");
  flashes.forEach((flash) => {
    // Add close button if not present
    if (!flash.querySelector(".flash-close")) {
      const closeBtn = document.createElement("button");
      closeBtn.className = "flash-close";
      closeBtn.innerHTML = "&times;";
      closeBtn.style.cssText = "float:right; background:none; border:none; cursor:pointer; font-size:18px; line-height:1; color:inherit; opacity:0.6;";
      closeBtn.onclick = () => flash.remove();
      flash.prepend(closeBtn);
    }

    setTimeout(() => {
      flash.style.transition = "opacity 0.5s ease, transform 0.5s ease";
      flash.style.opacity = "0";
      flash.style.transform = "translateY(-6px)";
      setTimeout(() => flash.remove(), 500);
    }, 6000);
  });

  // 2. Demo Account Fillers for Login
  const demoStudentBtn = document.getElementById("demoStudentBtn");
  const demoAdminBtn = document.getElementById("demoAdminBtn");
  const emailInput = document.getElementById("emailInput") || document.querySelector("input[name='email']");
  const passwordInput = document.getElementById("passwordInput") || document.querySelector("input[name='password']");

  if (demoStudentBtn && emailInput && passwordInput) {
    demoStudentBtn.addEventListener("click", () => {
      emailInput.value = "student@college.edu";
      passwordInput.value = "StudentPassword@123";
      emailInput.focus();
    });
  }

  if (demoAdminBtn && emailInput && passwordInput) {
    demoAdminBtn.addEventListener("click", () => {
      emailInput.value = "admin@college.edu";
      passwordInput.value = "AdminPassword@123";
      emailInput.focus();
    });
  }

  // 3. Notification Center Dropdown & Read Handler
  const notifBell = document.getElementById("notifBell");
  const notifDropdown = document.getElementById("notifDropdown");
  const markReadBtn = document.getElementById("markNotifsReadBtn");
  const notifBadge = document.getElementById("notifBadge");

  if (notifBell && notifDropdown) {
    notifBell.addEventListener("click", (e) => {
      e.stopPropagation();
      notifDropdown.classList.toggle("show");
    });

    document.addEventListener("click", (e) => {
      if (!notifDropdown.contains(e.target) && e.target !== notifBell) {
        notifDropdown.classList.remove("show");
      }
    });
  }

  if (markReadBtn) {
    markReadBtn.addEventListener("click", async () => {
      try {
        const res = await fetch("/api/notifications/read", { method: "POST" });
        if (res.ok) {
          if (notifBadge) notifBadge.style.display = "none";
          document.querySelectorAll(".notif-item.unread").forEach((item) => {
            item.classList.remove("unread");
          });
        }
      } catch (err) {
        console.error("Failed to mark notifications read:", err);
      }
    });
  }
});
