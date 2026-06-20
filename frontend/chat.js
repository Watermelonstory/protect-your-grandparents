/**
 * Protect Your Grandparents — Chat Interface
 *
 * This file handles:
 *  1. Name gate (first screen)
 *  2. Saving user name to localStorage
 *  3. Sending messages to the n8n webhook
 *  4. Displaying AI responses with risk level formatting
 *
 * =========================================================
 *  ⚙️  SESSION 2 SETUP — UPDATE THIS URL
 *  After you create the n8n workflow in Session 2,
 *  paste your webhook URL here:
 * =========================================================
 */
const WEBHOOK_URL = "YOUR_N8N_WEBHOOK_URL_HERE";
// Example: "https://n8n.calacdigitalai.com/webhook/scam-check"

// ============================================================
//  Name Gate Logic
// ============================================================

const nameGate   = document.getElementById("nameGate");
const chatPage   = document.getElementById("chatPage");
const nameForm   = document.getElementById("nameForm");
const nameInput  = document.getElementById("userNameInput");
const nameError  = document.getElementById("nameError");
const welcomeEl  = document.getElementById("welcomeName");

function getUserName() {
  return localStorage.getItem("pyg_user_name") || null;
}

function saveUserName(name) {
  localStorage.setItem("pyg_user_name", name.trim());
}

function showChat(name) {
  nameGate.style.display   = "none";
  chatPage.classList.add("active");
  welcomeEl.textContent    = `Welcome, ${name} 👋`;
  document.title           = `Hi ${name} — Scam Checker`;
  showWelcomeMessage(name);
}

// Check if already logged in from a previous visit
const existingName = getUserName();
if (existingName) {
  showChat(existingName);
}

// Handle name form submission
nameForm.addEventListener("submit", function (e) {
  e.preventDefault();
  const name = nameInput.value.trim();
  if (!name || name.length < 1) {
    nameError.style.display = "block";
    nameInput.focus();
    return;
  }
  nameError.style.display = "none";
  saveUserName(name);
  showChat(name);
});

// ============================================================
//  Chat Core
// ============================================================

const chatBody = document.getElementById("chatBody");
const userInput = document.getElementById("userInput");
const sendBtn   = document.getElementById("sendBtn");

let isWaiting = false;

/**
 * Appends a message bubble to the chat.
 * @param {string} role - "user" or "bot"
 * @param {string} content - Text to display (supports pre-wrap)
 * @param {object} options - { riskLevel: "low"|"medium"|"high" }
 */
function appendMessage(role, content, options = {}) {
  const wrapper = document.createElement("div");
  wrapper.className = `message ${role}`;

  const label = document.createElement("div");
  label.className = "message-label";
  label.textContent = role === "user" ? "You" : "Scam Checker";
  wrapper.appendChild(label);

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";

  // If bot and risk level is present, prepend the badge
  if (role === "bot" && options.riskLevel) {
    const badge = document.createElement("span");
    const level = options.riskLevel.toLowerCase();
    badge.className = `risk-badge risk-${level}`;
    badge.textContent = `Risk Level: ${options.riskLevel.toUpperCase()}`;
    bubble.appendChild(badge);
    bubble.appendChild(document.createElement("br"));
    bubble.appendChild(document.createElement("br"));
  }

  const text = document.createTextNode(content);
  bubble.appendChild(text);

  // If high risk, add a strong warning box below the message
  if (role === "bot" && options.riskLevel && options.riskLevel.toLowerCase() === "high") {
    const warn = document.createElement("div");
    warn.className = "warning-box";
    warn.textContent = "Do not send money, gift cards, or personal information. Contact a trusted family member first.";
    wrapper.appendChild(bubble);
    wrapper.appendChild(warn);
  } else {
    wrapper.appendChild(bubble);
  }

  chatBody.appendChild(wrapper);
  scrollToBottom();
  return wrapper;
}

/**
 * Shows animated typing indicator (three bouncing dots).
 */
function showTyping() {
  const wrapper = document.createElement("div");
  wrapper.className = "message bot";
  wrapper.id = "typingIndicator";

  const indicator = document.createElement("div");
  indicator.className = "typing-indicator";
  for (let i = 0; i < 3; i++) {
    const dot = document.createElement("div");
    dot.className = "typing-dot";
    indicator.appendChild(dot);
  }
  wrapper.appendChild(indicator);
  chatBody.appendChild(wrapper);
  scrollToBottom();
}

function hideTyping() {
  const el = document.getElementById("typingIndicator");
  if (el) el.remove();
}

function scrollToBottom() {
  chatBody.scrollTop = chatBody.scrollHeight;
}

/**
 * Show the initial welcome message when user enters their name.
 */
function showWelcomeMessage(name) {
  const greeting = `Hello, ${name}! 👋 I am your Scam Protection Assistant.

I am here to help you figure out if a phone call, text message, email, or situation might be a scam.

To get started, please paste the suspicious message below — or describe in your own words what happened. I will give you an honest assessment and tell you what to watch out for.

Remember: you can always call a family member before doing anything with money or personal information. That is always the right choice.`;

  appendMessage("bot", greeting);
}

// ============================================================
//  Sending a Message
// ============================================================

async function sendMessage() {
  if (isWaiting) return;

  const text = userInput.value.trim();
  if (!text) return;

  // Don't allow sending if webhook isn't configured yet
  if (WEBHOOK_URL === "YOUR_N8N_WEBHOOK_URL_HERE") {
    appendMessage("bot", "⚠️ The chatbot is not connected yet. The webhook URL needs to be set up in Session 2. Please check back soon!");
    return;
  }

  // Show user's message
  appendMessage("user", text);
  userInput.value = "";
  userInput.style.height = "auto";

  // Disable input while waiting
  isWaiting = true;
  sendBtn.disabled = true;
  userInput.disabled = true;

  showTyping();

  try {
    const userName = getUserName() || "Friend";

    const response = await fetch(WEBHOOK_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        message: text,
        userName: userName,
        timestamp: new Date().toISOString(),
      }),
    });

    if (!response.ok) {
      throw new Error(`Server error: ${response.status}`);
    }

    const data = await response.json();

    hideTyping();

    // Expected response shape from n8n:
    // { reply: "...", riskLevel: "low" | "medium" | "high" }
    const reply     = data.reply     || data.text   || data.message || JSON.stringify(data);
    const riskLevel = data.riskLevel || data.risk   || null;

    appendMessage("bot", reply, { riskLevel });

  } catch (err) {
    hideTyping();
    console.error("Chat error:", err);
    appendMessage("bot",
      "I am sorry — I had trouble reaching the assistant right now. " +
      "Please check that n8n is running and the webhook is active, then try again.\n\n" +
      "In the meantime, if this is urgent, please call a trusted family member."
    );
  } finally {
    isWaiting = false;
    sendBtn.disabled = false;
    userInput.disabled = false;
    userInput.focus();
  }
}

// ============================================================
//  Input Handlers
// ============================================================

sendBtn.addEventListener("click", sendMessage);

userInput.addEventListener("keydown", function (e) {
  // Enter sends; Shift+Enter adds a new line
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// Auto-resize textarea as user types
userInput.addEventListener("input", function () {
  this.style.height = "auto";
  this.style.height = Math.min(this.scrollHeight, 160) + "px";
});
