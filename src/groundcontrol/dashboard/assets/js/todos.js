import { IconButton, TodoEditor } from "todo_editor";
const fields = [
  ["problem", "Problem"],
  ["outcome", "Expected outcome"],
  ["steps", "Steps"],
  ["acceptance", "Acceptance criteria"],
  ["verification", "Verification"],
  ["notes", "Additional notes (optional)"],
];
const listFields = ["steps", "acceptance", "verification"];
const clone = (v) => JSON.parse(JSON.stringify(v));
const uid = () => crypto.randomUUID();

const NoteSize = {
  components: { IconButton },
  props: { fieldId: String },
  data() {
    return { expanded: false, previousHeight: "" };
  },
  template: `<icon-button class="td-note-size" :aria-controls="fieldId" :aria-expanded="expanded"
    :label="expanded ? 'Collapse text note' : 'Expand text note'"
    :icon="expanded ? 'expand_less' : 'expand_more'"
    @mousedown.prevent @click="toggle"/>`,
  methods: {
    toggle() {
      const field = document.getElementById(this.fieldId);
      if (this.expanded) {
        field.style.height = this.previousHeight;
      } else {
        this.previousHeight = field.style.height;
        field.style.height = field.getBoundingClientRect().height * 4 + "px";
      }
      this.expanded = !this.expanded;
    },
  },
};

export default {
  components: { IconButton, TodoEditor, NoteSize },
  template: `<main class="td" @paste="paste" @dragover.prevent @drop.prevent="dropFiles">
  <div v-if="error" role="alert" class="td-alert">{{error}}
    <button v-if="failed" @click="retry">Retry upload</button>
    <button @click="error=''">Dismiss</button>
  </div>
  <template v-if="!todoid">
    <div class="td-row">
      <div class="td-fill"><h1>Todos</h1><p>Capture feedback, plan changes and track outcomes.</p></div>
      <button class="primary" v-if="!readonly" @click="$refs.create.showModal();$nextTick(()=>$refs.title.focus())">＋ New Todo</button>
    </div>
    <dialog ref="create"><form @submit.prevent="create">
      <h2>New Todo</h2>
      <input ref="title" v-model.trim="title" placeholder="What needs to change?" aria-label="Todo title" required>
      <div class="td-row"><button type="button" @click="$refs.create.close()">Cancel</button>
      <button class="primary" :disabled="!title || busy">Create Todo</button></div>
    </form></dialog>
    <form class="td-card td-search" @submit.prevent="load(0,true)">
      <div class="td-query">
        <input ref="query" v-model="query" placeholder="Search notes, annotations and plans" aria-label="Search Todos">
        <icon-button v-if="query" label="Clear search" icon="close" @click="query='';$refs.query.focus()"/>
      </div>
      <select aria-label="Filter by state" v-model="filter" @change="load(0,true)">
        <option value="">All states</option><option v-for="s in states" :value="s">{{label(s)}}</option>
      </select>
      <select aria-label="Search mode" v-model="mode" @change="load(0,true)"><option value="hybrid">Hybrid</option><option value="lexical">Keywords</option><option value="semantic">Semantic</option></select>
      <button class="primary">Search</button>
      <icon-button v-if="searched" icon="cleaning_services" label="Reset search" @click="resetSearch"/>
    </form>
    <small v-if="result.fallback_reason">Keyword search · {{result.fallback_reason}}</small>
    <div class="td-card" v-if="!result.count && !busy"><h2>{{lastQuery||filter?'No matches':'No Todos yet'}}</h2>
      <p>{{lastQuery||filter?'Try a different search or state.':'Start with a title. Add notes or capture a page when ready.'}}</p>
    </div>
    <template v-for="group in groups" :key="group.state">
      <details class="td-card td-group" v-if="group.items.length" :open="group.state!='completed'||!!filter||!!lastQuery">
        <summary><span :class="['td-dot',group.state]"></span>{{label(group.state)}} <small>{{group.items.length}}</small></summary>
        <a v-for="row in group.items" :key="row.id" :href="'/todos/'+row.id+(row.anchor?'#'+row.anchor:'')" class="td-item">
          <code>{{row.id}}</code>
          <div class="td-fill"><strong>{{row.title}}</strong><small v-if="row.snippet">{{row.snippet}}</small></div>
          <small v-if="row.files">{{row.files}} file{{row.files===1?'':'s'}}</small>
          <small>{{date(row.updated_at)}}</small><span aria-hidden="true">›</span>
        </a>
      </details>
    </template>
    <div class="td-row" v-if="result.count>50">
      <button :disabled="!offset" @click="load(offset-50)">Previous</button>
      {{offset+1}}–{{offset+result.items.length}} of {{result.count}}
      <button :disabled="offset+50>=result.count" @click="load(offset+50)">Next</button>
    </div>
  </template>
  <template v-else-if="todo">
    <header class="td-heading">
      <div class="td-row td-navigation">
        <button class="td-back" @click="back"><span class="material-icons" aria-hidden="true">arrow_back</span>Back to Todos</button>
        <code>{{todo.id}}</code>
        <span v-if="todo.state!=='new'" class="td-badge">{{label(todo.state)}}</span>
        <small role="status" class="td-revision td-end">
          <span v-if="savedNow && status==='Saved'" class="td-saved">All changes saved</span><span v-else>{{status}}</span> · Rev {{todo.revision}} · <time :datetime="todo.updated_at">{{date(todo.updated_at)}}</time>
        </small>
      </div>
      <div class="td-row td-title-row">
        <div class="td-title">
          <input v-if="editing && !locked" ref="rename" v-model="newTitle" aria-label="Title"
            @keydown.enter.prevent="finishTitle" @keydown.esc="editing=false" @blur="finishTitle">
          <h1 v-else>{{todo.title}}</h1>
          <icon-button v-if="!locked" label="Edit title" icon="edit" @click="editTitle"/>
        </div>
        <div class="td-row td-end">
          <button v-if="!readonly && todo.state=='completed'" @click="act('reopen')">Reopen</button>
          <button v-if="!readonly && todo.state=='planned'" @click="act('complete')">Mark completed</button>
          <div class="td-row td-actions">
            <button v-if="!locked" class="primary" :disabled="busy" @click="saveNow">Save now</button>
            <button class="td-copy" aria-label="Copy task" title="Copy Todo ID and title for chat"
              @mousedown="editing && $event.preventDefault()" @click="copyTask">
              <span class="material-icons" aria-hidden="true">{{copied?'check':'content_copy'}}</span>
              <span>{{copied?'Copied':'Copy task'}}</span>
            </button>
            <icon-button v-if="!locked" class="td-danger" label="Delete Todo" icon="delete_outline"
              :disabled="busy" @click="$refs.deletion.showModal()"/>
          </div>
        </div>
      </div>
      <span class="td-copy-status" role="status">{{copied?'Task ID and title copied':''}}</span>
    </header>
    <dialog ref="manualCopy" aria-labelledby="td-copy-title">
      <h2 id="td-copy-title">Copy task</h2>
      <p>Clipboard access is unavailable. Copy the selected text to share this task.</p>
      <textarea readonly ref="reference" aria-label="Task reference" :value="taskReference"></textarea>
      <button @click="$refs.manualCopy.close()">Close</button>
    </dialog>
    <dialog ref="deletion" aria-labelledby="delete-title">
      <h2 id="delete-title">Delete {{todo.id}}?</h2>
      <p>“{{todo.title}}” will be removed from Todos and search. A local archive keeps the record and files. Linked work stays unchanged.</p>
      <div class="td-row">
        <button autofocus @click="$refs.deletion.close()">Cancel</button>
        <button class="td-danger" :disabled="busy" @click="deleteTodo">Confirm deletion</button>
      </div>
    </dialog>
    <div v-if="remote" class="td-alert">
      A newer revision is available. Local edits are preserved here.
      <button @click="compare">Compare</button><button @click="reload">Reload saved copy</button>
      <button v-if="pending.size" @click="reapply">Reapply local edits</button>
    </div>
    <dialog ref="diff"><button @click="$refs.diff.close()">Close</button><div class="td-row"><pre class="td-fill">{{comparison}}</pre></div></dialog>
    <div class="td-row td-tabs td-card">
      <button v-for="t in ['Notes','Plan','Activity','Linked work']" :aria-pressed="tab===t" @click="selectTab(t)">{{t}}</button>
      <small v-if="todo.review_changes">Evidence changed · Review plan</small>
    </div>
    <dialog ref="removeBlock" aria-labelledby="remove-title">
      <h2 id="remove-title">Remove this block?</h2>
      <p>The block will be removed from these notes. This cannot be undone.</p>
      <p v-if="citedRemoval">The plan will keep its reference to the file.</p>
      <div class="td-row">
        <button autofocus @click="$refs.removeBlock.close()">Cancel</button>
        <button class="td-danger" @click="confirmRemoval">Confirm removal</button>
      </div>
    </dialog>
    <div v-if="!locked && tab==='Notes'" class="td-row td-add" role="group" aria-label="Add to notes">
        <icon-button label="Add text" icon="post_add" @click="note"/>
        <icon-button label="Import media" icon="attach_file" @click="$refs.files.click()"/>
        <input ref="files" type="file" hidden multiple accept="image/*,audio/*,video/*,text/plain,.md" @change="importFiles($event.target.files);$event.target.value=''">
        <icon-button v-if="!stream" class="primary" label="Share tab" icon="screen_share" @click="share"/>
    </div>
    <div>
        <section v-show="tab=='Notes'">
          <dialog ref="sharing" class="td-card td-sharing" aria-label="Screen preview" @cancel.prevent="togglePreview">
            <div class="td-row td-end">
              <icon-button label="Capture frame" icon="photo_camera" class="primary" @click="capture(false)"/>
              <icon-button label="Redact frame" icon="privacy_tip" @click="capture(true)"/>
              <icon-button :label="expanded?'Restore preview':'Expand preview'" :icon="expanded?'fullscreen_exit':'fullscreen'" @click="togglePreview"/>
              <icon-button label="Stop sharing" icon="close" @click="stop"/>
            </div>
            <video ref="preview" muted autoplay playsinline></video>
          </dialog>
          <div class="td-card td-empty" v-if="!todo.blocks.length">
            <h2>Notes &amp; evidence</h2>
            <p>{{locked?'No notes.':'Add text, paste a screenshot or drop images, audio and video here.'}}</p>
          </div>
          <article class="td-card" v-for="(b,i) in todo.blocks" :key="b.id" :id="'td-'+b.id">
            <div class="td-row">
              <small class="td-fill">{{i+1}} / {{todo.blocks.length}} · {{b.path?todo.assets[b.path]:'Text'}}</small>
              <template v-if="!locked">
                <icon-button :disabled="i===0" @click="move(i,i-1)" label="Move up" icon="arrow_upward"/>
                <icon-button :disabled="i===todo.blocks.length-1" @click="move(i,i+1)" label="Move down" icon="arrow_downward"/>
                <icon-button label="Duplicate" icon="content_copy" @click="duplicate(i)"/>
                <icon-button label="Remove" icon="delete_outline" class="td-danger" @click="remove(i)"/>
              </template>
            </div>
            <template v-if="b.path">
              <div v-if="kind(b)=='image'" class="td-image">
                <img :src="media(b.path)" :alt="b.alt||b.text">
                <icon-button v-if="!locked" label="Annotate" icon="edit" @click="annotate(b)"/>
              </div>
              <audio v-else-if="kind(b)=='audio'" controls preload="metadata" :src="media(b.path)"></audio>
              <video v-else controls preload="metadata" :src="media(b.path)"></video>
              <textarea v-if="kind(b)=='image'" rows="6" :readonly="locked" v-model="b.alt" @input="dirty('edit')"
                placeholder="Image description" aria-label="Image description"></textarea>
              <textarea v-else v-model="b.text" rows="2" :readonly="locked" @input="dirty('edit')"
                aria-label="Caption" placeholder="Add a caption"></textarea>
              <small v-if="kind(b)=='image' && b.text && !isFilename(b)">{{b.text}}</small>
              <small v-for="a in b.annotations.filter(a=>a.text)">{{a.tool==='Pin'?a.number:'Note'}} · {{a.text}}</small>
            </template>
            <div v-else class="td-note">
              <textarea :id="'note-field-'+b.id" v-model="b.text" rows="4" :readonly="locked" @input="dirty('edit')"
                aria-label="Text note" placeholder="Write a note…"></textarea>
              <note-size :field-id="'note-field-'+b.id"/>
            </div>
          </article>
        </section>
        <section v-show="tab=='Plan'" class="td-card">
          <h2>{{todo.plan?'Plan · v'+todo.version:'Plan'}} {{todo.draft && !locked?' · Draft':''}}</h2>
          <div class="td-row td-fields">
            <button v-for="[key,name] in fields" :aria-pressed="field===key" @click="field=key">{{name}}</button>
            <button :aria-pressed="field==='evidence'" @click="field='evidence'">Evidence</button>
          </div>
          <textarea v-if="field!=='evidence'" :key="field" rows="16" :aria-label="fieldLabel"
            :placeholder="fieldLabel" :readonly="locked" v-model="form[field]" @input="dirty('draft')"></textarea>
          <div v-else class="td-evidence">
            <select v-if="!locked" aria-label="Add evidence" @change="cite($event.target.value);$event.target.value=''">
              <option value="">Add evidence from notes…</option>
              <option v-for="b in availableEvidence" :value="b.id">{{b.alt||b.text||b.path}}</option>
            </select>
            <p v-if="!form.evidence.length">No evidence selected.</p>
            <div v-for="(ref,i) in form.evidence" class="td-row">
              <a :href="media(ref.path)" target="_blank" rel="noopener">File {{i+1}} ↗</a>
              <input class="td-fill" :readonly="locked" placeholder="Caption" aria-label="Caption" v-model="ref.caption" @input="dirty('draft')">
              <icon-button v-if="!locked" label="Remove evidence" icon="delete_outline" @click="form.evidence.splice(i,1);dirty('draft')"/>
            </div>
          </div>
          <div class="td-row" v-if="!locked">
            <button class="primary" @click="act('publish',{plan:planData()})">Publish plan</button>
            <button @click="dirty('draft');flush()">Save draft</button>
            <button v-if="todo.plan" @click="withdraw">Withdraw plan</button>
          </div>
          <details v-for="(p,i) in todo.versions"><summary>Published version {{i+1}}</summary><pre>{{JSON.stringify(p,null,2)}}</pre></details>
        </section>
        <section v-show="tab=='Activity'" class="td-card">
          <h2>Activity</h2>
          <p v-for="e in [...todo.activity].reverse()">{{date(e.at)}} · {{e.actor}} · {{label(e.action)}}</p>
        </section>
        <section v-show="tab==='Linked work'" class="td-card">
          <h2>Linked work</h2>
          <template v-if="!readonly">
            <input v-model.trim="linkId" aria-label="Find task or specification" placeholder="Search tasks and specifications by name or ID">
            <div v-if="linkId" class="td-options">
              <p v-if="!matches.length" role="status">No matching tasks or specifications.</p>
              <button v-for="opt in matches" :key="opt.id" :disabled="busy" @click="link(opt)">
                <code>{{opt.id}}</code> {{opt.name}}
              </button>
            </div>
          </template>
          <div v-for="k in ['tasks','specs']">
            <h3>{{label(k)}}</h3>
            <div class="td-row" v-for="id in todo[k]">
              <a :href="'/'+k+'/'+id">{{id}}</a>
              <span class="td-fill">{{options.find(o=>o.id===id)?.name}}</span>
              <icon-button v-if="!readonly" label="Unlink" icon="link_off" @click="act('unlink',{[k]:[id]})"/>
            </div>
            <p v-if="!todo[k].length">None</p>
          </div>
        </section>
    </div>
    <todo-editor ref="editor" :save="saveImage" :busy="busy"/>
  </template>
  <a v-else href="/todos">‹ All Todos</a>
</main>`,
  props: { todoid: String, token: String, readonly: Boolean },
  data() {
    return {
      states: ["new", "planned", "completed"],
      fields,
      todo: null,
      result: { items: [], count: 0 },
      offset: 0,
      query: "",
      mode: "hybrid",
      filter: "",
      title: "",
      tab: "Notes",
      form: { evidence: [] },
      linkId: "",
      busy: false,
      error: "",
      pending: new Set(),
      remote: null,
      comparison: "",
      removal: null,
      savedNow: false,
      copied: false,
      failed: null,
      status: "Saved",
      field: "problem",
      options: [],
      newTitle: "",
      editing: false,
      lastQuery: "",
      searched: false,
      stream: null,
      expanded: false,
    };
  },
  computed: {
    taskReference() {
      return this.todo.id + " — " + this.todo.title;
    },
    groups() {
      return this.states.map((state) => ({
        state,
        items: this.result.items.filter((i) => i.state === state),
      }));
    },
    locked() {
      return this.readonly || this.todo?.state === "completed";
    },
    citedRemoval() {
      return (
        !!this.removal?.path && this.todo.plan?.evidence.some((r) => r.path === this.removal.path)
      );
    },
    matches() {
      const term = this.linkId.toLowerCase();
      return this.options
        .filter(
          (o) =>
            !this.todo[o.kind].includes(o.id) && (o.id + " " + o.name).toLowerCase().includes(term),
        )
        .slice(0, 12);
    },
    fieldLabel() {
      return fields.find(([key]) => key === this.field)?.[1];
    },
    availableEvidence() {
      return this.todo.blocks.filter(
        (b) => b.path && !this.form.evidence.some((r) => r.path === b.path),
      );
    },
  },
  async mounted() {
    this.queue = Promise.resolve();
    this.leave = (e) => {
      if (this.pending.size || this.busy || this.$refs.editor?.isOpen) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", this.leave);
    window.addEventListener("pagehide", this.stop);
    try {
      if (!this.todoid) {
        const params = new URLSearchParams(location.search);
        this.query = params.get("q") || "";
        this.filter = params.get("state") || "";
        this.mode = params.get("mode") || "hybrid";
        await this.load(
          Number(params.get("offset")) || 0,
          !!(this.query || this.filter || this.mode !== "hybrid"),
        );
      } else {
        await this.reload();
        if (location.hash === "#plan") this.tab = "Plan";
        this.$nextTick(() =>
          document.getElementById("td-" + location.hash.slice(1))?.scrollIntoView(),
        );
      }
      this.poll = setInterval(this.refresh, 5000);
    } catch (e) {
      this.error = e.message;
    }
  },
  beforeUnmount() {
    clearInterval(this.poll);
    clearTimeout(this.copyTimer);
    clearTimeout(this.saveTimer);
    clearTimeout(this.timer);
    this.stop();
    window.removeEventListener("beforeunload", this.leave);
    window.removeEventListener("pagehide", this.stop);
  },
  methods: {
    label(s) {
      return s[0].toUpperCase() + s.slice(1);
    },
    date(s) {
      return new Date(s).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
    },
    kind(b) {
      return this.todo.assets[b.path].split("/")[0];
    },
    media(path) {
      return "/gc-todo/media/" + this.todoid + "/" + path.split("/").pop();
    },
    async api(action, params = {}, body = null) {
      const headers = { "X-GC-Todo": this.token };
      if (!body) headers["Content-Type"] = "application/json";
      const response = await fetch(
        "/gc-todo" + (body ? "/upload?" + new URLSearchParams(params) : ""),
        {
          method: "POST",
          headers,
          body:
            body ||
            JSON.stringify({ action, id: this.todoid, revision: this.todo?.revision, ...params }),
        },
      );
      const data = await response.json();
      if (!response.ok) throw Error(data.detail || response.statusText);
      return data;
    },
    resetSearch() {
      this.query = this.filter = "";
      this.mode = "hybrid";
      return this.load(0, false);
    },
    async load(offset, submitted = this.searched) {
      const seq = (this.sequence = (this.sequence || 0) + 1);
      this.busy = true;
      try {
        const args = {
          query: this.query,
          states: this.filter ? [this.filter] : [],
          mode: this.mode,
          offset,
        };
        const result = await this.api("list", args);
        if (seq !== this.sequence) return;
        this.result = result;
        this.offset = offset;
        this.error = "";
        this.lastQuery = args.query;
        this.searched = submitted;
        history.replaceState(
          null,
          "",
          "?" + new URLSearchParams({ q: args.query, state: this.filter, mode: this.mode, offset }),
        );
      } catch (e) {
        if (seq === this.sequence) this.error = e.message;
      } finally {
        if (seq === this.sequence) this.busy = false;
      }
    },
    async create() {
      this.busy = true;
      try {
        const data = await this.api("create", { title: this.title });
        this.busy = false;
        location.assign("/todos/" + data.id);
      } catch (e) {
        this.$refs.create.close();
        this.error = e.message;
        this.busy = false;
      }
    },
    async refresh() {
      if (document.hidden || this.busy) return;
      if (!this.todoid) {
        if (!this.query && !this.lastQuery) await this.load(this.offset);
        return;
      }
      try {
        const latest = await this.api("show");
        if (!this.busy && latest.revision > this.todo.revision) this.remote = latest;
      } catch (e) {
        this.error = e.message;
      }
    },
    initForm() {
      const plan = (!this.locked && this.todo.draft) || this.todo.plan || {};
      const form = { evidence: clone(plan.evidence || []) };
      for (const [f] of fields)
        form[f] = Array.isArray(plan[f]) ? plan[f].join("\n") : plan[f] || "";
      this.form = form;
    },
    planData() {
      const plan = clone(this.form);
      for (const f of listFields)
        plan[f] = plan[f]
          .split("\n")
          .map((s) => s.trim())
          .filter(Boolean);
      return plan;
    },
    async reload() {
      this.todo = await this.api("show");
      this.initForm();
      this.pending.clear();
      this.remote = null;
      this.error = "";
      this.status = "Saved";
    },
    compare() {
      this.comparison =
        "Local\n" +
        JSON.stringify(
          { title: this.todo.title, blocks: this.todo.blocks, plan: this.planData() },
          null,
          2,
        ) +
        "\nSaved\n" +
        JSON.stringify(
          {
            title: this.remote.title,
            blocks: this.remote.blocks,
            plan: this.remote.draft || this.remote.plan,
          },
          null,
          2,
        );
      this.$refs.diff.showModal();
    },
    reapply() {
      if (!confirm("Replace the saved fields you edited with your local copies?")) return;
      const local = this.todo;
      this.todo = this.remote;
      this.remote = null;
      if (this.pending.has("edit"))
        Object.assign(this.todo, { title: local.title, blocks: local.blocks });
      if (!this.pending.has("draft")) this.initForm();
      this.flush();
    },
    dirty(kind) {
      if (this.locked) return;
      this.savedNow = false;
      this.pending.add(kind);
      this.status = "Unsaved";
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.flush(), 750);
    },
    commit(data) {
      const local = this.todo;
      if (this.pending.has("edit"))
        Object.assign(data, { title: local.title, blocks: local.blocks });
      this.todo = data;
      this.error = "";
      this.status = this.pending.size ? "Unsaved" : "Saved";
    },
    enqueue(fn) {
      this.queue = this.queue.then(async () => {
        this.busy = true;
        try {
          if (this.remote) throw Error("Review the newer revision before saving.");
          while (this.pending.size) {
            const action = [...this.pending][0];
            const args =
              action === "edit"
                ? { title: this.todo.title, blocks: this.todo.blocks }
                : { plan: this.planData() };
            this.pending.delete(action);
            this.status = "Saving…";
            try {
              this.commit(await this.api(action, args));
            } catch (e) {
              this.pending.add(action);
              throw e;
            }
          }
          if (fn) await fn();
          return true;
        } catch (e) {
          this.status = this.pending.size ? "Unsaved" : "Check changes";
          this.error = e.message;
          return false;
        } finally {
          this.busy = false;
        }
      });
      return this.queue;
    },
    async saveNow() {
      this.savedNow = false;
      clearTimeout(this.saveTimer);
      clearTimeout(this.timer);
      if ((await this.flush()) && !this.pending.size) {
        this.savedNow = true;
        this.saveTimer = setTimeout(() => (this.savedNow = false), 3000);
      }
    },
    flush() {
      return this.enqueue();
    },
    async back() {
      if (await this.flush()) {
        if (document.referrer.startsWith(location.origin + "/todos?")) history.back();
        else location.assign("/todos");
      }
    },
    act(action, args = {}) {
      return this.enqueue(async () => {
        const result = await this.api(action, args);
        this.commit(result);
        if (["withdraw", "publish", "reopen", "complete"].includes(action)) this.initForm();
        if (this.locked) this.stop();
      });
    },
    async copyTask() {
      this.finishTitle();
      clearTimeout(this.copyTimer);
      this.copied = false;
      try {
        await navigator.clipboard.writeText(this.taskReference);
        this.copied = true;
        this.copyTimer = setTimeout(() => (this.copied = false), 2200);
      } catch {
        this.$refs.manualCopy.showModal();
        this.$refs.reference.focus();
        this.$refs.reference.select();
      }
    },
    editTitle() {
      this.copied = false;
      this.newTitle = this.todo.title;
      this.editing = true;
      this.$nextTick(() => this.$refs.rename.select());
    },
    finishTitle() {
      if (!this.editing) return;
      this.editing = false;
      const title = this.newTitle.trim();
      if (title && title !== this.todo.title) {
        this.todo.title = title;
        this.dirty("edit");
      }
    },
    async deleteTodo() {
      this.$refs.deletion.close();
      if (await this.enqueue(() => this.api("delete"))) {
        this.stop();
        location.assign("/todos");
      }
    },
    async selectTab(tab) {
      this.tab = tab;
      if (tab !== "Linked work" || this.readonly) return;
      try {
        this.options = await this.api("link_options");
      } catch (e) {
        this.error = e.message;
      }
    },
    async link(option) {
      if (await this.act("link", { [option.kind]: [option.id] })) this.linkId = "";
    },
    withdraw() {
      if (confirm("Archive this plan and return to New?")) this.act("withdraw");
    },
    isFilename(b) {
      return /\.(png|jpe?g|gif|webp|bmp)$/i.test(b.text);
    },
    cite(id) {
      const b = this.availableEvidence.find((b) => b.id === id);
      if (!b) return;
      this.form.evidence.push({ path: b.path, caption: b.alt || b.text });
      this.dirty("draft");
    },
    note() {
      const id = uid();
      this.todo.blocks.push({ id, text: "", path: "", annotations: [] });
      this.dirty("edit");
      this.$nextTick(() =>
        document
          .getElementById("td-" + id)
          ?.querySelector("textarea")
          .focus(),
      );
    },
    move(from, to) {
      if (this.locked || !this.todo.blocks[from]) return;
      this.todo.blocks.splice(to, 0, this.todo.blocks.splice(from, 1)[0]);
      this.dirty("edit");
    },
    duplicate(i) {
      this.todo.blocks.splice(i + 1, 0, { ...clone(this.todo.blocks[i]), id: uid() });
      this.dirty("edit");
    },
    remove(i) {
      this.removal = this.todo.blocks[i];
      if (
        this.removal.path ||
        this.removal.text.trim() ||
        this.removal.alt?.trim() ||
        this.removal.annotations.length
      ) {
        this.$refs.removeBlock.showModal();
      } else this.confirmRemoval();
    },
    confirmRemoval() {
      this.$refs.removeBlock.close();
      const index = this.todo.blocks.findIndex((b) => b.id === this.removal.id);
      if (index >= 0) {
        this.todo.blocks.splice(index, 1);
        this.dirty("edit");
      }
      this.removal = null;
    },
    paste(e) {
      if (!this.$refs.editor?.isOpen && this.todo && e.clipboardData.files.length && !this.locked) {
        e.preventDefault();
        this.importFiles(e.clipboardData.files);
      }
    },
    dropFiles(e) {
      if (!this.$refs.editor?.isOpen && this.todo && !this.locked && e.dataTransfer.files.length)
        this.importFiles(e.dataTransfer.files);
    },
    async importFiles(files) {
      for (const file of [...files]) {
        if (file.type === "text/plain" || /\.md$/i.test(file.name)) {
          const text = await file.text();
          this.todo.blocks.push({ id: uid(), text, path: "", annotations: [] });
          this.dirty("edit");
        } else if (!(await this.upload(file))) break;
      }
    },
    upload(file, replace = "", operation = uid(), layers = []) {
      return this.enqueue(async () => {
        this.status = "Uploading " + file.name;
        const body = new FormData();
        body.append("file", file);
        if (replace) body.append("layers", JSON.stringify(layers));
        try {
          const data = await this.api(
            "upload",
            { key: this.todoid, revision: this.todo.revision, operation, replace },
            body,
          );
          if (this.pending.has("edit")) {
            const changed = data.blocks.find((b) => b.id === (replace || operation));
            if (replace)
              Object.assign(
                this.todo.blocks.find((b) => b.id === replace),
                { source: changed.source, path: changed.path, annotations: changed.annotations },
              );
            else this.todo.blocks.push(changed);
          }
          this.commit(data);
          this.failed = null;
        } catch (e) {
          this.failed = { file, replace, operation, layers };
          throw e;
        }
      });
    },
    retry() {
      const f = this.failed;
      return this.upload(f.file, f.replace, f.operation, f.layers);
    },
    async share() {
      try {
        this.stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
        this.$refs.preview.srcObject = this.stream;
        this.stream.getVideoTracks()[0].onended = this.stop;
        this.$refs.sharing.show();
      } catch {
        this.error = "Screen sharing unavailable. Paste a screenshot or import a file.";
      }
    },
    togglePreview() {
      const dialog = this.$refs.sharing;
      dialog.close();
      this.expanded = !this.expanded;
      if (this.expanded) dialog.showModal();
      else dialog.show();
    },
    stop() {
      this.$refs.sharing?.close();
      this.stream?.getTracks().forEach((t) => t.stop());
      this.stream = null;
      this.expanded = false;
      if (this.$refs.preview) this.$refs.preview.srcObject = null;
    },
    async capture(privateFrame) {
      const v = this.$refs.preview;
      if (!v.videoWidth) return;
      const c = document.createElement("canvas");
      c.width = v.videoWidth;
      c.height = v.videoHeight;
      c.getContext("2d").drawImage(v, 0, 0);
      if (privateFrame) {
        this.$refs.editor.open(c, null, []);
        return;
      }
      const id = uid();
      if (await this.upload(await this.png(c), "", id)) this.$refs.editor.open(c, id, []);
    },
    png(c) {
      return new Promise((resolve, reject) =>
        c.toBlob((blob) => {
          if (!blob) reject(Error("Cannot export the image. Reduce the frame size and retry."));
          else resolve(new File([blob], "Capture-" + Date.now() + ".png", { type: "image/png" }));
        }),
      );
    },
    async annotate(b) {
      const img = new Image();
      img.src = this.media(b.source || b.path);
      try {
        await img.decode();
        this.$refs.editor.open(img, b.id, b.annotations);
      } catch {
        this.error = "Cannot open image.";
      }
    },
    async saveImage(canvas, target, layers) {
      return this.upload(await this.png(canvas), target || "", uid(), layers);
    },
  },
};
