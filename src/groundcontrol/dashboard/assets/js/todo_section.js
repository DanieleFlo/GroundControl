/* One state of the Todos list: a header with the real total above rows that scroll and load by themselves. */
import { ActionButton } from "action_button";
import { nearEnd } from "near_end";

export const TodoSection = {
  components: { ActionButton },
  props: {
    state: { type: String, required: true },
    label: { type: String, required: true },
    count: { type: Number, required: true },
    loaded: { type: Number, required: true },
    open: Boolean,
    /* Loads the next batch, or throws. */
    load: { type: Function, required: true },
  },
  template: `<details ref="details" class="td-card td-group" :open="open" @toggle="loadIfNeeded">
    <summary><span :class="['td-dot', state]"></span>{{label}} <small>{{count}}</small></summary>
    <div ref="rows" class="td-group-rows" tabindex="0" role="region" :aria-label="label + ' Todos'"
      :aria-busy="loading" @scroll.passive="loadIfNeeded">
      <slot/>
      <p v-if="loading" class="td-group-more" role="status">Loading more…</p>
      <div v-if="failed" class="td-row td-group-more" role="alert">Could not load more Todos.
        <action-button kind="retry" @click="loadMore"/>
      </div>
    </div>
  </details>`,
  data() {
    return { loading: false, failed: false };
  },
  methods: {
    async loadIfNeeded() {
      const rows = this.$refs.rows;
      // A closed section has no height: there is nothing to scroll yet.
      if (this.failed || !rows?.clientHeight || !nearEnd(rows)) return;
      await this.loadMore();
    },
    async loadMore() {
      if (this.loading || this.loaded >= this.count) return;
      this.loading = true;
      this.failed = false;
      try {
        await this.load(this.state);
      } catch {
        this.failed = true;
      } finally {
        this.loading = false;
      }
    },
    /* What the page needs to show this section again as it is now. */
    view() {
      return { open: this.$refs.details.open, top: this.$refs.rows.scrollTop };
    },
    scrollTo(top) {
      this.$refs.rows.scrollTop = top;
    },
  },
};
