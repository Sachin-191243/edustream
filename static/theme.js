function applyEduTheme(theme) {
  document.documentElement.classList.add("theme-transitioning");
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("edustream-theme", theme);
  
  // Update all elements toggling theme
  document.querySelectorAll("[data-theme-label]").forEach((label) => {
    label.textContent = theme === "dark" ? "Dark" : "Light";
  });

  setTimeout(() => {
    document.documentElement.classList.remove("theme-transitioning");
  }, 500);
}

function initEduTheme() {
  const saved = localStorage.getItem("edustream-theme") || "dark";
  applyEduTheme(saved);

  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const current = document.documentElement.dataset.theme || "dark";
      applyEduTheme(current === "dark" ? "light" : "dark");
    });
  });
}

document.addEventListener("DOMContentLoaded", initEduTheme);
