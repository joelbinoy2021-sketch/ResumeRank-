/* ==========================================================================
   ResumeRank – Client-side UI Helpers
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  // Topbar Back & Forward navigation buttons (stays inside logged-in workspace)
  const backBtn = document.getElementById("rrBackBtn");
  const forwardBtn = document.getElementById("rrForwardBtn");

  if (backBtn && forwardBtn) {
    const publicPaths = new Set(["/", "/login", "/register", "/logout"]);
    const currentUrl = window.location.pathname + window.location.search;
    const isWorkspacePage = !publicPaths.has(window.location.pathname);

    if (isWorkspacePage) {
      const STACK_KEY = "rr_ws_nav_stack";
      const INDEX_KEY = "rr_ws_nav_index";
      const FLAG_KEY = "rr_ws_nav_action";

      let stack = [];
      let idx = -1;
      try {
        stack = JSON.parse(sessionStorage.getItem(STACK_KEY) || "[]");
        idx = parseInt(sessionStorage.getItem(INDEX_KEY) || "-1", 10);
      } catch (_e) {
        stack = [];
        idx = -1;
      }

      const pendingAction = sessionStorage.getItem(FLAG_KEY);
      sessionStorage.removeItem(FLAG_KEY);

      if (pendingAction === "back" && idx > 0) {
        idx -= 1;
      } else if (pendingAction === "forward" && idx < stack.length - 1) {
        idx += 1;
      } else if (stack[idx] !== currentUrl) {
        // Trim forward history when navigating to a new page naturally
        stack = stack.slice(0, idx + 1);
        // Never allow duplicate consecutive entries
        if (stack[stack.length - 1] !== currentUrl) {
          stack.push(currentUrl);
        }
        idx = stack.length - 1;
      }

      // Keep history stack compact
      if (stack.length > 30) {
        const overflow = stack.length - 30;
        stack = stack.slice(overflow);
        idx = Math.max(0, idx - overflow);
      }

      sessionStorage.setItem(STACK_KEY, JSON.stringify(stack));
      sessionStorage.setItem(INDEX_KEY, String(idx));

      // Visually disable arrows when at the edge of workspace history
      backBtn.disabled = idx <= 0;
      forwardBtn.disabled = idx >= stack.length - 1;

      backBtn.addEventListener("click", () => {
        if (idx > 0) {
          sessionStorage.setItem(FLAG_KEY, "back");
          window.location.href = stack[idx - 1];
        }
      });

      forwardBtn.addEventListener("click", () => {
        if (idx < stack.length - 1) {
          sessionStorage.setItem(FLAG_KEY, "forward");
          window.location.href = stack[idx + 1];
        }
      });

      // Reset workspace navigation stack on logout
      document.querySelectorAll('a[href="/logout"]').forEach((link) => {
        link.addEventListener("click", () => {
          sessionStorage.removeItem(STACK_KEY);
          sessionStorage.removeItem(INDEX_KEY);
          sessionStorage.removeItem(FLAG_KEY);
        });
      });
    }
  }

  // Mobile sidebar drawer toggle
  const sidebar = document.getElementById("rrSidebar");
  const backdrop = document.getElementById("rrSidebarBackdrop");
  const toggleBtn = document.getElementById("rrSidebarToggle");

  if (toggleBtn && sidebar && backdrop) {
    const closeSidebar = () => {
      sidebar.classList.remove("open");
      backdrop.classList.remove("show");
    };
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("show");
    });
    backdrop.addEventListener("click", closeSidebar);
  }

  // Enhanced drag-and-drop PDF upload dropzone
  const dropzone = document.getElementById("rrDropzone");
  const fileInput = document.getElementById("resume_file");
  const fileLabel = document.getElementById("rrSelectedFile");

  if (dropzone && fileInput) {
    const updateLabel = (file) => {
      if (!fileLabel) return;
      if (file) {
        const sizeKB = (file.size / 1024).toFixed(1);
        fileLabel.innerHTML = `<i class="bi bi-file-earmark-pdf-fill text-danger me-1"></i> <strong>${escapeHtml(file.name)}</strong> <span class="text-muted">(${sizeKB} KB)</span>`;
        fileLabel.classList.remove("d-none");
      } else {
        fileLabel.classList.add("d-none");
      }
    };

    dropzone.addEventListener("click", () => fileInput.click());

    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      });
    });

    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
      });
    });

    dropzone.addEventListener("drop", (e) => {
      if (e.dataTransfer && e.dataTransfer.files.length > 0) {
        fileInput.files = e.dataTransfer.files;
        updateLabel(e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener("change", () => {
      updateLabel(fileInput.files[0]);
    });
  }

  // Subtle loading state on form submit buttons marked with data-loading
  document.querySelectorAll("form[data-loading]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector('button[type="submit"]');
      if (btn && !btn.disabled) {
        btn.disabled = true;
        const text = form.getAttribute("data-loading") || "Processing...";
        btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status"></span>${escapeHtml(text)}`;
      }
    });
  });

  // Auto-dismiss non-warning flash alerts after 6 seconds
  document.querySelectorAll(".alert.auto-dismiss").forEach((alert) => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      bsAlert.close();
    }, 6000);
  });

  // =========================================================================
  // Cursor-Responsive Ambient Glow, Glass Specular Sheen & Subtle 3D Tilt
  // =========================================================================
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isTouchDevice = window.matchMedia("(pointer: coarse)").matches;

  if (!prefersReducedMotion && !isTouchDevice) {
    const root = document.documentElement;
    let targetX = window.innerWidth * 0.5;
    let targetY = window.innerHeight * 0.3;
    let currentX = targetX;
    let currentY = targetY;
    let rafId = null;

    // Smooth inertia follow for the ambient background glow
    const animateGlow = () => {
      currentX += (targetX - currentX) * 0.11;
      currentY += (targetY - currentY) * 0.11;
      root.style.setProperty("--cursor-x", `${currentX.toFixed(1)}px`);
      root.style.setProperty("--cursor-y", `${currentY.toFixed(1)}px`);

      if (Math.abs(targetX - currentX) > 0.4 || Math.abs(targetY - currentY) > 0.4) {
        rafId = requestAnimationFrame(animateGlow);
      } else {
        rafId = null;
      }
    };

    window.addEventListener(
      "pointermove",
      (e) => {
        targetX = e.clientX;
        targetY = e.clientY;
        if (!rafId) rafId = requestAnimationFrame(animateGlow);
      },
      { passive: true }
    );

    // Specular light sheen tracking inside every .rr-card
    document.querySelectorAll(".rr-card").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        card.style.setProperty("--mx", `${x.toFixed(1)}px`);
        card.style.setProperty("--my", `${y.toFixed(1)}px`);
      });
    });

    // Subtle Apple-like perspective tilt on interactive hover cards & hero preview
    document.querySelectorAll(".rr-card-hover, .rr-hero-mock").forEach((el) => {
      const maxTilt = el.classList.contains("rr-hero-mock") ? 5 : 3.2;

      el.addEventListener("pointermove", (e) => {
        const rect = el.getBoundingClientRect();
        const px = (e.clientX - rect.left) / rect.width;
        const py = (e.clientY - rect.top) / rect.height;
        const rotateY = (px - 0.5) * maxTilt * 2;
        const rotateX = (0.5 - py) * maxTilt * 2;
        el.style.transform = `perspective(900px) rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) translateY(-3px)`;
      });

      el.addEventListener("pointerleave", () => {
        el.style.transform = "";
      });
    });

    // Subtle magnetic hover pull on primary CTAs
    document.querySelectorAll(".btn-rr-primary").forEach((btn) => {
      btn.addEventListener("pointermove", (e) => {
        const rect = btn.getBoundingClientRect();
        const dx = (e.clientX - (rect.left + rect.width / 2)) * 0.14;
        const dy = (e.clientY - (rect.top + rect.height / 2)) * 0.14;
        btn.style.transform = `translate(${dx.toFixed(1)}px, ${(dy - 1).toFixed(1)}px)`;
      });

      btn.addEventListener("pointerleave", () => {
        btn.style.transform = "";
      });
    });
  }
});

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
