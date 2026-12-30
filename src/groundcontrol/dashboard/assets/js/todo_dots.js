/* Dots beside a published plan, one per task. Their size follows what the window shows. */

const DOT_ROOM = 28; // Free width needed beside the cards.
const EDGE = 16;
const WIDEST_PITCH = 26;
const NARROWEST_PITCH = 14;
const SETTLE_MS = 200;

export const cardId = (taskId) => "td-task-" + taskId;
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

export const TodoDots = {
  props: { tasks: { type: Array, required: true } },
  emits: ["go"],
  template: `<teleport to="body">
    <nav v-show="fits" class="td-dots" aria-label="Plan tasks" :style="{left: left + 'px', top: center + 'px'}">
      <div ref="column" class="td-dots-column" :style="{maxHeight: room + 'px'}" @scroll.passive="hint=-1">
        <button v-for="(task, index) in tasks" :key="task.id" ref="dots" type="button" class="td-dot-link"
          :class="{'is-current': index===current}" :style="{height: pitch + 'px', '--td-fill': fills[index] || 0}"
          :aria-label="name(task)" :aria-current="index===current ? 'true' : null" :tabindex="index===tabStop ? 0 : -1"
          @click="go(index)" @keydown="move($event, index)" @focus="focused=index;show(index)" @blur="focused=-1;hint=-1"
          @pointerenter="show(index)" @pointerleave="hint=focused"><span aria-hidden="true"></span></button>
      </div>
      <span v-if="tasks[hint]" class="td-dots-hint" :style="{top: hintTop + 'px'}" aria-hidden="true">{{name(tasks[hint])}}</span>
    </nav>
  </teleport>`,
  data() {
    return {
      fits: false,
      left: 0,
      center: 0,
      room: 0,
      fills: [], // Share of the window that each card fills.
      current: 0,
      target: -1, // The chosen task stays current until the reader scrolls away from it.
      focused: -1,
      hint: -1,
      hintTop: 0,
    };
  },
  computed: {
    pitch() {
      return clamp(this.room / this.tasks.length, NARROWEST_PITCH, WIDEST_PITCH);
    },
    tabStop() {
      return this.focused >= 0 ? this.focused : this.current;
    },
  },
  watch: {
    tasks() {
      this.target = this.hint = -1;
      this.$nextTick(this.schedule);
    },
    current() {
      this.$nextTick(this.revealCurrent);
    },
  },
  mounted() {
    window.addEventListener("scroll", this.onScroll, { passive: true });
    window.addEventListener("resize", this.schedule);
    for (const type of ["wheel", "touchmove"])
      window.addEventListener(type, this.release, { passive: true });
    this.resizes = new ResizeObserver(this.schedule);
    this.resizes.observe(document.body);
    this.schedule();
  },
  beforeUnmount() {
    window.removeEventListener("scroll", this.onScroll);
    window.removeEventListener("resize", this.schedule);
    for (const type of ["wheel", "touchmove"]) window.removeEventListener(type, this.release);
    this.resizes.disconnect();
    cancelAnimationFrame(this.frame);
    clearTimeout(this.settling);
  },
  methods: {
    name(task) {
      return task.id + " · " + task.title;
    },
    schedule() {
      cancelAnimationFrame(this.frame);
      this.frame = requestAnimationFrame(this.measure);
    },
    onScroll() {
      if (this.target >= 0) {
        if (this.settledAt === null) this.settle();
        else if (Math.abs(window.scrollY - this.settledAt) > 2) this.release();
      }
      this.schedule();
    },
    /* The scroll started by a dot is over when no scroll event has come for a while. */
    settle() {
      clearTimeout(this.settling);
      this.settling = setTimeout(() => (this.settledAt = window.scrollY), SETTLE_MS);
    },
    release() {
      clearTimeout(this.settling);
      if (this.target < 0) return;
      this.target = -1;
      this.schedule();
    },
    headerBottom() {
      return document.querySelector(".gc-header")?.getBoundingClientRect().bottom || 0;
    },
    measure() {
      const boxes = this.tasks.map((t) => document.getElementById(cardId(t.id))?.getBoundingClientRect());
      if (!boxes.length || boxes.some((box) => !box)) return;
      const top = this.headerBottom();
      const height = window.innerHeight - top;
      const width = document.documentElement.clientWidth;
      const middle = top + height / 2;
      this.fits = width - boxes[0].right >= DOT_ROOM;
      this.left = (width + boxes[0].right) / 2;
      this.center = middle;
      this.room = height - 2 * EDGE;
      this.fills = boxes.map(
        (box) => Math.max(0, Math.min(box.bottom, window.innerHeight) - Math.max(box.top, top)) / height,
      );
      this.current = this.target >= 0 ? this.target : this.mostVisible(boxes, middle);
    },
    /* The card that fills most of the window, or the nearest one. */
    mostVisible(boxes, middle) {
      const distance = (box) => Math.max(box.top - middle, middle - box.bottom, 0);
      let best = 0;
      for (let index = 1; index < boxes.length; index += 1) {
        const gain = this.fills[index] - this.fills[best];
        if (gain > 0 || (gain === 0 && distance(boxes[index]) < distance(boxes[best]))) best = index;
      }
      return best;
    },
    behavior() {
      return window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
    },
    go(index) {
      const card = document.getElementById(cardId(this.tasks[index].id)).getBoundingClientRect();
      this.target = index;
      this.settledAt = null;
      this.settle();
      this.schedule();
      window.scrollTo({
        top: window.scrollY + card.top - this.headerBottom() - EDGE,
        behavior: this.behavior(),
      });
      this.$emit("go", this.tasks[index].id);
    },
    move(event, index) {
      const last = this.tasks.length - 1;
      const next = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: last }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      this.$refs.dots[clamp(next, 0, last)].focus();
    },
    show(index) {
      const dot = this.$refs.dots[index].getBoundingClientRect();
      this.hintTop = dot.top + dot.height / 2 - this.$refs.column.getBoundingClientRect().top;
      this.hint = index;
    },
    revealCurrent() {
      const column = this.$refs.column;
      if (!column || column.scrollHeight <= column.clientHeight) return;
      const top = (this.current + 0.5) * this.pitch - column.clientHeight / 2;
      column.scrollTo({ top, behavior: this.behavior() });
    },
  },
};
