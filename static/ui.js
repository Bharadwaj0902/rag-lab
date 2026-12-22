"use strict";
const $ = id => document.getElementById(id);
const mode = location.pathname.slice(1);
const course = mode === "lecturelens";
const title = course ? "LectureLens" : "GitContext";
let busy = false;
let project = null;
let historyItems = [];
const icons = {
  git: '<path d="M6 4v12a4 4 0 0 0 4 4h4M6 12h7a5 5 0 0 0 5-5V6"/><circle cx="6" cy="4" r="2"/><circle cx="18" cy="4" r="2"/><circle cx="16" cy="20" r="2"/>',
  course: '<path d="M3 19V5a12 12 0 0 1 9 1 12 12 0 0 1 9-1v14a12 12 0 0 0-9 1 12 12 0 0 0-9-1ZM12 6v14"/>',
  arrow: '<path d="M5 12h14m-6-6 6 6-6 6"/>',
  seek: '<path d="M7 4v16l13-8Z"/>',
  file: '<path d="M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4"/>',
  code: '<path d="m7 7-5 5 5 5M17 7l5 5-5 5M14 4l-4 16"/>',
  up: '<path d="M12 20V4m-7 7 7-7 7 7"/>',
  add: '<path d="M12 5v14M5 12h14"/>',
};
function el(tag, str, cls) {
  const n = document.createElement(tag);
  if (str !== undefined) n.textContent = str;
  if (cls) n.className = cls;
  return n;
}
function icon(name) {
  const n = el("span", "", "icon");
  n.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+icons[name]+'</svg>';
  return n;
}
function button(text, action, cls="quiet") {
  const b = el("button", text, cls);
  b.type = "button";
  b.onclick = action;
  return b;
}
function formatTime(seconds) {
  const n = Math.floor(seconds);
  return String(Math.floor(n / 60)).padStart(2,"0")+":"+String(n%60).padStart(2,"0");
}
function pauseMedia() {
  $("player").replaceChildren();
}
document.title = title + " · Local workspace";
document.body.dataset.mode = mode;
$("brand").append(icon(course ? "course":"git"), title);
$("brand").href = "/" + mode;
document.querySelector('nav a[href="/'+mode+'"]').setAttribute("aria-current","page");
$("scope").textContent = course ? "Course library" : "Repository";
$("switch").append(icon("add"),course ? "Add materials" : "Open repository");
$("ask").append(icon("up"));
document.querySelector(".pill").textContent = course ? "Study" : "Explore";
$("tagline").textContent = course ? "PDF pages & recordings" : "Code & commit history";
document.querySelector("h1").textContent = course ? "Ask your course." : "Ask your codebase.";
document.querySelector(".lead").textContent = course
  ? "Find an explanation and jump to the page or the moment it was taught."
  : "Trace an implementation, find an error message or read why a change was made.";
$("prompt").placeholder = course ? "What would you like to revisit?" : "Ask about a function, file or change…";
$("importTitle").textContent = course ? "Add course materials" : "Open a repository";
$("help").textContent = course ? "Select your PDF notes and English recordings together. This replaces the current course for this session."
  : "Enter a local Git repository folder or a public GitHub HTTPS URL. Only committed content will be searched.";
$("input").setAttribute("aria-label", course ? "Course materials":"Repository folder or URL");
if (course) {
  $("input").type = "file";
  $("input").accept = ".pdf,.mp4,.webm,.wav,.mp3,.m4a";
  $("input").multiple = true;
} else {
  $("input").placeholder = "C:\\Projects\\my-app";
}
$("limits").textContent = course
  ? "PDF, MP4, WebM, MP3, M4A or WAV · 12 files · 300 MB total. Local transcription can take several minutes."
  : "Up to 500 source files and 60 recent commits. Loading from GitHub requires internet access.";
$("switch").onclick = () => $("dialog").showModal();
$("cancel").onclick = () => $("dialog").close();
$("demo").onclick = () => openProject("open?reset=true");

async function request(route, body, label) {
  if (busy) return;
  busy = true;
  $("status").textContent = label;
  $("status").className = "working";
  for (const id of ["switch","demo","ask","prompt","writer"]) $(id).disabled = true;
  try {
    const headers = {"X-Local":"1"};
    if (body && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }
    const resp = await fetch("/api/"+mode+"/"+route, {method:"POST", headers, body});
    const data = await resp.json();
    if (!resp.ok) throw Error(data.detail || "Please check the selected input.");
    $("status").textContent = "";
    $("status").className = "";
    return data;
  } catch(e) {
    $("status").className = "error";
    $("status").textContent = e.message;
  } finally {
    for (const id of ["switch","demo","ask","prompt","writer"]) $(id).disabled = false;
    busy = false;
  }
}
function showIdeas() {
  let ideas = course
    ? ["Where did the professor explain backpropagation?", "How is precision defined?", "When does early stopping end training?"]
    : ["Where is login handled?", "Why was reserve_seat changed?", 'What raises "Workshop full"?'];
  if (!project.demo) {
    ideas = course ? [] : ["How do I run the project?", "Where are requests handled?"];
  }
  $("suggestions").hidden = !ideas.length;
  $("ideas").replaceChildren();
  for (const [i,q] of ideas.entries()) {
    const b = button("",()=>ask(q),"idea");
    b.append(icon((course ? ["seek","file","seek"] : ["code","git","code"])[i]),el("span",q),icon("arrow"));
    $("ideas").append(b);
  }
}
async function openProject(route="open", body) {
  if (busy) return;
  pauseMedia();
  const data = await request(route,body,course ? "Reading pages and transcribing audio on this computer…" : "Reading source files and commit history…");
  if (!data) return;
  project = data;
  historyItems = [];
  $("recent").hidden = $("results").hidden = true;
  $("collection").textContent = data.name;
  $("meta").textContent = data.files.length+" files · "+data.count+" passages"+(course ? "" : " · "+data.commits+" commits");
  $("demo").hidden = data.demo;
  $("library").hidden = false;
  $("files").replaceChildren();
  for (const path of data.files) {
    const li = el("li");
    const file = el("span",course ? path : path.split("/").pop());
    li.title = path;
    li.append(icon(/\.(mp4|webm|m4a|mp3|wav)$/i.test(path) ? "seek" : "file"), file);
    $("files").append(li);
  }
  $("prompt").value = "";
  showIdeas();
}
$("import").onsubmit = e => {
  e.preventDefault();
  let body = {path:$("input").value};
  if (course) {
    body = new FormData();
    for (const file of $("input").files) body.append("files",file);
  }
  $("dialog").close();
  openProject("index",body);
};
function citation(p) {
  const content = el("div", "", "citation");
  let label = p.path;
  if (p.kind === "pdf") label += " · Page "+p.page;
  if (p.kind === "video") label += " · "+formatTime(p.start);
  if (p.commit) label += (p.line ? ":"+p.line : " · Commit message")+" · "+p.commit.slice(0,8);
  if (p.kind === "video") {
    const b = button("Play from "+formatTime(p.start),()=>play(p),"jump");
    b.prepend(icon("seek"));
    content.append(b,el("span", p.path));
  } else if (p.url) {
    const a = el("a",label);
    a.href = p.url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    content.append(a);
  } else {
    content.append(el("span", label));
  }
  if (p.commit) content.title = p.commit;
  return content;
}
function play(p) {
  const media = el(/\.(mp3|m4a|wav)$/i.test(p.path) ? "audio" : "video");
  media.controls = true;
  media.preload = "metadata";
  media.src = p.url;
  media.addEventListener("loadedmetadata",()=>{media.currentTime = Math.max(0,p.start-.25);},{once:true});
  media.onerror = () => $("player").replaceChildren(el("p","This browser can’t play the recording. Try an H.264 MP4 or MP3."));
  $("player").replaceChildren(media);
  media.play().catch(()=>{});
  media.scrollIntoView({block:"nearest",behavior:"smooth"});
}
function showAnswer(q, result) {
  if (busy) return;
  pauseMedia();
  $("prompt").value = q;
  $("results").hidden = false;
  $("suggestions").hidden = true;
  $("speed").textContent = result.total_ms < 1000 ? Math.round(result.total_ms)+" ms" : (result.total_ms/1000).toFixed(1)+" s";
  $("answerTitle").textContent = result.refused ? "No supporting source" : "Source excerpt";
  $("source").replaceChildren();
  $("draft").replaceChildren();
  $("more").replaceChildren();
  if (result.draft) {
    $("draft").append(el("div","AI summary · Verify against the excerpt","cap"),el("p",result.draft));
  }
  const [top,...rest] = result.sources;
  if (top) $("source").append(citation(top));
  $("source").append(el(top?.kind==="code" ? "pre" : "p",result.answer));
  if (top && result.answer !== top.text.trim()) {
    const full = el("details");
    full.append(el("summary","Show full passage"),el("pre",top.text));
    $("source").append(full);
  }
  if (rest.length) {
    $("more").append(el("div","Other search results","cap"));
    for (const p of rest) {
      const d = el("details");
      const label = p.path+(p.page ? " · Page "+p.page : p.commit ? " · "+p.commit.slice(0,8) : " · "+formatTime(p.start));
      d.append(el("summary",label),citation(p),el(p.kind==="code" ? "pre" : "p",p.text));
      $("more").append(d);
    }
  }
  $("more").append(button("Ask another question",()=> {
    pauseMedia();
    $("results").hidden = true;
    $("prompt").value = "";
    showIdeas();
    $("prompt").focus();
  },"quiet again"));
}
async function ask(q) {
  if (!q.trim() || busy || !project) return;
  if (!course && historyItems.length) {
    const symbol = historyItems[0][1].sources[0]?.symbol;
    if (symbol) q = q.replace(/\b(?:this|that) (?:function|method|class|symbol)\b/i,()=>symbol);
  }
  const generate = $("writer").checked;
  $("prompt").value = q;
  pauseMedia();
  $("suggestions").hidden = $("results").hidden = true;
  const res = await request("ask",{question:q,generate},generate ? "Searching and writing a local summary…" : "Searching and reranking passages…");
  if (!res) return;
  showAnswer(q,res);
  historyItems = [[q,res],...historyItems.filter(h=>h[0]!==q)].slice(0,6);
  $("recent").hidden = false;
  $("previous").replaceChildren(...historyItems.map(([q,r])=>button(q,()=>showAnswer(q,r))));
}
$("query").onsubmit = e => { e.preventDefault(); ask($("prompt").value); };
$("prompt").onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("query").requestSubmit();
  }
};
openProject();
