function showToast(message) {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => {
    toast.classList.remove("show");
  }, 2600);
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-open-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dialog = document.getElementById(btn.dataset.openDialog);
      if (dialog && typeof dialog.showModal === "function") {
        dialog.showModal();
      }
    });
  });

  document.querySelectorAll("[data-close-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dialog = document.getElementById(btn.dataset.closeDialog);
      if (dialog) dialog.close();
    });
  });

  // Fallback for browsers without native <dialog closedby="any"> support
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    const isOutside = (event, dialog) => {
      const rect = dialog.getBoundingClientRect();
      return (
        event.clientX < rect.left ||
        event.clientX > rect.right ||
        event.clientY < rect.top ||
        event.clientY > rect.bottom
      );
    };
    document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
      let pressedOutside = false;
      dialog.addEventListener("pointerdown", (e) => {
        pressedOutside = isOutside(e, dialog);
      });
      dialog.addEventListener("pointerup", (e) => {
        if (pressedOutside && isOutside(e, dialog)) {
          dialog.close();
        }
      });
    });
  }

  // Overview project search & status filter
  const projectSearch = document.getElementById("projectSearch");
  const projectStatusFilter = document.getElementById("projectStatusFilter");
  const applyProjectFilters = () => {
    const query = (projectSearch?.value || "").trim().toLowerCase();
    const status = projectStatusFilter?.value || "all";
    document.querySelectorAll(".project-card").forEach((card) => {
      const matchesText = !query || (card.dataset.title || "").includes(query);
      const matchesStatus = status === "all" || card.dataset.status === status;
      card.classList.toggle("hidden", !(matchesText && matchesStatus));
    });
  };
  if (projectSearch) projectSearch.addEventListener("input", applyProjectFilters);
  if (projectStatusFilter) projectStatusFilter.addEventListener("change", applyProjectFilters);

  // Workspace Board / List toggle & task filtering
  const boardView = document.getElementById("boardView");
  const listView = document.getElementById("listView");
  const btnBoard = document.getElementById("btnBoardView");
  const btnList = document.getElementById("btnListView");

  if (btnBoard && btnList && boardView && listView) {
    btnBoard.addEventListener("click", () => {
      boardView.classList.remove("hidden");
      listView.classList.add("hidden");
      btnBoard.className = "btn btn-secondary btn-sm";
      btnList.className = "btn btn-ghost btn-sm";
    });
    btnList.addEventListener("click", () => {
      listView.classList.remove("hidden");
      boardView.classList.add("hidden");
      btnList.className = "btn btn-secondary btn-sm";
      btnBoard.className = "btn btn-ghost btn-sm";
    });
  }

  const searchInput = document.getElementById("taskSearch");
  const priorityFilter = document.getElementById("priorityFilter");
  const applyTaskFilters = () => {
    const query = (searchInput?.value || "").trim().toLowerCase();
    const priority = priorityFilter?.value || "all";
    document.querySelectorAll(".task-card, .task-row").forEach((el) => {
      const matchesTitle = !query || (el.dataset.title || "").includes(query);
      const matchesPriority = priority === "all" || el.dataset.priority === priority;
      el.classList.toggle("hidden", !(matchesTitle && matchesPriority));
    });
  };
  if (searchInput) searchInput.addEventListener("input", applyTaskFilters);
  if (priorityFilter) priorityFilter.addEventListener("change", applyTaskFilters);
});

async function apiRequest(url, method, payload) {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: payload !== undefined ? JSON.stringify(payload) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

// --- Overview & Project Actions ---

async function createProject(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.target).entries());
  try {
    await apiRequest("/api/projects", "POST", payload);
    showToast("Project created");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function openSynopsisModal(projectId) {
  try {
    const project = await apiRequest(`/api/projects/${projectId}`, "GET");
    document.getElementById("synId").value = project.id;
    document.getElementById("synName").value = project.name || "";
    document.getElementById("synCategory").value = project.category || "";
    document.getElementById("synStatus").value = project.status || "in_review";
    document.getElementById("synText").value = project.synopsis || project.description || "";
    document.getElementById("synWorkspaceLink").href = `/projects?project_id=${project.id}`;

    const fbWrap = document.getElementById("synFeedbackWrap");
    const fbText = document.getElementById("synFeedbackText");
    if (project.feedback_note) {
      fbText.textContent = `Supervisor feedback: ${project.feedback_note}`;
      fbWrap.classList.remove("hidden");
    } else {
      fbWrap.classList.add("hidden");
    }

    document.getElementById("synopsisDialog").showModal();
  } catch (err) {
    showToast(err.message);
  }
}

async function saveSynopsis(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.target).entries());
  const id = payload.id;
  try {
    await apiRequest(`/api/projects/${id}`, "PATCH", payload);
    showToast("Synopsis updated");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteProject(projectId) {
  try {
    await apiRequest(`/api/projects/${projectId}`, "DELETE");
    showToast("Project deleted");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

// --- Workspace Task & Milestone Actions ---

async function createTask(event, projectId) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.target).entries());
  payload.project_id = projectId;
  try {
    await apiRequest("/api/tasks", "POST", payload);
    showToast("Task added");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function updateTaskStatus(taskId, status) {
  try {
    await apiRequest(`/api/tasks/${taskId}`, "PATCH", { status });
    showToast("Task updated");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteTask(taskId) {
  try {
    await apiRequest(`/api/tasks/${taskId}`, "DELETE");
    showToast("Task deleted");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function createMilestone(event, projectId) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.target).entries());
  payload.project_id = projectId;
  try {
    await apiRequest("/api/milestones", "POST", payload);
    showToast("Milestone added");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function toggleMilestone(milestoneId, completed) {
  try {
    await apiRequest(`/api/milestones/${milestoneId}`, "PATCH", { completed });
    showToast(completed ? "Milestone completed" : "Milestone reopened");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteMilestone(milestoneId) {
  try {
    await apiRequest(`/api/milestones/${milestoneId}`, "DELETE");
    showToast("Milestone removed");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

// --- Supervisor Actions ---

async function updateSupervisor(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.target).entries());
  try {
    await apiRequest("/api/supervisor", "PATCH", payload);
    showToast("Supervisor profile updated");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function createMeeting(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.target).entries());
  try {
    await apiRequest("/api/meetings", "POST", payload);
    showToast("Meeting scheduled");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function updateMeetingStatus(meetingId, status) {
  try {
    await apiRequest(`/api/meetings/${meetingId}`, "PATCH", { status });
    showToast("Meeting updated");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteMeeting(meetingId) {
  try {
    await apiRequest(`/api/meetings/${meetingId}`, "DELETE");
    showToast("Meeting removed");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function sendMessage(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.target).entries());
  payload.sender = "student";
  try {
    await apiRequest("/api/messages", "POST", payload);
    showToast("Message sent to supervisor");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}

async function markMessageRead(messageId) {
  try {
    await apiRequest(`/api/messages/${messageId}/read`, "PATCH");
    showToast("Marked as read");
    window.location.reload();
  } catch (err) {
    showToast(err.message);
  }
}
