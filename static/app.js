// EduStream Student App Logic
const state = {
  subjects: [],
  selectedSubjectId: null,
  search: "",
  semester: "all",
  currentTab: "library", // library, dashboard, bookmarks, certificates
  student: null, // authenticated student object
  dashboardData: null,
  activeVideoId: null,
  lastSavedProgress: 0,
  progressSaveInterval: null
};

// DOM elements cache
const subjectList = document.querySelector("#subjectList");
const semesterFilter = document.querySelector("#semesterFilter");
const searchInput = document.querySelector("#searchInput");
const focusSubjectTitle = document.querySelector("#focusSubjectTitle");
const focusSubjectDesc = document.querySelector("#focusSubjectDesc");
const subjectProgress = document.querySelector("#subjectProgress");
const focusVideoCount = document.querySelector("#focusVideoCount");
const focusPaperCount = document.querySelector("#focusPaperCount");
const subjectDetailView = document.querySelector("#subjectDetailView");
const videoGrid = document.querySelector("#videoGrid");
const paperList = document.querySelector("#paperList");
const videoSection = document.querySelector("#videoSection");
const paperSection = document.querySelector("#paperSection");

// Tabs & Navigation
const navLibraryBtn = document.querySelector("#navLibraryBtn");
const navDashboardBtn = document.querySelector("#navDashboardBtn");
const navBookmarksBtn = document.querySelector("#navBookmarksBtn");
const navCertificatesBtn = document.querySelector("#navCertificatesBtn");

const libraryView = document.querySelector("#libraryView");
const dashboardView = document.querySelector("#dashboardView");
const bookmarksView = document.querySelector("#bookmarksView");
const certificatesView = document.querySelector("#certificatesView");
const quizView = document.querySelector("#quizView");

// Auth Elements
const authModal = document.querySelector("#authModal");
const openAuthModalBtn = document.querySelector("#openAuthModalBtn");
const sidebarPortalBtn = document.querySelector("#sidebarPortalBtn");
const closeAuthModalBtn = document.querySelector("#closeAuthModalBtn");
const toggleRegisterLink = document.querySelector("#toggleRegisterLink");
const toggleLoginLink = document.querySelector("#toggleLoginLink");
const loginFormContainer = document.querySelector("#loginFormContainer");
const registerFormContainer = document.querySelector("#registerFormContainer");
const studentLoginForm = document.querySelector("#studentLoginForm");
const studentRegisterForm = document.querySelector("#studentRegisterForm");
const authHeaderArea = document.querySelector("#authHeaderArea");
const sidebarAuthPromo = document.querySelector("#sidebarAuthPromo");
const sidebarStudentProfile = document.querySelector("#sidebarStudentProfile");
const sidebarStudentName = document.querySelector("#sidebarStudentName");
const sidebarStudentEmail = document.querySelector("#sidebarStudentEmail");
const studentProfileAvatar = document.querySelector("#studentProfileAvatar");
const logoutStudentBtn = document.querySelector("#logoutStudentBtn");

// Notifications Bell Elements
const notificationWrapper = document.querySelector("#notificationWrapper");
const notificationBellBtn = document.querySelector("#notificationBellBtn");
const notificationBadge = document.querySelector("#notificationBadge");
const notificationDropdown = document.querySelector("#notificationDropdown");
const notificationsList = document.querySelector("#notificationsList");
const markAllReadBtn = document.querySelector("#markAllReadBtn");

// Video Player Modal Elements
const videoPlayerModal = document.querySelector("#videoPlayerModal");
const closeVideoModalBtn = document.querySelector("#closeVideoModalBtn");
const workspaceVideoPlayer = document.querySelector("#workspaceVideoPlayer");
const modalVideoTitle = document.querySelector("#modalVideoTitle");
const modalVideoDesc = document.querySelector("#modalVideoDesc");

// Toast alerts container
const toastContainer = document.querySelector("#toastContainer");

// Quiz Elements
const quizBannerCard = document.querySelector("#quizBannerCard");
const startQuizBtn = document.querySelector("#startQuizBtn");
const exitQuizBtn = document.querySelector("#exitQuizBtn");
const submitQuizBtn = document.querySelector("#submitQuizBtn");
const quizQuestionsContainer = document.querySelector("#quizQuestionsContainer");
const quizTitleLabel = document.querySelector("#quizTitleLabel");
const quizSubtitleLabel = document.querySelector("#quizSubtitleLabel");

// ----------------------------------------------------
// UI Helpers
// ----------------------------------------------------
function showToast(message, type = "success") {
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <span style="font-weight:600;">${escapeHtml(message)}</span>
  `;
  toastContainer.appendChild(toast);
  
  // Slide out and remove
  setTimeout(() => {
    toast.style.transform = "translateX(120%)";
    toast.style.transition = "transform 0.3s ease";
    setTimeout(() => {
      toast.remove();
    }, 300);
  }, 3500);
}

function staggerAnimation(container) {
  const children = container.children;
  Array.from(children).forEach((child, index) => {
    child.style.opacity = 0;
    child.style.animation = "fadeUp 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards";
    child.style.animationDelay = `${index * 0.05}s`;
  });
}

function renderLoadingSkeletons(target, count = 3) {
  let html = "";
  for (let i = 0; i < count; i++) {
    html += `<div class="skeleton-shimmer skeleton-card" style="margin-top: 12px; height: 72px;"></div>`;
  }
  target.innerHTML = html;
}

// ----------------------------------------------------
// Authentication Handlers
// ----------------------------------------------------
async function checkAuth() {
  try {
    const res = await fetch("/api/student/me");
    const data = await res.json();
    if (data.ok && data.authenticated) {
      state.student = data.student;
      updateAuthUI(true);
      await loadDashboard();
    } else {
      state.student = null;
      updateAuthUI(false);
    }
  } catch (err) {
    console.error("Auth check failed", err);
  }
}

function updateAuthUI(isAuth) {
  if (isAuth && state.student) {
    authHeaderArea.innerHTML = `
      <div style="display: flex; align-items: center; gap: 12px;">
        <span style="font-weight: 700; color: white;">Hi, ${escapeHtml(state.student.name.split(" ")[0])}</span>
        <div style="width: 38px; height: 38px; border-radius: 50%; background: rgba(255,255,255,0.2); color: white; display: grid; place-items: center; font-weight: 800; border: 2px solid white;">
          ${escapeHtml(state.student.name[0].toUpperCase())}
        </div>
      </div>
    `;
    
    sidebarAuthPromo.style.display = "none";
    sidebarStudentProfile.style.display = "flex";
    sidebarStudentName.textContent = state.student.name;
    sidebarStudentEmail.textContent = state.student.email;
    studentProfileAvatar.textContent = state.student.name[0].toUpperCase();
    
    navDashboardBtn.style.display = "flex";
    navBookmarksBtn.style.display = "flex";
    navCertificatesBtn.style.display = "flex";
    notificationWrapper.style.display = "block";
    
    const tabMySubjects = document.querySelector("#tabMySubjectsBtn");
    if (tabMySubjects) tabMySubjects.style.display = "block";
  } else {
    authHeaderArea.innerHTML = `<button class="primary-button" id="openAuthModalBtn" type="button">Student Portal</button>`;
    
    // Rebind since we dynamically rendered it
    document.querySelector("#openAuthModalBtn").addEventListener("click", openAuth);
    
    sidebarAuthPromo.style.display = "flex";
    sidebarStudentProfile.style.display = "none";
    
    navDashboardBtn.style.display = "none";
    navBookmarksBtn.style.display = "none";
    navCertificatesBtn.style.display = "none";
    notificationWrapper.style.display = "none";
    
    const tabMySubjects = document.querySelector("#tabMySubjectsBtn");
    if (tabMySubjects) tabMySubjects.style.display = "none";
    
    if (state.currentTab !== "library") {
      switchTab("library");
    }
  }
  render();
}

function openAuth() {
  authModal.classList.add("active");
  loginFormContainer.style.display = "block";
  registerFormContainer.style.display = "none";
}

function closeAuth() {
  authModal.classList.remove("active");
}

studentLoginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = new FormData(studentLoginForm);
  const body = Object.fromEntries(form.entries());
  
  try {
    const res = await fetch("/api/student/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (data.ok) {
      state.student = data.student;
      showToast(`Welcome back, ${state.student.name}!`);
      closeAuth();
      studentLoginForm.reset();
      updateAuthUI(true);
      await loadDashboard();
    } else {
      showToast(data.error || "Invalid username or password", "error");
    }
  } catch (err) {
    showToast("Server connection error", "error");
  }
});

studentRegisterForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = new FormData(studentRegisterForm);
  const body = Object.fromEntries(form.entries());
  
  try {
    const res = await fetch("/api/student/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (data.ok) {
      showToast("Account established successfully! Please log in.");
      studentRegisterForm.reset();
      loginFormContainer.style.display = "block";
      registerFormContainer.style.display = "none";
    } else {
      showToast(data.error || "Email already in use", "error");
    }
  } catch (err) {
    showToast("Server connection error", "error");
  }
});

logoutStudentBtn.addEventListener("click", async () => {
  try {
    const res = await fetch("/api/student/logout", { method: "POST" });
    const data = await res.json();
    if (data.ok) {
      showToast("Logged out successfully");
      state.student = null;
      state.dashboardData = null;
      updateAuthUI(false);
    }
  } catch (err) {
    showToast("Error logging out", "error");
  }
});

// Switch links
toggleRegisterLink.addEventListener("click", (e) => {
  e.preventDefault();
  loginFormContainer.style.display = "none";
  registerFormContainer.style.display = "block";
});

toggleLoginLink.addEventListener("click", (e) => {
  e.preventDefault();
  loginFormContainer.style.display = "block";
  registerFormContainer.style.display = "none";
});

openAuthModalBtn.addEventListener("click", openAuth);
sidebarPortalBtn.addEventListener("click", openAuth);
closeAuthModalBtn.addEventListener("click", closeAuth);

// ----------------------------------------------------
// Tab Navigation
// ----------------------------------------------------
function switchTab(tabId) {
  state.currentTab = tabId;
  
  // Buttons
  navLibraryBtn.classList.toggle("active", tabId === "library");
  navDashboardBtn.classList.toggle("active", tabId === "dashboard");
  navBookmarksBtn.classList.toggle("active", tabId === "bookmarks");
  navCertificatesBtn.classList.toggle("active", tabId === "certificates");
  
  // Views
  libraryView.style.display = tabId === "library" ? "block" : "none";
  dashboardView.style.display = tabId === "dashboard" ? "block" : "none";
  bookmarksView.style.display = tabId === "bookmarks" ? "block" : "none";
  certificatesView.style.display = tabId === "certificates" ? "block" : "none";
  quizView.style.display = "none"; // Hide quiz on tab swap
  
  if (tabId === "dashboard") {
    loadDashboard();
  } else if (tabId === "bookmarks") {
    renderBookmarks();
  } else if (tabId === "certificates") {
    renderCertificates();
  }
}

navLibraryBtn.addEventListener("click", () => switchTab("library"));
navDashboardBtn.addEventListener("click", () => switchTab("dashboard"));
navBookmarksBtn.addEventListener("click", () => switchTab("bookmarks"));
navCertificatesBtn.addEventListener("click", () => switchTab("certificates"));

// Segmented tab toggling
const tabAllSubjectsBtn = document.querySelector("#tabAllSubjectsBtn");
const tabMySubjectsBtn = document.querySelector("#tabMySubjectsBtn");

tabAllSubjectsBtn.addEventListener("click", () => {
  tabAllSubjectsBtn.classList.add("active");
  tabMySubjectsBtn.classList.remove("active");
  state.semester = "all";
  semesterFilter.value = "all";
  render();
});

tabMySubjectsBtn.addEventListener("click", () => {
  tabMySubjectsBtn.classList.add("active");
  tabAllSubjectsBtn.classList.remove("active");
  render();
});

// ----------------------------------------------------
// Core Data Handlers
// ----------------------------------------------------
async function loadContent() {
  renderLoadingSkeletons(subjectList);
  try {
    const res = await fetch("/api/content");
    const payload = await res.json();
    state.subjects = payload.subjects || [];
    
    // Auto-select first if none active
    if (!state.selectedSubjectId && state.subjects.length) {
      state.selectedSubjectId = state.subjects[0].id;
    }
    
    // Populate semester drop list
    const semesters = [...new Set(state.subjects.map(s => s.semester))].sort();
    semesterFilter.innerHTML = `
      <option value="all">All semesters</option>
      ${semesters.map(sem => `<option value="${escapeAttribute(sem)}">${escapeHtml(sem)}</option>`).join("")}
    `;
    
    render();
  } catch (err) {
    subjectList.innerHTML = `<div class="empty-state"><h3>Library Error</h3><p>Could not connect to service API.</p></div>`;
  }
}

async function loadDashboard() {
  if (!state.student) return;
  try {
    const res = await fetch("/api/student/dashboard");
    const data = await res.json();
    if (data.ok) {
      state.dashboardData = data;
      renderDashboard();
    }
  } catch (err) {
    console.error("Dashboard pull failed", err);
  }
}

// ----------------------------------------------------
// Rendering Views
// ----------------------------------------------------
function filteredSubjects() {
  const query = state.search.toLowerCase();
  
  // Enrolled tab constraint
  let subjects = state.subjects;
  if (state.student && tabMySubjectsBtn.classList.contains("active") && state.dashboardData) {
    const enrolledIds = state.dashboardData.enrollments.map(e => e.subject_id);
    subjects = subjects.filter(s => enrolledIds.includes(s.id));
  }
  
  return subjects.filter((subject) => {
    const semMatches = state.semester === "all" || subject.semester === state.semester;
    const text = [
      subject.name,
      subject.semester,
      subject.description,
      ...subject.videos.map(v => v.title),
      ...subject.papers.map(p => `${p.title} ${p.year}`)
    ].join(" ").toLowerCase();
    
    return semMatches && text.includes(query);
  });
}

function renderSubjectList() {
  const list = filteredSubjects();
  if (!list.length) {
    subjectList.innerHTML = `
      <div class="empty-state">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <h3>No courses found</h3>
        <p>Try refining your search terms or semester filter.</p>
      </div>
    `;
    return;
  }
  
  subjectList.innerHTML = list.map((sub) => {
    const isEnrolled = state.student && state.dashboardData && state.dashboardData.enrollments.some(e => e.subject_id === sub.id);
    const progress = isEnrolled ? (state.dashboardData.enrollments.find(e => e.subject_id === sub.id).progress || 0) : 0;
    
    const actionBtn = state.student
      ? (isEnrolled
          ? `<button class="subject-action-btn unenroll-btn" data-unenroll-id="${sub.id}">Enrolled</button>`
          : `<button class="subject-action-btn enroll-btn" data-enroll-id="${sub.id}">Enroll</button>`)
      : `<button class="subject-action-btn enroll-btn" onclick="openAuth()">Enroll</button>`;
      
    const progressStyle = isEnrolled ? `border-left: 4px solid var(--accent);` : "";
      
    return `
      <div class="subject-card ${sub.id === state.selectedSubjectId ? "active" : ""}" data-subject-id="${sub.id}" style="${progressStyle}">
        <div class="subject-icon">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
        </div>
        <div class="subject-info" style="cursor: pointer;">
          <h3>${escapeHtml(sub.name)}</h3>
          <div class="subject-meta">
            <span>${escapeHtml(sub.semester)}</span>
            <span>·</span>
            <span>${sub.videos.length} Lectures</span>
            <span>·</span>
            <span>${sub.papers.length} Papers</span>
            ${isEnrolled ? `<span>·</span><span style="color:var(--accent); font-weight:700;">${progress}% Completed</span>` : ""}
          </div>
        </div>
        <div>
          ${actionBtn}
        </div>
      </div>
    `;
  }).join("");
  
  // Event bindings
  subjectList.querySelectorAll(".subject-card .subject-info").forEach(info => {
    info.addEventListener("click", () => {
      const card = info.closest(".subject-card");
      state.selectedSubjectId = Number(card.dataset.subjectId);
      render();
    });
  });
  
  subjectList.querySelectorAll("[data-enroll-id]").forEach(btn => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const id = btn.dataset.enrollId;
      await enrollSubject(id);
    });
  });

  subjectList.querySelectorAll("[data-unenroll-id]").forEach(btn => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const id = btn.dataset.unenrollId;
      if (confirm("Are you sure you want to unenroll? Progress will be lost.")) {
        await unenrollSubject(id);
      }
    });
  });
}

async function enrollSubject(id) {
  try {
    const res = await fetch("/api/student/enroll", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ subject_id: id })
    });
    const data = await res.json();
    if (data.ok) {
      showToast("Enrolled successfully!");
      await loadDashboard();
      await loadContent();
    }
  } catch (err) {
    showToast("Enrollment error", "error");
  }
}

async function unenrollSubject(id) {
  try {
    const res = await fetch("/api/student/unenroll", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ subject_id: id })
    });
    const data = await res.json();
    if (data.ok) {
      showToast("Unenrolled from subject.");
      await loadDashboard();
      await loadContent();
    }
  } catch (err) {
    showToast("Unenrollment error", "error");
  }
}

function renderSelectedSubject() {
  const sub = state.subjects.find(s => s.id === state.selectedSubjectId);
  if (!sub) {
    subjectDetailView.style.display = "none";
    return;
  }
  
  subjectDetailView.style.display = "block";
  focusSubjectTitle.textContent = sub.name;
  focusSubjectDesc.textContent = `${sub.semester} · ${sub.description || "Course details pending syllabus updates."}`;
  
  const isEnrolled = state.student && state.dashboardData && state.dashboardData.enrollments.some(e => e.subject_id === sub.id);
  const progress = isEnrolled ? (state.dashboardData.enrollments.find(e => e.subject_id === sub.id).progress || 0) : 0;
  
  subjectProgress.textContent = `${progress}%`;
  
  focusVideoCount.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right:4px;"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/></svg>
    ${sub.videos.length} Lectures
  `;
  focusPaperCount.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right:4px;"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
    ${sub.papers.length} Papers
  `;
  
  // Render Quiz Banner if available
  checkAndRenderQuizBanner(sub.id, isEnrolled);
  
  // Render videos
  if (!sub.videos.length) {
    videoGrid.innerHTML = `<p class="muted" style="grid-column: 1/-1;">No video lectures have been uploaded for this subject.</p>`;
  } else {
    videoGrid.innerHTML = sub.videos.map(v => {
      // Find bookmarks & watch history
      const isBookmarked = state.student && state.dashboardData && state.dashboardData.bookmarks.some(b => b.video_id === v.id);
      const watchInfo = state.student && state.dashboardData ? state.dashboardData.watch_history.find(h => h.video_id === v.id) : null;
      
      const percent = watchInfo && v.duration ? (watchInfo.last_timestamp / v.duration) * 100 : 0;
      const isCompleted = watchInfo ? watchInfo.completed : false;
      
      const bookmarkClass = isBookmarked ? "active" : "";
      const bookmarkIcon = isBookmarked 
        ? `<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>`
        : `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>`;
      
      const bookmarkButton = state.student 
        ? `<button class="video-bookmark-btn ${bookmarkClass}" data-bookmark-vid="${v.id}" aria-label="Save bookmark">${bookmarkIcon}</button>`
        : "";
        
      const completionBadge = isCompleted 
        ? `<span class="video-completion-badge">Completed</span>`
        : "";
        
      const progressTracker = (percent > 0 && !isCompleted)
        ? `<div class="video-progress-bar"><div class="video-progress-fill" style="width: ${percent}%"></div></div>`
        : "";
        
      const playAction = isEnrolled 
        ? `playVideo(${v.id}, '${escapeAttribute(v.title)}', '${escapeAttribute(v.description)}', '${escapeAttribute(v.storage_url)}')`
        : `showToast('Please enroll in this subject to watch media assets.', 'warning')`;

      return `
        <article class="video-card animate-fade-up">
          <div class="video-thumbnail-wrapper">
            <div class="video-play-overlay" onclick="${playAction}">
              <div class="video-play-btn">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>
              </div>
            </div>
            ${bookmarkButton}
            ${completionBadge}
            ${progressTracker}
            <video preload="metadata" src="${escapeAttribute(v.storage_url)}#t=2" style="pointer-events: none;"></video>
          </div>
          <div class="video-body">
            <h3>${escapeHtml(v.title)}</h3>
            <p>${escapeHtml(v.description || "Lecture description pending.")}</p>
          </div>
        </article>
      `;
    }).join("");
    
    // Bind bookmarks
    videoGrid.querySelectorAll("[data-bookmark-vid]").forEach(btn => {
      btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        const vid = btn.dataset.bookmarkVid;
        await toggleBookmark(vid);
      });
    });
  }

  // Render papers
  if (!sub.papers.length) {
    paperList.innerHTML = `<p class="muted">No test papers have been uploaded yet.</p>`;
  } else {
    paperList.innerHTML = sub.papers.map(p => `
      <article class="paper-item animate-fade-up">
        <div class="paper-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
        </div>
        <div class="paper-info">
          <h3>${escapeHtml(p.title)}</h3>
          <p>${escapeHtml(p.year)} Academic Session · PDF Resource</p>
        </div>
        <div>
          <a class="download-button" href="${escapeAttribute(p.storage_url)}" target="_blank" rel="noopener" download>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            <span>Download</span>
          </a>
        </div>
      </article>
    `).join("");
  }
}

async function toggleBookmark(videoId) {
  try {
    const res = await fetch("/api/student/bookmark", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ video_id: videoId })
    });
    const data = await res.json();
    if (data.ok) {
      showToast(data.bookmarked ? "Video saved to bookmarks" : "Video removed from bookmarks");
      await loadDashboard();
      render();
    }
  } catch (err) {
    showToast("Bookmark error", "error");
  }
}

async function checkAndRenderQuizBanner(subjectId, isEnrolled) {
  if (!isEnrolled) {
    quizBannerCard.style.display = "none";
    return;
  }
  
  try {
    const res = await fetch(`/api/quiz/${subjectId}`);
    const data = await res.json();
    if (data.ok && data.quiz) {
      quizBannerCard.style.display = "flex";
      
      // Update action
      startQuizBtn.onclick = () => {
        openQuiz(data.quiz);
      };
    } else {
      quizBannerCard.style.display = "none";
    }
  } catch (err) {
    quizBannerCard.style.display = "none";
  }
}

// ----------------------------------------------------
// Video Playback & Watch Progress Synced Saving
// ----------------------------------------------------
function playVideo(id, title, desc, url) {
  state.activeVideoId = id;
  modalVideoTitle.textContent = title;
  modalVideoDesc.textContent = desc || "Lecture presentation.";
  workspaceVideoPlayer.src = url;
  
  // See if there's resume history
  let resumeTime = 0;
  if (state.dashboardData) {
    const hist = state.dashboardData.watch_history.find(h => h.video_id === id);
    if (hist && !hist.completed && hist.last_timestamp > 5) {
      resumeTime = hist.last_timestamp;
    }
  }
  
  videoPlayerModal.classList.add("active");
  workspaceVideoPlayer.load();
  
  if (resumeTime > 0) {
    workspaceVideoPlayer.currentTime = resumeTime;
    showToast(`Resumed playback from ${formatTime(resumeTime)}`);
  }
  
  workspaceVideoPlayer.play();
  
  // Set up periodic progress save (throttle/debounce: save every 8 seconds)
  state.lastSavedProgress = workspaceVideoPlayer.currentTime;
  state.progressSaveInterval = setInterval(() => {
    syncWatchProgress(false);
  }, 8000);
}

function closeVideoModal() {
  videoPlayerModal.classList.remove("active");
  syncWatchProgress(true); // Final save
  clearInterval(state.progressSaveInterval);
  workspaceVideoPlayer.pause();
  workspaceVideoPlayer.src = "";
  state.activeVideoId = null;
}

closeVideoModalBtn.addEventListener("click", closeVideoModal);

async function syncWatchProgress(isFinal = false) {
  if (!state.activeVideoId || !state.student) return;
  
  const video = workspaceVideoPlayer;
  const currTime = video.currentTime;
  const duration = video.duration || 0;
  
  // Only save if timestamp changed significantly or is final close
  if (!isFinal && Math.abs(currTime - state.lastSavedProgress) < 3) return;
  
  // If close to ending (90% completed), mark as completed
  const completed = (duration > 0 && currTime / duration >= 0.9) ? 1 : 0;
  
  state.lastSavedProgress = currTime;
  
  try {
    const res = await fetch("/api/student/watch-progress", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        video_id: state.activeVideoId,
        timestamp: currTime,
        completed: completed
      })
    });
    
    const data = await res.json();
    if (data.ok && completed && !isFinal) {
      showToast("Lecture progress completed!", "success");
      // Reload dashboard stats silently
      loadDashboard().then(() => render());
    }
  } catch (err) {
    console.error("Progress save failed", err);
  }
}

function formatTime(secs) {
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return `${m}:${s < 10 ? '0' : ''}${s}`;
}

// ----------------------------------------------------
// Quiz Rendering & Submitting
// ----------------------------------------------------
function openQuiz(quiz) {
  // Swap panel view
  libraryView.style.display = "none";
  quizView.style.display = "block";
  
  quizTitleLabel.textContent = quiz.title;
  quizSubtitleLabel.textContent = `Passing threshold: ${quiz.passing_score}%`;
  
  if (!quiz.questions || !quiz.questions.length) {
    quizQuestionsContainer.innerHTML = `<p class="muted">No questions configured for this quiz yet.</p>`;
    submitQuizBtn.style.display = "none";
    return;
  }
  
  submitQuizBtn.style.display = "inline-flex";
  submitQuizBtn.onclick = () => submitQuiz(quiz.id);
  
  quizQuestionsContainer.innerHTML = quiz.questions.map((q, qIndex) => `
    <div class="quiz-question-card" data-question-id="${q.id}">
      <span style="font-size:0.8rem; font-weight:800; color:var(--accent); text-transform:uppercase;">Question ${qIndex + 1}</span>
      <div class="quiz-question-text">${escapeHtml(q.question)}</div>
      <div class="quiz-options">
        <label class="quiz-option-label">
          <input type="radio" name="question_${q.id}" value="A">
          <span>A. ${escapeHtml(q.option_a)}</span>
        </label>
        <label class="quiz-option-label">
          <input type="radio" name="question_${q.id}" value="B">
          <span>B. ${escapeHtml(q.option_b)}</span>
        </label>
        <label class="quiz-option-label">
          <input type="radio" name="question_${q.id}" value="C">
          <span>C. ${escapeHtml(q.option_c)}</span>
        </label>
        <label class="quiz-option-label">
          <input type="radio" name="question_${q.id}" value="D">
          <span>D. ${escapeHtml(q.option_d)}</span>
        </label>
      </div>
    </div>
  `).join("");
  
  staggerAnimation(quizQuestionsContainer);
}

async function submitQuiz(quizId) {
  const cards = quizQuestionsContainer.querySelectorAll(".quiz-question-card");
  const answers = {};
  
  let unanswered = false;
  cards.forEach(card => {
    const qid = card.dataset.questionId;
    const selected = card.querySelector(`input[name="question_${qid}"]:checked`);
    if (!selected) {
      unanswered = true;
      card.style.borderColor = "var(--danger)";
    } else {
      card.style.borderColor = "var(--line)";
      answers[qid] = selected.value;
    }
  });
  
  if (unanswered) {
    showToast("Please answer all questions before submitting.", "error");
    return;
  }
  
  submitQuizBtn.disabled = true;
  submitQuizBtn.textContent = "Submitting answers...";
  
  try {
    const res = await fetch("/api/student/quiz-submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        quiz_id: quizId,
        answers: answers
      })
    });
    
    const data = await res.json();
    if (data.ok) {
      showQuizResults(data, cards);
    } else {
      showToast(data.error || "Submission failed", "error");
      submitQuizBtn.disabled = false;
      submitQuizBtn.innerHTML = `<span>Submit Assessment</span>`;
    }
  } catch (err) {
    showToast("Server error during submit", "error");
    submitQuizBtn.disabled = false;
  }
}

function showQuizResults(data, cards) {
  // Scroll to top
  quizView.scrollIntoView({ behavior: "smooth" });
  
  // Render headers
  quizSubtitleLabel.innerHTML = `
    <span style="font-weight:800; font-size:1.2rem; color:${data.passed ? 'var(--success)' : 'var(--danger)'}">
      ${data.passed ? 'PASSED' : 'FAILED'} — Score: ${data.score}/${data.total} (${data.percentage}%)
    </span>
  `;
  
  submitQuizBtn.style.display = "none";
  
  // Highlight correct/incorrect options
  cards.forEach(card => {
    const qid = card.dataset.questionId;
    const correctOpt = data.correct_answers[qid];
    const labels = card.querySelectorAll(".quiz-option-label");
    
    labels.forEach(label => {
      const input = label.querySelector("input");
      // Disable options
      input.disabled = true;
      
      const optVal = input.value;
      if (optVal === correctOpt) {
        label.classList.add("correct");
      }
      if (input.checked && optVal !== correctOpt) {
        label.classList.add("incorrect");
      }
    });
  });
  
  if (data.passed) {
    showToast("Quiz passed! Certificate generated.", "success");
  } else {
    showToast("Score below passing threshold. Try again.", "warning");
  }
  
  // Reload dashboard details in background
  loadDashboard();
}

exitQuizBtn.addEventListener("click", () => {
  quizView.style.display = "none";
  libraryView.style.display = "block";
  render();
});

// ----------------------------------------------------
// Bookmarks View Rendering
// ----------------------------------------------------
function renderBookmarks() {
  if (!state.student || !state.dashboardData) return;
  const list = state.dashboardData.bookmarks;
  
  if (!list.length) {
    bookmarksGrid.innerHTML = `
      <div class="empty-state" style="grid-column: 1/-1;">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>
        <h3>No bookmarks saved</h3>
        <p>Click the bookmark flag icon on any course video to save it here.</p>
      </div>
    `;
    return;
  }
  
  bookmarksGrid.innerHTML = list.map(b => {
    // Find subject in primary dataset
    const sub = state.subjects.find(s => s.videos.some(v => v.id === b.video_id));
    const subName = sub ? sub.name : "EduStream Library";
    
    return `
      <article class="video-card animate-fade-up">
        <div class="video-thumbnail-wrapper">
          <div class="video-play-overlay" onclick="playVideo(${b.video_id}, '${escapeAttribute(b.video_title)}', '', '${escapeAttribute(b.storage_url)}')">
            <div class="video-play-btn">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>
            </div>
          </div>
          <button class="video-bookmark-btn active" data-bookmark-vid="${b.video_id}" aria-label="Remove bookmark">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>
          </button>
          <video preload="metadata" src="${escapeAttribute(b.storage_url)}#t=2" style="pointer-events: none;"></video>
        </div>
        <div class="video-body">
          <h3>${escapeHtml(b.video_title)}</h3>
          <p>${escapeHtml(subName)} Course Lecture</p>
        </div>
      </article>
    `;
  }).join("");
  
  bookmarksGrid.querySelectorAll("[data-bookmark-vid]").forEach(btn => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      await toggleBookmark(btn.dataset.bookmarkVid);
      renderBookmarks();
    });
  });
  
  staggerAnimation(bookmarksGrid);
}

// ----------------------------------------------------
// Certificates View Rendering
// ----------------------------------------------------
function renderCertificates() {
  if (!state.student || !state.dashboardData) return;
  const list = state.dashboardData.certificates;
  
  if (!list.length) {
    certificatesGrid.innerHTML = `
      <div class="empty-state" style="grid-column: 1/-1;">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/></svg>
        <h3>No certificates unlocked yet</h3>
        <p>Complete all course videos, pass the subject assessments, and unlock credentials.</p>
      </div>
    `;
    return;
  }
  
  certificatesGrid.innerHTML = list.map(c => `
    <article class="cert-card animate-fade-up">
      <div class="cert-card-icon">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/></svg>
      </div>
      <h3>${escapeHtml(c.subject_name)} Completion Certificate</h3>
      <p>Issued on ${escapeHtml(c.issue_date.split("T")[0])} · Semester: ${escapeHtml(c.semester)}</p>
      <a class="cert-btn" href="/api/certificate/${c.id}" target="_blank">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
        <span>Download Certificate</span>
      </a>
    </article>
  `).join("");
  
  staggerAnimation(certificatesGrid);
}

// ----------------------------------------------------
// Notifications Bell Dropdown Handlers
// ----------------------------------------------------
notificationBellBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  notificationDropdown.classList.toggle("active");
});

document.addEventListener("click", () => {
  notificationDropdown.classList.remove("active");
});

notificationDropdown.addEventListener("click", (e) => {
  e.stopPropagation();
});

markAllReadBtn.addEventListener("click", async () => {
  if (!state.dashboardData || !state.dashboardData.notifications.length) return;
  
  const unread = state.dashboardData.notifications.filter(n => !n.read);
  for (let n of unread) {
    try {
      await fetch("/api/student/notification-read", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ notification_id: n.id })
      });
    } catch (err) {}
  }
  
  showToast("All notifications marked as read");
  await loadDashboard();
});

function renderNotifications() {
  if (!state.student || !state.dashboardData) return;
  
  const list = state.dashboardData.notifications;
  const unreadCount = list.filter(n => !n.read).length;
  
  if (unreadCount > 0) {
    notificationBadge.style.display = "grid";
    notificationBadge.textContent = unreadCount;
  } else {
    notificationBadge.style.display = "none";
  }
  
  if (!list.length) {
    notificationsList.innerHTML = `<p class="muted" style="padding:20px; text-align:center; margin:0;">No announcements yet.</p>`;
    return;
  }
  
  notificationsList.innerHTML = list.map(n => `
    <div class="notification-item ${n.read ? '' : 'unread'}" data-notify-id="${n.id}">
      <p>${escapeHtml(n.message)}</p>
      <span>${escapeHtml(n.created_at.split("T")[0])}</span>
    </div>
  `).join("");
  
  notificationsList.querySelectorAll(".notification-item.unread").forEach(item => {
    item.addEventListener("click", async () => {
      const nid = item.dataset.notifyId;
      try {
        const res = await fetch("/api/student/notification-read", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ notification_id: nid })
        });
        const data = await res.json();
        if (data.ok) {
          await loadDashboard();
        }
      } catch (err) {}
    });
  });
}

// ----------------------------------------------------
// Dashboard View Renderer
// ----------------------------------------------------
function renderDashboard() {
  if (!state.dashboardData) return;
  const data = state.dashboardData;
  
  welcomeStudentLabel.textContent = `Welcome back, ${escapeHtml(state.student.name)}`;
  statEnrolledCount.textContent = data.stats.enrolled_count;
  statCompletedCount.textContent = data.stats.completed_count;
  statCertCount.textContent = data.stats.certificates_count;
  
  // Continue Watching Section
  const cwList = data.watch_history.filter(h => !h.completed);
  if (!cwList.length) {
    document.querySelector("#continueLearningSection").style.display = "none";
  } else {
    document.querySelector("#continueLearningSection").style.display = "flex";
    
    document.querySelector("#continueLearningGrid").innerHTML = cwList.map(h => {
      return `
        <article class="video-card animate-fade-up">
          <div class="video-thumbnail-wrapper">
            <div class="video-play-overlay" onclick="playVideo(${h.video_id}, '${escapeAttribute(h.video_title)}', '', '${escapeAttribute(h.storage_url)}')">
              <div class="video-play-btn">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>
              </div>
            </div>
            <video preload="metadata" src="${escapeAttribute(h.storage_url)}#t=${h.last_timestamp || 2}" style="pointer-events: none;"></video>
          </div>
          <div class="video-body">
            <h3>${escapeHtml(h.video_title)}</h3>
            <p>${escapeHtml(h.subject_name)} · Resume at ${formatTime(h.last_timestamp)}</p>
          </div>
        </article>
      `;
    }).join("");
  }
  
  // Progress List
  if (!data.enrollments.length) {
    document.querySelector("#enrolledProgressList").innerHTML = `
      <div class="empty-state">
        <h3>Not enrolled in any courses</h3>
        <p>Visit the library view and click enroll to get started.</p>
      </div>
    `;
  } else {
    document.querySelector("#enrolledProgressList").innerHTML = data.enrollments.map(e => `
      <div class="paper-item animate-fade-up" style="grid-template-columns: 1fr auto; padding: 18px 24px;">
        <div style="width: 100%;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
            <strong style="font-size:1.05rem;">${escapeHtml(e.subject_name)}</strong>
            <span style="font-size:0.85rem; font-weight:700; color:var(--accent);">${e.progress}% Completed</span>
          </div>
          <div style="width: 100%; height: 8px; border-radius: 4px; background: var(--panel-3); overflow:hidden;">
            <div style="height: 100%; width: ${e.progress}%; background: linear-gradient(90deg, var(--accent), var(--accent-3)); border-radius: 4px; transition: width 0.3s;"></div>
          </div>
        </div>
        <button class="ghost-button" onclick="goToSubjectDetail(${e.subject_id})" style="align-self: center; margin-left: 16px;">
          <span>Study desk</span>
        </button>
      </div>
    `).join("");
  }
  
  renderNotifications();
}

function goToSubjectDetail(subjectId) {
  switchTab("library");
  state.selectedSubjectId = subjectId;
  render();
}

// ----------------------------------------------------
// Master Render Orchestrator
// ----------------------------------------------------
function render() {
  renderSubjectList();
  renderSelectedSubject();
}

// ----------------------------------------------------
// Event Bindings & Init
// ----------------------------------------------------
searchInput.addEventListener("input", (e) => {
  state.search = e.target.value;
  render();
});

semesterFilter.addEventListener("change", (e) => {
  state.semester = e.target.value;
  render();
});

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function escapeAttribute(value) {
  return escapeHtml(value);
}

// Kick-off init
document.addEventListener("DOMContentLoaded", () => {
  checkAuth();
  loadContent();
});
