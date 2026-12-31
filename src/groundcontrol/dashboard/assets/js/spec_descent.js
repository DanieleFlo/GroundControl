/* Panel below a flow diagram: from a specification to its code, one column for each step (S085). */
import { ActionButton } from "action_button";

const specKey = (id) => `spec:${id}`;
const fileKey = (path) => `file:${path}`;
const linkKey = (id) => `link:${id}`;
const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

export const SpecDescent = {
  components: { ActionButton },
  props: {
    /* The specification card of the flow, with the reasons of its drift. */
    card: { type: Object, required: true },
    rpc: { type: Function, required: true },
  },
  emits: ["close"],
  data() {
    return { columns: [this.specColumn(this.card.id)], notice: "" };
  },
  async mounted() {
    await this.load(this.columns[0]);
    this.focusColumn(0);
  },
  methods: {
    specColumn(id) {
      return { key: specKey(id), type: "spec", id, chosen: "", error: "", data: null };
    },
    fileColumn(file) {
      return { key: fileKey(file.path), type: "file", id: file.path, chosen: "", error: "", data: file };
    },
    linkColumn(link, path) {
      return { key: linkKey(link.id), type: "link", id: link.id, path, link, chosen: "", error: "", data: null };
    },
    shortPath(path) {
      return path.split("/").slice(-2).join("/");
    },
    name(column) {
      if (column.type === "spec") return column.id;
      return column.type === "file" ? this.shortPath(column.id) : column.link.name;
    },
    lines(link) {
      return link.line_start ? `${link.kind}, lines ${link.line_start}–${link.line_end}` : link.kind;
    },
    /* The groups of items that a column offers. */
    groups(column) {
      if (!column.data || column.type === "link") return [];
      if (column.type === "file") {
        const items = column.data.links.map((link) => ({
          key: linkKey(link.id), title: link.name, note: link.found ? this.lines(link) : "code not found",
          open: () => this.linkColumn(link, column.id),
        }));
        return [{ name: "", items }];
      }
      if (!column.data.exists) return [];
      const spec = (item) => ({
        key: specKey(item.id), id: item.id, title: item.title, note: `${item.count} below`, open: () => this.specColumn(item.id),
      });
      const file = (item) => ({
        key: fileKey(item.path), title: this.shortPath(item.path), hint: item.path,
        note: plural(item.links.length, "linked part"), open: () => this.fileColumn(item),
      });
      return [
        { name: "Parts of it", items: column.data.specs.filter((item) => item.part).map(spec) },
        { name: "Refined by", items: column.data.specs.filter((item) => !item.part).map(spec) },
        { name: "Code", items: column.data.files.map(file) },
      ].filter((group) => group.items.length);
    },
    async load(column) {
      column.error = "";
      try {
        if (column.type === "spec") column.data = await this.rpc({ action: "below", id: column.id });
        if (column.type === "link") column.data = await this.rpc({ action: "source", id: column.id });
      } catch (error) {
        column.error = String(error.message || error);
      }
    },
    async open(index, item) {
      this.notice = "";
      this.columns.splice(index + 1);
      this.columns[index].chosen = item.key;
      this.columns.push(item.open());
      const column = this.columns[index + 1];
      await this.load(column);
      if (this.columns[index + 1] === column) this.focusColumn(index + 1);
    },
    back(index) {
      const { chosen } = this.columns[index];
      this.notice = "";
      this.columns.splice(index + 1);
      this.columns[index].chosen = "";
      this.$nextTick(() => {
        const column = this.$refs.columns.children[index];
        (column.querySelector(`[data-key="${CSS.escape(chosen)}"]`) || column).focus();
      });
    },
    focusColumn(index) {
      this.$nextTick(() => {
        const box = this.$refs.columns;
        if (!box) return; // Closed meanwhile.
        box.children[index].focus({ preventScroll: true });
        box.scrollLeft = box.scrollWidth;
      });
    },
    onKey(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        if (this.columns.length > 1) this.back(this.columns.length - 2);
        else this.$emit("close");
        return;
      }
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      const column = event.target.closest(".gc-descent-column");
      if (!step || !column || event.target.closest("pre")) return;
      const items = [...column.querySelectorAll(".gc-descent-item")];
      const next = items[items.indexOf(document.activeElement) + step];
      if (!next) return;
      event.preventDefault();
      next.focus();
    },
    /* The same column in the present state of the project, or null when it is not below the one before any more. */
    async current(column, before) {
      if (column.type === "file") {
        const file = before.data.files.find((item) => item.path === column.id);
        return file ? { data: file } : null;
      }
      if (column.type === "link") {
        const link = before.data.links.find((item) => item.id === column.id);
        return link ? { link, data: await this.rpc({ action: "source", id: column.id }) } : null;
      }
      if (before && !before.data.specs.some((item) => item.id === column.id)) return null;
      return { data: await this.rpc({ action: "below", id: column.id }) };
    },
    /* A live refresh keeps the path up to the first step that no longer exists. */
    async refresh() {
      const path = [...this.columns];
      for (const [index, column] of path.entries()) {
        let found;
        try {
          found = await this.current(column, path[index - 1]);
        } catch {
          return; // The next refresh tries again.
        }
        // The user went elsewhere meanwhile.
        if (this.columns[index] !== column) return;
        if (!found || (index && found.data.exists === false)) {
          // Only a user who is inside the panel loses the focused element with the closed column.
          const inside = this.$el.contains(document.activeElement);
          this.columns.splice(index);
          this.columns[index - 1].chosen = "";
          this.notice = `${this.name(column)} is no longer here, so the path was closed up to the step before it.`;
          if (inside) this.focusColumn(index - 1);
          return;
        }
        Object.assign(column, found, { error: "" });
        if (found.data.exists === false) {
          this.columns.splice(1);
          return;
        }
      }
    },
  },
  template: `<section class="gc-descent" :aria-label="'From ' + card.id + ' to its code'" @keydown="onKey">
    <div class="gc-descent-bar">
      <nav aria-label="Opened steps" class="gc-descent-path">
        <template v-for="(column, index) in columns" :key="column.key">
          <span v-if="index" aria-hidden="true">›</span>
          <button type="button" class="gc-descent-crumb" :aria-current="index === columns.length - 1 ? 'step' : null"
            @click="back(index)">{{name(column)}}</button>
        </template>
      </nav>
      <action-button kind="cancel" icon-only label="Close the specification panel" @click="$emit('close')"/>
    </div>
    <p v-if="notice" role="status" class="gc-descent-notice">{{notice}}</p>
    <div ref="columns" class="gc-descent-columns">
      <div v-for="(column, index) in columns" :key="column.key" class="gc-descent-column" tabindex="-1" role="group"
        :aria-label="name(column)" :aria-busy="!column.data && !column.error ? 'true' : 'false'"
        :class="{'gc-descent-thin': columns.length - index > 2, 'gc-descent-code': column.type === 'link'}">
        <header class="gc-descent-head">
          <template v-if="column.type === 'spec'">
            <a :href="'/specs/' + column.id">{{column.id}}</a>
            <template v-if="column.data && column.data.exists">
              <strong>{{column.data.title}}</strong>
              <span class="gc-descent-extra gc-muted">{{column.data.kind}} · {{column.data.status}} · revision {{column.data.revision}}</span>
              <span v-if="column.data.intent" class="gc-descent-extra gc-descent-intent" :title="column.data.intent">{{column.data.intent}}</span>
            </template>
            <ul v-if="!index && card.reasons.length" class="gc-descent-extra gc-descent-reasons">
              <li v-for="reason in card.reasons" :key="reason">{{reason}}</li>
            </ul>
          </template>
          <strong v-else-if="column.type === 'file'" :title="column.id">{{shortPath(column.id)}}</strong>
          <template v-else>
            <a :href="'/bindings/' + column.id">{{column.link.name}}</a>
            <span class="gc-muted">{{column.path}} · {{lines(column.link)}}</span>
          </template>
        </header>
        <p v-if="column.error" role="alert" class="gc-descent-note">{{column.error}}
          <action-button kind="retry" @click="load(column)"/></p>
        <p v-else-if="!column.data" role="status" class="gc-descent-note">Loading…</p>
        <p v-else-if="column.data.exists === false" class="gc-descent-note">This specification no longer exists.</p>
        <template v-else-if="column.type === 'link'">
          <pre v-if="column.data.ok" tabindex="0" :aria-label="'Source of ' + column.link.name">{{column.data.content}}</pre>
          <p v-else class="gc-descent-note">{{column.data.error}}</p>
        </template>
        <template v-else>
          <div v-for="group in groups(column)" :key="group.name" role="group" :aria-label="group.name || 'Linked parts'">
            <div v-if="group.name" class="gc-descent-group gc-descent-extra">{{group.name}}</div>
            <button v-for="item in group.items" :key="item.key" type="button" class="gc-descent-item" :data-key="item.key"
              :title="item.hint" :aria-expanded="column.chosen === item.key ? 'true' : 'false'" @click="open(index, item)">
              <span><b v-if="item.id">{{item.id}}</b> {{item.title}}</span>
              <small>{{item.note}}</small>
            </button>
          </div>
          <p v-if="!groups(column).length" class="gc-descent-note">Nothing is linked below this specification.</p>
          <a v-if="column.data.proofs" href="/lean" class="gc-descent-extra gc-descent-proofs">{{column.data.proofs}} Lean {{column.data.proofs === 1 ? "artifact" : "artifacts"}}</a>
        </template>
      </div>
    </div>
  </section>`,
};
