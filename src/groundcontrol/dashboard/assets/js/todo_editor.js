import {
  fullFrame,
  readScene,
  serialized,
  resizeFrame,
  font,
  layerBounds,
  hitLayer,
  render,
} from "todo_canvas";
export const IconButton = {
  props: ["label", "icon"],
  template: `<button class="td-icon" type="button" :aria-label="label" :title="label">
    <svg v-if="icon==='eraser'" aria-hidden="true" width="22" height="22" viewBox="0 0 24 24"
      fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round">
      <path d="M8 20 2 14 14 2 22 10 12 20H8ZM7 9 15 17M12 20H22"/>
    </svg>
    <svg v-else-if="icon==='highlighter'" aria-hidden="true" width="22" height="22" viewBox="0 0 24 24"
      fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
      <path d="m9 11-6 6v3h9l3-3"/>
      <path d="m22 12-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4"/>
      <path d="M3 20h18" stroke-width="2.6" stroke-opacity="0.45"/>
    </svg>
    <span v-else class="material-icons" aria-hidden="true">{{icon}}</span>
  </button>`,
};

const icons = {
  "Move layer": "near_me",
  Hand: "pan_tool",
  Arrow: "north_east",
  Box: "crop_square",
  Highlight: "highlighter",
  Pen: "edit",
  Eraser: "eraser",
  Text: "title",
  Pin: "place",
  Redact: "visibility_off",
};
const directions = { left: [-1, 0], up: [0, -1], down: [0, 1], right: [1, 0] };
const edges = ["left", "top", "right", "bottom"];
const geometry = (x, y, w, h, frame) => ({
  left: (x / frame.w) * 100 + "%",
  top: (y / frame.h) * 100 + "%",
  width: (w / frame.w) * 100 + "%",
  height: (h / frame.h) * 100 + "%",
});
const frozen = ({ frame, layers }) => Object.freeze({ frame, layers });
const shift = (a, dx, dy, image) => ({
  ...a,
  points: a.points.map(([x, y]) => [x + dx / image.width, y + dy / image.height]),
});

export const TodoEditor = {
  components: { IconButton },
  props: { save: Function, busy: Boolean },
  template: `<dialog ref="dialog" class="td-editor" aria-labelledby="td-edit-heading" @cancel.prevent="escape" @keydown="keyboard">
    <header class="td-row">
      <h2 class="td-fill" id="td-edit-heading">Annotate screenshot</h2>
      <button @click="close" :disabled="saving">Cancel</button>
      <button class="primary" @click="submit" :disabled="busy || saving">Save image</button>
    </header>
    <div class="td-row td-toolbar" role="group" aria-label="Image tools" :inert="saving">
      <icon-button v-for="name in tools" :key="name" :label="name" :icon="icons[name]"
        :aria-pressed="tool===name" @click="choose(name)"/>
      <span class="td-rule"></span>
      <label class="td-color">Ink <input type="color" v-model="ink" aria-label="Ink"></label>
      <label class="td-color">Background <input type="color" aria-label="Background color" :value="frame.ink" @change="setBackground($event.target.value)"></label>
      <div class="td-row td-end">
        <icon-button label="Undo" icon="undo" @click="undo" :disabled="!past.length && !draft"/>
        <icon-button label="Redo" icon="redo" @click="redo" :disabled="!future.length"/>
        <label>Zoom <input type="range" min="25" max="300" step="25" v-model.number="zoom" aria-label="Zoom"></label>
        <button class="td-zoom" title="Fit image" aria-label="Fit image" @click="zoom=100">{{zoom}}%</button>
      </div>
    </div>
    <div class="td-row td-options-bar" :inert="saving">
      <template v-if="tool==='Text'">
        <select aria-label="Font family" v-model="family">
          <option value="sans-serif">Sans serif</option><option value="serif">Serif</option><option value="monospace">Monospace</option>
        </select>
        <label>Size <input type="number" aria-label="Font size" min="6" max="256" v-model.number="fontSize" @change="fontSize=px"> px</label>
        <icon-button label="Bold" icon="format_bold" :aria-pressed="bold" @click="bold=!bold"/>
        <icon-button label="Italic" icon="format_italic" :aria-pressed="italic" @click="italic=!italic"/>
        <icon-button label="Underline" icon="format_underlined" :aria-pressed="underline" @click="underline=!underline"/>
        <template v-if="draft">
          <button @click="discard">Discard text</button>
          <button class="primary" @click="applyText" :disabled="!draft.text.trim()">Apply text</button>
        </template>
        <small v-else>Click the image to type.</small>
      </template>
      <template v-else-if="tool==='Move layer'">
        <select aria-label="Layer selection" :value="active ? selected[0] : -1" @change="selectOne(Number($event.target.value))">
          <option value="-1">{{selected.length > 1 ? selected.length+' layers selected' : 'Select a layer…'}}</option>
          <option v-for="row in choices" :key="row.index" :value="row.index">{{row.name}}</option>
        </select>
        <icon-button v-if="active?.tool==='Text'" label="Edit text" icon="edit" @click="editText(selected[0])"/>
        <icon-button :label="selected.length>1 ? 'Delete layers' : 'Delete layer'" icon="delete_outline" @click="remove" :disabled="!selected.length"/>
      </template>
      <template v-else-if="tool==='Hand'">
        <button @click="resetFrame">Reset frame</button>
        <select aria-label="Frame edge" v-model="edge"><option v-for="e in edges" :value="e">{{e}}</option></select>
        <icon-button icon="remove" label="Shrink edge" @click="adjust(-10)"/>
        <icon-button icon="add" label="Expand edge" @click="adjust(10)"/>
      </template>
      <label v-else-if="tool==='Pin'">Pin caption <input aria-label="Pin caption" v-model="caption" placeholder="Optional"></label>
      <label v-else-if="tool==='Eraser'">Eraser size
        <select aria-label="Eraser size" v-model.number="eraser"><option v-for="n in [4,8,16,32,64]" :value="n">{{n}} px</option></select>
      </label>
      <label v-else-if="['Arrow','Box','Pen'].includes(tool)">Stroke
        <select v-model.number="stroke" aria-label="Stroke width"><option v-for="n in [1,2,3,4,6,8,12,16,24]" :value="n">{{n}} px</option></select>
      </label>
      <template v-if="tool==='Hand'||tool==='Move layer'">
        <icon-button v-for="(delta,name) in directions" :key="name" :label="'Move '+name" :icon="'keyboard_arrow_'+name"
          @click="nudge(name,5)" :disabled="tool!=='Hand'&&!selected.length"/>
      </template>
      <small class="td-end">{{frame.w}} × {{frame.h}} px</small>
    </div>
    <div class="td-stage" ref="stage">
      <div class="td-workspace" :style="workspace.style">
        <canvas ref="preview" v-show="workspace.cropped" class="td-crop-preview" :style="workspace.source" aria-hidden="true"></canvas>
        <div class="td-paper" :style="workspace.paper">
          <canvas tabindex="0" ref="canvas" :data-tool="tool" aria-label="Image canvas" @pointerdown="begin" @pointermove="move"
            @pointerenter="hover" @pointerleave="cursor=null" @pointerup="end" @pointercancel="cancel" @dblclick="doubleClick"></canvas>
          <div class="td-overlay" aria-hidden="true">
            <div v-for="box in selections" :key="box.index" class="td-selection" :style="box.style"></div>
            <div v-if="marquee" class="td-marquee" :style="marqueeStyle"></div>
            <div v-if="cursor" class="td-eraser" :style="cursorStyle"></div>
          </div>
          <textarea v-if="draft" ref="type" class="td-type" wrap="off" rows="1" aria-label="Annotation text"
            :style="textStyle" v-model="draft.text" @keydown.ctrl.enter.prevent="applyText" @keydown.meta.enter.prevent="applyText"
            @keydown.esc.prevent.stop="discard"></textarea>
          <button v-for="e in edges" :key="e" :aria-label="'Resize '+e" :title="'Drag inward to crop or outward to extend the '+e+' edge'"
            :class="['td-handle',e]" @pointerdown="begin($event,e)" @pointermove="move" @pointerup="end" @pointercancel="cancel"
            @keydown.enter.prevent="adjust(10,e)" @keydown.space.prevent="adjust(-10,e)"></button>
        </div>
      </div>
    </div>
    <small v-if="!target">Redactions will be baked into the only uploaded copy.</small>
    <small v-else>{{hint}}</small>
    <p v-if="error" role="alert" class="td-alert">{{error}}</p>
  </dialog>`,
  data() {
    return {
      icons,
      edges,
      directions,
      isOpen: false,
      tool: "Arrow",
      scene: frozen({ frame: { x: 0, y: 0, w: 1, h: 1, ink: "#ffffff" }, layers: [] }),
      target: null,
      past: [],
      future: [],
      zoom: 100,
      scale: 1,
      selected: [],
      cursor: null,
      marquee: null,
      edge: "left",
      ink: "#ed344e",
      caption: "",
      eraser: 16,
      stroke: 3,
      draft: null,
      fontSize: 24,
      family: "sans-serif",
      bold: false,
      italic: false,
      underline: false,
      error: "",
      saving: false,
    };
  },
  computed: {
    frame() {
      return this.scene.frame;
    },
    tools() {
      return Object.keys(icons).filter((name) => name !== "Redact" || !this.target);
    },
    active() {
      return this.selected.length === 1 ? this.scene.layers[this.selected[0]] : null;
    },
    px() {
      return Math.min(256, Math.max(6, Math.round(this.fontSize) || 16));
    },
    workspace() {
      const { x, y, w, h } = this.frame;
      if (!this.image) return {};
      const { width, height } = this.image;
      const left = Math.min(0, x),
        top = Math.min(0, y);
      const area = { w: Math.max(width, x + w) - left, h: Math.max(height, y + h) - top };
      return {
        style: {
          width: "min(" + this.zoom + "%, " + (this.zoom * area.w) / area.h + "cqh)",
          aspectRatio: area.w + " / " + area.h,
        },
        cropped: w < area.w || h < area.h,
        source: geometry(-left, -top, width, height, area),
        paper: geometry(x - left, y - top, w, h, area),
      };
    },
    choices() {
      return this.scene.layers
        .map((a, index) => ({
          index,
          name:
            a.tool + " · " + (a.text?.slice(0, 40) || (a.tool === "Pin" ? a.number : index + 1)),
        }))
        .reverse();
    },
    hint() {
      if (this.tool === "Hand")
        return "Drag to pan inside the frame. Reset frame restores the original bounds.";
      if (this.tool === "Move layer")
        return "Drag from empty space to select layers. Drag a selection or use arrow keys to move it. Double-click text to edit.";
      if (this.tool === "Eraser") return "The circle shows where pen strokes will be erased.";
      if (this.tool === "Text")
        return "Enter adds a line. Ctrl+Enter applies text. Escape cancels.";
      return "Drag an edge inward to crop or outward to extend. Use Hand to reframe.";
    },
    selections() {
      if (this.tool !== "Move layer") return [];
      return this.selected.map((index) => {
        const b = this.bounds(index);
        return { index, style: geometry(b.x, b.y, Math.max(2, b.w), Math.max(2, b.h), this.frame) };
      });
    },
    marqueeStyle() {
      const { x, y, w, h } = this.marquee;
      return geometry(x, y, w, h, this.frame);
    },
    cursorStyle() {
      const [x, y] = this.cursor;
      const r = this.eraser / 2;
      return geometry(x - r, y - r, this.eraser, this.eraser, this.frame);
    },
    typography() {
      return {
        font_size: this.px,
        family: this.family,
        bold: this.bold,
        italic: this.italic,
        underline: this.underline,
        ink: this.ink,
      };
    },
    textStyle() {
      const { x, y, text } = this.draft;
      const g = this.$refs.canvas.getContext("2d");
      g.font = font(this.typography, this.px);
      const lines = text.split("\n");
      const w = lines.reduce(
        (max, line) => Math.max(max, g.measureText(line).width + 14),
        Math.max(this.px * 6, 110 / this.scale),
      );
      const h = lines.length * this.px * 1.25 + 8 / this.scale;
      return {
        ...geometry(x, y, Math.min(w, this.frame.w - x), Math.min(h, this.frame.h - y), this.frame),
        font: font(this.typography, this.px * this.scale),
        lineHeight: "1.25",
        color: this.ink,
        textDecoration: this.underline ? "underline" : "none",
      };
    },
  },
  beforeUnmount() {
    this.observer?.disconnect();
  },
  methods: {
    open(image, target, annotations) {
      this.image = image;
      this.target = target;
      this.scratch = document.createElement("canvas");
      this.scene = frozen(readScene(image, annotations));
      this.past = [];
      this.future = [];
      this.selected = [];
      this.zoom = 100;
      this.error = "";
      this.caption = "";
      this.fontSize = Math.max(16, Math.min(96, Math.round(image.width / 54)));
      this.tool = target ? "Arrow" : "Redact";
      this.isOpen = true;
      this.$refs.dialog.showModal();
      this.paint();
      this.observer = new ResizeObserver(() => {
        this.scale = this.$refs.canvas.getBoundingClientRect().width / this.frame.w || 1;
      });
      this.observer.observe(this.$refs.canvas);
      this.$refs.stage.scrollTo(0, 0);
    },
    close() {
      if (this.saving) return;
      this.observer?.disconnect();
      this.$refs.dialog.close();
      this.isOpen = false;
      this.draft = this.drag = this.image = this.scratch = this.previewScratch = null;
      this.selected = [];
      this.past = [];
      this.future = [];
      this.scene = frozen({ frame: this.frame, layers: [] });
      this.cursor = this.marquee = null;
      this.$refs.canvas.width = this.$refs.preview.width = 1;
    },
    escape() {
      if (this.draft) this.discard();
      else if (this.drag) this.cancel();
      else this.close();
    },
    async submit() {
      if (this.saving) return;
      this.applyText();
      this.saving = true;
      try {
        const data = this.target ? serialized(this.image, this.scene) : [];
        const ok = await this.save(this.$refs.canvas, this.target, data);
        if (!ok) this.error = "Could not save this image. Cancel to see the details or try again.";
        else {
          this.saving = false;
          this.close();
        }
      } catch (e) {
        this.error = e.message;
      } finally {
        this.saving = false;
      }
    },
    paint() {
      render(this.$refs.canvas, this.scratch, this.image, this.scene, this.draft?.index);
      if (this.workspace.cropped) {
        const { x, y, w, h } = this.frame;
        const preview = this.$refs.preview;
        // Keep the frame transparent here, including when the original has alpha.
        render(
          preview,
          (this.previewScratch ??= document.createElement("canvas")),
          this.image,
          { frame: fullFrame(this.image), layers: this.scene.layers },
          this.draft?.index,
        );
        preview.getContext("2d").clearRect(x, y, w, h);
      }
    },
    commit(next, previous = this.scene) {
      this.past.push(previous);
      if (this.past.length > 100) this.past.shift();
      this.future = [];
      this.scene = frozen(next);
      this.paint();
    },
    undo() {
      if (this.draft) return this.discard();
      if (!this.past.length) return;
      this.future.push(this.scene);
      this.selected = [];
      this.scene = this.past.pop();
      this.paint();
    },
    redo() {
      if (!this.future.length || this.draft) return;
      this.past.push(this.scene);
      this.selected = [];
      this.scene = this.future.pop();
      this.paint();
    },
    choose(name) {
      this.applyText();
      this.cursor = null;
      this.tool = name;
      if (name !== "Move layer") this.selected = [];
    },
    setBackground(ink) {
      this.applyText();
      this.commit({ ...this.scene, frame: { ...this.frame, ink } });
    },
    resetFrame() {
      this.commit({ ...this.scene, frame: { ...fullFrame(this.image), ink: this.frame.ink } });
    },
    adjust(delta, edge = this.edge) {
      this.applyText();
      this.commit({ ...this.scene, frame: resizeFrame(this.frame, edge, delta) });
    },
    selectOne(index) {
      this.selected = index < 0 ? [] : [index];
    },
    bounds(index) {
      return layerBounds(
        this.$refs.canvas.getContext("2d"),
        this.scene.layers[index],
        this.image,
        this.frame,
      );
    },
    enclosedLayers({ x, y, w, h }) {
      const indices = [];
      this.scene.layers.forEach((a, i) => {
        if (a.tool === "Eraser") return;
        const b = this.bounds(i);
        if (b.x >= x && b.y >= y && b.x + b.w <= x + w && b.y + b.h <= y + h) indices.push(i);
      });
      return indices;
    },
    remove() {
      if (!this.selected.length) return;
      const selection = new Set(this.selected);
      const layers = this.scene.layers.filter((a, i) => !selection.has(i));
      this.selected = [];
      this.commit({ ...this.scene, layers });
    },
    translate(scene, dx, dy) {
      if (this.tool === "Hand") {
        const { x, y } = scene.frame;
        return { ...scene, frame: { ...scene.frame, x: x - dx, y: y - dy } };
      }
      const layers = scene.layers.slice();
      for (const index of this.selected) layers[index] = shift(layers[index], dx, dy, this.image);
      return { ...scene, layers };
    },
    nudge(name, amount) {
      const [x, y] = directions[name];
      this.commit(this.translate(this.scene, x * amount, y * amount));
    },
    keyboard(e) {
      if (this.saving || this.drag || e.target.matches("input,textarea,select")) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        return e.shiftKey ? this.redo() : this.undo();
      }
      if (this.tool !== "Hand" && !(this.tool === "Move layer" && this.selected.length)) return;
      if (e.key === "Delete" && this.tool === "Move layer") return this.remove();
      if (e.key.startsWith("Arrow")) {
        e.preventDefault();
        this.nudge(e.key.slice(5).toLowerCase(), e.shiftKey ? 10 : 1);
      }
    },
    editText(index, x, y) {
      const a = this.scene.layers[index];
      if (a) {
        const b = this.bounds(index);
        x = b.x;
        y = b.y;
        this.fontSize = a.font_size || Math.max(16, Math.round(this.image.width / 65));
        for (const key of ["family", "bold", "italic", "underline", "ink"]) this[key] = a[key];
      }
      this.tool = "Text";
      this.selected = [];
      this.draft = { index, x, y, text: a?.text || "" };
      this.paint();
      this.$nextTick(() => {
        const input = this.$refs.type;
        input?.focus({ preventScroll: true });
        input?.select();
      });
    },
    discard() {
      this.draft = null;
      this.paint();
    },
    applyText() {
      if (!this.draft) return;
      const { x, y, text, index } = this.draft;
      if (!text.trim()) return this.discard();
      const layers = this.scene.layers.slice();
      const i = index < 0 ? layers.length : index;
      layers[i] = { tool: "Text", ...this.typography, text, points: [this.point(x, y)] };
      this.draft = null;
      this.selectOne(i);
      this.commit({ ...this.scene, layers });
    },
    point(x, y) {
      return [(x + this.frame.x) / this.image.width, (y + this.frame.y) / this.image.height];
    },
    locate(e) {
      const r = this.$refs.canvas.getBoundingClientRect();
      return [
        ((e.clientX - r.left) * this.frame.w) / r.width,
        ((e.clientY - r.top) * this.frame.h) / r.height,
      ];
    },
    hit(x, y) {
      return hitLayer(
        this.$refs.canvas.getContext("2d"),
        this.image,
        this.scene,
        x,
        y,
        6 / this.scale,
      );
    },
    doubleClick(e) {
      if (this.tool !== "Move layer") return;
      const i = this.hit(...this.locate(e));
      if (this.scene.layers[i]?.tool === "Text") this.editText(i);
    },
    begin(e, edge = null) {
      if (!e.isPrimary || e.button !== 0 || this.saving || this.drag) return;
      this.applyText();
      const [x, y] = this.locate(e);
      const start = {
        edge,
        x: e.clientX,
        y: e.clientY,
        scale: this.$refs.canvas.getBoundingClientRect().width / this.frame.w,
        scene: this.scene,
      };
      if (!edge) {
        if (this.tool === "Move layer") {
          const index = this.hit(x, y);
          if (index < 0) {
            start.origin = [x, y];
            start.previous = this.selected;
            this.selected = [];
          } else if (!this.selected.includes(index)) this.selectOne(index);
        } else if (this.tool === "Text") {
          e.preventDefault();
          const i = this.hit(x, y);
          if (this.scene.layers[i]?.tool === "Text") this.editText(i);
          else
            this.editText(
              -1,
              Math.max(0, Math.min(x, this.frame.w - this.px)),
              Math.max(0, Math.min(y, this.frame.h - this.px * 1.25 - 8 / start.scale)),
            );
          return;
        } else if (this.tool !== "Hand") {
          const mark = {
            tool: this.tool,
            ink: this.ink,
            points: [this.point(x, y)],
            stroke: this.stroke,
          };
          if (this.tool === "Pin") {
            mark.text = this.caption;
            mark.number =
              1 +
              this.scene.layers.reduce((n, a) => (a.tool === "Pin" ? Math.max(n, a.number) : n), 0);
          }
          if (this.tool === "Eraser") {
            mark.size = this.eraser;
            this.cursor = [x, y];
          }
          start.mark = mark;
        }
      }
      e.currentTarget.setPointerCapture(e.pointerId);
      this.drag = start;
    },
    hover(e) {
      if (this.tool === "Eraser" && !this.drag?.edge) this.cursor = this.locate(e);
    },
    move(e) {
      const d = this.drag;
      this.hover(e);
      if (!d) return;
      if (d.origin) {
        const [x, y] = d.origin;
        const [px, py] = this.locate(e);
        const u = Math.max(0, Math.min(this.frame.w, px));
        const v = Math.max(0, Math.min(this.frame.h, py));
        this.marquee = {
          x: Math.min(x, u),
          y: Math.min(y, v),
          w: Math.abs(u - x),
          h: Math.abs(v - y),
        };
        return;
      }
      const dx = Math.round((e.clientX - d.x) / d.scale),
        dy = Math.round((e.clientY - d.y) / d.scale);
      d.changed = !!(dx || dy);
      if (d.edge) {
        const amount = { left: -dx, right: dx, top: -dy, bottom: dy }[d.edge];
        this.scene = frozen({ ...d.scene, frame: resizeFrame(d.scene.frame, d.edge, amount) });
      } else if (d.mark) {
        const p = this.point(...this.locate(e));
        if (["Pen", "Eraser"].includes(this.tool)) d.mark.points.push(p);
        else if (this.tool !== "Pin") d.mark.points[1] = p;
        this.scene = frozen({ ...d.scene, layers: [...d.scene.layers, d.mark] });
      } else this.scene = frozen(this.translate(d.scene, dx, dy));
      this.paint();
    },
    end(e) {
      if (!this.drag) return;
      this.move(e);
      const { scene, changed, mark, origin } = this.drag;
      this.drag = null;
      if (e.pointerType === "touch") this.cursor = null;
      if (origin) {
        if (this.marquee.w && this.marquee.h) this.selected = this.enclosedLayers(this.marquee);
        this.marquee = null;
        return;
      }
      if (changed || mark) {
        if (mark) this.selectOne(this.scene.layers.length - 1);
        this.commit(this.scene, scene);
      }
    },
    cancel() {
      if (!this.drag) return;
      this.cursor = this.marquee = null;
      if (this.drag.origin) this.selected = this.drag.previous;
      this.scene = this.drag.scene;
      this.drag = null;
      this.paint();
    },
  },
};
