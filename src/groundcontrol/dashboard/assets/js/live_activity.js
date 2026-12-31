/* Live Activity on Overview and the Activity Log page: what happens in the project, newest first (S084). */
import { ActionButton } from "action_button";
import { nearEnd } from "near_end";

const position = (event) => `${event.at}\n${event.id}`;
const same = (a, b) =>
  ["type", "title", "target", "result", "state", "approval_id"].every((field) => a[field] === b[field]);

export default {
  components: { ActionButton },
  props: {
    /* Label, icon, tone and group of each type. */
    looks: { type: Object, required: true },
    /* The buttons of Overview: one filter for each group of types. */
    groups: { type: Array, default: () => [] },
    /* The types that the user left out. Only the Activity Log page has them, and a menu to change them. */
    stored: { type: Array, default: null },
  },
  template: `<section class="gc-activity" :aria-label="stored ? 'Activity Log' : 'Live Activity'">
    <div class="gc-activity-bar">
      <span v-if="!stored" class="gc-activity-heading">Live Activity
        <a class="gc-preview-link" href="/activity" aria-label="Open Activity Log" title="Open Activity Log"
          ><span class="material-icons" aria-hidden="true">arrow_forward</span></a></span>
      <details v-else ref="menu" class="gc-activity-menu" @keydown.esc="closeMenu" @focusout="leaveMenu">
        <summary><span class="material-icons" aria-hidden="true">filter_list</span><span class="sr-only">Show </span>{{menuLabel}}<span class="material-icons gc-activity-arrow" aria-hidden="true">expand_more</span></summary>
        <div class="gc-activity-choices" role="group" aria-label="Types of event to show">
          <label class="gc-activity-all"><input type="checkbox" :checked="!hidden.length"
            :indeterminate="hidden.length > 0 && hidden.length < types.length" @change="hide($event.target.checked ? [] : types)">All types</label>
          <label v-for="type in types" :key="type" :class="'gc-activity-' + looks[type].tone"><input type="checkbox"
            :checked="!hidden.includes(type)" @change="toggle(type)"><span class="material-icons" aria-hidden="true">{{looks[type].icon}}</span>{{looks[type].label}}</label>
        </div>
      </details>
      <span class="gc-activity-status" :class="{'gc-activity-paused': paused}">
        <span class="material-icons" aria-hidden="true">{{paused ? "pause" : "sensors"}}</span>{{paused ? "Paused" : "Live"}}
      </span>
      <action-button :kind="paused ? 'resume' : 'pause'" @click="togglePause"/>
    </div>
    <div v-if="!stored" class="gc-activity-filters" role="group" aria-label="Show">
      <button v-for="name in ['', ...groups]" :key="name" type="button" class="gc-activity-filter" :aria-pressed="filter === name"
        @click="choose(name)">{{name || "All"}}</button>
    </div>
    <div class="gc-activity-pane">
      <action-button v-if="waiting.length" kind="view" class="gc-activity-new" :label="newLabel" @click="showNew"/>
      <div ref="list" class="gc-activity-list" tabindex="0" role="region" aria-label="Events" :aria-busy="loading"
        @scroll.passive="scrolled">
        <p v-if="failed" role="alert" class="gc-activity-note">Could not load the activity.
          <action-button kind="retry" @click="retry"/></p>
        <p v-else-if="loading && !events.length" role="status" class="gc-activity-note">Loading…</p>
        <p v-else-if="!events.length" class="gc-activity-note">{{emptyText}}</p>
        <ol>
          <li v-for="row in rows" :key="row.key" :class="['gc-activity-row', 'gc-activity-' + looks[row.type].tone]">
            <time :datetime="row.at" :title="fullTime(row.at)">{{shortTime(row.at)}}</time>
            <span class="gc-activity-type"><span class="material-icons" aria-hidden="true">{{icon(row)}}</span>{{label(row)}}</span>
            <span v-if="row.result || row.approval_id || row.count > 1" class="gc-activity-result">{{row.result}}
              <a v-if="row.approval_id" :href="'/approvals/' + row.approval_id">{{row.approval_id}}</a>
              <span v-if="row.count > 1" class="gc-activity-count" :aria-label="row.count + ' times'">×{{row.count}}</span>
            </span>
            <span class="gc-activity-title" :title="row.title + ' ' + row.target">
              <template v-if="isCommand(row)">{{row.title + " "}}</template><a v-if="row.url" :href="row.url">{{row.target}}</a><template v-else-if="row.type !== 'git'">{{row.target}}</template><template v-if="!isCommand(row)">{{" " + row.title}}</template>
            </span>
          </li>
        </ol>
        <p v-if="loading && events.length" role="status" class="gc-activity-note">Loading more…</p>
      </div>
    </div>
  </section>`,
  data() {
    /* `waiting` holds what arrived while the user was reading or had paused. */
    // `filter` is the name of a group on Overview, and the types left out on the Activity Log page.
    const hidden = (this.stored || []).filter((type) => this.looks[type]);
    return { events: [], waiting: [], more: false, unread: false, paused: false, hidden, filter: hidden.join(), loading: true, failed: false };
  },
  computed: {
    types() {
      return Object.keys(this.looks);
    },
    menuLabel() {
      const shown = this.types.length - this.hidden.length;
      return this.hidden.length ? `${shown} of ${this.types.length} types` : "All types";
    },
    emptyText() {
      if (this.stored && this.hidden.length === this.types.length) return "No type is checked. Choose what to show in the menu above.";
      if (!this.filter) return "Nothing has happened yet.";
      return this.stored ? "No events of the checked types yet." : "No events of this type yet.";
    },
    newLabel() {
      return `${this.waiting.length}${this.unread ? "+" : ""} new ${this.waiting.length === 1 ? "event" : "events"}`;
    },
    rows() {
      const rows = [];
      for (const event of this.events) {
        const last = rows.at(-1);
        // The oldest event of a row names it: a newer equal one then changes the row instead of replacing it.
        if (last && same(last, event)) Object.assign(last, { count: last.count + 1, key: event.id });
        else rows.push({ ...event, count: 1, key: event.id });
      }
      return rows;
    },
  },
  mounted() {
    this.$emit("load", { filter: this.filter });
    document.addEventListener("pointerdown", this.leaveMenuByPointer);
  },
  unmounted() {
    document.removeEventListener("pointerdown", this.leaveMenuByPointer);
  },
  methods: {
    label(row) {
      const states = { running: "Running", interrupted: "Interrupted" };
      const text = states[row.state] || this.looks[row.type].label;
      return row.state === "failed" && row.type !== "check_failed" ? `${text}, failed` : text;
    },
    /* A command is read as it was typed: its target comes last. */
    isCommand(row) {
      return row.title.startsWith("spec ") && row.type !== "check_passed" && row.type !== "check_failed";
    },
    icon(row) {
      return { running: "hourglass_top", interrupted: "warning" }[row.state] || this.looks[row.type].icon;
    },
    shortTime(at) {
      const time = new Date(at);
      const today = time.toDateString() === new Date().toDateString();
      return time.toLocaleString("en-GB", today ? { timeStyle: "medium" } : { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
    },
    fullTime(at) {
      return new Date(at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "medium" });
    },
    toggle(type) {
      this.hide(this.types.filter((other) => this.hidden.includes(other) !== (other === type)));
    },
    /* The choice is stored at once. */
    hide(types) {
      this.$emit("choose", { hidden: types });
      this.restore(types);
    },
    /* Also shows the stored choice again when a new one could not be stored. */
    restore(types) {
      this.hidden = types;
      this.choose(types.join());
    },
    closeMenu() {
      this.$refs.menu.open = false;
      this.$refs.menu.querySelector("summary").focus();
    },
    leaveMenu(event) {
      if (event.relatedTarget && !this.$refs.menu.contains(event.relatedTarget)) this.$refs.menu.open = false;
    },
    leaveMenuByPointer(event) {
      if (this.$refs.menu && !this.$refs.menu.contains(event.target)) this.$refs.menu.open = false;
    },
    choose(filter) {
      Object.assign(this, { filter, events: [], waiting: [], unread: false, loading: true, failed: false });
      this.$emit("load", { filter });
    },
    retry() {
      this.choose(this.filter);
    },
    togglePause() {
      this.paused = !this.paused;
      if (!this.paused) this.showNew();
    },
    showNew() {
      this.paused = false;
      this.$refs.list.scrollTop = 0;
      this.$emit("load", { filter: this.filter });
    },
    scrolled() {
      const list = this.$refs.list;
      if (this.waiting.length && !this.paused && list.scrollTop === 0) this.showNew();
      if (this.loading || this.failed || !this.more || !nearEnd(list)) return;
      this.loading = true;
      const last = this.events.at(-1);
      this.$emit("load", { filter: this.filter, before: [last.at, last.id] });
    },
    /* The first page of a filter, or the current one again. */
    replace(filter, page) {
      if (filter !== this.filter) return;
      this.loading = false;
      this.failed = !page;
      if (!page) return;
      const oldest = page.events.at(-1);
      // Older events that are already loaded stay, unless something between the two parts is missing.
      const joined = oldest && this.events.some((event) => event.id === oldest.id);
      const rest = joined ? this.events.filter((event) => position(event) < position(oldest)) : [];
      this.events = [...page.events, ...rest];
      if (!joined) this.more = page.more;
      this.waiting = [];
      this.unread = false;
    },
    append(filter, page) {
      if (filter !== this.filter) return;
      this.loading = false;
      this.failed = !page;
      if (!page) return;
      const known = new Set(this.events.map((event) => event.id));
      this.events.push(...page.events.filter((event) => !known.has(event.id)));
      this.more = page.more;
    },
    /* News from the shared check. It must not move what the user reads. */
    arrived(filter, page) {
      if (filter !== this.filter || !page) return;
      if (!this.paused && this.$refs.list.scrollTop === 0) return this.replace(filter, page);
      const newest = this.events[0] ? position(this.events[0]) : "";
      this.waiting = page.events.filter((event) => position(event) > newest);
      this.unread = page.more && this.waiting.length === page.events.length;
      if (this.paused) return;
      // A command on screen that ended changes in place.
      const current = new Map(page.events.map((event) => [event.id, event]));
      this.events = this.events.map((event) => current.get(event.id) || event);
    },
  },
};
