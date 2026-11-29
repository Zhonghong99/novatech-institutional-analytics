const axisDate = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const dateLabel = (date) => axisDate.format(new Date(date + "T00:00:00Z"));

function tickStep(span) {
  const rough = Math.max(1, span / 4);
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  const units = rough / magnitude;
  return (units <= 1 ? 1 : units <= 2 ? 2 : units <= 5 ? 5 : 10) * magnitude;
}

export function mountChart(canvas, points, { mode, label, exact, compact, grouped }) {
  if (!canvas || !points.length) return () => {};
  const ctx = canvas.getContext("2d");
  const caption = canvas.nextElementSibling;
  const gutter = { left: 55, top: 12, right: 14, bottom: 27 };
  const step = tickStep(Math.max(0, ...points.map((p) => p.value)) - Math.min(0, ...points.map((p) => p.value)));
  const max = Math.ceil(Math.max(step, ...points.map((p) => p.value)) / step) * step;
  const min = Math.floor(Math.min(0, ...points.map((p) => p.value)) / step) * step;
  const color = mode === "line" ? "#3a5fca" : "#24877f";
  let active = -1;

  function draw() {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const scale = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    const area = { width: width - gutter.left - gutter.right, height: height - gutter.top - gutter.bottom };
    const x = (i) => gutter.left + (i + .5) * area.width / points.length;
    const y = (value) => gutter.top + area.height * (max - value) / (max - min);
    ctx.font = '12px "Segoe UI", system-ui, sans-serif';
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    ctx.lineWidth = 1;
    for (let tick = min; tick <= max; tick += step) {
      const py = y(tick);
      ctx.strokeStyle = tick === 0 ? "#a9b8cb" : "#e3e9f1";
      ctx.beginPath();
      ctx.moveTo(gutter.left, py);
      ctx.lineTo(width - gutter.right, py);
      ctx.stroke();
      ctx.fillStyle = "#536582";
      ctx.fillText(compact(tick), gutter.left - 7, py);
    }
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    const labels = Math.max(2, Math.min(5, Math.floor(area.width / 56)));
    for (const i of new Set(Array.from({ length: labels }, (_, i) => Math.round(i * (points.length - 1) / (labels - 1))))) {
      const text = dateLabel(points[i].date);
      const px = Math.max(gutter.left + 9, Math.min(x(i), width - 27));
      ctx.fillText(text, px, height - 19);
    }
    if (mode === "line") {
      if (points.length > 1) {
        const fill = ctx.createLinearGradient(0, gutter.top, 0, y(0));
        fill.addColorStop(0, "#dae5ff");
        fill.addColorStop(1, "#f7faff");
        ctx.beginPath();
        ctx.moveTo(x(0), y(0));
        points.forEach((p, i) => ctx.lineTo(x(i), y(p.value)));
        ctx.lineTo(x(points.length - 1), y(0));
        ctx.closePath();
        ctx.fillStyle = fill;
        ctx.fill();
        ctx.beginPath();
        points.forEach((p, i) => {
          if (i === 0) ctx.moveTo(x(i), y(p.value));
          else ctx.lineTo(x(i), y(p.value));
        });
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.4;
        ctx.lineJoin = "round";
        ctx.stroke();
      }
      const selected = active < 0 ? points.length - 1 : active;
      ctx.beginPath();
      ctx.arc(x(selected), y(points[selected].value), 3.5, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
    } else {
      const barWidth = Math.min(44, Math.max(1, .7 * area.width / points.length));
      points.forEach((p, i) => {
        ctx.fillStyle = active === i ? "#125952" : color;
        ctx.fillRect(x(i) - barWidth / 2, Math.min(y(0), y(p.value)), barWidth, Math.abs(y(p.value) - y(0)));
      });
    }
    if (active >= 0) {
      ctx.strokeStyle = "#7e90a7";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.moveTo(x(active), gutter.top);
      ctx.lineTo(x(active), height - gutter.bottom);
      ctx.stroke();
      ctx.setLineDash([]);
    }
  }
  function select(index) {
    if (active === index) return;
    active = index;
    const point = points[index < 0 ? points.length - 1 : index];
    const time = grouped ? point.date.slice(0, 7) : dateLabel(point.date);
    caption.textContent = `${time} · ${label} ${exact(point.value)}`;
    draw();
  }
  const initial = points.at(-1);
  caption.textContent = `${grouped ? initial.date.slice(0, 7) : dateLabel(initial.date)} · ${label} ${exact(initial.value)}`;
  const observer = new ResizeObserver(draw);
  observer.observe(canvas);
  canvas.addEventListener("pointermove", (event) => {
    const rect = canvas.getBoundingClientRect();
    const fraction = (event.clientX - rect.left - gutter.left) / (rect.width - gutter.left - gutter.right);
    select(Math.min(points.length - 1, Math.max(0, Math.floor(fraction * points.length))));
  });
  canvas.addEventListener("pointerleave", () => select(-1));
  canvas.addEventListener("blur", () => select(-1));
  canvas.addEventListener("keydown", (event) => {
    const current = active < 0 ? points.length - 1 : active;
    const positions = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: points.length - 1 };
    if (!Object.hasOwn(positions, event.key)) return;
    event.preventDefault();
    select(Math.min(points.length - 1, Math.max(0, positions[event.key])));
  });
  return () => observer.disconnect();
}
