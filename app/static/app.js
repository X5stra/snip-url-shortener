// Snip's page. User-controlled text is assigned with textContent, never innerHTML.

import { isCurrentSelection } from "./selection.js";

const form = document.querySelector("#create-form");
const urlInput = document.querySelector("#url");
const aliasInput = document.querySelector("#alias");
const submitButton = document.querySelector("#submit");
const formError = document.querySelector("#form-error");
const result = document.querySelector("#result");
const shortLink = document.querySelector("#short-link");
const resultTarget = document.querySelector("#result-target");
const copyButton = document.querySelector("#copy");
const refreshButton = document.querySelector("#refresh");
const listStatus = document.querySelector("#list-status");
const tableWrap = document.querySelector(".table-wrap");
const linkList = document.querySelector("#link-list");
const detail = document.querySelector("#detail");

/** @type {Array<{code: string, url: string, short_url: string, click_count: number}>} */
let links = [];
/** @type {string | null} */
let selectedCode = null;
/** @type {string | null} */
let pendingDelete = null;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hide(formError);
  setBusy(true);
  const payload = { url: urlInput.value.trim() };
  const alias = aliasInput.value.trim();
  if (alias) payload.alias = alias;

  try {
    const response = await fetch("/api/links", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showError(messageFrom(body));
      return;
    }
    showResult(body);
    urlInput.value = "";
    aliasInput.value = "";
    await loadLinks(body.code);
  } catch {
    showError("Could not reach Snip. Is the server running?");
  } finally {
    setBusy(false);
  }
});

copyButton.addEventListener("click", async () => {
  const original = copyButton.textContent;
  try {
    await copyText(shortLink.textContent || "");
    copyButton.textContent = "Copied";
  } catch {
    copyButton.textContent = "Copy failed";
  }
  window.setTimeout(() => {
    copyButton.textContent = original;
  }, 1400);
});

refreshButton.addEventListener("click", () => {
  loadLinks(selectedCode);
});

linkList.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const row = button.closest("tr");
  const code = row?.dataset.code;
  if (!code) return;
  const action = button.dataset.action;
  if (action === "select") selectLink(code);
  else if (action === "copy") copyShortUrl(code, button);
  else if (action === "delete") askDelete(code);
  else if (action === "confirm") removeLink(code);
  else if (action === "cancel") {
    pendingDelete = null;
    renderLinks();
  }
});

loadLinks(null);

function setBusy(busy) {
  submitButton.disabled = busy;
  submitButton.textContent = busy ? "Shortening…" : "Shorten";
}

function showError(message) {
  formError.textContent = message;
  formError.hidden = false;
}

function hide(element) {
  element.hidden = true;
  element.textContent = "";
}

function showResult(link) {
  const href = safeHttpUrl(link.short_url);
  shortLink.textContent = link.short_url;
  if (href) shortLink.href = href;
  else shortLink.removeAttribute("href");
  resultTarget.textContent = `Points at ${link.url}`;
  result.hidden = false;
}

async function loadLinks(selectCode) {
  const selectionAtStart = selectedCode;
  listStatus.hidden = false;
  listStatus.textContent = "Loading links…";
  try {
    const response = await fetch("/api/links?limit=100", { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error("load failed");
    links = await response.json();
    // Keep a click the user made while this list was loading.
    if (selectCode && selectedCode === selectionAtStart) selectedCode = selectCode;
    if (selectedCode && !links.some((link) => link.code === selectedCode)) {
      selectedCode = null;
      detail.hidden = true;
      detail.replaceChildren();
    }
    renderLinks();
    if (selectedCode) await showDetail(selectedCode);
  } catch {
    listStatus.textContent = "Could not load links.";
    tableWrap.hidden = true;
  }
}

function renderLinks() {
  pendingDelete = pendingDelete && links.some((link) => link.code === pendingDelete) ? pendingDelete : null;
  linkList.replaceChildren();
  if (links.length === 0) {
    listStatus.hidden = false;
    listStatus.textContent = "No links yet. Shorten a URL and it will show up here.";
    tableWrap.hidden = true;
    return;
  }
  listStatus.hidden = true;
  tableWrap.hidden = false;
  for (const link of links) linkList.append(renderRow(link));
}

function renderRow(link) {
  const row = document.createElement("tr");
  row.dataset.code = link.code;
  if (link.code === selectedCode) row.classList.add("is-selected");

  const codeCell = document.createElement("th");
  codeCell.scope = "row";
  const select = document.createElement("button");
  select.type = "button";
  select.className = "code-button";
  select.dataset.action = "select";
  select.textContent = link.code;
  select.title = "Show recent clicks";
  codeCell.append(select);

  const countCell = document.createElement("td");
  countCell.className = "count";
  countCell.textContent = String(link.click_count);

  const destCell = document.createElement("td");
  destCell.className = "dest";
  destCell.textContent = link.url;
  destCell.title = link.url;

  const actionCell = document.createElement("td");
  actionCell.className = "actions";
  if (pendingDelete === link.code) {
    actionCell.append(actionButton("confirm", "Confirm", "danger"), actionButton("cancel", "Cancel", ""));
  } else {
    actionCell.append(actionButton("copy", "Copy", ""), actionButton("delete", "Delete", "danger"));
  }

  row.append(codeCell, countCell, destCell, actionCell);
  return row;
}

function actionButton(action, label, extraClass) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = extraClass ? `text-button ${extraClass}` : "text-button";
  button.dataset.action = action;
  button.textContent = label;
  return button;
}

function askDelete(code) {
  pendingDelete = code;
  renderLinks();
}

async function removeLink(code) {
  let response;
  try {
    response = await fetch(`/api/links/${encodeURIComponent(code)}`, { method: "DELETE" });
  } catch {
    // fetch rejects when the browser never gets a response. Leave Confirm in place so they can retry.
    listStatus.hidden = false;
    listStatus.textContent = "Could not reach Snip, so the link was not deleted.";
    return;
  }
  if (!response.ok) {
    listStatus.hidden = false;
    listStatus.textContent = "Could not delete that link.";
    return;
  }
  pendingDelete = null;
  if (selectedCode === code) {
    selectedCode = null;
    detail.hidden = true;
    detail.replaceChildren();
  }
  if (codeFromShortUrl(shortLink.textContent || "") === code) result.hidden = true;
  await loadLinks(selectedCode);
}

async function selectLink(code) {
  selectedCode = code;
  pendingDelete = null;
  renderLinks();
  await showDetail(code);
}

async function showDetail(code) {
  if (!isCurrentSelection(code, selectedCode)) return;
  detail.hidden = false;
  detail.replaceChildren(paragraph("Loading clicks…"));
  try {
    const response = await fetch(`/api/links/${encodeURIComponent(code)}?recent=10`, {
      headers: { Accept: "application/json" },
    });
    if (!isCurrentSelection(code, selectedCode)) return;
    if (!response.ok) throw new Error("missing");
    const body = await response.json();
    if (!isCurrentSelection(code, selectedCode, body.code)) return;
    renderDetail(body);
  } catch {
    if (!isCurrentSelection(code, selectedCode)) return;
    detail.replaceChildren(paragraph("Could not load clicks for this link."));
  }
}

function renderDetail(link) {
  const heading = document.createElement("h3");
  heading.textContent = link.code;
  const summary = document.createElement("p");
  summary.className = "help";
  const noun = link.click_count === 1 ? "click" : "clicks";
  summary.textContent = `${link.click_count} ${noun}. Newest first.`;

  detail.replaceChildren(heading, summary);
  if (!link.recent_clicks.length) {
    detail.append(paragraph("No clicks yet. Open the short link to record one."));
    return;
  }
  const list = document.createElement("ul");
  for (const click of link.recent_clicks) {
    const item = document.createElement("li");
    const when = document.createElement("span");
    when.className = "when";
    when.textContent = formatTime(click.clicked_at);
    const meta = document.createElement("span");
    const referrer = click.referrer || "Direct";
    const agent = click.user_agent || "Unknown client";
    meta.textContent = referrer;
    const agentLine = document.createElement("span");
    agentLine.className = "agent";
    agentLine.textContent = agent;
    agentLine.title = agent;
    const stack = document.createElement("span");
    stack.append(meta, document.createElement("br"), agentLine);
    item.append(when, stack);
    list.append(item);
  }
  detail.append(list);
}

async function copyShortUrl(code, button) {
  const link = links.find((item) => item.code === code);
  if (!link) return;
  const original = button.textContent;
  try {
    await copyText(link.short_url);
    button.textContent = "Copied";
  } catch {
    button.textContent = "Failed";
  }
  window.setTimeout(() => {
    if (button.isConnected) button.textContent = original;
  }, 1200);
}

function paragraph(text) {
  const element = document.createElement("p");
  element.className = "help";
  element.textContent = text;
  return element;
}

function messageFrom(payload) {
  const detailMessage = payload && payload.detail;
  if (typeof detailMessage === "string") return detailMessage;
  if (Array.isArray(detailMessage)) {
    const text = detailMessage
      .map((item) => String(item.msg || "Invalid value").replace(/^Value error,\s*/i, ""))
      .join(" ");
    return text || "Check the URL and alias, then try again.";
  }
  return "Check the URL and alias, then try again.";
}

async function readJson(response) {
  try {
    return await response.json();
  } catch {
    return {};
  }
}

function formatTime(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function codeFromShortUrl(value) {
  try {
    return new URL(value).pathname.replace(/^\//, "");
  } catch {
    return "";
  }
}

function safeHttpUrl(value) {
  if (typeof value !== "string") return null;
  if (value.startsWith("https://") || value.startsWith("http://")) return value;
  return null;
}

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      const write = navigator.clipboard.writeText(text);
      const timeout = new Promise((_, reject) => {
        window.setTimeout(() => reject(new Error("clipboard timeout")), 400);
      });
      await Promise.race([write, timeout]);
      return;
    } catch {
      // Some browsers expose clipboard but reject or hang. Try the fallback.
    }
  }
  const input = document.createElement("textarea");
  input.value = text;
  input.setAttribute("readonly", "");
  input.style.position = "fixed";
  input.style.left = "-9999px";
  document.body.append(input);
  input.select();
  const copied = document.execCommand("copy");
  input.remove();
  if (!copied) throw new Error("copy failed");
}
