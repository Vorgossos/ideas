const drawing = document.querySelector("#drawing");
const redraw = document.querySelector("#redraw");
const tau = Math.PI * 2;
let edition = 0;

// A ribbon of ellipses. Each turn changes its orientation and eccentricity.
function draw() {
  const [twist, tilt, skew, count] = [
    [1.5, -27, 0.66, 144], [1, 21, 0.88, 128], [2, -15, 0.8, 152],
    [0.5, -36, 0.54, 120], [2.5, 0, 0.93, 170]
  ][edition++ % 5];
  const group = document.createElementNS(drawing.namespaceURI, "g");
  for (let i = 0; i < count; i++) {
    const t = tau * i / count;
    const x = 116 * Math.cos(t), y = 116 * skew * Math.sin(t);
    const ellipse = document.createElementNS(drawing.namespaceURI, "ellipse");
    ellipse.setAttribute("rx", 103);
    ellipse.setAttribute("ry", 38 + 14 * Math.sin(t * 2));
    ellipse.setAttribute("transform", `rotate(${tilt}) translate(${x} ${y}) rotate(${twist * t * 360 / tau + 30})`);
    group.append(ellipse);
  }
  drawing.replaceChildren(group);
  const bounds = drawing.getBBox();
  const pad = 4;
  drawing.setAttribute("viewBox", [bounds.x - pad, bounds.y - pad,
    bounds.width + 2 * pad, bounds.height + 2 * pad].join(" "));
}
draw();
redraw.hidden = false;
redraw.addEventListener("click", () => {
  draw();
  if (matchMedia("(prefers-reduced-motion: no-preference)").matches) {
    drawing.animate([{ opacity: 0 }, { opacity: 1 }], 350);
  }
});

const statusText = document.querySelector("#status");
const entries = document.querySelector("#entries");
const dateFormat = new Intl.DateTimeFormat("en-AU", {
  day: "numeric", month: "short", year: "numeric", timeZone: "UTC"
});

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function entry(item) {
  const li = document.createElement("li");
  const link = document.createElement("a");
  link.className = "entry";
  link.href = "./" + item.slug + "/";
  const time = element("time", dateFormat.format(new Date(item.date)));
  time.dateTime = item.date;
  link.append(time);
  if (item.thumbnail) {
    const image = new Image();
    image.loading = "lazy";
    image.alt = "";
    image.src = link.href + item.thumbnail;
    link.append(image);
  }
  const copy = document.createElement("div");
  if (item.category) {
    const category = element("span", item.category);
    category.className = "category";
    copy.append(category);
  }
  copy.append(element("h3", item.title), element("p", item.description));
  link.append(copy, document.querySelector(".source svg").cloneNode(true));
  li.append(link);
  return li;
}

async function catalogue() {
  try {
    const response = await fetch("./catalogue.json");
    if (!response.ok) throw new Error(response.status);
    const items = await response.json();
    items.sort((a, b) => b.date.localeCompare(a.date));
    entries.replaceChildren(...items.map(entry));
    if (!items.length) statusText.textContent = "Nothing listed yet.";
  } catch {
    statusText.textContent = "Couldn’t load the catalogue. Please refresh.";
  }
}
catalogue();
