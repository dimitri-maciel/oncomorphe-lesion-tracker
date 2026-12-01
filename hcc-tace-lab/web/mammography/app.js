import {FrameLoader} from "/frame-loader.js";

const $ = id => document.getElementById(id);
const controls = ["cohort", "case", "view", "overlay", "reference", "analyze", "zoom-out", "zoom-in", "reset", "fit"];
const stages = ["prior", "current"];
const panels = Object.fromEntries(stages.map(stage => {
  const root = document.querySelector(`[data-stage="${stage}"]`);
  return [stage, {root, viewport: root.querySelector(".viewport"), frame: root.querySelector(".frame"),
    img: root.querySelector("img"), marks: root.querySelector(".marks"), placeholder: root.querySelector(".placeholder"),
    label: root.querySelector(".view-id"), details: root.querySelector(".image-details"), ref: root.querySelector(".ref-details"),
    x: 0, y: 0, drag: null, bounds: null}];
}));
const loader = new FrameLoader(14);
let studies = [], study = null, selection = {}, activePath = "", generation = 0;
let fitTissue = true;
let zoom = 1, result = null, references = {}, selected = -1;
let availableDetectors = {};
let modelChoice = null;
let preferredCase = new URLSearchParams(location.search).get("case");
let preferredView = new URLSearchParams(location.search).get("view");

async function json(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("The requested information is unavailable.");
  return response.json();
}
function status(text) {
  $("message").textContent = text;
  $("message").hidden = !text;
}
function options(select, rows) {
  select.replaceChildren(...rows.map(([label, value]) => new Option(label, value)));
  select.disabled = rows.length === 0;
}
function viewLabel(value) {
  const [side, projection] = value.split("-");
  return (side === "L" ? "Left" : "Right") + " " + projection;
}
function showImage(stage, text) {
  const panel = panels[stage];
  panel.frame.hidden = !!text;
  panel.placeholder.hidden = !text;
  panel.placeholder.textContent = text;
}
function displayBounds(image) {
  const width = 96, height = 96;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", {willReadFrequently: true});
  context.drawImage(image, 0, 0, width, height);
  const data = context.getImageData(0, 0, width, height).data;
  const rows = Array(height).fill(0), columns = Array(width).fill(0);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (data[(y * width + x) * 4] < 16) continue;
      rows[y]++;
      columns[x]++;
    }
  }
  const range = (counts, cross) => {
    const threshold = Math.max(3, cross * .09, Math.max(...counts) * .18);
    const significant = count => count > threshold;
    const start = counts.findIndex(significant);
    const end = counts.findLastIndex(significant) + 1;
    const pad = Math.max(3, (end - start) * .08);
    return start < 0 || end - start < 12 ? [0, 1] :
      [Math.max(0, (start - pad) / counts.length), Math.min(1, (end + pad) / counts.length)];
  };
  const [left, right] = range(columns, height);
  const [top, bottom] = range(rows, width);
  return [left, top, right, bottom];
}
function transform(panel) {
  const image = panel.img, viewport = panel.viewport;
  if (!image.naturalWidth) return;
  const [left, top, right, bottom] = (fitTissue && panel.bounds) || [0, 0, 1, 1];
  const ratio = Math.min(viewport.clientWidth / (image.naturalWidth * (right - left)),
                         viewport.clientHeight / (image.naturalHeight * (bottom - top)));
  const width = image.naturalWidth * ratio * zoom, height = image.naturalHeight * ratio * zoom;
  const xOrigin = (0.5 - (left + right) / 2) * width;
  const yOrigin = (0.5 - (top + bottom) / 2) * height;
  const clamp = (value, origin, size, visible) => {
    const movement = Math.max(0, (size - visible) / 2);
    return Math.max(-movement, Math.min(movement, origin + value));
  };
  const x = clamp(panel.x, xOrigin, width, viewport.clientWidth);
  const y = clamp(panel.y, yOrigin, height, viewport.clientHeight);
  panel.x = x - xOrigin;
  panel.y = y - yOrigin;
  panel.frame.style.width = width + "px";
  panel.frame.style.height = height + "px";
  panel.frame.style.transform = `translate(-50%, -50%) translate(${x}px, ${y}px)`;
}
function magnify(value) {
  zoom = Math.max(1, Math.min(value, 4));
  if (zoom === 1) {
    for (const panel of Object.values(panels)) panel.x = panel.y = 0;
  }
  $("zoom-output").textContent = zoom === 1 ? "Fit" : Math.round(zoom * 100) + "%";
  $("zoom-out").disabled = zoom === 1;
  $("zoom-in").disabled = zoom === 4;
  for (const panel of Object.values(panels)) {
    panel.viewport.classList.toggle("zoomed", zoom > 1);
    transform(panel);
  }
}
function draw() {
  const paired = result?.comparison.pairs.find(pair => pair.current === selected);
  for (const stage of stages) {
    const panel = panels[stage];
    panel.marks.replaceChildren();
    const candidates = $("overlay").checked ? (result?.[stage] || []) : [];
    const clinical = $("reference").checked ? (references[stage]?.regions || []) : [];
    for (const [regions, published] of [[candidates, false], [clinical, true]]) {
      regions.forEach(({box}, index) => {
        const [x1, y1, x2, y2] = box;
        const mark = document.createElement("span");
        mark.className = "region";
        if (published) mark.classList.add("reference");
        if (!published && index === (stage === "current" ? selected : paired?.prior)) mark.classList.add("selected");
        Object.assign(mark.style, {left: x1 * 100 + "%", top: y1 * 100 + "%",
          width: (x2 - x1) * 100 + "%", height: (y2 - y1) * 100 + "%"});
        if (!published) {
          const number = document.createElement("span");
          number.className = "region-number";
          number.textContent = index + 1;
          mark.append(number);
        }
        panel.marks.append(mark);
      });
    }
    const ref = references[stage];
    panel.ref.textContent = !$("reference").checked || !ref ? "" :
      (ref.status === "available" ? `${ref.regions.length} published regions` : "Annotation unavailable");
  }
}
function comparison(title, text) {
  $("comparison-status").textContent = title;
  $("comparison-text").textContent = text;
}
function displayResults() {
  const labels = {
    candidate_match: ["Possible correspondence", "Check candidate locations on both exams before interpreting the measurements."],
    no_prior_match: ["No reliable correspondence", "No prior candidate met the matching criteria."],
    no_prior: ["Prior exam unavailable", "Only the current view was analyzed."],
    no_current_proposal: ["No candidates returned", "The detector did not mark a region in the current view."],
    no_current_image: ["Current view unavailable", "Choose a different view to run the detector."],
  };
  comparison(...labels[result.comparison.status]);
  $("export").hidden = false;
  $("findings").replaceChildren(...result.current.map((candidate, i) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-pressed", i === selected);
    const label = document.createElement("b");
    label.textContent = "Candidate " + (i + 1);
    button.append(label);
    const detail = document.createElement("span");
    detail.className = "measurement";
    const pair = result.comparison.pairs.find(item => item.current === i);
    const format = size => size.map(n => n.toFixed(1)).join(" × ") + " mm";
    const parts = [];
    if (candidate.size_mm) parts.push("Current " + format(candidate.size_mm));
    if (pair?.projected_change_mm) parts.push("Projected change " + format(pair.projected_change_mm));
    detail.textContent = parts.join(" · ") || "Projected size unavailable";
    button.append(detail);
    button.addEventListener("click", () => {
      selected = i;
      [...$("findings").children].forEach((node, index) => node.setAttribute("aria-pressed", index === i));
      draw();
    });
    return button;
  }));
  draw();
}
async function loadFrame(stage, token) {
  const info = selection[stage];
  const panel = panels[stage];
  panel.label.textContent = info ? viewLabel($("view").value) : "";
  panel.details.textContent = info ? `${info.columns} × ${info.rows} px` +
    (info.birads === null ? "" : ` · BI-RADS ${info.birads}`) : "";
  panel.ref.textContent = "";
  if (!info) return showImage(stage, stage === "prior" ? "No prior exam for this view." : "Current image unavailable.");
  showImage(stage, "Loading mammogram…");
  try {
    const url = activePath + "/" + stage + "/image";
    const blob = await loader.load(stage, url);
    if (!blob || token !== generation) return;
    loader.pin(stage, url);
    panel.img.src = blob;
    await panel.img.decode();
    if (token !== generation) return;
    panel.bounds = displayBounds(panel.img);
    panel.x = panel.y = 0;
    transform(panel);
    showImage(stage, "");
    $("zoom-in").disabled = zoom >= 4;
    $("reset").disabled = $("fit").disabled = false;
  } catch {
    if (token === generation) showImage(stage, "Mammogram could not be opened.");
  }
}
async function loadReferences() {
  const token = generation;
  const root = activePath;
  if (!$("reference").checked) return draw();
  await Promise.all(stages.filter(stage => selection[stage]?.has_reference).map(async stage => {
    try {
      if (references[stage]) return;
      const body = await json(root + "/" + stage + "/reference");
      if (token === generation) references[stage] = body;
    } catch {
      if (token === generation) references[stage] = {status: "unavailable", regions: []};
    }
  }));
  if (token === generation) draw();
}
function openView() {
  const token = ++generation;
  selection = study.views[$("view").value];
  $("detector-scope").textContent = $("detector").value === "digital_eye_refined" ?
    ($("view").value.endsWith("CC") ?
      "Experimental CC refinement with the baseline mark limit. Lesion identity remains unverified." :
      "Digital Eye candidates on MLO views. Lesion identity remains unverified.") :
    $("detector").value === "digital_eye" && $("view").value.endsWith("CC") ?
    "Exploratory CC output. Digital Eye’s prior external benchmark evaluated MLO views. Lesion identity remains unverified." :
    "Review experimental mass candidates and possible matches on the prior exam.";
  activePath = "/api/cases/" + study.id + "/" + $("view").value;
  history.replaceState(null, "", "?" + new URLSearchParams({case: study.id, view: $("view").value}));
  zoom = 1;
  result = null;
  references = {};
  selected = -1;
  $("zoom-output").textContent = "Fit";
  $("zoom-in").disabled = $("zoom-out").disabled = $("reset").disabled = $("fit").disabled = true;
  for (const panel of Object.values(panels)) {
    panel.x = panel.y = 0;
    panel.bounds = null;
    panel.viewport.classList.remove("zoomed");
  }
  $("reference").disabled = !Object.values(selection).some(info => info.has_reference);
  if ($("reference").disabled) $("reference").checked = false;
  $("findings").replaceChildren();
  $("export").hidden = true;
  $("analyze").disabled = !selection.current;
  $("analyze").textContent = "Analyze view";
  comparison("Awaiting analysis", selection.prior ? "Both exams are available for this view." : "This case has a single exam for this view.");
  draw();
  stages.forEach(stage => loadFrame(stage, token));
  loadReferences();
}
async function openStudy() {
  const token = ++generation;
  const caseId = $("case").value;
  for (const id of ["analyze", "view", "reference", "zoom-in", "zoom-out", "fit", "reset"]) $(id).disabled = true;
  $("export").hidden = true;
  $("citation").hidden = true;
  $("findings").replaceChildren();
  comparison("Opening case", "Loading study details.");
  for (const stage of stages) {
    showImage(stage, "Loading case…");
    const panel = panels[stage];
    panel.label.textContent = "";
    panel.details.textContent = "";
    panel.ref.textContent = "";
    panel.marks.replaceChildren();
  }
  status("");
  try {
    const item = await json("/api/cases/" + caseId);
    if (token !== generation) return;
    study = item;
    $("citation").textContent = study.source;
    $("citation").href = study.citation;
    $("citation").hidden = false;
    $("detector-control").hidden = Object.keys(availableDetectors).length < 2;
    $("detector").value = modelChoice || study.default_detector || "classical";
    options($("view"), Object.keys(study.views).map(view => [viewLabel(view), view]));
    if (preferredView && study.views[preferredView]) $("view").value = preferredView;
    preferredView = null;
    openView();
  } catch {
    if (token === generation) {
      for (const stage of stages) showImage(stage, "Image unavailable.");
      comparison("Case unavailable", "Select another case to continue.");
    }
  }
}
function openCohort() {
  modelChoice = null;
  const cohort = studies.filter(item => item.source === $("cohort").value);
  options($("case"), cohort.map((item, index) => [`Case ${String(index + 1).padStart(2, "0")}`, item.id]));
  if (cohort.some(item => item.id === preferredCase)) $("case").value = preferredCase;
  preferredCase = null;
  openStudy();
}
$("cohort").addEventListener("change", openCohort);
$("case").addEventListener("change", openStudy);
$("view").addEventListener("change", openView);
$("detector").addEventListener("change", () => {
  modelChoice = $("detector").value;
  openView();
});
$("overlay").addEventListener("change", draw);
$("reference").addEventListener("change", loadReferences);
$("zoom-in").addEventListener("click", () => magnify(zoom * 1.4));
$("zoom-out").addEventListener("click", () => magnify(zoom / 1.4));
function resetZoom() {
  for (const panel of Object.values(panels)) panel.x = panel.y = 0;
  magnify(1);
}
$("reset").addEventListener("click", resetZoom);
$("fit").addEventListener("click", () => {
  fitTissue = !fitTissue;
  $("fit").textContent = fitTissue ? "Full image" : "Fit breast";
  resetZoom();
});
$("analyze").addEventListener("click", async () => {
  const token = generation;
  $("analyze").disabled = true;
  $("analyze").textContent = "Analyzing…";
  comparison("Analyzing images", "The detector is locating candidate regions.");
  try {
    const method = $("detector").value;
    const response = await json(activePath + "/analyze?" + new URLSearchParams({detector: method}));
    if (token !== generation) return;
    result = response;
    selected = result.current.length ? 0 : -1;
    displayResults();
  } catch {
    if (token === generation) comparison("Analysis unavailable", "The image could not be processed.");
  } finally {
    if (token === generation) {
      $("analyze").disabled = false;
      $("analyze").textContent = "Analyze view";
    }
  }
});
$("export").addEventListener("click", () => {
  if (!result) return;
  const payload = {case: study.id, source: study.source, citation: study.citation, view: $("view").value,
    exams: selection, ...result};
  const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "oncomorphe-" + study.id + "-" + $("view").value + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
for (const panel of Object.values(panels)) {
  new ResizeObserver(() => transform(panel)).observe(panel.viewport);
  panel.viewport.addEventListener("pointerdown", event => {
    if (zoom === 1 || panel.frame.hidden || event.button !== 0) return;
    panel.drag = {x: event.clientX - panel.x, y: event.clientY - panel.y};
    panel.viewport.setPointerCapture(event.pointerId);
    panel.viewport.classList.add("dragging");
  });
  panel.viewport.addEventListener("pointermove", event => {
    if (!panel.drag) return;
    panel.x = event.clientX - panel.drag.x;
    panel.y = event.clientY - panel.drag.y;
    transform(panel);
  });
  for (const event of ["pointerup", "lostpointercapture"]) panel.viewport.addEventListener(event, () => {
    panel.drag = null;
    panel.viewport.classList.remove("dragging");
  });
  panel.viewport.addEventListener("keydown", event => {
    const direction = {ArrowLeft: [-32, 0], ArrowRight: [32, 0], ArrowUp: [0, -32], ArrowDown: [0, 32]}[event.key];
    if (!direction || zoom === 1) return;
    event.preventDefault();
    panel.x += direction[0];
    panel.y += direction[1];
    transform(panel);
  });
}
try {
  const [items, detectors] = await Promise.all([json("/api/cases"), json("/api/detectors")]);
  studies = items;
  availableDetectors = Object.fromEntries(Object.entries(detectors).filter(([, method]) => method));
  const labels = {neural: "Neural detector (ONNX)", classical: "Contrast baseline",
    digital_eye: "Digital Eye (experimental)", digital_eye_refined: "Digital Eye + CC verifier (experimental)"};
  options($("detector"), Object.keys(availableDetectors).map(key => [labels[key], key]));
  if (studies.length) {
    const names = [...new Set(studies.map(item => item.source))];
    options($("cohort"), names.map(name => [name, name]));
    const initial = studies.find(item => item.id === preferredCase);
    if (initial) $("cohort").value = initial.source;
    openCohort();
  } else {
    controls.forEach(id => { $(id).disabled = true; });
    status("No studies are indexed. Import a supported cohort and restart the workspace.");
  }
} catch {
  status("The study catalog could not be loaded.");
}
