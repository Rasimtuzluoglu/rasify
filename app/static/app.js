/* rasify — arayüz mantığı (bağımlılık yok) */

const STORAGE_KEY = "rasify.jobId";
const POLL_FAST = 1000;
const POLL_SLOW = 3000;

const els = {
  form: document.getElementById("form"),
  textarea: document.getElementById("urls"),
  submit: document.getElementById("submit"),
  paste: document.getElementById("paste"),
  formError: document.getElementById("form-error"),
  steps: document.getElementById("steps"),
  results: document.getElementById("results"),
  list: document.getElementById("list"),
  counter: document.getElementById("counter"),
  overallPct: document.getElementById("overall-pct"),
  overallSummary: document.getElementById("overall-summary"),
  overallTrack: document.getElementById("overall-track"),
  overallFill: document.getElementById("overall-fill"),
  notice: document.getElementById("notice"),
  zip: document.getElementById("zip"),
  clear: document.getElementById("clear"),
  toasts: document.getElementById("toasts"),
  bitrate: document.getElementById("bitrate"),
  hint: document.getElementById("hint"),
  ttl: document.getElementById("ttl"),
  theme: document.getElementById("theme"),
  qr: document.getElementById("qr"),
  qrImg: document.getElementById("qr-img"),
  qrUrl: document.getElementById("qr-url"),
  history: document.getElementById("history"),
  historyList: document.getElementById("history-list"),
  historyClear: document.getElementById("history-clear"),
};

const state = {
  jobId: null,
  job: null,
  health: null,
  rows: new Map(),
  timer: null,
  failures: 0,
};

const STATUS_TEXT = {
  queued: "Sırada",
  downloading: "İndiriliyor",
  converting: "Çevriliyor",
  done: "Hazır",
  error: "Hata",
  canceled: "İptal",
};

/* ---------- yardımcılar ---------- */

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.detail || `İstek başarısız (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return data;
}

function toast(message, kind = "info") {
  const el = document.createElement("div");
  el.className = "toast" + (kind === "error" ? " is-error" : "");
  el.textContent = message;
  els.toasts.append(el);
  const life = kind === "error" ? 6500 : 3200;
  setTimeout(() => {
    el.style.transition = "opacity .3s ease";
    el.style.opacity = "0";
    setTimeout(() => el.remove(), 320);
  }, life);
}

function showFormError(message) {
  els.formError.textContent = message;
  els.formError.hidden = false;
}

function hideFormError() {
  els.formError.hidden = true;
  els.formError.textContent = "";
}

function setLoading(loading) {
  els.submit.classList.toggle("is-loading", loading);
  els.submit.disabled = loading;
  els.submit.setAttribute("aria-busy", String(loading));
  const label = els.submit.querySelector(".btn-label");
  if (label) label.textContent = loading ? "Hazırlanıyor…" : "Dönüştür";
  els.textarea.readOnly = loading;
}

function formatBytes(bytes) {
  if (!bytes) return "";
  const mb = bytes / (1024 * 1024);
  if (mb >= 1) return `${mb.toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/* ---------- tema ---------- */

const THEMES = ["auto", "light", "dark"];
const THEME_LABEL = { auto: "otomatik", light: "açık", dark: "koyu" };

function applyTheme(theme) {
  const value = THEMES.includes(theme) ? theme : "auto";
  document.documentElement.dataset.theme = value;
  try {
    localStorage.setItem("rasify.theme", value);
  } catch {
    /* gizli mod */
  }
  els.theme.setAttribute("aria-label", `Tema: ${THEME_LABEL[value]}`);
  els.theme.title = `Tema: ${THEME_LABEL[value]}`;
}

els.theme.addEventListener("click", () => {
  const current = document.documentElement.dataset.theme || "auto";
  const next = THEMES[(THEMES.indexOf(current) + 1) % THEMES.length];
  applyTheme(next);
});

applyTheme(document.documentElement.dataset.theme || "auto");

/* ---------- pano kısayolu ---------- */

const canReadClipboard =
  window.isSecureContext &&
  typeof navigator.clipboard?.readText === "function";

function appendFromClipboard(text) {
  const incoming = text.trim();
  if (!incoming) {
    toast("Pano boş görünüyor.");
    return;
  }
  const current = els.textarea.value.trim();
  els.textarea.value = current ? `${current}\n${incoming}` : incoming;
  hideFormError();
  els.textarea.focus();
  const end = els.textarea.value.length;
  els.textarea.setSelectionRange(end, end);
  toast("Panodan eklendi.");
}

if (canReadClipboard) {
  els.paste.hidden = false;
  els.paste.addEventListener("click", async () => {
    try {
      appendFromClipboard(await navigator.clipboard.readText());
    } catch {
      toast("Panoya erişilemedi.", "error");
    }
  });
}

/* ---------- gönderim ---------- */

els.form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideFormError();

  const text = els.textarea.value.trim();
  if (!text) {
    showFormError("En az bir YouTube linki yapıştır.");
    els.textarea.focus();
    return;
  }

  setLoading(true);
  try {
    const job = await api("/api/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    els.textarea.value = "";
    startJob(job);
    loadHistory();
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    els.results.scrollIntoView({
      behavior: reduceMotion ? "auto" : "smooth",
      block: "start",
    });
  } catch (error) {
    showFormError(error.message);
  } finally {
    setLoading(false);
  }
});

els.textarea.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    els.form.requestSubmit();
  }
});

/* ---------- iş akışı ---------- */

function startJob(job) {
  state.job = job;
  state.jobId = job.id;
  state.failures = 0;
  state.rows.clear();
  els.list.replaceChildren();
  els.results.hidden = false;
  els.steps.hidden = true;
  localStorage.setItem(STORAGE_KEY, job.id);
  render(job);
  if (!job.counts.finished) schedulePoll(400);
}

function reset({ notify = null } = {}) {
  clearTimeout(state.timer);
  state.jobId = null;
  state.job = null;
  state.failures = 0;
  state.rows.clear();
  els.list.replaceChildren();
  els.results.hidden = true;
  els.steps.hidden = false;
  els.zip.disabled = true;
  els.counter.textContent = "";
  els.notice.hidden = true;
  setOverall(0, "");
  localStorage.removeItem(STORAGE_KEY);
  if (notify) toast(notify, "error");
}

async function clearJob() {
  reset();
}

els.clear.addEventListener("click", clearJob);

els.zip.addEventListener("click", () => {
  if (!state.job?.zipUrl) return;
  toast("İndirme başladı.");
  const link = document.createElement("a");
  link.href = state.job.zipUrl;
  link.download = "";
  document.body.append(link);
  link.click();
  link.remove();
});

/* ---------- genel ilerleme ---------- */

function overallPercent(items) {
  if (!items.length) return 0;
  let sum = 0;
  for (const item of items) {
    if (item.status === "done" || item.status === "error" || item.status === "canceled") {
      sum += 100;
    } else if (item.status === "downloading" || item.status === "converting") {
      sum += Math.max(0, Math.min(100, item.percent || 0));
    }
  }
  return Math.round(sum / items.length);
}

function overallSummary(job) {
  const { counts, items } = job;
  const settled = counts.done + counts.error + counts.canceled;
  const parts = [];

  if (counts.finished) {
    parts.push(`${counts.done}/${counts.total} hazır`);
    if (counts.error) parts.push(`${counts.error} hata`);
    if (counts.canceled) parts.push(`${counts.canceled} iptal`);
    if (!counts.error && !counts.canceled) {
      const totalSize = items.reduce((sum, item) => sum + (item.size || 0), 0);
      if (totalSize) parts.push(formatBytes(totalSize));
    }
  } else {
    parts.push(`${settled}/${counts.total} video`);
    if (counts.error) parts.push(`${counts.error} hata`);
    if (counts.active) {
      const converting = items.some((item) => item.status === "converting");
      parts.push(`${counts.active} ${converting ? "çevriliyor" : "indiriliyor"}`);
    }
  }

  return parts.join(" · ");
}

function setOverall(percent, summary) {
  const value = Math.max(0, Math.min(100, percent));
  const text = `${value}%`;
  if (els.overallPct.textContent !== text) els.overallPct.textContent = text;
  if (els.overallSummary.textContent !== summary) {
    els.overallSummary.textContent = summary;
  }
  els.overallFill.style.transform = `scaleX(${value / 100})`;
  els.overallTrack.setAttribute("aria-valuenow", String(value));
  els.overallTrack.setAttribute("aria-valuetext", `%${value} tamamlandı`);
}

/* ---------- çizim ---------- */

function render(job) {
  state.job = job;
  const { counts } = job;
  const parts = [`${counts.done} / ${counts.total} hazır`];
  if (counts.error) parts.push(`${counts.error} hata`);
  if (counts.canceled) parts.push(`${counts.canceled} iptal`);
  const counterText = parts.join(" · ");
  if (els.counter.textContent !== counterText) els.counter.textContent = counterText;

  const rawOverall = overallPercent(job.items);
  let shownOverall = rawOverall;
  if (counts.finished && (counts.error || counts.canceled)) {
    // Hata/iptal varsa "yüzde 100" yanıltıcı olur: başarı oranını göster.
    shownOverall = Math.round((counts.done / counts.total) * 100);
  } else if (!counts.finished && rawOverall >= 100) {
    shownOverall = 99;
  }
  setOverall(shownOverall, overallSummary(job));

  const notices = [];
  if (job.playlistTruncated) {
    const limit = state.health?.maxPlaylistItems ?? 50;
    notices.push(`Playlist ${limit} videoda kesildi; kalanları ayrı bir liste olarak ekleyebilirsin.`);
  }
  if (job.rejected?.length) {
    notices.push(`Atlanan ${job.rejected.length} link: ${job.rejected.slice(0, 3).join(" · ")}`);
  }
  const noticeText = notices.join(" ");
  if (els.notice.textContent !== noticeText) els.notice.textContent = noticeText;
  els.notice.hidden = notices.length === 0;

  for (const item of job.items) {
    let row = state.rows.get(item.id);
    if (!row) {
      row = createRow(item);
      state.rows.set(item.id, row);
      els.list.append(row);
    }
    updateRow(row, item);
  }

  els.zip.disabled = counts.done === 0;
  els.zip.textContent = counts.done ? `ZIP indir (${counts.done})` : "ZIP indir";
}

function createRow(item) {
  const row = document.createElement("li");
  row.className = "item";
  row.style.setProperty("--i", String(Math.min(Math.max(item.index - 1, 0), 6)));

  const thumb = document.createElement("div");
  thumb.className = "thumb";
  const img = new Image();
  img.alt = "";
  img.decoding = "async";
  img.referrerPolicy = "no-referrer";
  img.addEventListener("error", () => img.remove(), { once: true });
  thumb.append(img);
  img.src = item.thumb;

  const body = document.createElement("div");
  body.className = "item-body";

  const title = document.createElement("p");
  title.className = "item-title";

  const meta = document.createElement("p");
  meta.className = "item-meta";
  const chip = document.createElement("span");
  chip.className = "chip";
  const dot = document.createElement("span");
  dot.className = "dot";
  dot.setAttribute("aria-hidden", "true");
  const label = document.createElement("span");
  label.className = "status";
  chip.append(dot, label);
  const extra = document.createElement("span");
  extra.className = "item-extra";
  meta.append(chip, extra);

  const track = document.createElement("div");
  track.className = "track";
  track.setAttribute("role", "progressbar");
  track.setAttribute("aria-valuemin", "0");
  track.setAttribute("aria-valuemax", "100");
  const fill = document.createElement("div");
  fill.className = "fill";
  track.append(fill);

  body.append(title, meta, track);

  const actions = document.createElement("div");
  actions.className = "item-actions";

  row.append(thumb, body, actions);
  row._parts = { title, label, extra, track, fill, actions };
  return row;
}

function updateRow(row, item) {
  const { title, label, extra, track, fill, actions } = row._parts;
  row.dataset.status = item.status;

  if (title.textContent !== item.title) {
    title.textContent = item.title;
    track.setAttribute("aria-label", `İlerleme: ${item.title}`);
  }

  let statusText = STATUS_TEXT[item.status] || item.status;
  let detail = "";
  let detailIsError = false;

  if (item.status === "downloading") {
    const bits = [];
    if (item.percent > 0) bits.push(`%${Math.floor(item.percent)}`);
    if (item.speed) bits.push(item.speed);
    if (item.eta) bits.push(`kalan ${item.eta}`);
    detail = bits.join(" · ");
    track.setAttribute("aria-valuetext", `%${Math.floor(Math.max(0, item.percent))} indirildi`);
  } else if (item.status === "converting") {
    track.removeAttribute("aria-valuenow");
    track.setAttribute("aria-valuetext", "Dosya dönüştürülüyor");
  } else if (item.status === "done") {
    detail = formatBytes(item.size);
  } else if (item.status === "error") {
    detail = item.error || "İndirilemedi";
    detailIsError = true;
  } else if (item.status === "canceled") {
    detail = item.error || "İptal edildi";
  }

  if (item.status !== "downloading" && item.status !== "converting") {
    track.removeAttribute("aria-valuetext");
  }

  if (label.textContent !== statusText) label.textContent = statusText;
  if (extra.textContent !== detail) extra.textContent = detail;
  extra.classList.toggle("err", detailIsError);

  const percent =
    item.status === "done" || item.status === "converting" ? 100 : item.percent;
  const clamped = Math.max(0, Math.min(100, percent));
  fill.style.transform = `scaleX(${clamped / 100})`;
  if (item.status !== "converting") {
    track.setAttribute("aria-valuenow", String(Math.round(clamped)));
  }

  const active =
    item.status === "downloading" || item.status === "converting" || item.status === "queued";
  const kind = item.downloadUrl
    ? "download"
    : item.canRetry
      ? "retry"
      : active
        ? "cancel"
        : "";

  if (actions.dataset.kind !== kind) {
    actions.dataset.kind = kind;
    actions.replaceChildren();
    const jobId = state.jobId;

    if (kind === "download") {
      const link = document.createElement("a");
      link.className = "btn btn-xs";
      link.textContent = "MP3 indir";
      link.href = item.downloadUrl;
      link.setAttribute("download", "");
      link.addEventListener("click", () => toast("MP3 indiriliyor…"));
      actions.append(link);
    } else if (kind === "retry") {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-xs";
      button.textContent = "Tekrar";
      button.setAttribute("aria-label", `Yeniden dene: ${item.title}`);
      button.addEventListener("click", () => itemAction("retry", jobId, item.id));
      actions.append(button);
    } else if (kind === "cancel") {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-xs btn-quiet";
      button.textContent = "İptal";
      button.setAttribute("aria-label", `İptal: ${item.title}`);
      button.addEventListener("click", () => itemAction("cancel", jobId, item.id));
      actions.append(button);
    }
  } else if (kind === "download") {
    const link = actions.querySelector("a");
    if (link && link.getAttribute("href") !== item.downloadUrl) {
      link.href = item.downloadUrl;
    }
  }
}

async function itemAction(kind, jobId, itemId) {
  if (!jobId) return;
  try {
    const job = await api(`/api/jobs/${jobId}/items/${itemId}/${kind}`, { method: "POST" });
    render(job);
    if (!job.counts.finished) schedulePoll(POLL_FAST);
    toast(kind === "retry" ? "Yeniden kuyruğa alındı." : "İptal edildi.");
    loadHistory();
  } catch (error) {
    toast(error.message, "error");
  }
}

/* ---------- yoklama ---------- */

function schedulePoll(delay) {
  clearTimeout(state.timer);
  state.timer = setTimeout(poll, delay);
}

async function poll() {
  if (!state.jobId) return;
  try {
    const job = await api(`/api/jobs/${state.jobId}`);
    state.failures = 0;
    render(job);
    if (!job.counts.finished) {
      schedulePoll(document.hidden ? POLL_SLOW : POLL_FAST);
    }
  } catch (error) {
    if (error.status === 404) {
      reset({ notify: "Bu dönüşümün süresi doldu, dosyalar silindi." });
      return;
    }
    state.failures += 1;
    if (state.failures >= 5) {
      toast("Bağlantı kurulamadı. Sayfayı yenileyip tekrar dene.", "error");
      return;
    }
    schedulePoll(POLL_SLOW);
  }
}

document.addEventListener("visibilitychange", () => {
  if (!document.hidden && state.jobId && state.job && !state.job.counts.finished) {
    schedulePoll(POLL_FAST);
  }
});

/* ---------- sağlık bilgisi / QR ---------- */

function applyHealth(health) {
  state.health = health;
  els.bitrate.textContent = String(health.bitrate).replace(/k$/i, "");
  els.ttl.textContent = String(health.ttlMinutes);

  if (els.hint && els.hint.firstChild && els.hint.firstChild.nodeType === 3) {
    els.hint.firstChild.textContent = `En fazla ${health.maxUrls} video · `;
  }

  if (health.lanUrl) {
    els.qr.hidden = false;
    els.qrUrl.textContent = health.lanUrl;
    els.qrImg.src = `/api/qr.svg?url=${encodeURIComponent(health.lanUrl)}`;
  } else {
    els.qr.hidden = true;
  }
}

async function loadHealth() {
  try {
    applyHealth(await api("/api/health"));
  } catch {
    /* sağlık bilgisi kritik değil */
  }
}

/* ---------- geçmiş ---------- */

function historyDate(timestamp) {
  try {
    return new Date(timestamp * 1000).toLocaleString("tr-TR", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

function historyRow(entry) {
  const row = document.createElement("li");
  row.className = "history-item";

  const info = document.createElement("div");
  info.className = "history-info";

  const title = document.createElement("p");
  title.className = "history-title";
  title.textContent = entry.album || (entry.total === 1 ? "Tek video" : `${entry.total} video`);

  const meta = document.createElement("p");
  meta.className = "history-meta";
  meta.textContent = `${historyDate(entry.createdAt)} · ${entry.total} video`;

  info.append(title, meta);

  const button = document.createElement("button");
  button.type = "button";
  button.className = "btn btn-xs btn-quiet";
  button.textContent = "Yeniden indir";
  button.addEventListener("click", () => repeatEntry(entry.id));

  row.append(info, button);
  return row;
}

function renderHistory(entries) {
  if (!entries || !entries.length) {
    els.history.hidden = true;
    els.historyList.replaceChildren();
    return;
  }
  els.history.hidden = false;
  els.historyList.replaceChildren(...entries.map(historyRow));
}

async function loadHistory() {
  try {
    const data = await api("/api/history");
    renderHistory(data.entries);
  } catch {
    /* geçmiş kritik değil */
  }
}

async function repeatEntry(entryId) {
  try {
    const job = await api(`/api/history/${entryId}/repeat`, { method: "POST" });
    startJob(job);
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    els.results.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
    toast("Yeniden başlatıldı.");
    loadHistory();
  } catch (error) {
    toast(error.message, "error");
  }
}

els.historyClear.addEventListener("click", async () => {
  try {
    await api("/api/history", { method: "DELETE" });
    renderHistory([]);
    toast("Geçmiş temizlendi.");
  } catch (error) {
    toast(error.message, "error");
  }
});

/* ---------- açılış ---------- */

async function boot() {
  await loadHealth();
  loadHistory();

  if ("serviceWorker" in navigator && window.isSecureContext) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    });
  }

  const saved = localStorage.getItem(STORAGE_KEY);
  if (!saved) return;
  state.jobId = saved;
  try {
    const job = await api(`/api/jobs/${saved}`);
    startJob(job);
    if (!job.counts.finished) schedulePoll(POLL_FAST);
  } catch {
    localStorage.removeItem(STORAGE_KEY);
    state.jobId = null;
  }
}

boot();
