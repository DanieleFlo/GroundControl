// Model coordinates are normalized to the immutable source, never to the crop.
export function fullFrame(image) {
  return { x: 0, y: 0, w: image.width, h: image.height, ink: "#ffffff" };
}

export function readScene(image, annotations) {
  const frame = fullFrame(image);
  const layers = [];
  let crop;
  for (const a of annotations) {
    if (a.tool === "Extend" && a.points.length === 2) {
      const [[l, t], [r, b]] = a.points;
      Object.assign(frame, {
        x: -l,
        y: -t,
        w: image.width + l + r,
        h: image.height + t + b,
        ink: a.ink,
      });
    } else if (a.tool === "Crop") {
      // Older editors kept an export-only crop rectangle.
      const [[x, y], [u, v] = [x, y]] = a.points;
      if (Math.abs(x - u) * image.width > 1 && Math.abs(y - v) * image.height > 1)
        crop = {
          x: Math.min(x, u) * image.width,
          y: Math.min(y, v) * image.height,
          w: Math.abs(u - x) * image.width,
          h: Math.abs(v - y) * image.height,
        };
    } else if (a.tool !== "Extend") layers.push(a);
  }
  if (crop) for (const key of ["x", "y", "w", "h"]) frame[key] = Math.round(crop[key]);
  return { frame, layers };
}

/* Position of a pin as fractions of the exported image, or null when it lies outside the frame. */
export function pinPosition(annotations, number, exported) {
  const pin = annotations.find((a) => a.tool === "Pin" && a.number === number);
  if (!pin) return null;
  const extend = annotations.findLast((a) => a.tool === "Extend" && a.points.length === 2);
  const [[l, t], [r, b]] = extend ? extend.points : [[0, 0], [0, 0]];
  const [px, py] = pin.points[0];
  const x = (px * (exported.width - l - r) + l) / exported.width;
  const y = (py * (exported.height - t - b) + t) / exported.height;
  return x >= 0 && x <= 1 && y >= 0 && y <= 1 ? { x, y } : null;
}

export function serialized(image, { frame, layers }) {
  const { x, y, w, h, ink } = frame;
  return [
    ...layers,
    {
      tool: "Extend",
      ink,
      points: [
        [-x, -y],
        [x + w - image.width, y + h - image.height],
      ],
    },
  ];
}

export function resizeFrame(start, edge, delta) {
  const horizontal = edge === "left" || edge === "right";
  const length = horizontal ? "w" : "h";
  const frame = { ...start };
  const max = Math.min(16384, Math.floor(32000000 / start[horizontal ? "h" : "w"]));
  frame[length] = Math.min(max, Math.max(Math.min(16, start[length]), start[length] + delta));
  if (edge === "left") frame.x += start.w - frame.w;
  if (edge === "top") frame.y += start.h - frame.h;
  return frame;
}

export const font = (a, size) =>
  (a.italic ? "italic " : "") + (a.bold ? "bold " : "") + size + "px " + (a.family || "sans-serif");
const unit = (image) => Math.max(16, Math.round(image.width / 65));

export function textSize(a, image) {
  return a.font_size || unit(image);
}

function coordinates(a, image, frame) {
  return a.points.map(([x, y]) => [x * image.width - frame.x, y * image.height - frame.y]);
}

function linePath(points, arrow, size) {
  const path = new Path2D();
  const [x, y] = points[0],
    [u, v] = points.at(-1);
  path.moveTo(x, y);
  for (const point of points) path.lineTo(...point);
  if (arrow) {
    const angle = Math.atan2(v - y, u - x);
    for (const sign of [-1, 1]) {
      path.moveTo(u, v);
      path.lineTo(u - size * Math.cos(angle + 0.5 * sign), v - size * Math.sin(angle + 0.5 * sign));
    }
  }
  return path;
}

export function layerBounds(g, a, image, frame) {
  const points = coordinates(a, image, frame);
  const [x, y] = points[0],
    size = unit(image);
  if (a.tool === "Pin") return { x: x - size, y: y - size, w: 2 * size, h: 2 * size };
  if (a.tool === "Text") {
    const px = textSize(a, image);
    g.font = font(a, px);
    const lines = a.text.split("\n");
    return {
      x,
      y: a.font_size ? y : y - px,
      w: lines.reduce((w, s) => Math.max(w, g.measureText(s).width), 0),
      h: lines.length * px * 1.25,
    };
  }
  let l = x,
    r = x,
    t = y,
    b = y;
  for (const [u, v] of points) {
    l = Math.min(l, u);
    r = Math.max(r, u);
    t = Math.min(t, v);
    b = Math.max(b, v);
  }
  return { x: l, y: t, w: r - l, h: b - t };
}

export function hitLayer(g, image, { layers, frame }, x, y, tolerance) {
  return layers.findLastIndex((a) => {
    if (a.tool === "Eraser") return false;
    if (["Arrow", "Pen"].includes(a.tool)) {
      g.lineWidth = (a.stroke || unit(image) / 6) + 2 * tolerance;
      return g.isPointInStroke(
        linePath(coordinates(a, image, frame), a.tool === "Arrow", unit(image)),
        x,
        y,
      );
    }
    const b = layerBounds(g, a, image, frame);
    if (
      x < b.x - tolerance ||
      y < b.y - tolerance ||
      x > b.x + b.w + tolerance ||
      y > b.y + b.h + tolerance
    )
      return false;
    return (
      a.tool !== "Box" ||
      Math.min(x - b.x, y - b.y, b.x + b.w - x, b.y + b.h - y) <= tolerance + (a.stroke || 2)
    );
  });
}

function drawLayer(g, a, image, frame) {
  const points = coordinates(a, image, frame);
  const [x, y] = points[0],
    [u, v] = points.at(-1);
  const size = unit(image);
  g.save();
  g.lineCap = g.lineJoin = "round";
  g.lineWidth = a.stroke || size / 6;
  g.fillStyle = g.strokeStyle = a.ink;
  switch (a.tool) {
    case "Arrow":
    case "Pen":
    case "Eraser":
      if (a.tool === "Eraser") {
        g.globalCompositeOperation = "destination-out";
        g.lineWidth = a.size;
      }
      g.stroke(linePath(points, a.tool === "Arrow", size));
      break;
    case "Box":
      g.strokeRect(x, y, u - x, v - y);
      break;
    case "Highlight":
      g.globalAlpha = 0.35;
      g.fillRect(x, y, u - x, v - y);
      break;
    case "Redact":
      g.fillStyle = "black";
      g.fillRect(x, y, u - x, v - y);
      break;
    case "Pin":
      g.beginPath();
      g.arc(x, y, size * 0.8, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = "white";
      g.font = "bold " + size + "px sans-serif";
      g.textAlign = "center";
      g.fillText(a.number, x, y + size * 0.35);
      break;
    case "Text": {
      const px = textSize(a, image);
      g.font = a.font_size ? font(a, px) : "600 " + size + "px sans-serif";
      const top = a.font_size ? y : Math.max(px, y) - px;
      a.text.split("\n").forEach((line, i) => {
        const baseline = top + px * (1 + i * 1.25);
        g.fillText(line, x, baseline);
        if (a.underline)
          g.fillRect(x, baseline + px * 0.08, g.measureText(line).width, Math.max(1, px / 16));
      });
      break;
    }
  }
  g.restore();
}

// Stroke erasers operate on pen ink only. Composite ink at its own stack position.
export function render(canvas, scratch, image, { frame, layers }, editing = -1) {
  const { w, h, x, y, ink } = frame;
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  const g = canvas.getContext("2d");
  g.fillStyle = ink;
  g.fillRect(0, 0, w, h);
  g.clearRect(-x, -y, image.width, image.height);
  g.drawImage(image, -x, -y);
  const lastEraser = layers.findLastIndex((a) => a.tool === "Eraser");
  layers.forEach((a, i) => {
    if (i === editing || a.tool === "Eraser") return;
    if (a.tool === "Pen" && i < lastEraser) {
      if (scratch.width !== w) scratch.width = w;
      if (scratch.height !== h) scratch.height = h;
      const pen = scratch.getContext("2d");
      pen.clearRect(0, 0, w, h);
      drawLayer(pen, a, image, frame);
      for (let j = i + 1; j <= lastEraser; j++)
        if (layers[j].tool === "Eraser") drawLayer(pen, layers[j], image, frame);
      g.drawImage(scratch, 0, 0);
    } else drawLayer(g, a, image, frame);
  });
}
