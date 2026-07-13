// EduStream Administration Console Script
const adminState = {
  subjects: [],
  quizzes: [],
  authenticated: false
};

// DOM elements cache
const loginPanel = document.querySelector("#loginPanel");
const dashboardPanel = document.querySelector("#dashboardPanel");
const loginForm = document.querySelector("#loginForm");
const subjectForm = document.querySelector("#subjectForm");
const videoForm = document.querySelector("#videoForm");
const paperForm = document.querySelector("#paperForm");
const logoutButton = document.querySelector("#logoutButton");
const adminLibrary = document.querySelector("#adminLibrary");

// Extra controls elements
const createQuizForm = document.querySelector("#createQuizForm");
const addQuestionForm = document.querySelector("#addQuestionForm");
const announcementForm = document.querySelector("#announcementForm");
const targetQuizId = document.querySelector("#targetQuizId");

// Analytics counters
const analyticsTotalStudents = document.querySelector("#analyticsTotalStudents");
const analyticsTotalEnrollments = document.querySelector("#analyticsTotalEnrollments");
const analyticsTotalCompletions = document.querySelector("#analyticsTotalCompletions");
const analyticsTotalResources = document.querySelector("#analyticsTotalResources");

// Upload Progress Indicators
const videoUploadProgressWrapper = document.querySelector("#videoUploadProgressWrapper");
const videoSubmitBtn = document.querySelector("#videoSubmitBtn");
const paperUploadProgressWrapper = document.querySelector("#paperUploadProgressWrapper");
const paperSubmitBtn = document.querySelector("#paperSubmitBtn");

// Drag-Drop Zone elements
const videoDropzone = document.querySelector("#videoDropzone");
const videoDropzoneText = document.querySelector("#videoDropzoneText");
const videoFile = document.querySelector("#videoFile");

const paperDropzone = document.querySelector("#paperDropzone");
const paperDropzoneText = document.querySelector("#paperDropzoneText");
const paperFile = document.querySelector("#paperFile");

const toastContainer = document.querySelector("#toastContainer");

// ----------------------------------------------------
// UI Alerts & Drag-Drop Handling
// ----------------------------------------------------
function showToast(message, type = "success") {
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span style="font-weight:600;">${escapeHtml(message)}</span>`;
  toastContainer.appendChild(toast);
  
  setTimeout(() => {
    toast.style.transform = "translateX(120%)";
    toast.style.transition = "transform 0.3s ease";
    setTimeout(() => {
      toast.remove();
    }, 300);
  }, 3500);
}

function bindDragAndDrop(zone, input, textNode, defaultMsg) {
  zone.addEventListener("dragover", (e) => {
    e.preventDefault();
    zone.classList.add("dragover");
  });
  
  zone.addEventListener("dragleave", () => {
    zone.classList.remove("dragover");
  });
  
  zone.addEventListener("drop", (e) => {
    e.preventDefault();
    zone.classList.remove("dragover");
    if (e.dataTransfer.files.length) {
      input.files = e.dataTransfer.files;
      textNode.textContent = `File selected: ${input.files[0].name}`;
    }
  });

  input.addEventListener("change", () => {
    if (input.files.length) {
      textNode.textContent = `File selected: ${input.files[0].name}`;
    } else {
      textNode.textContent = defaultMsg;
    }
  });
}

// ----------------------------------------------------
// Authentication & Bootstrapping
// ----------------------------------------------------
async function boot() {
  try {
    const res = await fetch("/api/admin/me");
    const data = await res.json();
    adminState.authenticated = Boolean(data.authenticated);
    setAuthView();
    if (adminState.authenticated) {
      await loadContent();
      await loadAnalytics();
    }
  } catch (err) {
    showToast("Server connection error during boot", "error");
  }
}

function setAuthView() {
  loginPanel.classList.toggle("hidden", adminState.authenticated);
  dashboardPanel.classList.toggle("hidden", !adminState.authenticated);
  logoutButton.classList.toggle("hidden", !adminState.authenticated);
}

async function loadContent() {
  try {
    const res = await fetch("/api/content");
    const data = await res.json();
    adminState.subjects = data.subjects || [];
    renderAdmin();
  } catch (err) {
    showToast("Failed to load library content catalog", "error");
  }
}

async function loadAnalytics() {
  try {
    const res = await fetch("/api/admin/analytics");
    const data = await res.json();
    if (data.ok) {
      analyticsTotalStudents.textContent = data.total_students;
      analyticsTotalEnrollments.textContent = data.total_enrollments;
      analyticsTotalCompletions.textContent = data.total_completions;
      
      const resCount = adminState.subjects.reduce((sum, s) => sum + s.videos.length + s.papers.length, 0);
      analyticsTotalResources.textContent = resCount;
    }
  } catch (err) {
    console.error("Analytics fetch failed", err);
  }
}

// ----------------------------------------------------
// Rendering Admin Dashboard Control Room
// ----------------------------------------------------
function renderAdmin() {
  // Populate dropdowns
  renderSubjectOptions(videoForm.elements.subject_id);
  renderSubjectOptions(paperForm.elements.subject_id);
  renderSubjectOptions(createQuizForm.elements.subject_id);
  
  // Render active quiz selectors
  loadQuizzesList();

  if (!adminState.subjects.length) {
    adminLibrary.innerHTML = `<p class="muted">No subjects have been created in the catalog yet.</p>`;
    return;
  }

  adminLibrary.innerHTML = adminState.subjects.map(sub => `
    <article class="admin-library-subject animate-fade-up">
      <header>
        <div>
          <h3>${escapeHtml(sub.name)}</h3>
          <p class="muted">${escapeHtml(sub.semester)} · ${escapeHtml(sub.description || 'No summary overview provided')}</p>
        </div>
        <button class="danger-button" type="button" data-delete-subject-id="${sub.id}">Delete Subject</button>
      </header>
      
      <div class="admin-resource-list">
        <!-- Render Quiz indicator if exists -->
        <div id="subjectQuizAdmin_${sub.id}" style="padding-bottom:12px; margin-bottom:12px; border-bottom: 1px solid var(--line);">
          <span class="muted">Checking quiz configurations...</span>
        </div>

        <!-- Render videos -->
        ${sub.videos.map(v => `
          <div class="admin-resource-item">
            <div class="admin-resource-item-info">
              <strong>Video: ${escapeHtml(v.title)}</strong>
              <span>Local storage: ${escapeHtml(v.file_name)} · Mode: ${escapeHtml(v.storage_type)}</span>
            </div>
            <button class="danger-button" style="padding: 4px 8px; font-size: 0.75rem;" type="button" data-delete-video-id="${v.id}">Delete Video</button>
          </div>
        `).join("")}

        <!-- Render papers -->
        ${sub.papers.map(p => `
          <div class="admin-resource-item">
            <div class="admin-resource-item-info">
              <strong>Paper: ${escapeHtml(p.title)}</strong>
              <span>Session: ${escapeHtml(p.year)} · Local storage: ${escapeHtml(p.file_name)}</span>
            </div>
            <button class="danger-button" style="padding: 4px 8px; font-size: 0.75rem;" type="button" data-delete-paper-id="${p.id}">Delete Paper</button>
          </div>
        `).join("")}
        
        ${(!sub.videos.length && !sub.papers.length) ? '<p class="muted" style="margin:0;">No lectures or exam papers uploaded to this subject.</p>' : ''}
      </div>
    </article>
  `).join("");

  // Event bindings
  adminLibrary.querySelectorAll("[data-delete-subject-id]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.deleteSubjectId;
      if (confirm("Are you sure you want to delete this subject? All videos and papers attached to it will be lost.")) {
        await deleteItem("subjects", id);
      }
    });
  });

  adminLibrary.querySelectorAll("[data-delete-video-id]").forEach(btn => {
    btn.addEventListener("click", async () => {
      await deleteItem("videos", btn.dataset.deleteVideoId);
    });
  });

  adminLibrary.querySelectorAll("[data-delete-paper-id]").forEach(btn => {
    btn.addEventListener("click", async () => {
      await deleteItem("papers", btn.dataset.deletePaperId);
    });
  });

  // Pull individual quizzes details for subjects
  adminState.subjects.forEach(sub => {
    fetchQuizDetailsForSubject(sub.id);
  });
}

function renderSubjectOptions(select) {
  const currentValue = select.value;
  select.innerHTML = adminState.subjects.map(sub => `
    <option value="${sub.id}">${escapeHtml(sub.semester)} - ${escapeHtml(sub.name)}</option>
  `).join("");
  if (currentValue && [...select.options].some(opt => opt.value === currentValue)) {
    select.value = currentValue;
  }
}

async function fetchQuizDetailsForSubject(subjectId) {
  const container = document.querySelector(`#subjectQuizAdmin_${subjectId}`);
  if (!container) return;
  
  try {
    const res = await fetch(`/api/quiz/${subjectId}`);
    const data = await res.json();
    if (data.ok && data.quiz) {
      container.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; background: rgba(99,102,241,0.06); padding: 8px 12px; border-radius: 6px; border: 1px solid var(--line-strong);">
          <div>
            <strong style="color:var(--accent);">Quiz: ${escapeHtml(data.quiz.title)}</strong>
            <span class="muted" style="font-size:0.8rem; margin-left:12px;">Passing: ${data.quiz.passing_score}% · ${data.quiz.questions ? data.quiz.questions.length : 0} Questions</span>
          </div>
          <button class="danger-button" style="padding: 4px 8px; font-size: 0.75rem;" onclick="deleteQuiz(${data.quiz.id})">Delete Quiz</button>
        </div>
      `;
    } else {
      container.innerHTML = `<span class="muted" style="font-size:0.8rem;">No quiz configured for this subject.</span>`;
    }
  } catch (err) {
    container.innerHTML = `<span class="muted" style="font-size:0.8rem;">Failed to resolve quiz status.</span>`;
  }
}

async function loadQuizzesList() {
  const quizzes = [];
  
  // Request info for subjects to build active quiz select menu
  for (let sub of adminState.subjects) {
    try {
      const res = await fetch(`/api/quiz/${sub.id}`);
      const data = await res.json();
      if (data.ok && data.quiz) {
        quizzes.push({
          id: data.quiz.id,
          title: `${sub.name} - ${data.quiz.title}`
        });
      }
    } catch (err) {}
  }
  
  const currentValue = targetQuizId.value;
  if (!quizzes.length) {
    targetQuizId.innerHTML = `<option value="">No quizzes available</option>`;
  } else {
    targetQuizId.innerHTML = quizzes.map(q => `
      <option value="${q.id}">${escapeHtml(q.title)}</option>
    `).join("");
    if (currentValue && quizzes.some(q => q.id == currentValue)) {
      targetQuizId.value = currentValue;
    }
  }
}

// ----------------------------------------------------
// Mutation & Forms Submissions
// ----------------------------------------------------
loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = Object.fromEntries(new FormData(loginForm).entries());
  try {
    const res = await fetch("/api/admin/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
      showToast("Access verified. Welcome, Administrator.");
      adminState.authenticated = true;
      setAuthView();
      loginForm.reset();
      await loadContent();
      await loadAnalytics();
    } else {
      showToast(data.error || "Invalid username or password", "error");
    }
  } catch (err) {
    showToast("Server connection error", "error");
  }
});

logoutButton.addEventListener("click", async () => {
  try {
    await fetch("/api/admin/logout", { method: "POST" });
    adminState.authenticated = false;
    setAuthView();
    showToast("Console session closed.");
  } catch (err) {
    showToast("Failed to close session cleanly", "error");
  }
});

subjectForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = Object.fromEntries(new FormData(subjectForm).entries());
  
  try {
    const res = await fetch("/api/admin/subjects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    
    const data = await res.json();
    if (data.ok) {
      showToast("New Subject Course created.");
      subjectForm.reset();
      adminState.subjects = data.subjects || adminState.subjects;
      renderAdmin();
      await loadAnalytics();
    } else {
      showToast(data.error || "Action failed", "error");
    }
  } catch (err) {
    showToast("Server mutation error", "error");
  }
});

videoForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  
  // Progress UI
  videoSubmitBtn.disabled = true;
  videoSubmitBtn.textContent = "Uploading video resource...";
  videoUploadProgressWrapper.style.display = "block";
  
  try {
    const res = await fetch("/api/admin/videos", {
      method: "POST",
      body: new FormData(videoForm)
    });
    
    const data = await res.json();
    if (data.ok) {
      showToast("Video uploaded and catalogued successfully.");
      videoForm.reset();
      videoDropzoneText.textContent = "Drag and drop file here, or click to browse";
      adminState.subjects = data.subjects || adminState.subjects;
      renderAdmin();
      await loadAnalytics();
    } else {
      showToast(data.error || "Video upload failed", "error");
    }
  } catch (err) {
    showToast("Video upload server error", "error");
  } finally {
    videoSubmitBtn.disabled = false;
    videoSubmitBtn.innerHTML = `<span>Upload Media Resource</span>`;
    videoUploadProgressWrapper.style.display = "none";
  }
});

paperForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  
  // Progress UI
  paperSubmitBtn.disabled = true;
  paperSubmitBtn.textContent = "Uploading document resource...";
  paperUploadProgressWrapper.style.display = "block";
  
  try {
    const res = await fetch("/api/admin/papers", {
      method: "POST",
      body: new FormData(paperForm)
    });
    
    const data = await res.json();
    if (data.ok) {
      showToast("Exam paper PDF catalogued successfully.");
      paperForm.reset();
      paperDropzoneText.textContent = "Drag and drop file here, or click to browse";
      adminState.subjects = data.subjects || adminState.subjects;
      renderAdmin();
      await loadAnalytics();
    } else {
      showToast(data.error || "Paper upload failed", "error");
    }
  } catch (err) {
    showToast("Paper upload server error", "error");
  } finally {
    paperSubmitBtn.disabled = false;
    paperSubmitBtn.innerHTML = `<span>Upload Document Resource</span>`;
    paperUploadProgressWrapper.style.display = "none";
  }
});

// Quiz Establish
createQuizForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = Object.fromEntries(new FormData(createQuizForm).entries());
  payload.passing_score = Number(payload.passing_score);
  
  try {
    const res = await fetch("/api/admin/quizzes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
      showToast("Subject Quiz configuration established.");
      createQuizForm.reset();
      await loadContent();
    } else {
      showToast(data.error || "Failed to establish quiz", "error");
    }
  } catch (err) {
    showToast("Server error during quiz build", "error");
  }
});

// Question Add
addQuestionForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const quizId = targetQuizId.value;
  if (!quizId) {
    showToast("Please establish or select a quiz first", "warning");
    return;
  }
  
  const payload = {
    quiz_id: Number(quizId),
    question: document.querySelector("#questionText").value,
    option_a: document.querySelector("#optA").value,
    option_b: document.querySelector("#optB").value,
    option_c: document.querySelector("#optC").value,
    option_d: document.querySelector("#optD").value,
    correct_option: document.querySelector("#correctOption").value
  };
  
  try {
    const res = await fetch("/api/admin/questions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
      showToast("Question added to Quiz.");
      addQuestionForm.reset();
      await loadContent();
    } else {
      showToast(data.error || "Failed to add question", "error");
    }
  } catch (err) {
    showToast("Server error adding question", "error");
  }
});

// Announcement Broadcast
announcementForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = Object.fromEntries(new FormData(announcementForm).entries());
  
  try {
    const res = await fetch("/api/admin/notifications", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
      showToast("Announcement broadcasted successfully.");
      announcementForm.reset();
    } else {
      showToast(data.error || "Dispatch failed", "error");
    }
  } catch (err) {
    showToast("Server error during announcement dispatch", "error");
  }
});

// ----------------------------------------------------
// Deletion Helpers
// ----------------------------------------------------
async function deleteItem(kind, id) {
  try {
    const res = await fetch(`/api/admin/${kind}/${id}`, { method: "DELETE" });
    const data = await res.json();
    if (data.ok) {
      showToast("Resource removed from library catalog.");
      adminState.subjects = data.subjects || adminState.subjects;
      renderAdmin();
      await loadAnalytics();
    } else {
      showToast(data.error || "Deletion failed", "error");
    }
  } catch (err) {
    showToast("Server catalog update error", "error");
  }
}

async function deleteQuiz(id) {
  if (confirm("Are you sure you want to delete this quiz and all its associated questions?")) {
    try {
      const res = await fetch(`/api/admin/quizzes/${id}`, { method: "DELETE" });
      const data = await res.json();
      if (data.ok) {
        showToast("Quiz config deleted successfully.");
        await loadContent();
      } else {
        showToast(data.error || "Quiz delete failed", "error");
      }
    } catch (err) {
      showToast("Server communication error", "error");
    }
  }
}

// Global exposure for dynamic window calls
window.deleteQuiz = deleteQuiz;

// ----------------------------------------------------
// Initialize Console UI bindings
// ----------------------------------------------------
document.addEventListener("DOMContentLoaded", () => {
  boot();
  
  // Drag Drop Bindings
  bindDragAndDrop(videoDropzone, videoFile, videoDropzoneText, "Drag and drop file here, or click to browse");
  bindDragAndDrop(paperDropzone, paperFile, paperDropzoneText, "Drag and drop file here, or click to browse");
});

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
