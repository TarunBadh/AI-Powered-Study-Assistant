const uploadForm = document.getElementById("uploadForm");
const pdfFileInput = document.getElementById("pdfFile");

const summaryBtn = document.getElementById("summaryBtn");
const flashcardsBtn = document.getElementById("flashcardsBtn");
const quizBtn = document.getElementById("quizBtn");
const askBtn = document.getElementById("askBtn");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const itemCountSelect = document.getElementById("itemCount");

const uploadStatus = document.getElementById("uploadStatus");
const actionStatus = document.getElementById("actionStatus");

const summaryOutput = document.getElementById("summaryOutput");
const flashcardsOutput = document.getElementById("flashcardsOutput");
const quizOutput = document.getElementById("quizOutput");
const answerOutput = document.getElementById("answerOutput");
const questionInput = document.getElementById("questionInput");
const docMeta = document.getElementById("docMeta");

let currentDocId = null;
let currentDocumentText = "";

function getSelectedCount() {
  const raw = Number(itemCountSelect.value);
  if (!Number.isFinite(raw)) {
    return 10;
  }
  return Math.max(1, Math.min(20, Math.floor(raw)));
}

function setStatus(element, message, isError = false) {
  element.textContent = message;
  element.classList.toggle("error", isError);
}

function setLoading(button, isLoading, label) {
  if (!button.dataset.originalLabel) {
    button.dataset.originalLabel = button.textContent;
  }

  if (isLoading) {
    button.classList.add("is-loading");
    button.textContent = label;
    button.disabled = true;
    return;
  }

  button.classList.remove("is-loading");
  button.textContent = button.dataset.originalLabel;
  if (currentDocId) {
    setButtonsEnabled(true);
  }
}

function setButtonsEnabled(enabled) {
  summaryBtn.disabled = !enabled;
  flashcardsBtn.disabled = !enabled;
  quizBtn.disabled = !enabled;
  askBtn.disabled = !enabled;
}

function renderCards(items, container, titlePrefix = "Q") {
  container.innerHTML = "";
  if (!items.length) {
    container.textContent = "No items generated.";
    return;
  }

  items.forEach((item, index) => {
    const wrapper = document.createElement("article");
    wrapper.className = titlePrefix === "Flashcard" ? "card-item" : "quiz-item";

    const heading = document.createElement("h3");
    heading.textContent = `${titlePrefix} ${index + 1}`;

    const q = document.createElement("p");
    const qStrong = document.createElement("strong");
    qStrong.textContent = "Question:";
    q.appendChild(qStrong);
    q.append(` ${item.question || ""}`);

    const a = document.createElement("p");
    const aStrong = document.createElement("strong");
    aStrong.textContent = "Answer:";
    a.appendChild(aStrong);
    a.append(` ${item.answer || ""}`);

    wrapper.appendChild(heading);
    wrapper.appendChild(q);
    wrapper.appendChild(a);
    container.appendChild(wrapper);
  });
}

async function postJSON(url, body) {
  return apiRequest(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function normalizeErrorMessage(error) {
  const raw = (error && error.message ? String(error.message) : "").toLowerCase();
  if (raw.includes("failed to fetch") || raw.includes("networkerror") || raw.includes("network request failed")) {
    return "Cannot connect to server. Start Flask and open http://127.0.0.1:5000.";
  }
  if (raw.includes("aborted") || raw.includes("timeout")) {
    return "Request timed out. Please try again.";
  }
  return error.message || "Something went wrong.";
}

async function parseResponsePayload(response) {
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      return await response.json();
    } catch {
      return null;
    }
  }

  try {
    const text = await response.text();
    return text ? { error: text.slice(0, 240) } : null;
  } catch {
    return null;
  }
}

async function apiRequest(url, options) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 45000);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
    });

    const payload = await parseResponsePayload(response);
    if (!response.ok) {
      throw new Error((payload && payload.error) || `Request failed with status ${response.status}.`);
    }

    return payload || {};
  } catch (error) {
    throw new Error(normalizeErrorMessage(error));
  } finally {
    clearTimeout(timeoutId);
  }
}

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const file = pdfFileInput.files[0];
  if (!file) {
    uploadStatus.textContent = "Please choose a PDF file.";
    return;
  }

  const formData = new FormData();
  formData.append("file", file);

  setLoading(uploadForm.querySelector("button"), true, "Uploading...");
  setStatus(uploadStatus, "Uploading and reading PDF...");

  try {
    const data = await apiRequest("/upload", {
      method: "POST",
      body: formData,
    });

    currentDocId = data.doc_id;
    currentDocumentText = data.document_text || "";
    setButtonsEnabled(true);
    setStatus(uploadStatus, `Uploaded: ${data.filename} (${data.char_count} characters extracted)`);
    setStatus(actionStatus, "Ready. Choose a feature to generate output.");

    docMeta.innerHTML = "";
    const filePill = document.createElement("span");
    filePill.className = "meta-pill";
    filePill.textContent = `File: ${data.filename}`;
    const charPill = document.createElement("span");
    charPill.className = "meta-pill";
    charPill.textContent = `Characters: ${data.char_count}`;
    docMeta.appendChild(filePill);
    docMeta.appendChild(charPill);

    summaryOutput.textContent = "";
    flashcardsOutput.textContent = "";
    quizOutput.textContent = "";
    answerOutput.textContent = "";
  } catch (error) {
    setButtonsEnabled(false);
    currentDocId = null;
    currentDocumentText = "";
    setStatus(uploadStatus, normalizeErrorMessage(error), true);
  } finally {
    setLoading(uploadForm.querySelector("button"), false);
  }
});

summaryBtn.addEventListener("click", async () => {
  setLoading(summaryBtn, true, "Generating...");
  setStatus(actionStatus, "Generating detailed summary...");
  try {
    const data = await postJSON("/summary", {
      doc_id: currentDocId,
      document_text: currentDocumentText,
    });
    summaryOutput.textContent = data.summary;
    setStatus(actionStatus, "Summary ready.");
  } catch (error) {
    setStatus(actionStatus, normalizeErrorMessage(error), true);
  } finally {
    setLoading(summaryBtn, false);
  }
});

flashcardsBtn.addEventListener("click", async () => {
  const count = getSelectedCount();
  setLoading(flashcardsBtn, true, "Generating...");
  setStatus(actionStatus, `Generating ${count} flashcards...`);
  try {
    const data = await postJSON("/flashcards", {
      doc_id: currentDocId,
      document_text: currentDocumentText,
      count,
    });
    renderCards(data.flashcards || [], flashcardsOutput, "Flashcard");
    setStatus(actionStatus, `Flashcards ready (${(data.flashcards || []).length}).`);
  } catch (error) {
    setStatus(actionStatus, normalizeErrorMessage(error), true);
  } finally {
    setLoading(flashcardsBtn, false);
  }
});

quizBtn.addEventListener("click", async () => {
  const count = getSelectedCount();
  setLoading(quizBtn, true, "Generating...");
  setStatus(actionStatus, `Generating ${count} quiz items...`);
  try {
    const data = await postJSON("/quiz", {
      doc_id: currentDocId,
      document_text: currentDocumentText,
      count,
    });
    renderCards(data.quiz || [], quizOutput, "Q");
    setStatus(actionStatus, `Quiz ready (${(data.quiz || []).length}).`);
  } catch (error) {
    setStatus(actionStatus, normalizeErrorMessage(error), true);
  } finally {
    setLoading(quizBtn, false);
  }
});

askBtn.addEventListener("click", async () => {
  const question = questionInput.value.trim();
  if (!question) {
    answerOutput.textContent = "Enter a question first.";
    return;
  }

  setLoading(askBtn, true, "Thinking...");
  answerOutput.textContent = "Thinking...";
  try {
    const data = await postJSON("/ask", {
      doc_id: currentDocId,
      document_text: currentDocumentText,
      question,
    });
    answerOutput.textContent = data.answer;
  } catch (error) {
    answerOutput.textContent = normalizeErrorMessage(error);
  } finally {
    setLoading(askBtn, false);
  }
});

questionInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    askBtn.click();
  }
});

function applyTheme(theme) {
  document.body.classList.toggle("dark", theme === "dark");
  localStorage.setItem("studyAssistantTheme", theme);
}

themeToggleBtn.addEventListener("click", () => {
  const isDark = document.body.classList.contains("dark");
  applyTheme(isDark ? "light" : "dark");
});

applyTheme(localStorage.getItem("studyAssistantTheme") || "light");
