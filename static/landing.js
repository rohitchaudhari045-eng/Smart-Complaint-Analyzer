/**
 * Smart Complaint Analyzer — Landing Page Client Logic (landing.js)
 * Handles interactive real-time classifier playground and FAQ accordion.
 */

document.addEventListener("DOMContentLoaded", () => {
  // 1. FAQ Accordion Toggle
  const faqButtons = document.querySelectorAll(".faq-question");
  faqButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = btn.closest(".faq-item");
      const isOpen = item.classList.contains("open");
      document.querySelectorAll(".faq-item").forEach((fi) => fi.classList.remove("open"));
      if (!isOpen) {
        item.classList.add("open");
      }
    });
  });

  // 2. Interactive AI Classifier Playground
  const textarea = document.getElementById("demoTextarea");
  const testBtn = document.getElementById("demoTestBtn");
  const chips = document.querySelectorAll(".demo-prompt-chips .chip");

  const catVal = document.getElementById("demoCategory");
  const prioBadge = document.getElementById("demoPriority");
  const deptVal = document.getElementById("demoDepartment");
  const confVal = document.getElementById("demoConfidence");
  const confFill = document.getElementById("demoConfidenceFill");
  const safetyAlert = document.getElementById("demoSafetyAlert");

  // Sample quick-fill buttons
  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const sampleText = chip.getAttribute("data-sample");
      if (textarea && sampleText) {
        textarea.value = sampleText;
        runLiveClassification(sampleText);
      }
    });
  });

  if (testBtn && textarea) {
    testBtn.addEventListener("click", () => {
      const text = textarea.value.trim();
      if (!text) {
        alert("Please enter a complaint description to test.");
        return;
      }
      runLiveClassification(text);
    });
  }

  async function runLiveClassification(text) {
    if (!text) return;
    if (testBtn) {
      testBtn.disabled = true;
      testBtn.textContent = "Analyzing...";
    }

    try {
      const response = await fetch("/api/classify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      if (!response.ok) throw new Error("Classification failed");
      const data = await response.json();

      // Update UI with results
      if (catVal) catVal.textContent = data.category || "Unassigned";
      if (deptVal) deptVal.textContent = data.department || "General Administration";
      if (confVal) confVal.textContent = `${data.confidence}%`;
      if (confFill) confFill.style.width = `${Math.min(data.confidence, 100)}%`;

      if (prioBadge) {
        prioBadge.textContent = data.priority;
        prioBadge.className = `badge badge-${(data.priority || "low").toLowerCase()}`;
      }

      if (safetyAlert) {
        if (data.safety_override) {
          safetyAlert.style.display = "block";
          safetyAlert.textContent = "Safety override triggered: critical keyword escalated priority.";
        } else {
          safetyAlert.style.display = "none";
        }
      }
    } catch (err) {
      console.warn("Classifier API unavailable, fallback client estimation:", err);
    } finally {
      if (testBtn) {
        testBtn.disabled = false;
        testBtn.textContent = "Classify with AI";
      }
    }
  }
});
