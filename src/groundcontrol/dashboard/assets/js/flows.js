import { IconButton } from "icon_button";

let elkLoadPromise = null;

function loadElkScript() {
  if (typeof window === "undefined") return Promise.resolve(null);
  if (typeof window.ELK === "function") return Promise.resolve(window.ELK);
  if (elkLoadPromise) return elkLoadPromise;
  elkLoadPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector('script[data-gc-elk="true"]');
    if (existing) {
      existing.addEventListener("load", () => resolve(window.ELK || null), { once: true });
      existing.addEventListener("error", () => reject(new Error("Failed to load ELK")), { once: true });
      return;
    }
    const script = document.createElement("script");
    script.src = "/gc-flow/assets/elk.bundled.js";
    script.async = true;
    script.dataset.gcElk = "true";
    script.onload = () => resolve(window.ELK || null);
    script.onerror = () => reject(new Error("Failed to load ELK"));
    document.head.appendChild(script);
  });
  return elkLoadPromise;
}

function wrapLines(text, maxChars = 28, maxLines = 2) {
  const words = String(text || "").trim().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const lines = [];
  let current = "";
  for (const word of words) {
    const next = current ? `${current} ${word}` : word;
    if (next.length <= maxChars) {
      current = next;
    } else {
      if (current) lines.push(current);
      if (lines.length === maxLines - 1) {
        current = word;
        break;
      }
      current = word;
    }
  }
  if (current) lines.push(current);
  if (lines.length > maxLines) lines.length = maxLines;
  const last = lines[lines.length - 1];
  if (last && last.length > maxChars) {
    lines[lines.length - 1] = last.slice(0, maxChars - 1) + "…";
  } else if (lines.length === maxLines && words.join(" ").length > lines.join(" ").length) {
    lines[maxLines - 1] =
      last.length >= maxChars - 1 ? last.slice(0, maxChars - 2) + "…" : last + "…";
  }
  return lines;
}

function cylinderBodyPath({ x, y, width, height }) {
  const rx = width / 2 - 1;
  const ry = 8;
  return [
    `M ${x + 1} ${y + ry}`,
    `L ${x + 1} ${y + height - ry}`,
    `A ${rx} ${ry} 0 0 0 ${x + width - 1} ${y + height - ry}`,
    `L ${x + width - 1} ${y + ry}`,
    `Z`,
  ].join(" ");
}

function diamondPoints({ x, y, width, height }) {
  const cx = x + width / 2;
  const cy = y + height / 2;
  return `${cx},${y} ${x + width},${cy} ${cx},${y + height} ${x},${cy}`;
}

// One color per meaning. Red is reserved for specification drift.
const TONES = {
  neutral: { stroke: "var(--gc-border-strong)", fill: "var(--gc-surface-subtle)", text: "var(--gc-fg)", arrow: "gc-flow-arrow" },
  cluster: { stroke: "var(--gc-primary)", fill: "var(--gc-primary-soft)", text: "var(--gc-fg)", arrow: "gc-flow-arrow" },
  stale: { stroke: "var(--gc-danger)", fill: "var(--gc-danger-soft)", text: "var(--gc-danger-text)", arrow: "gc-flow-arrow" },
  added: { stroke: "var(--gc-success)", fill: "var(--gc-flow-added-fill)", text: "var(--gc-success-text)", arrow: "gc-flow-arrow-success" },
  now: { stroke: "var(--gc-primary)", fill: "var(--gc-flow-now-fill)", text: "var(--gc-primary-text)", arrow: "gc-flow-arrow-primary" },
  before: { stroke: "var(--gc-warning)", fill: "var(--gc-flow-before-fill)", text: "var(--gc-warning-text)", arrow: "gc-flow-arrow-before" },
};

const VIEW_MODES = [
  { id: "before", label: "Before" },
  { id: "both", label: "Both" },
  { id: "now", label: "Now" },
];

const CHANGE_LABELS = { added: "New", modified: "Changed", removed: "Removed" };
const CHIP_PREFIX = { added: "+ ", modified: "~ ", removed: "- " };
const MIN_ZOOM = 0.1;
const MAX_ZOOM = 2.6;
// Box titles are at least 10.8 units high, so they measure 12 px on screen at this zoom.
const READABLE_ZOOM = 12 / 10.8;
// Room to read a level before the next one opens: two steps of the zoom buttons.
const READING_ROOM = 1.6;
const DEEPEN_RATIO = 1.42;
const COARSEN_RATIO = 0.7;
const MIN_VISIBLE_PX = 60;
const PAIR_PADDING = 12;
const PAIR_TAG_GAP = 34;
const ROW_BATCH = 45;
const COPIED_MS = 1800;

function nearEnd(element) {
  return element.scrollHeight - element.scrollTop - element.clientHeight <= element.clientHeight;
}

function chipTone(status, comparing) {
  if (status === "added") return "added";
  if (status === "removed" || status === "modified") return comparing ? "before" : "stale";
  return "neutral";
}

// A single flow box: shape by kind, title, description and specification chips.
const FlowBox = {
  props: {
    box: { type: Object, required: true },
    tone: { type: String, default: "neutral" },
    detailed: { type: Boolean, default: false },
    comparing: { type: Boolean, default: false },
  },
  emits: ["open-spec"],
  computed: {
    colors() {
      return TONES[this.tone];
    },
    outline() {
      return {
        fill: this.colors.fill,
        stroke: this.colors.stroke,
        "stroke-width": 1.8,
        "stroke-linejoin": "round",
        "stroke-dasharray": this.tone === "before" ? "6 4" : null,
      };
    },
    centerX() {
      return this.box.x + this.box.width / 2;
    },
    isDecision() {
      return this.box.kind === "decision";
    },
    isStore() {
      return this.box.kind === "store";
    },
    titleLines() {
      return this.isDecision ? wrapLines(this.box.label, 18, 2) : wrapLines(this.box.label, 26, 1);
    },
    titleY() {
      const { y, height } = this.box;
      if (this.isDecision) return y + height / 2 - (this.titleLines.length > 1 ? 4 : -4);
      if (this.isStore) return y + 34;
      return this.detailed ? y + 23 : y + height / 2 + 4;
    },
    descriptionLines() {
      return this.detailed && !this.isDecision ? wrapLines(this.box.description, 32, 2) : [];
    },
    descriptionY() {
      return this.box.y + (this.isStore ? 49 : 39);
    },
    chips() {
      const specs = this.detailed ? this.box.specs || [] : [];
      const step = this.isDecision ? 62 : 66;
      const width = this.isDecision ? 58 : 60;
      const left = this.isDecision
        ? this.centerX - (Math.min(specs.length, 3) * step) / 2 + 2
        : this.box.x + 14;
      const top = this.isDecision
        ? this.box.y + this.box.height - 26
        : this.box.y + (this.isStore ? 68 : 62);
      return specs.map((spec, index) => ({
        id: spec.id,
        label: `${CHIP_PREFIX[spec.diff_status] || ""}${spec.id}`,
        x: left + (index % 3) * step,
        y: top + (this.isDecision ? 0 : Math.floor(index / 3) * 22),
        width,
        colors: this.chipColors(spec.diff_status),
      }));
    },
  },
  methods: {
    cylinderBodyPath,
    diamondPoints,
    chipColors(status) {
      const tone = chipTone(status, this.comparing);
      return tone === "neutral" ? { ...TONES.neutral, fill: "var(--gc-surface)" } : TONES[tone];
    },
  },
  template: `
  <g>
    <polygon v-if="isDecision" :points="diamondPoints(box)" v-bind="outline" />
    <template v-else-if="isStore">
      <path :d="cylinderBodyPath(box)" v-bind="outline" />
      <ellipse :cx="centerX" :cy="box.y + 8" :rx="box.width / 2 - 1" ry="8" v-bind="outline" />
    </template>
    <template v-else>
      <rect
        :x="box.x" :y="box.y" :width="box.width" :height="box.height"
        :rx="box.kind === 'start' || box.kind === 'end' ? 32 : 9"
        v-bind="outline"
      />
      <rect
        v-if="box.kind === 'io'"
        :x="box.x + 1" :y="box.y + 8" width="6" :height="Math.max(12, box.height - 16)" rx="3"
        :fill="colors.stroke" opacity="0.7"
      />
    </template>
    <text :y="titleY" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--gc-fg)">
      <tspan v-for="(line, i) in titleLines" :key="i" :x="centerX" :dy="i ? 13 : 0">{{ line }}</tspan>
    </text>
    <text v-if="descriptionLines.length" :y="descriptionY" text-anchor="middle" font-size="9.5" fill="var(--gc-fg-muted)">
      <tspan v-for="(line, i) in descriptionLines" :key="i" :x="centerX" :dy="i ? 12 : 0">{{ line }}</tspan>
    </text>
    <g v-for="chip in chips" :key="chip.id" class="gc-flow-spec-chip" @click.stop="$emit('open-spec', chip.id)">
      <rect
        :x="chip.x" :y="chip.y" :width="chip.width" height="17" rx="4"
        :fill="chip.colors.fill" :stroke="chip.colors.stroke" stroke-width="1.2"
      />
      <text
        :x="chip.x + chip.width / 2" :y="chip.y + 11.5"
        text-anchor="middle" font-size="8.8" font-weight="700" :fill="chip.colors.text"
      >{{ chip.label }}</text>
    </g>
  </g>
  `,
};

export default {
  components: { FlowBox, IconButton },
  props: {
    token: { type: String, required: true },
    flowid: { type: String, default: "" },
    readonly: { type: Boolean, default: false },
    prompts: { type: String, default: "{}" },
  },
  data() {
    return {
      rows: [],
      favorites: [],
      totalRows: 0,
      rowsLoading: false,
      rowsFailed: false,
      loaded: false,
      selectedId: "",
      detail: null,
      selectedVersion: null,
      compareTo: null,
      viewMode: "both",
      viewModes: VIEW_MODES,
      focusedNodeIds: [],
      loading: true,
      stageLoading: false,
      error: "",
      toast: "",
      copiedPrompt: "",
      changeLimit: ROW_BATCH,
      overlayCollapsed: false,
      layoutNodes: [],
      layoutEdges: [],
      contentW: 900,
      contentH: 520,
      zoom: 1,
      fitTarget: null,
      dockedPx: 0,
      panX: 32,
      panY: 88,
      dragging: false,
      dragStartX: 0,
      dragStartY: 0,
      panStartX: 0,
      panStartY: 0,
      activeSpec: null,
      hoveredNodeId: null,
      currentLevelIdx: 0,
      elkInstance: null,
      _rafId: null,
      _layoutSeq: 0,
      _detailSeq: 0,
      _feedSeq: 0,
    };
  },
  computed: {
    promptTemplates() {
      try {
        return JSON.parse(this.prompts || "{}");
      } catch {
        return {};
      }
    },
    rowSummary() {
      return `${this.rows.length ? 1 : 0}–${this.rows.length} of ${this.totalRows} flows`;
    },
    visibleChanges() {
      return this.comparison.changes.slice(0, this.changeLimit);
    },
    isFitted() {
      const target = this.fitTarget;
      return Boolean(
        target &&
          Math.abs(this.zoom - target.zoom) < 0.001 &&
          Math.abs(this.panX - target.panX) < 0.5 &&
          Math.abs(this.panY - target.panY) < 0.5
      );
    },
    comparison() {
      return (this.detail && this.detail.comparison) || null;
    },
    comparableVersions() {
      const versions = (this.detail && this.detail.versions) || [];
      return versions.filter((item) => item.version !== this.selectedVersion);
    },
    levels() {
      const source = this.comparison || this.detail;
      return (source && source.hierarchy && source.hierarchy.levels) || [];
    },
    currentLevel() {
      if (!this.levels.length) return { level: 0, name: "Macro", show_specs: true, nodes: [], edges: [] };
      const clamped = Math.max(0, Math.min(this.levels.length - 1, this.currentLevelIdx));
      return this.levels[clamped];
    },
    levelRenderKey() {
      return `${this.selectedId}-${this.selectedVersion}-${this.currentLevel.level}-${this.compareTo ?? "sync"}`;
    },
    isStale() {
      return Boolean(this.detail && this.detail.sync && this.detail.sync.is_out_of_sync);
    },
    zoomPct() {
      return Math.round(this.zoom * 100);
    },
    svgViewTransform() {
      return `translate(${this.panX}, ${this.panY}) scale(${this.zoom})`;
    },
    visibleNodes() {
      return this.layoutNodes.filter(this.isVisible);
    },
    visibleEdges() {
      return this.layoutEdges.filter(this.isVisible);
    },
    comparisonSummary() {
      if (!this.comparison) return "";
      const s = this.comparison.summary;
      if (!s.has_structural_changes) return "No structural changes between these versions";
      return `Boxes +${s.nodes_added} ~${s.nodes_modified} -${s.nodes_removed} · Links +${s.edges_added} ~${s.edges_modified} -${s.edges_removed}`;
    },
    visibleTones() {
      const tones = new Set(this.visibleEdges.map(this.edgeTone));
      const addBox = (node, tone, detailed) => {
        tones.add(tone);
        if (!detailed) return;
        for (const spec of node.specs || []) {
          const chip = chipTone(spec.diff_status, Boolean(this.comparison));
          if (chip !== "neutral") tones.add(chip);
        }
      };
      for (const node of this.visibleNodes) {
        if (node.now_box) {
          for (const { box, tone } of this.pairBoxes(node)) addBox(box, tone, true);
          continue;
        }
        addBox(node, this.nodeTone(node), this.currentLevel.show_specs && !node.is_cluster);
        for (const child of (node.laidChildren || []).filter(this.isVisible)) tones.add(this.nodeTone(child));
        for (const edge of (node.laidEdges || []).filter(this.isVisible)) tones.add(this.edgeTone(edge));
      }
      return tones;
    },
    legendItems() {
      const labels = this.comparison
        ? {
            before: `Before (v${this.comparison.before_version})`,
            now: `Changed, now (v${this.comparison.now_version})`,
            added: `New in v${this.comparison.now_version}`,
            neutral: "Unchanged",
          }
        : {
            neutral: "Step or link",
            cluster: "Group of steps",
            stale: "Changed or removed specification",
            added: "New specification",
          };
      return Object.entries(labels)
        .filter(([tone]) => this.visibleTones.has(tone))
        .map(([tone, label]) => ({ tone, label }));
    },
    connectedEdgeSet() {
      const set = new Set();
      if (!this.hoveredNodeId) return set;
      for (const e of this.visibleEdges) {
        if (e.source === this.hoveredNodeId || e.target === this.hoveredNodeId) {
          set.add(e.id);
        }
      }
      return set;
    },
    connectedNodeSet() {
      const set = new Set();
      if (!this.hoveredNodeId) return set;
      set.add(this.hoveredNodeId);
      for (const e of this.visibleEdges) {
        if (e.source === this.hoveredNodeId) set.add(e.target);
        if (e.target === this.hoveredNodeId) set.add(e.source);
      }
      return set;
    },
  },
  async mounted() {
    window.addEventListener("gc-flows-refresh", this.handleExternalRefresh);
    window.addEventListener("resize", this.handleResize);
    this.ensureElk();
    await this.loadList(this.flowid || "");
  },
  beforeUnmount() {
    this.cancelAnimation();
    clearTimeout(this._toastTimer);
    clearTimeout(this._copiedTimer);
    window.removeEventListener("gc-flows-refresh", this.handleExternalRefresh);
    window.removeEventListener("resize", this.handleResize);
  },
  methods: {
    wrapLines,
    async ensureElk() {
      if (this.elkInstance) return this.elkInstance;
      try {
        const ELKCtor = await loadElkScript();
        if (typeof ELKCtor === "function") {
          this.elkInstance = new ELKCtor();
        }
      } catch {
        this.elkInstance = null;
      }
      return this.elkInstance;
    },
    cancelAnimation() {
      if (this._rafId !== null) {
        cancelAnimationFrame(this._rafId);
        this._rafId = null;
      }
      if (this._animationDone) this._animationDone();
      this._animationDone = null;
    },
    prefersReducedMotion() {
      return (
        typeof window !== "undefined" &&
        window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
      );
    },
    animateCamera(targetZoom, targetPanX, targetPanY, duration = 300) {
      this.cancelAnimation();
      if (this.prefersReducedMotion() || duration <= 0) {
        this.zoom = targetZoom;
        this.panX = targetPanX;
        this.panY = targetPanY;
        return Promise.resolve();
      }
      const startZoom = this.zoom;
      const startPanX = this.panX;
      const startPanY = this.panY;
      const startTime = performance.now();
      const tick = (now) => {
        const t = Math.min(1, (now - startTime) / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        this.zoom = startZoom + (targetZoom - startZoom) * eased;
        this.panX = startPanX + (targetPanX - startPanX) * eased;
        this.panY = startPanY + (targetPanY - startPanY) * eased;
        if (t < 1) {
          this._rafId = requestAnimationFrame(tick);
        } else {
          this.cancelAnimation();
        }
      };
      this._rafId = requestAnimationFrame(tick);
      return new Promise((resolve) => {
        this._animationDone = resolve;
      });
    },
    handleResize() {
      if (this.detail) this.fitView(false);
    },
    async handleExternalRefresh() {
      await this.loadList(this.selectedId, true);
    },
    async rpc(payload) {
      const resp = await fetch("/gc-flow", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-GC-Flow": this.token,
        },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) {
        const text = await resp.text();
        throw Object.assign(new Error(text || `HTTP ${resp.status}`), { status: resp.status });
      }
      return await resp.json();
    },
    showToast(msg) {
      this.toast = msg;
      clearTimeout(this._toastTimer);
      this._toastTimer = setTimeout(() => {
        if (this.toast === msg) this.toast = "";
      }, 2800);
    },
    async fetchRows({ append = false, alsoLoad = [] } = {}) {
      const seq = ++this._feedSeq;
      const loadedIds = [...this.rows.map((flow) => flow.id), ...alsoLoad];
      const feed = await this.rpc({ action: "feed", loaded_ids: loadedIds, append });
      if (seq !== this._feedSeq) return;
      this.rows = feed.rows;
      this.favorites = feed.favorites;
      this.totalRows = feed.total;
      this.rowsFailed = false;
      this.loaded = true;
    },
    async loadMoreRows() {
      if (this.rowsLoading || this.rows.length >= this.totalRows) return;
      this.rowsLoading = true;
      try {
        await this.fetchRows({ append: true });
      } catch {
        this.rowsFailed = true;
      } finally {
        this.rowsLoading = false;
      }
    },
    onRowsScroll(event) {
      if (!this.rowsFailed && nearEnd(event.target)) this.loadMoreRows();
    },
    onChangesScroll(event) {
      if (nearEnd(event.target) && this.changeLimit < this.comparison.changes.length) this.changeLimit += ROW_BATCH;
    },
    firstFlowId() {
      const first = this.favorites[0] || this.rows[0];
      return first ? first.id : "";
    },
    clearSelection() {
      this.selectedId = "";
      this.selectedVersion = null;
      this.resetComparison();
      this.activeSpec = null;
      this.currentLevelIdx = 0;
    },
    async loadList(preferredId = "", silent = false, alsoLoad = []) {
      if (!silent) this.loading = true;
      this.error = "";
      try {
        await this.fetchRows({ alsoLoad });
        await this.openFlow(preferredId || this.selectedId || this.firstFlowId(), silent);
      } catch (err) {
        this.error = String(err.message || err);
      } finally {
        if (!silent) this.loading = false;
      }
    },
    async openFlow(id, silent) {
      this.selectedId = id;
      if (!id) {
        this.detail = null;
        this.layoutNodes = [];
        this.layoutEdges = [];
        return;
      }
      try {
        await this.loadDetail(id, this.selectedVersion, this.compareTo, silent);
      } catch (err) {
        // A flow that is unknown or was deleted elsewhere gives way to the first available one.
        const fallback = this.firstFlowId();
        if (err.status !== 422 || fallback === id) throw err;
        this.clearSelection();
        await this.openFlow(fallback, silent);
      }
    },
    async selectFlow(id) {
      if (id === this.selectedId && this.detail) return;
      this.selectedId = id;
      this.selectedVersion = null;
      this.resetComparison();
      this.activeSpec = null;
      this.hoveredNodeId = null;
      this.currentLevelIdx = 0;
      if (typeof window !== "undefined" && window.history && window.history.replaceState) {
        window.history.replaceState(null, "", `/flows/${id}`);
      }
      await this.reportErrors(() => this.loadDetail(id));
      this.$nextTick(() => this.fitView(true));
    },
    async loadDetail(id, version = null, compareTo = null, silent = false) {
      const seq = ++this._detailSeq;
      this.stageLoading = !silent;
      try {
        const data = await this.rpc({ action: "show", id, version, compare_to: compareTo });
        if (seq !== this._detailSeq) return;
        const isFirst = !this.detail;
        this.detail = data;
        this.selectedVersion = data.selected_version;
        const maxIdx = Math.max(0, ((data.hierarchy && data.hierarchy.levels) || []).length - 1);
        this.currentLevelIdx = Math.min(this.currentLevelIdx, maxIdx);
        await this.computeLayout();
        if (isFirst) {
          await this.$nextTick();
          this.fitView(false);
        }
      } finally {
        if (seq === this._detailSeq) this.stageLoading = false;
      }
    },
    async reportErrors(task) {
      try {
        await task();
      } catch (err) {
        this.error = String(err.message || err);
      }
    },
    async toggleFavorite(id) {
      await this.reportErrors(async () => {
        const { favorite_flow_ids: favorites } = await this.rpc({ action: "toggle_favorite", id });
        await this.loadList(this.selectedId, true, [id]);
        await this.$nextTick();
        this.focusStar(id, favorites.includes(id));
      });
    },
    focusStar(id, isFavorite) {
      // Keyboard focus follows the flow between the table and the favorites strip.
      const list = isFavorite ? this.$refs.favorites : this.$refs.table;
      const star = list && list.querySelector(`[data-flow-star="${id}"]`);
      if (star) star.focus();
    },
    resetComparison() {
      this.compareTo = null;
      this.viewMode = "both";
      this.focusedNodeIds = [];
      this.changeLimit = ROW_BATCH;
    },
    async onVersionChange(event) {
      const version = Number(event.target.value);
      const latest = this.detail.current_version;
      let compareTo = this.compareTo === version ? null : this.compareTo;
      if (compareTo === null && version !== latest) compareTo = latest;
      this.selectedVersion = version;
      await this.applyComparison(compareTo);
    },
    async onCompareChange(event) {
      await this.applyComparison(Number(event.target.value));
    },
    async clearComparison() {
      await this.applyComparison(null);
      this.$refs.compareSelect.focus();
    },
    async applyComparison(compareTo) {
      this.resetComparison();
      this.compareTo = compareTo;
      this.activeSpec = null;
      await this.reportErrors(() =>
        this.loadDetail(this.selectedId, this.selectedVersion, compareTo, true)
      );
      if (this.comparison) {
        // Before and now boxes are side by side only at full detail.
        this.currentLevelIdx = this.levels.length - 1;
        await this.computeLayout();
      }
      this.$nextTick(() => this.fitView(true));
    },
    isVisible(item) {
      if (!this.comparison || this.viewMode === "both") return true;
      return item.presence === "both" || item.presence === this.viewMode;
    },
    nodeTone(node) {
      if (!this.comparison) {
        if (node.sync_status === "out_of_sync") return "stale";
        return node.is_cluster ? "cluster" : "neutral";
      }
      if (node.presence === "before") return "before";
      if (node.presence === "now") return "added";
      const changed = node.is_cluster ? this.clusterChanges(node) : node.diff_status === "modified";
      return changed ? "now" : "neutral";
    },
    clusterChanges(node) {
      if (!node.diff_counts) return "";
      const { added, modified, removed } = node.diff_counts;
      return added + modified + removed ? `+${added} ~${modified} -${removed}` : "";
    },
    nodeTag(node) {
      if (!this.comparison) return "";
      if (node.is_cluster) return this.clusterChanges(node);
      if (node.presence === "before") return `ONLY IN v${this.comparison.before_version}`;
      if (node.presence === "now") return `NEW · v${this.comparison.now_version}`;
      return node.diff_status === "modified" ? "CHANGED" : "";
    },
    tagWidth(text) {
      return String(text).length * 5.9 + 16;
    },
    pairBoxes(node) {
      const x = node.x + PAIR_PADDING;
      const nowY = node.y + PAIR_PADDING;
      const beforeY = nowY + node.now_box.height + PAIR_TAG_GAP;
      const sides = [
        { side: "now", tone: "now", tag: `NOW · v${this.comparison.now_version}`, box: { ...node.now_box, x, y: nowY } },
        { side: "before", tone: "before", tag: `BEFORE · v${this.comparison.before_version}`, box: { ...node.before_box, x, y: beforeY } },
      ];
      return sides.filter((item) => this.viewMode === "both" || item.side === this.viewMode);
    },
    toneColors(tone) {
      return TONES[tone];
    },
    edgeTone(edge) {
      if (edge.presence === "before") return "before";
      if (edge.presence === "now") return edge.diff_status === "added" ? "added" : "now";
      return "neutral";
    },
    edgeMarker(edge) {
      const tone = this.edgeTone(edge);
      const active = tone === "neutral" && this.connectedEdgeSet.has(edge.id);
      return `url(#${active ? "gc-flow-arrow-primary" : TONES[tone].arrow})`;
    },
    edgeDash(edge) {
      if (edge.presence === "before") return "2 5";
      return edge.kind === "data" || edge.kind === "error" ? "6 4" : null;
    },
    edgeText(edge) {
      const side = { before: "before", added: "new", now: "now" }[this.edgeTone(edge)];
      return [side, edge.label].filter(Boolean).join(": ");
    },
    changeLabel(status) {
      return CHANGE_LABELS[status];
    },
    async focusChange(change) {
      const leaf = this.levels.length - 1;
      if (this.currentLevelIdx !== leaf) {
        this.currentLevelIdx = leaf;
        await this.computeLayout();
      }
      this.viewMode = "both";
      this.focusedNodeIds = change.node_ids;
      this.$refs.stage.scrollIntoView({
        block: "nearest",
        behavior: this.prefersReducedMotion() ? "auto" : "smooth",
      });
      this.centerNodes(this.layoutNodes.filter((node) => change.node_ids.includes(node.id)));
    },
    centerNodes(nodes) {
      if (!nodes.length) return;
      const { clientWidth, clientHeight } = this.$refs.stage;
      const left = Math.min(...nodes.map((n) => n.x));
      const top = Math.min(...nodes.map((n) => n.y));
      const width = Math.max(...nodes.map((n) => n.x + n.width)) - left;
      const height = Math.max(...nodes.map((n) => n.y + n.height)) - top;
      const zoom = Math.max(MIN_ZOOM, Math.min(1.1, (clientWidth * 0.8) / width, (clientHeight * 0.6) / height));
      this.animateCamera(
        zoom,
        clientWidth / 2 - (left + width / 2) * zoom,
        clientHeight * 0.58 - (top + height / 2) * zoom
      );
    },
    toggleOverlay() {
      this.overlayCollapsed = !this.overlayCollapsed;
      this.$nextTick(() => this.fitView(true));
    },
    formatPrompt(templateKey) {
      const tpl =
        this.promptTemplates[templateKey] ||
        "Synchronize Project Flow {id} ({title}) with the current specifications and codebase.";
      const id = (this.detail && this.detail.id) || this.selectedId || "";
      const title = (this.detail && this.detail.title) || "";
      return tpl.replaceAll("{id}", id).replaceAll("{title}", title);
    },
    async copyPrompt(templateKey, label) {
      const text = this.formatPrompt(templateKey);
      try {
        await navigator.clipboard.writeText(text);
        this.copiedPrompt = templateKey;
        clearTimeout(this._copiedTimer);
        this._copiedTimer = setTimeout(() => (this.copiedPrompt = ""), COPIED_MS);
        this.showToast(`${label} copied to clipboard`);
      } catch {
        this.showToast(`Prompt ready: ${text}`);
      }
    },
    openDeleteDialog() {
      if (this.$refs.deleteDialog) this.$refs.deleteDialog.showModal();
    },
    closeDeleteDialog() {
      if (this.$refs.deleteDialog) this.$refs.deleteDialog.close();
    },
    async confirmDelete() {
      const id = this.selectedId;
      this.closeDeleteDialog();
      await this.reportErrors(async () => {
        await this.rpc({ action: "delete", id });
        this.clearSelection();
        this.showToast(`Deleted ${id}`);
        await this.loadList();
        this.$nextTick(() => this.fitView(false));
      });
    },
    levelIcon(index) {
      if (index === this.levels.length - 1) return "apps";
      return index ? "grid_view" : "crop_square";
    },
    dockedHeight(stageHeight) {
      // Controls docked at the bottom: always the legend, and the toolbar on narrow screens.
      const { chrome, legend, toolbar } = this.$refs;
      if (!chrome) return 0;
      const tops = [legend, toolbar].map((el) => el.offsetTop).filter((top) => top > stageHeight / 2);
      return tops.length ? stageHeight - chrome.offsetTop - Math.min(...tops) : 0;
    },
    computeFitTarget() {
      const stage = this.$refs.stage;
      const w = (stage && stage.clientWidth) || 960;
      const h = (stage && stage.clientHeight) || 520;
      const safeLeft = 24;
      const overlay = this.$refs.overlay;
      const safeTop = Math.min(h * 0.42, Math.max(64, overlay ? overlay.offsetHeight + 24 : 172));
      const safeRight = 24;
      this.dockedPx = this.dockedHeight(h);
      const safeBottom = this.dockedPx + 16;
      const availW = Math.max(240, w - safeLeft - safeRight);
      const availH = Math.max(120, h - safeTop - safeBottom);
      const scaleX = availW / Math.max(220, this.contentW);
      const scaleY = availH / Math.max(160, this.contentH);
      const nextZoom = Math.max(MIN_ZOOM, Math.min(1.18, scaleX, scaleY));
      const panX = safeLeft + (availW - this.contentW * nextZoom) / 2;
      const panY = safeTop + (availH - this.contentH * nextZoom) / 2;
      return { zoom: nextZoom, panX, panY };
    },
    fitView(animate = true) {
      const target = this.computeFitTarget();
      this.fitTarget = target;
      return this.animateCamera(target.zoom, target.panX, target.panY, animate ? 320 : 0);
    },
    keepGraphInView() {
      // Panning or zooming never loses the diagram: the closest box stays at least partly in the stage.
      const { clientWidth, clientHeight } = this.$refs.stage;
      const shift = (start, size, stage) => {
        const kept = Math.min(MIN_VISIBLE_PX, size);
        return Math.max(kept - size, Math.min(stage - kept, start)) - start;
      };
      const shifts = this.visibleNodes.map((node) => ({
        x: shift(this.panX + node.x * this.zoom, node.width * this.zoom, clientWidth),
        y: shift(this.panY + node.y * this.zoom, node.height * this.zoom, clientHeight),
      }));
      if (!shifts.length) return;
      const closest = shifts.reduce((a, b) => (Math.hypot(b.x, b.y) < Math.hypot(a.x, a.y) ? b : a));
      this.panX += closest.x;
      this.panY += closest.y;
    },
    titledBoxes() {
      // A cluster that draws its steps counts as those steps.
      return this.visibleNodes.flatMap((node) => {
        const children = (node.laidChildren || []).filter(this.isVisible);
        return children.length
          ? children.map((child) => ({ ...child, member_ids: [child.id] }))
          : [{ ...node, member_ids: node.member_ids || [node.id] }];
      });
    },
    nearestBox(boxes, x, y) {
      const distance = (box) =>
        Math.hypot(
          Math.max(box.x - x, 0, x - box.x - box.width),
          Math.max(box.y - y, 0, y - box.y - box.height)
        );
      return boxes.reduce((best, box) => (distance(box) < distance(best) ? box : best));
    },
    stepsAt(anchorX, anchorY) {
      const boxes = this.titledBoxes();
      if (!boxes.length) return [];
      return this.nearestBox(boxes, (anchorX - this.panX) / this.zoom, (anchorY - this.panY) / this.zoom).member_ids;
    },
    async frameSteps(stepIds, anchorX, anchorY) {
      // Show the middle one of the given steps at a readable size, near the point being zoomed into.
      const boxes = this.titledBoxes().filter((box) => box.member_ids.some((id) => stepIds.includes(id)));
      this.fitTarget = this.computeFitTarget();
      if (!boxes.length || this.fitTarget.zoom >= READABLE_ZOOM) return this.fitView(true);
      const mean = (center) => boxes.reduce((sum, box) => sum + center(box), 0) / boxes.length;
      const box = this.nearestBox(
        boxes,
        mean((b) => b.x + b.width / 2),
        mean((b) => b.y + b.height / 2)
      );
      const { clientWidth, clientHeight } = this.$refs.stage;
      const x = Math.max(clientWidth * 0.25, Math.min(clientWidth * 0.75, anchorX));
      const y = Math.max(clientHeight * 0.4, Math.min(clientHeight * 0.65, anchorY));
      return this.animateCamera(
        READABLE_ZOOM,
        x - (box.x + box.width / 2) * READABLE_ZOOM,
        y - (box.y + box.height / 2) * READABLE_ZOOM,
        320
      );
    },
    async changeLevel(idx, frame = () => this.fitView(true)) {
      // Zoom input is ignored until the new level is laid out and framed.
      this._levelChanging = true;
      try {
        this.currentLevelIdx = idx;
        await this.computeLayout();
        await this.$nextTick();
        await frame();
      } finally {
        this._levelChanging = false;
      }
    },
    zoomBy(factor) {
      const { clientWidth, clientHeight } = this.$refs.stage;
      return this.applyZoom(this.zoom * factor, clientWidth / 2, clientHeight / 2);
    },
    async applyZoom(nextZoom, anchorX, anchorY) {
      if (this._levelChanging) return;
      this.cancelAnimation();
      const fitZoom = this.fitTarget ? this.fitTarget.zoom : 1;
      const coarsenZoom = fitZoom * COARSEN_RATIO;
      // A diagram that fits only at the minimum zoom can still zoom out to the coarser level.
      const minZoom = Math.min(MIN_ZOOM, coarsenZoom * 0.9);
      const clamped = Math.max(minZoom, Math.min(MAX_ZOOM, nextZoom));
      const zoomingIn = clamped > this.zoom;
      const ratio = clamped / this.zoom;
      this.panX = anchorX - (anchorX - this.panX) * ratio;
      this.panY = anchorY - (anchorY - this.panY) * ratio;
      this.zoom = clamped;
      this.keepGraphInView();

      // Monotonic hysteresis: zooming in only advances deeper, and only after the titles were readable;
      // zooming out only steps coarser.
      const deepenZoom = fitZoom >= READABLE_ZOOM ? fitZoom * DEEPEN_RATIO : READABLE_ZOOM * READING_ROOM;
      if (zoomingIn && this.zoom > deepenZoom && this.currentLevelIdx < this.levels.length - 1) {
        const steps = this.stepsAt(anchorX, anchorY);
        await this.changeLevel(this.currentLevelIdx + 1, () => this.frameSteps(steps, anchorX, anchorY));
      } else if (!zoomingIn && this.zoom < coarsenZoom && this.currentLevelIdx > 0) {
        await this.changeLevel(this.currentLevelIdx - 1);
      }
    },
    async stepLevel(idx) {
      if (idx === this.currentLevelIdx) {
        this.fitView(true);
        return;
      }
      this.activeSpec = null;
      this.focusedNodeIds = [];
      await this.changeLevel(Math.max(0, Math.min(this.levels.length - 1, idx)));
    },
    onWheel(event) {
      const rect = event.currentTarget.getBoundingClientRect();
      const factor = event.deltaY < 0 ? 1.12 : 0.89;
      this.applyZoom(this.zoom * factor, event.clientX - rect.left, event.clientY - rect.top);
    },
    startPan(event) {
      if (event.target.closest(".gc-flow-spec-chip")) return;
      this.cancelAnimation();
      this.dragging = true;
      this.dragStartX = event.clientX;
      this.dragStartY = event.clientY;
      this.panStartX = this.panX;
      this.panStartY = this.panY;
    },
    onPan(event) {
      if (!this.dragging) return;
      this.panX = this.panStartX + (event.clientX - this.dragStartX);
      this.panY = this.panStartY + (event.clientY - this.dragStartY);
      this.keepGraphInView();
    },
    endPan() {
      this.dragging = false;
    },
    async drillCluster() {
      if (this.currentLevelIdx < this.levels.length - 1) {
        await this.stepLevel(this.currentLevelIdx + 1);
      }
    },
    openSpec(specId) {
      if (!this.detail || !this.detail.spec_cards) return;
      const card = this.detail.spec_cards[specId];
      if (card) this.activeSpec = card;
    },
    formatDate(iso) {
      if (!iso) return "";
      return String(iso).slice(0, 16).replace("T", " ");
    },
    roundedEdgePath(points, radius = 10) {
      if (!points || points.length < 2) return "";
      if (points.length === 2) {
        return `M ${points[0].x} ${points[0].y} L ${points[1].x} ${points[1].y}`;
      }
      let d = `M ${points[0].x} ${points[0].y}`;
      for (let i = 1; i < points.length - 1; i++) {
        const prev = points[i - 1];
        const curr = points[i];
        const next = points[i + 1];
        const v1x = prev.x - curr.x;
        const v1y = prev.y - curr.y;
        const v2x = next.x - curr.x;
        const v2y = next.y - curr.y;
        const len1 = Math.hypot(v1x, v1y) || 1;
        const len2 = Math.hypot(v2x, v2y) || 1;
        const r = Math.min(radius, len1 / 2, len2 / 2);
        const p1x = curr.x + (v1x / len1) * r;
        const p1y = curr.y + (v1y / len1) * r;
        const p2x = curr.x + (v2x / len2) * r;
        const p2y = curr.y + (v2y / len2) * r;
        d += ` L ${p1x} ${p1y} Q ${curr.x} ${curr.y} ${p2x} ${p2y}`;
      }
      const end = points[points.length - 1];
      d += ` L ${end.x} ${end.y}`;
      return d;
    },
    edgeLabelWidth(label) {
      return Math.max(28, String(label || "").length * 6.2 + 12);
    },
    fallbackLayout(level) {
      const nodes = level.nodes || [];
      const cols = Math.max(1, Math.min(4, Math.ceil(Math.sqrt(nodes.length))));
      const positioned = [];
      const map = {};
      nodes.forEach((n, idx) => {
        const col = idx % cols;
        const row = Math.floor(idx / cols);
        const w = n.width || 220;
        const h = n.height || 86;
        const item = { ...n, x: 24 + col * 310, y: 24 + row * 170, width: w, height: h, laidChildren: [], laidEdges: [] };
        positioned.push(item);
        map[n.id] = item;
      });
      const edges = (level.edges || []).map((e) => {
        const s = map[e.source];
        const t = map[e.target];
        const pts = [
          { x: s ? s.x + s.width : 0, y: s ? s.y + s.height / 2 : 0 },
          { x: t ? t.x : 0, y: t ? t.y + t.height / 2 : 0 },
        ];
        return {
          ...e,
          points: pts,
          labelX: (pts[0].x + pts[1].x) / 2,
          labelY: (pts[0].y + pts[1].y) / 2,
        };
      });
      this.layoutNodes = positioned;
      this.layoutEdges = edges;
      this.contentW = Math.max(400, ...positioned.map((n) => n.x + n.width + 24));
      this.contentH = Math.max(240, ...positioned.map((n) => n.y + n.height + 24));
    },
    async layoutSingleLevel(elk, level) {
      const nodes = (level && level.nodes) || [];
      if (!nodes.length) return { nodes: [], edges: [], w: 600, h: 360 };
      const elkGraph = {
        id: "root",
        layoutOptions: {
          "elk.algorithm": "layered",
          "elk.direction": "RIGHT",
          "elk.edgeRouting": "ORTHOGONAL",
          "elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX",
          "elk.layered.crossingMinimization.strategy": "LAYER_SWEEP",
          "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
          "elk.spacing.nodeNode": "38",
          "elk.spacing.edgeNode": "26",
          "elk.layered.spacing.nodeNodeBetweenLayers": "76",
          "elk.layered.spacing.edgeNodeBetweenLayers": "28",
          "elk.hierarchyHandling": "INCLUDE_CHILDREN",
          "elk.edgeLabels.inline": "true",
        },
        children: nodes.map((n) => {
          const item = { id: n.id, width: n.width || 226, height: n.height || 86 };
          if (n.is_cluster && n.children && n.children.length) {
            item.layoutOptions = {
              "elk.algorithm": "layered",
              "elk.direction": "RIGHT",
              "elk.edgeRouting": "ORTHOGONAL",
              "elk.padding": "[top=48,left=20,bottom=20,right=20]",
              "elk.spacing.nodeNode": "24",
              "elk.layered.spacing.nodeNodeBetweenLayers": "42",
            };
            item.children = n.children.map((c) => ({ id: c.id, width: c.width || 210, height: c.height || 70 }));
            item.edges = (n.edges || []).map((ce) => ({ id: ce.id, sources: [ce.source], targets: [ce.target] }));
          }
          return item;
        }),
        edges: (level.edges || []).map((e) => {
          const text = this.edgeText(e);
          return {
            id: e.id,
            sources: [e.source],
            targets: [e.target],
            labels: text ? [{ text, width: this.edgeLabelWidth(text), height: 17 }] : [],
          };
        }),
      };
      const laid = await elk.layout(elkGraph);
      return this.projectElkResult(laid, level);
    },
    projectElkResult(laid, level) {
      const nodes = (level && level.nodes) || [];
      const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
      const extractEdgePts = (e, ox = 0, oy = 0) => {
        const pts = [];
        for (const sec of e.sections || []) {
          if (sec.startPoint) pts.push({ x: sec.startPoint.x + ox, y: sec.startPoint.y + oy });
          if (sec.bendPoints) {
            for (const bp of sec.bendPoints) pts.push({ x: bp.x + ox, y: bp.y + oy });
          }
          if (sec.endPoint) pts.push({ x: sec.endPoint.x + ox, y: sec.endPoint.y + oy });
        }
        return pts;
      };
      const outNodes = [];
      for (const ch of laid.children || []) {
        if (!(ch.id in byId)) continue;
        const meta = byId[ch.id];
        const innerMeta = Object.fromEntries((meta.children || []).map((c) => [c.id, c]));
        const laidChildren = (ch.children || [])
          .filter((ic) => ic.id in innerMeta)
          .map((ic) => ({ ...innerMeta[ic.id], x: ch.x + ic.x, y: ch.y + ic.y, width: ic.width, height: ic.height }));
        const innerEdgeMeta = Object.fromEntries((meta.edges || []).map((ce) => [ce.id, ce]));
        const laidEdges = (ch.edges || [])
          .filter((ce) => ce.id in innerEdgeMeta)
          .map((ce) => ({ ...innerEdgeMeta[ce.id], points: extractEdgePts(ce, ch.x, ch.y) }));
        outNodes.push({ ...meta, x: ch.x, y: ch.y, width: ch.width, height: ch.height, laidChildren, laidEdges });
      }
      const edgeMeta = Object.fromEntries((level.edges || []).map((e) => [e.id, e]));
      const outEdges = [];
      for (const e of laid.edges || []) {
        if (e.id in edgeMeta) {
          const pts = extractEdgePts(e, 0, 0);
          const mid = pts[Math.floor(pts.length / 2)] || { x: 0, y: 0 };
          const label = (e.labels || [])[0];
          const placed = label && label.x !== undefined;
          outEdges.push({
            ...edgeMeta[e.id],
            points: pts,
            labelX: placed ? label.x + label.width / 2 : mid.x,
            labelY: placed ? label.y + 10 : mid.y,
          });
        }
      }
      return {
        nodes: outNodes,
        edges: outEdges,
        w: (laid.width || 600) + 24,
        h: (laid.height || 360) + 24,
      };
    },
    async computeLayout() {
      const seq = ++this._layoutSeq;
      const level = this.currentLevel;
      const nodes = level.nodes || [];
      if (!nodes.length) {
        this.layoutNodes = [];
        this.layoutEdges = [];
        return;
      }
      const elk = await this.ensureElk();
      if (seq !== this._layoutSeq) return;
      try {
        if (!elk) throw new Error("The layout engine is unavailable");
        const mainProj = await this.layoutSingleLevel(elk, level);
        if (seq !== this._layoutSeq) return;
        this.layoutNodes = mainProj.nodes;
        this.layoutEdges = mainProj.edges;
        this.contentW = mainProj.w;
        this.contentH = mainProj.h;
      } catch {
        this.fallbackLayout(level);
      }
      this.fitTarget = this.computeFitTarget();
    },
  },
  template: `
  <div class="gc-flow-page">
    <div v-if="error" role="alert" class="gc-alert-danger p-3 rounded">
      <strong>Error:</strong> {{ error }}
      <button class="gc-flow-btn" style="margin-left:0.5rem" @click="error=''">Dismiss</button>
    </div>

    <Transition name="gc-toast-fade">
      <div v-if="toast" role="status" class="gc-flow-toast">✓ {{ toast }}</div>
    </Transition>

    <div v-if="loading && !loaded" class="gc-loading gc-flow-loading" aria-busy="true">
      <span class="sr-only" role="status">Loading flows</span>
      <div class="gc-card gc-placeholder gc-placeholder-flow-table"><div v-for="n in 5" :key="n" class="gc-loading-bar"></div></div>
      <div class="gc-loading-strip">
        <div v-for="n in 3" :key="n" class="gc-card gc-placeholder gc-placeholder-flow-strip"><div class="gc-loading-bar"></div><div class="gc-loading-bar"></div></div>
      </div>
      <div class="gc-card gc-placeholder gc-placeholder-diagram"><div class="gc-loading-bar gc-loading-caption"></div><div class="gc-loading-bar"></div></div>
    </div>

    <div v-if="loaded && !totalRows && !favorites.length" class="gc-flow-empty">
      <h2 class="gc-heading" style="margin:0 0 0.35rem;font-size:1.1rem;font-weight:700">No Project Flows Yet</h2>
      <p class="gc-muted" style="margin:0 0 0.75rem;font-size:0.875rem">
        Ask your agent to author a Project Flow using <code>spec flow create</code> or copy the template prompt below.
      </p>
      <button class="gc-flow-btn gc-flow-btn-primary" @click="copyPrompt('create', 'Create flow prompt')">
        Copy Create Flow Prompt
      </button>
    </div>

    <template v-else-if="loaded">
      <section class="gc-flow-list" aria-labelledby="gc-flow-others-title">
        <h2 id="gc-flow-others-title" class="gc-flow-section-title">Other Flows</h2>
        <p v-if="!totalRows" class="gc-flow-meta">All flows are in your favorites.</p>
        <div v-else ref="table" class="gc-flow-table-scroll" tabindex="0" role="region" aria-label="Other flows" @scroll.passive="onRowsScroll">
          <table class="gc-overview-flows-table">
            <thead>
              <tr>
                <th scope="col">Title</th>
                <th scope="col">Status</th>
                <th scope="col" class="gc-flow-col-date">Created</th>
                <th scope="col" class="gc-flow-col-date">Last Modified</th>
                <th scope="col" class="gc-flow-col-star">Favorite</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in rows"
                :key="item.id"
                class="gc-overview-flows-row"
                :class="{ 'gc-flow-row-active': item.id === selectedId }"
                @click="selectFlow(item.id)"
              >
                <td>
                  <button
                    class="gc-flow-row-open"
                    :aria-current="item.id === selectedId ? 'true' : undefined"
                    @click.stop="selectFlow(item.id)"
                  ><span class="gc-flow-row-id">{{ item.id }}</span> {{ item.title }}</button>
                </td>
                <td>
                  <span class="gc-flow-badge" :class="item.is_out_of_sync ? 'gc-flow-badge-stale' : 'gc-flow-badge-ok'">
                    {{ item.is_out_of_sync ? 'Out of Sync' : 'In Sync' }}
                  </span>
                </td>
                <td class="gc-flow-col-date">{{ formatDate(item.created_at).slice(0, 10) }}</td>
                <td class="gc-flow-col-date">{{ formatDate(item.updated_at).slice(0, 10) }}</td>
                <td class="gc-flow-col-star">
                  <button
                    class="gc-flow-star gc-flow-star-inline"
                    :data-flow-star="item.id"
                    :aria-label="'Add to favorites: ' + item.title"
                    title="Add to favorites"
                    @click.stop="toggleFavorite(item.id)"
                  >☆</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="totalRows" class="gc-flow-meta gc-flow-row-count">
          <span role="status">{{ rowsFailed ? 'Could not load more flows.' : rowSummary }}</span>
          <button v-if="rowsFailed" class="gc-flow-btn" @click="loadMoreRows">Retry</button>
        </div>
      </section>

      <h2 class="gc-flow-section-title">Favorites</h2>
      <p v-if="!favorites.length" class="gc-flow-meta">No favorites yet. Use the star in the table to pin a flow here.</p>
      <div ref="favorites">
      <TransitionGroup name="gc-flow-strip-move" tag="div" class="gc-flow-strip" role="list" aria-label="Favorite flow previews">
        <div v-for="item in favorites" :key="item.id" role="listitem" class="gc-flow-card-wrap">
          <button
            class="gc-flow-card"
            :class="{
              'gc-flow-card-active': item.id === selectedId,
              'gc-flow-card-stale': item.is_out_of_sync
            }"
            @click="selectFlow(item.id)"
            :aria-current="item.id === selectedId ? 'true' : undefined"
          >
            <div class="gc-flow-card-preview" v-html="item.preview_svg"></div>
            <div class="gc-flow-card-footer">
              <span class="gc-flow-card-title" :title="item.title">{{ item.title }}</span>
              <span
                class="gc-flow-sync-dot"
                :class="item.is_out_of_sync ? 'gc-flow-sync-dot-stale' : 'gc-flow-sync-dot-ok'"
                :title="item.is_out_of_sync ? 'Out of sync' : 'In sync'"
                aria-hidden="true"
              ></span>
            </div>
            <span class="gc-flow-meta">{{ item.id }} · v{{ item.current_version }}</span>
          </button>
          <button
            class="gc-flow-star gc-flow-star-active"
            :data-flow-star="item.id"
            :aria-label="'Remove from favorites: ' + item.title"
            title="Remove from favorites"
            @click.stop="toggleFavorite(item.id)"
          >★</button>
        </div>
      </TransitionGroup>
      </div>

      <div
        v-if="detail || stageLoading"
        ref="stage"
        class="gc-flow-stage"
        :class="{ 'gc-flow-stage-stale': isStale }"
        :aria-busy="stageLoading ? 'true' : 'false'"
      >
        <div v-if="stageLoading" class="gc-loading gc-flow-stage-loading">
          <span class="sr-only" role="status">Loading diagram</span>
          <div class="gc-loading-bar gc-loading-caption"></div>
          <div class="gc-flow-stage-loading-boxes"><div v-for="n in 3" :key="n" class="gc-loading-bar"></div></div>
        </div>
        <template v-if="detail">
        <div ref="chrome" class="gc-flow-chrome">
        <div ref="toolbar" class="gc-flow-toolbar" role="toolbar" aria-label="Diagram zoom controls">
          <button class="gc-flow-btn" @click="zoomBy(1 / 1.2)" aria-label="Zoom out">−</button>
          <span class="gc-flow-meta" style="min-width:40px;text-align:center">{{ zoomPct }}%</span>
          <button class="gc-flow-btn" @click="zoomBy(1.2)" aria-label="Zoom in">+</button>
          <button
            class="gc-flow-btn gc-flow-btn-icon gc-flow-btn-fit"
            :aria-disabled="isFitted ? 'true' : 'false'"
            @click="isFitted || fitView(true)"
          ><span class="material-icons" aria-hidden="true">fit_screen</span>Fit</button>
          <button
            v-for="(lvl, index) in levels"
            :key="lvl.level"
            class="gc-flow-btn gc-flow-btn-icon"
            :class="{ 'gc-flow-btn-primary': lvl.level === currentLevel.level }"
            @click="stepLevel(lvl.level)"
          ><span class="material-icons" aria-hidden="true">{{ levelIcon(index) }}</span>{{ lvl.name }}</button>
          <div v-if="comparison" class="gc-flow-view-modes" role="group" aria-label="Comparison view">
            <button
              v-for="mode in viewModes"
              :key="mode.id"
              class="gc-flow-btn"
              :class="{ 'gc-flow-btn-primary': mode.id === viewMode }"
              :aria-pressed="mode.id === viewMode ? 'true' : 'false'"
              @click="viewMode = mode.id"
            >{{ mode.label }}</button>
          </div>
        </div>
        <div ref="legend" class="gc-flow-legend" role="note" aria-label="Diagram color legend">
          <span><strong>Level:</strong> {{ currentLevel.name }}</span>
          <span v-for="item in legendItems" :key="item.tone" :data-legend="item.tone">
            <i class="gc-flow-swatch" :class="'gc-flow-swatch-' + item.tone"></i>{{ item.label }}
          </span>
          <span>Hover node to trace links</span>
        </div>
        </div>

        <div ref="overlay" class="gc-flow-overlay" :class="{ 'gc-flow-overlay-stale': isStale, 'gc-flow-overlay-collapsed': overlayCollapsed }">
          <div class="gc-flow-overlay-row">
            <span class="gc-flow-badge" :class="isStale ? 'gc-flow-badge-stale' : 'gc-flow-badge-ok'">
              {{ isStale ? 'Out of Sync (' + detail.sync.drift_count + ')' : 'In Sync' }}
            </span>
            <div class="gc-flow-actions">
              <template v-if="!overlayCollapsed">
              <icon-button
                v-if="isStale" class="gc-flow-btn gc-flow-action" label="Copy sync prompt"
                :icon="copiedPrompt === 'sync' ? 'check' : 'play_arrow'"
                @click="copyPrompt('sync', 'Sync prompt')"
              />
              <icon-button
                class="gc-flow-btn gc-flow-action" label="Copy modify prompt"
                :icon="copiedPrompt === 'modify' ? 'check' : 'edit_note'"
                @click="copyPrompt('modify', 'Modify prompt')"
              />
              <icon-button
                v-if="!readonly" class="gc-flow-btn gc-flow-btn-danger"
                label="Delete flow" icon="delete_outline" @click="openDeleteDialog"
              />
              </template>
              <button
                class="gc-flow-btn"
                @click="toggleOverlay"
                :aria-label="overlayCollapsed ? 'Expand flow metadata panel' : 'Collapse flow metadata panel'"
                :title="overlayCollapsed ? 'Expand panel' : 'Collapse panel'"
              >{{ overlayCollapsed ? '▾' : '▴' }}</button>
            </div>
          </div>
          <template v-if="!overlayCollapsed">
            <select
              class="gc-flow-select"
              :value="selectedVersion"
              @change="onVersionChange"
              aria-label="Select flow version"
            >
              <option v-for="v in detail.versions" :key="v.version" :value="v.version">
                v{{ v.version }} · {{ v.summary }}
              </option>
            </select>
            <div class="gc-flow-meta">
              Created {{ formatDate(detail.created_at) }} · Updated {{ formatDate(detail.updated_at) }}
            </div>
            <div class="gc-flow-compare">
              <label class="gc-flow-meta" for="gc-flow-compare-select">Compare with</label>
              <div class="gc-flow-compare-row">
              <select
                id="gc-flow-compare-select"
                ref="compareSelect"
                class="gc-flow-select"
                :value="compareTo ?? ''"
                :disabled="!comparableVersions.length"
                @change="onCompareChange"
              >
                <option value="" disabled hidden>{{ comparableVersions.length ? 'Choose a version' : 'Only one version available' }}</option>
                <option v-for="v in comparableVersions" :key="v.version" :value="v.version">
                  v{{ v.version }} · {{ formatDate(v.created_at) }} · {{ v.summary }}
                </option>
              </select>
              <icon-button
                v-if="compareTo !== null" class="gc-flow-btn gc-flow-clear"
                label="Clear comparison" icon="close" @click="clearComparison"
              />
              </div>
            </div>
            <div v-if="comparison" class="gc-flow-diff-note" role="status">
              <strong>Before: v{{ comparison.before_version }} → Now: v{{ comparison.now_version }}</strong><br />
              {{ comparisonSummary }}
            </div>
          </template>
        </div>

        <svg
          class="gc-flow-svg-viewport"
          @wheel.prevent="onWheel"
          @pointerdown="startPan"
          @pointermove="onPan"
          @pointerup="endPan"
          @pointerleave="endPan"
          role="img"
          :aria-label="detail.title + ' logical diagram'"
        >
          <defs>
            <marker id="gc-flow-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--gc-border-strong)" />
            </marker>
            <marker id="gc-flow-arrow-primary" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--gc-primary)" />
            </marker>
            <marker id="gc-flow-arrow-before" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--gc-warning)" />
            </marker>
            <marker id="gc-flow-arrow-success" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--gc-success)" />
            </marker>
          </defs>

          <g :transform="svgViewTransform">
            <Transition name="gc-flow-level-fade" mode="out-in">
              <g :key="levelRenderKey" class="gc-flow-graph-layer">
                <g v-for="edge in visibleEdges" :key="edge.id" :data-edge="edge.id">
                  <path
                    :d="roundedEdgePath(edge.points, 12)"
                    fill="none"
                    class="gc-flow-edge-path"
                    :class="{
                      'gc-flow-edge-active': connectedEdgeSet.has(edge.id),
                      'gc-flow-edge-dimmed': hoveredNodeId && !connectedEdgeSet.has(edge.id)
                    }"
                    :stroke="toneColors(edgeTone(edge)).stroke"
                    :stroke-width="edge.count > 1 ? 2.4 : 1.75"
                    :stroke-dasharray="edgeDash(edge)"
                    :marker-end="edgeMarker(edge)"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  />
                  <g v-if="edgeText(edge)">
                    <rect
                      :x="edge.labelX - edgeLabelWidth(edgeText(edge)) / 2"
                      :y="edge.labelY - 10"
                      :width="edgeLabelWidth(edgeText(edge))"
                      height="17"
                      rx="8.5"
                      fill="var(--gc-surface)"
                      :stroke="edge.presence === 'both' ? 'var(--gc-border)' : toneColors(edgeTone(edge)).stroke"
                      stroke-width="1"
                    />
                    <text
                      :x="edge.labelX"
                      :y="edge.labelY + 2"
                      text-anchor="middle"
                      font-size="9.5"
                      font-weight="600"
                      fill="var(--gc-fg-muted)"
                    >{{ edgeText(edge) }}</text>
                  </g>
                </g>

                <g
                  v-for="node in visibleNodes"
                  :key="node.id"
                  :data-node="node.id"
                  class="gc-flow-node-group"
                  :class="{
                    'gc-flow-node-dimmed': hoveredNodeId && !connectedNodeSet.has(node.id),
                    'gc-flow-node-highlighted': hoveredNodeId === node.id || focusedNodeIds.includes(node.id)
                  }"
                  @mouseenter="hoveredNodeId = node.id"
                  @mouseleave="hoveredNodeId = null"
                  @dblclick.stop="node.is_cluster && drillCluster()"
                >
                  <title>{{ node.label }}{{ node.description ? ' — ' + node.description : '' }}</title>

                  <template v-if="node.now_box">
                    <rect
                      :x="node.x" :y="node.y" :width="node.width" :height="node.height" rx="14"
                      class="gc-flow-diff-pair-halo"
                    />
                    <g v-for="item in pairBoxes(node)" :key="item.side" :data-side="item.side">
                      <flow-box :box="item.box" :tone="item.tone" detailed comparing @open-spec="openSpec" />
                      <rect
                        :x="item.box.x + 8" :y="item.box.y - 9" :width="tagWidth(item.tag)" height="17" rx="8.5"
                        :fill="toneColors(item.tone).stroke"
                      />
                      <text
                        :x="item.box.x + 8 + tagWidth(item.tag) / 2" :y="item.box.y + 2.7"
                        text-anchor="middle" font-size="8.8" font-weight="800" fill="var(--gc-on-primary)"
                      >{{ item.tag }}</text>
                    </g>
                  </template>

                  <template v-else-if="node.is_cluster">
                    <rect
                      :x="node.x" :y="node.y" :width="node.width" :height="node.height" rx="12"
                      :fill="toneColors(nodeTone(node)).fill" :stroke="toneColors(nodeTone(node)).stroke"
                      stroke-width="2" stroke-dasharray="6 4"
                    />
                    <text :x="node.x + 14" :y="node.y + 23" font-size="12.5" font-weight="700" fill="var(--gc-fg)">
                      {{ wrapLines(node.label, 30, 1)[0] }}
                    </text>
                    <text :x="node.x + 14" :y="node.y + 40" font-size="10" fill="var(--gc-fg-muted)">
                      {{ node.description }} · double-click to expand
                    </text>
                    <path
                      v-for="ce in (node.laidEdges || []).filter(isVisible)"
                      :key="ce.id"
                      :d="roundedEdgePath(ce.points, 8)"
                      fill="none"
                      :stroke="toneColors(edgeTone(ce)).stroke"
                      stroke-width="1.35"
                      :stroke-dasharray="edgeDash(ce)"
                      :marker-end="edgeMarker(ce)"
                    />
                    <g v-for="child in (node.laidChildren || []).filter(isVisible)" :key="child.id">
                      <rect
                        :x="child.x" :y="child.y" :width="child.width" :height="child.height" rx="7"
                        :fill="toneColors(nodeTone(child)).fill" :stroke="toneColors(nodeTone(child)).stroke" stroke-width="1.5"
                      />
                      <text :x="child.x + child.width / 2" :y="child.y + child.height / 2 + 4"
                        text-anchor="middle" font-size="10.8" font-weight="600" fill="var(--gc-fg)">
                        {{ wrapLines(child.label, 24, 1)[0] }}
                      </text>
                    </g>
                  </template>

                  <flow-box
                    v-else
                    :box="node"
                    :tone="nodeTone(node)"
                    :detailed="currentLevel.show_specs"
                    :comparing="Boolean(comparison)"
                    @open-spec="openSpec"
                  />
                  <g v-if="nodeTag(node) && !node.now_box">
                    <rect
                      :x="node.x + node.width - tagWidth(nodeTag(node)) - 6" :y="node.y - 10"
                      :width="tagWidth(nodeTag(node))" height="17" rx="8.5"
                      :fill="toneColors(nodeTone(node)).stroke"
                    />
                    <text
                      :x="node.x + node.width - tagWidth(nodeTag(node)) / 2 - 6" :y="node.y + 1.7"
                      text-anchor="middle" font-size="8.8" font-weight="800" fill="var(--gc-on-primary)"
                    >{{ nodeTag(node) }}</text>
                  </g>
                </g>
              </g>
            </Transition>
          </g>
        </svg>

        <Transition name="gc-popover-slide">
          <div v-if="activeSpec" class="gc-flow-spec-popover" :style="{ '--gc-flow-docked': dockedPx + 'px' }" role="dialog" aria-label="Specification quick info">
            <div class="gc-flow-overlay-row">
              <strong class="gc-heading" style="font-size:0.88rem">{{ activeSpec.id }} · {{ activeSpec.kind }}</strong>
              <button class="gc-flow-btn" @click="activeSpec = null" aria-label="Close specification popover">✕</button>
            </div>
            <div class="gc-heading" style="font-size:0.84rem;font-weight:700">{{ activeSpec.title }}</div>
            <div class="gc-flow-meta">
              Status: {{ activeSpec.status }} · Rev {{ activeSpec.revision }} · {{ activeSpec.binding_count }} binding(s)
            </div>
            <div class="gc-muted" style="font-size:0.78rem;line-height:1.4">{{ activeSpec.intent }}</div>
            <ul v-if="activeSpec.reasons && activeSpec.reasons.length" style="margin:0;padding-left:1rem;font-size:0.73rem;color:var(--gc-danger-text)">
              <li v-for="(r, i) in activeSpec.reasons" :key="i">{{ r }}</li>
            </ul>
            <a :href="activeSpec.url" class="gc-flow-btn gc-flow-btn-primary" style="text-align:center;text-decoration:none">
              Open Full Specification
            </a>
          </div>
        </Transition>

        <dialog ref="deleteDialog" class="gc-flow-dialog" aria-labelledby="gc-flow-delete-title">
          <h3 id="gc-flow-delete-title" style="margin:0 0 0.5rem;font-size:1rem;font-weight:700">Delete Project Flow?</h3>
          <p class="gc-muted" style="margin:0 0 1rem;font-size:0.85rem">
            This will permanently delete <strong>{{ detail.id }} ({{ detail.title }})</strong> and its version history.
          </p>
          <div style="display:flex;justify-content:flex-end;gap:0.5rem">
            <button class="gc-flow-btn" @click="closeDeleteDialog">Cancel</button>
            <button class="gc-flow-btn gc-flow-btn-danger" @click="confirmDelete">Delete Flow</button>
          </div>
        </dialog>
        </template>
      </div>

      <section v-if="comparison && comparison.changes.length" class="gc-flow-changes" aria-labelledby="gc-flow-changes-title">
        <h2 id="gc-flow-changes-title" class="gc-flow-section-title">
          What changed from v{{ comparison.before_version }} to v{{ comparison.now_version }}
        </h2>
        <div class="gc-flow-changes-scroll" tabindex="0" role="region" aria-labelledby="gc-flow-changes-title" @scroll.passive="onChangesScroll">
          <table class="gc-overview-flows-table">
            <thead>
              <tr>
                <th scope="col">Item</th>
                <th scope="col">Before (v{{ comparison.before_version }})</th>
                <th scope="col">Now (v{{ comparison.now_version }})</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="change in visibleChanges" :key="change.kind + change.id">
                <td>
                  <button class="gc-flow-row-open" @click="focusChange(change)">{{ change.title }}</button>
                  <span class="gc-flow-meta">{{ changeLabel(change.status) }} {{ change.kind === 'node' ? 'box' : 'link' }}</span>
                </td>
                <td v-for="side in ['before', 'now']" :key="side" :class="'gc-flow-change-' + side">
                  <span v-if="(side === 'before' && change.status === 'added') || (side === 'now' && change.status === 'removed')" class="gc-flow-meta">Not present</span>
                  <div v-else v-for="field in change.fields" :key="field.name">
                    <strong>{{ field.name }}:</strong> {{ field[side] || 'none' }}
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
  `,
};
