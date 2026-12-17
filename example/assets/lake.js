const canvas = document.querySelector("canvas");
const ctx = canvas.getContext("2d", { alpha: false });
const reflection = document.createElement("canvas");
const slider = document.querySelector("#time");
const clock = document.querySelector("output");
const play = document.querySelector("button");
const { sin, cos, PI } = Math;
let w, h, unit, shore, seed, playing = false;

function random() {
  seed = (1664525 * seed + 1013904223) >>> 0;
  return seed / 4294967296;
}

// Hour, zenith, middle sky, horizon, distant rock, near rock, water, sun.
const light = [
  [0,   "091127", "193057", "6484a7", "304974", "0a162a", "102239", "fff8df"],
  [4,   "111631", "353e73", "dd8a84", "635078", "131c37", "171e38", "ffebcf"],
  [5.8, "49568a", "ee8e93", "ffdb91", "b9757c", "242744", "29304d", "fff6c9"],
  [8,   "226b98", "88c6d1", "fff1bc", "97b4ac", "19364b", "144358", "fffcdb"],
  [12,  "175e98", "76bbe3", "def3e6", "7daaca", "153449", "16566c", "fffbe9"],
  [15,  "3e7196", "aac4d5", "ffdda7", "ac8d8e", "24334a", "1b364e", "fff8da"],
  [17,  "545789", "fe927c", "ffd17c", "c56558", "202742", "192239", "fff4be"],
  [18,  "383668", "d95167", "ff904d", "9f4255", "201f39", "211f39", "ffe994"],
  [19.4,"171b44", "654375", "f17b67", "643a61", "101932", "181d39", "ffce72"],
  [21,  "101738", "283761", "76688b", "423c67", "0b162c", "101b34", "fff7dd"],
  [24,  "091127", "193057", "6484a7", "304974", "0a162a", "102239", "fff8df"]
].map(([t, ...colors]) => [t, colors.map(c => c.match(/../g).map(v => parseInt(v, 16)))]);

function mix(a, b, f) {
  return a.map((v, i) => v + f * (b[i] - v));
}
const rgb = (c, a = 1) => `rgba(${c.map(Math.round).join(",")},${a})`;
function colours(hour) {
  const i = light.findIndex(([t]) => t > hour);
  const [t, a] = light[i - 1], [end, b] = light[i];
  return a.map((c, j) => mix(c, b[j], (hour - t) / (end - t)));
}

function wash(top, bottom, ...stops) {
  const g = ctx.createLinearGradient(0, top, 0, bottom);
  stops.forEach(([position, colour]) => g.addColorStop(position, colour));
  ctx.fillStyle = g;
}
function circle(x, y, radius, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, PI * 2);
  ctx.fill();
}

function sky(hour, [high, middle, low, , , , gold]) {
  wash(0, shore, [0, rgb(high)], [.64, rgb(middle)], [1, rgb(low)]);
  ctx.fillRect(0, 0, w, h);
  const angle = (hour - 12) * PI / 12;
  const night = cos(angle) < 0;
  const x = w * (.5 + .19 * sin(angle) * (night ? -1 : 1));
  const compact = w / h < 1.65;
  const y = h * (.565 - (compact ? .275 : .413) * Math.abs(cos(angle)) ** (compact ? .32 : .52));
  const r = Math.min(unit * (night ? .047 : .081), h * (night ? .034 : .059));
  const pale = night ? [244, 245, 239] : gold;
  const dark = Math.min(1, Math.max(0, -cos(angle) * 2));
  seed = 717;
  for (let i = 0; i < 150; i++) {
    circle(random() * w, random() * shore, random() * unit * .0019,
      rgb(pale, dark * random()));
  }
  const glow = ctx.createRadialGradient(x, y, r, x, y, unit * .55);
  const intensity = Math.min(1, Math.abs(cos(angle)) * 11);
  glow.addColorStop(0, rgb(pale, intensity * (night ? .23 : .57)));
  glow.addColorStop(.36, rgb(pale, intensity * (night ? .075 : .17)));
  glow.addColorStop(1, rgb(pale, 0));
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, w, shore);
  circle(x, y, r, rgb(pale));
  for (let i = 0; i < 27; i++) {
    const cx = random() * w, cy = (.16 + random() * .36) * h;
    const width = (.02 + random() * .21) * w;
    ctx.fillStyle = rgb(pale, (1 - dark) * random() * .21);
    ctx.beginPath();
    ctx.moveTo(cx - width, cy);
    ctx.quadraticCurveTo(cx, cy - random() * unit * .009, cx + width, cy);
    ctx.fill();
  }
  return [x, pale, Math.min(1, Math.abs(cos(angle)) * 9)];
}

function pine(x, base, size) {
  ctx.moveTo(x, base - size);
  for (const side of [1, -1]) {
    for (let j = 1; j <= 18; j++) {
      const f = j / 18;
      const dx = side * size * f * (.08 + random() * .12);
      ctx.lineTo(x + dx, base - size * (1 - f));
      ctx.lineTo(x + dx * .36, base - size * (1.075 - f));
    }
    ctx.lineTo(x, base);
    ctx.moveTo(x, base - size);
  }
}

// Each successive ridge has a lower pass and a sharper tree line.
function ridges([, , haze, far, near]) {
  seed = 418;
  for (let j = 0; j < 7; j++) {
    const rock = mix(far, near, j / 6);
    const base = .465 + .021 * j;
    const trees = [];
    let noise = 0;
    ctx.beginPath();
    ctx.moveTo(0, shore);
    for (let i = 0; i <= 840; i++) {
      const u = i / 840;
      noise = noise * .944 + (random() - .5) * .006;
      const slope = Math.pow(2 * Math.abs(u - .5), 1.65);
      const crest = (.055 + .068 * sin(j * 2 + 1)) * slope
        + .026 * sin(u * 9 + 2.52 * j) + .014 * cos(u * 21 + 4 * j)
        + .007 * sin(41 * u + j * 2) + .004 * cos(u * 91) + noise;
      const x = w * u, y = Math.min(shore + .04 * h, h * (base - crest + .025 * j * u / 6));
      ctx.lineTo(x, y);
      if (j >= 4) {
        const size = (j - 3) * unit * (.001 + random() ** 2 * .004);
        if (y <= shore) trees.push([x, y, size]);
      }
    }
    ctx.lineTo(w, shore + 2);
    wash(h * (base - .065), h * (base + .058),
      [0, rgb(rock)], [1, rgb(mix(rock, haze, .42 * (1 - j / 6)))]);
    ctx.fill();
    ctx.beginPath();
    for (const tree of trees) pine(...tree);
    ctx.fill();
  }
}

function water([, , , , , deep], [sun, shine, strength]) {
  reflection.getContext("2d").drawImage(canvas, 0, 0);
  ctx.save();
  ctx.translate(0, shore * 2);
  ctx.scale(1, -1);
  seed = 843;
  for (let y = shore; y > 2 * shore - h; ) {
    const band = Math.ceil(random() * unit * .005);
    const drift = Math.round((random() - .5) * Math.min(32, (shore - y) * .12));
    y -= band;
    ctx.drawImage(reflection, 16 + drift, y, w - 32, band, 0, y, w, band);
  }
  ctx.restore();
  wash(shore, h, [0, rgb(deep, .08)], [.35, rgb(deep, .42)], [.94, rgb(deep)]);
  ctx.fillRect(0, shore, w, h - shore);
  seed = 177;
  for (let i = 0; i < 1800; i++) {
    const d = random() ** 1.5;
    const y = shore + d * (h - shore);
    const length = (.001 + random() * (.01 + d * .052)) * w;
    const x = random() * w;
    ctx.fillStyle = rgb(i % 2 ? deep : shine, random() * .16 * (1 - d));
    ctx.fillRect(x, y, length, .6 + d * h * .002);
  }
  for (let i = 0; i < 390; i++) {
    const d = random() ** 1.4, offset = (random() + random() - 1);
    const x = sun + offset * unit * (.07 + .16 * d);
    const size = random() * (.03 + d * .085) * unit;
    ctx.fillStyle = rgb(shine, strength * random() * (1 - d) * (1 - Math.abs(offset)));
    ctx.fillRect(x - size / 2, shore + d * .27 * h, size, .0018 * unit);
  }
}

function foreground([, , , , near]) {
  seed = 909;
  const ink = mix(near, [0, 9, 18], .58);
  ctx.fillStyle = rgb(ink);
  // Two wooded headlands and their reflections.
  for (let i = 0; i < 2; i++) {
    const end = w * (i ? .174 : .295);
    const base = h * (i ? .734 : .695);
    ctx.save();
    if (i) { ctx.translate(w, 0); ctx.scale(-1, 1); }
    for (const reflection of [false, true]) {
      seed = 770 + i;
      ctx.save();
      if (reflection) {
        ctx.translate(0, base * 1.8);
        ctx.scale(1, -.8);
        ctx.globalAlpha = .66;
      }
      ctx.beginPath();
      ctx.moveTo(0, base - unit * .13);
      ctx.quadraticCurveTo(end * .46, base - unit * .025, end, base);
      ctx.lineTo(0, base);
      ctx.fill();
      ctx.beginPath();
      for (let j = 0; j < 200; j++) {
        const t = random();
        pine(t * end, base - unit * .08 * (1 - t) ** 2,
          unit * (.04 + random() ** 2 * .26) * (1 - t) ** 1.45);
      }
      ctx.fill();
      ctx.restore();
    }
    ctx.restore();
  }
  ctx.strokeStyle = rgb(ink, .9);
  ctx.lineWidth = unit * .0021;
  for (const [u, v, size] of [[.45,.32,1],[.401,.30,.69],[.485,.274,.62],[.515,.31,.45]]) {
    const x = u * w, y = v * h, s = size * unit * .014;
    ctx.beginPath();
    ctx.moveTo(x - s, y - .42 * s);
    ctx.quadraticCurveTo(x - .25 * s, y - .4 * s, x, y);
    ctx.quadraticCurveTo(x + .21 * s, y - .5 * s, x + s, y - s * .56);
    ctx.stroke();
  }
}

function render(value) {
  const minutes = Math.floor(value) % 1440;
  const show = n => String(n).padStart(2, "0");
  clock.value = show(Math.floor(minutes / 60)) + ":" + show(minutes % 60);
  slider.value = minutes;
  slider.setAttribute("aria-valuetext", clock.value);
  slider.style.setProperty("--time", (minutes / 1439 * 100) + "%");
  const hour = minutes / 60;
  const palette = colours(hour);
  const sun = sky(hour, palette);
  ridges(palette);
  water(palette, sun);
  foreground(palette);
}

function resize() {
  const ratio = Math.min(2, devicePixelRatio, 1750 / canvas.clientWidth);
  w = canvas.width = Math.round(canvas.clientWidth * ratio);
  h = canvas.height = Math.round(canvas.clientHeight * ratio);
  unit = Math.min(w, h);
  shore = Math.round(.585 * h);
  reflection.width = w;
  reflection.height = shore;
  render(+slider.value);
}

// One static tile adds paper grain without repainting individual pixels each frame.
const tile = document.createElement("canvas");
tile.width = tile.height = 180;
const brush = tile.getContext("2d");
const grain = brush.createImageData(180, 180);
seed = 379;
for (let i = 0; i < grain.data.length; i += 4) {
  grain.data[i] = grain.data[i + 1] = grain.data[i + 2] = random() * 255;
  grain.data[i + 3] = 255;
}
brush.putImageData(grain, 0, 0);
document.querySelector(".grain").style.backgroundImage = "url(" + tile.toDataURL() + ")";
new ResizeObserver(resize).observe(canvas);
resize();

let frame;
function playback(active) {
  playing = active;
  cancelAnimationFrame(frame);
  play.classList.toggle("playing", active);
  play.title = active ? "Pause" : "Play through the day";
  play.setAttribute("aria-label", play.title);
  if (!active) return;
  const start = performance.now(), from = +slider.value;
  function tick(now) {
    const next = (from + Math.max(now - start, 0) / 25) % 1440;
    if (Math.floor(next) !== +slider.value) render(next);
    frame = requestAnimationFrame(tick);
  }
  frame = requestAnimationFrame(tick);
}
play.addEventListener("click", () => playback(!playing));
document.addEventListener("visibilitychange", () => { if (document.hidden) playback(false); });
slider.addEventListener("input", () => { playback(false); render(+slider.value); });
let startX, startTime;
canvas.addEventListener("pointerdown", e => {
  if (!e.isPrimary) return;
  playback(false);
  startX = e.clientX;
  startTime = +slider.value;
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener("pointermove", e => {
  if (!e.isPrimary || !canvas.hasPointerCapture(e.pointerId)) return;
  const delta = (e.clientX - startX) * 1440 / canvas.clientWidth;
  render((startTime + delta % 1440 + 1440) % 1440);
});
