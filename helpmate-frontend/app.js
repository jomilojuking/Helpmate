
// Point the page at a deployed backend by setting window.HELPMATE_API before this file loads.
const API_BASE = window.HELPMATE_API || "http://localhost:8000";
const SESSION_KEY = "helpmate_session_id";

const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const messages = document.getElementById("messages");
const welcome = document.getElementById("welcome");
const sendButton = document.getElementById("sendButton");
const errorMessage = document.getElementById("errorMessage");
const connection = document.getElementById("connection");
const connectionText = document.getElementById("connectionText");

let sessionId = sessionStorage.getItem(SESSION_KEY) || createSessionId();

function createSessionId() {
    const id = window.crypto?.randomUUID
        ? window.crypto.randomUUID()
        : `session-${Date.now()}-${Math.random().toString(16).slice(2)}`;

    sessionStorage.setItem(SESSION_KEY, id);
    return id;
}

function setConnection(isOnline) {
    const dot = connection.querySelector(".status-dot");

    dot.classList.toggle("online", isOnline);
    dot.classList.toggle("offline", !isOnline);

    connectionText.textContent = isOnline
        ? "Backend connected"
        : "Backend offline";
}

async function checkBackend() {
    try {
        const response = await fetch(`${API_BASE}/health`);

        if (!response.ok) {
            throw new Error("Health check failed");
        }

        setConnection(true);
    } catch {
        setConnection(false);
    }
}

function showError(message) {
    errorMessage.textContent = message;
    errorMessage.hidden = false;
}

function clearError() {
    errorMessage.textContent = "";
    errorMessage.hidden = true;
}

function formatAgent(agent) {
    return String(agent)
        .replace(/[_-]/g, " ")
        .replace(/\b\w/g, letter => letter.toUpperCase());
}

function addMessage(role, text, data = {}) {
    welcome.hidden = true;

    const row = document.createElement("div");
    row.className = `message ${role}`;

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = role === "user" ? "You" : "H";

    const wrap = document.createElement("div");
    wrap.className = "bubble-wrap";

    const label = document.createElement("div");
    label.className = "message-label";
    label.textContent = role === "user"
        ? "YOU"
        : data.agent
            ? `HELPMATE · ${formatAgent(data.agent)}`
            : "HELPMATE";

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = text;

    wrap.append(label, bubble);

    if (role !== "user" && Array.isArray(data.sources)) {
        const sourceList = document.createElement("div");
        sourceList.className = "source-list";

        data.sources.forEach(source => {
            if (!source || !source.url) return;

            const link = document.createElement("a");
            link.className = "source-link";
            link.href = source.url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = source.title || "View source";

            sourceList.appendChild(link);
        });

        if (sourceList.children.length > 0) {
            wrap.appendChild(sourceList);
        }
    }

    if (role !== "user" && data.disclaimer) {
        const disclaimer = document.createElement("div");
        disclaimer.className = "disclaimer";
        disclaimer.textContent = data.disclaimer;
        wrap.appendChild(disclaimer);
    }

    if (role !== "user" && data.answer_id !== "none" && data.agent) {
        wrap.appendChild(buildFeedback());
    }

    row.append(avatar, wrap);
    messages.appendChild(row);

    row.scrollIntoView({
        behavior: "smooth",
        block: "nearest"
    });
}

// Thumbs up / down under each answer. Stored by the backend for the evaluation.
function buildFeedback() {
    const box = document.createElement("div");
    box.className = "feedback";

    const prompt = document.createElement("span");
    prompt.textContent = "Was this helpful?";

    const send = async helpful => {
        box.replaceChildren();
        box.textContent = "Thanks for the feedback.";

        try {
            await fetch(`${API_BASE}/feedback`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    session_id: sessionId,
                    rating: helpful ? 5 : 1,
                    helpful
                })
            });
        } catch {
            /* feedback is best effort */
        }
    };

    const yes = document.createElement("button");
    yes.type = "button";
    yes.textContent = "Yes";
    yes.onclick = () => send(true);

    const no = document.createElement("button");
    no.type = "button";
    no.textContent = "No";
    no.onclick = () => send(false);

    box.append(prompt, yes, no);
    return box;
}

function showTyping() {
    const row = document.createElement("div");
    row.className = "message";
    row.id = "typingIndicator";

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = "H";

    const text = document.createElement("div");
    text.className = "typing";
    text.textContent = "Helpmate is thinking...";

    row.append(avatar, text);
    messages.appendChild(row);

    row.scrollIntoView({
        behavior: "smooth",
        block: "nearest"
    });
}

function removeTyping() {
    document.getElementById("typingIndicator")?.remove();
}

function resizeInput() {
    messageInput.style.height = "auto";

    messageInput.style.height =
        `${Math.min(messageInput.scrollHeight, 130)}px`;
}

async function sendMessage(message) {
    const cleanMessage = message.trim();

    if (!cleanMessage || sendButton.disabled) {
        return;
    }

    clearError();
    addMessage("user", cleanMessage);

    messageInput.value = "";
    resizeInput();

    sendButton.disabled = true;
    showTyping();

    try {
        const response = await fetch(`${API_BASE}/chat`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: cleanMessage,
                session_id: sessionId,
                profile: window.helpmateProfileContext ? window.helpmateProfileContext() : undefined
            })
        });

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            const detail = data.detail || `Request failed (${response.status})`;

            throw new Error(
                typeof detail === "string"
                    ? detail
                    : JSON.stringify(detail)
            );
        }

        removeTyping();

        if (data.session_id) {
            sessionId = data.session_id;
            sessionStorage.setItem(SESSION_KEY, sessionId);
        }

        addMessage(
            "assistant",
            data.answer || "I couldn't find a response to that question.",
            data
        );

        setConnection(true);
    } catch (error) {
        removeTyping();
        setConnection(false);

        showError(
            `Couldn't connect to Helpmate. Make sure the backend is running at ${API_BASE} and its CORS settings allow this frontend. Details: ${error.message}`
        );
    } finally {
        sendButton.disabled = false;
        messageInput.focus();
    }
}

chatForm.addEventListener("submit", event => {
    event.preventDefault();
    sendMessage(messageInput.value);
});

messageInput.addEventListener("input", resizeInput);

messageInput.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        chatForm.requestSubmit();
    }
});

document.querySelectorAll("[data-prompt]").forEach(button => {
    button.addEventListener("click", () => {
        const prompt = button.dataset.prompt;
        messageInput.value = prompt;
        resizeInput();
        sendMessage(prompt);
    });
});

document.getElementById("newChat").addEventListener("click", () => {
    messages.replaceChildren();
    welcome.hidden = false;
    clearError();

    sessionId = createSessionId();
    messageInput.value = "";
    resizeInput();
    messageInput.focus();
});

checkBackend();
