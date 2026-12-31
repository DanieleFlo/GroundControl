import { ActionButton } from "action_button";
import { IconButton } from "icon_button";
import { TodoDots, cardId } from "todo_dots";
import { TodoEditor } from "todo_editor";
import { TodoSection } from "todo_section";
import { pinPosition } from "todo_canvas";
import { pinReference, plainText, renderMarkdown, retargetPins } from "todo_markdown";

const TASK_STATUSES = [
  ["pending", "Pending"],
  ["in_progress", "In progress"],
  ["blocked", "Blocked"],
  ["done", "Done"],
  ["failed", "Failed"],
  ["cancelled", "Cancelled"],
];
const DEFAULT_WORKFLOWS = [
  "feature",
  "bugfix",
  "refactor",
  "hotfix",
  "release",
  "security_audit",
  "commit_and_push",
];
const PROMPT_ACTIONS = {
  create: { icon: "auto_awesome", label: "Copy create plan prompt" },
  implement: { icon: "play_arrow", label: "Copy implement plan prompt" },
  modify: { icon: "edit_note", label: "Copy modify plan prompt" },
};
const STATUS_LABELS = Object.fromEntries(TASK_STATUSES);
const clone = (v) => JSON.parse(JSON.stringify(v));
const uid = () => crypto.randomUUID();
const linesOf = (value) =>
  String(value || "")
    .split("\n")
    .map((s) => s.trim())
    .filter(Boolean);
const parseIds = (value) => [
  ...new Set(
    String(value || "")
      .split(/[\s,]+/)
      .map((s) => s.trim())
      .filter(Boolean),
  ),
];

const PRIORITIES = [
  { value: "normal", label: "Normal" },
  { value: "low", label: "Low" },
];
const PRIORITY_FILTERS = [{ value: "", label: "All priorities" }, ...PRIORITIES];
const VIEW_KEY = "gc-todos-view";

const NoteSize = {
  components: { ActionButton },
  props: { fieldId: String, compact: Boolean },
  emits: ["toggle"],
  template: `<action-button class="td-note-size" icon-only :aria-controls="fieldId" :aria-expanded="!compact"
    :label="compact ? 'Expand text note' : 'Collapse text note'"
    :kind="compact ? 'expand' : 'collapse'"
    @mousedown.prevent @click="$emit('toggle')"/>`,
};

export default {
  components: { ActionButton, IconButton, TodoDots, TodoEditor, TodoSection, NoteSize },
  template: `<main class="td" :class="{'td-dragging': dragging && canDrop}"
    @click="followPin" @paste="paste" @dragenter="dragEnter" @dragover="dragOver" @dragleave="dragLeave" @drop.prevent="dropFiles">
  <div v-if="dragging && canDrop" class="td-drop-overlay" role="status" aria-live="polite">
    <div class="td-drop-overlay-inner">
      <span class="material-icons" aria-hidden="true">cloud_upload</span>
      <strong>Drop images or files to add them to notes</strong>
    </div>
  </div>
  <div v-if="error" role="alert" class="td-alert">{{error}}
    <action-button kind="retry" v-if="failed" label="Retry upload" @click="retry"/>
    <action-button kind="cancel" label="Dismiss" @click="error=actionError='';failed=null"/>
  </div>
  <template v-if="!todoid">
    <div class="td-row">
      <div class="td-fill"><h1>Todos</h1><p>Capture feedback, plan changes and track outcomes.</p></div>
      <action-button kind="create" v-if="!readonly" label="New Todo" @click="$refs.create.showModal();$nextTick(()=>$refs.title.focus())"/>
    </div>
    <dialog ref="create"><form @submit.prevent="create">
      <h2>New Todo</h2>
      <input ref="title" v-model.trim="title" placeholder="What needs to change?" aria-label="Todo title" required>
      <div class="td-row"><action-button kind="cancel" @click="$refs.create.close()"/>
      <action-button kind="create" type="submit" label="Create Todo" :disabled="!title || busy"/></div>
    </form></dialog>
    <form class="td-card td-search" @submit.prevent="search">
      <div class="td-query">
        <input ref="query" v-model="query" placeholder="Search notes, annotations and plans" aria-label="Search Todos">
        <action-button kind="cancel" icon-only v-if="query" label="Clear search" @click="query='';$refs.query.focus()"/>
      </div>
      <select aria-label="Filter by state" v-model="filter" @change="search">
        <option value="">All states</option><option v-for="s in states" :value="s">{{label(s)}}</option>
      </select>
      <select v-if="priorityApplies" ref="priorityFilter" aria-label="Filter new Todos by priority" v-model="priority" @change="search">
        <option v-for="p in priorityFilters" :key="p.value" :value="p.value">{{p.label}}</option>
      </select>
      <select aria-label="Search mode" v-model="mode" @change="search"><option value="hybrid">Hybrid</option><option value="lexical">Keywords</option><option value="semantic">Semantic</option></select>
      <action-button kind="search" type="submit"/>
      <action-button kind="reset" icon-only v-if="searched" label="Reset search" @click="resetSearch"/>
    </form>
    <small v-if="result.fallback_reason">Keyword search · {{result.fallback_reason}}</small>
    <p role="status" class="td-visually-hidden">{{notice}}</p>
    <div class="td-card" v-if="!result.count && !busy"><h2>{{filtered?'No matches':'No Todos yet'}}</h2>
      <p>{{filtered?'Try a different search, state or priority.':'Start with a title. Add notes or capture a page when ready.'}}</p>
    </div>
    <template v-for="group in groups" :key="group.state">
      <todo-section v-if="group.count" ref="sections" :state="group.state" :label="label(group.state)"
        :count="group.count" :loaded="group.items.length" :open="isOpen(group.state)" :load="loadMore">
        <template v-for="(row, index) in group.items" :key="row.id">
          <h3 v-if="group.loadedLow && index===group.items.length-group.loadedLow" class="td-low-heading">Low priority <small>{{group.low_count}}</small></h3>
          <div class="td-item" :class="{'is-pointer': pointerPriority===row.id}">
            <a class="td-item-link" :href="'/todos/'+row.id+(row.anchor?'#'+row.anchor:'')">
              <code>{{row.id}}</code>
              <div class="td-item-main">
                <div class="td-item-headline">
                  <strong>{{row.title}}</strong>
                  <span v-if="row.has_plan" class="td-item-progress" :style="{'--td-done': row.progress_pct + '%'}">{{row.done_tasks}}/{{row.total_tasks}} tasks · {{row.progress_pct}}%</span>
                  <span v-else class="td-item-progress is-empty">Unplanned</span>
                </div>
                <small v-if="row.snippet">{{row.snippet}}</small>
              </div>
              <div class="td-item-meta td-end">
                <small v-if="row.files">{{row.files}} file{{row.files===1?'':'s'}}</small>
                <small class="td-item-dates">Created {{date(row.created_at)}} · Updated {{date(row.updated_at)}}</small>
              </div>
              <span aria-hidden="true">›</span>
            </a>
            <select v-if="row.priority" :id="'td-priority-'+row.id" class="td-priority" :aria-label="'Priority of '+row.id"
              :value="row.priority" :disabled="readonly" @change="setPriority(row, $event.target)"
              @pointerdown="pointerPriority=row.id" @keydown="$event.key!=='Escape'&&(pointerPriority='')" @blur="pointerPriority=''">
              <option v-for="p in priorities" :key="p.value" :value="p.value">{{p.label}}</option>
            </select>
          </div>
        </template>
      </todo-section>
    </template>
  </template>
  <template v-else-if="todo">
    <header class="td-heading">
      <div class="td-row td-navigation">
        <action-button kind="previous" label="Back to Todos" @click="back"/>
        <code>{{todo.id}}</code>
        <span v-if="todo.state!=='new'" class="td-badge" :class="'is-' + todo.state">{{label(todo.state)}}</span>
        <small role="status" class="td-revision td-end">
          <span :class="{'td-saved': status==='Saved'}">{{status==='Saved'?'All changes saved':status}}</span> · Rev {{todo.revision}} · <time :datetime="todo.updated_at">{{date(todo.updated_at)}}</time>
        </small>
      </div>
      <div class="td-row td-title-row">
        <div class="td-title">
          <input v-if="editing && !locked" ref="rename" v-model="newTitle" aria-label="Title"
            @keydown.enter.prevent="finishTitle" @keydown.esc="editing=false" @blur="finishTitle">
          <h1 v-else>{{todo.title}}</h1>
          <action-button kind="edit" icon-only v-if="!locked" label="Edit title" @click="editTitle"/>
        </div>
        <div class="td-row td-end">
          <action-button kind="reset" v-if="!readonly && todo.state=='completed'" label="Reopen" @click="act('reopen')"/>
          <action-button kind="complete" v-if="!readonly && todo.state=='planned' && allTasksDone" :disabled="!!todo.completion_blocked" @click="act('complete')"/>
          <div class="td-row td-actions">
            <action-button kind="copy" class="td-copy" :done="copied" :label="copied?'Copied':'Copy task'"
              aria-label="Copy task" title="Copy Todo ID and title for chat"
              @mousedown="editing && $event.preventDefault()" @click="copyTask"/>
            <action-button kind="delete" icon-only v-if="!locked" label="Delete Todo"
              :disabled="busy" @click="$refs.deletion.showModal()"/>
          </div>
        </div>
      </div>
      <span class="td-copy-status" role="status">{{promptCopied ? promptButtonLabel + ' copied' : (copied ? 'Task ID and title copied' : '')}}</span>
    </header>
    <dialog ref="manualCopy" aria-labelledby="td-copy-title">
      <h2 id="td-copy-title">{{manualCopyTitle}}</h2>
      <p>Clipboard access is unavailable. Copy the selected text below.</p>
      <textarea readonly ref="reference" aria-label="Task reference" :value="manualCopyText"></textarea>
      <action-button kind="cancel" label="Close" @click="$refs.manualCopy.close()"/>
    </dialog>
    <dialog ref="deletion" aria-labelledby="delete-title">
      <h2 id="delete-title">Delete {{todo.id}}?</h2>
      <p>“{{todo.title}}” will be removed from Todos and search. A local archive keeps the record and files. Linked work stays unchanged.</p>
      <div class="td-row">
        <action-button kind="cancel" autofocus @click="$refs.deletion.close()"/>
        <action-button kind="delete" label="Confirm deletion" :disabled="busy" @click="deleteTodo"/>
      </div>
    </dialog>
    <div v-if="remote" class="td-alert">
      A newer revision is available. Local edits are preserved here.
      <action-button kind="preview" label="Compare" @click="compare"/><action-button kind="retry" label="Reload saved copy" @click="reload"/>
      <action-button kind="save" v-if="pending.size" label="Reapply local edits" @click="reapply"/>
    </div>
    <dialog ref="diff"><action-button kind="cancel" label="Close" @click="$refs.diff.close()"/><div class="td-row"><pre class="td-fill">{{comparison}}</pre></div></dialog>
    <nav class="td-row td-tabs td-flow-bar td-card" aria-label="Todo workflow views">
      <button type="button" class="td-flow-step is-human" :aria-pressed="tab==='Notes'" @click="selectTab('Notes')">
        <span class="material-icons" aria-hidden="true">person</span>
        <span>Human Notes</span>
      </button>
      <div class="td-flow-connector" aria-hidden="true">
        <span class="td-flow-line"></span>
        <span class="material-icons td-flow-arrow">arrow_forward</span>
      </div>
      <div class="td-flow-agent-group">
        <button type="button" class="td-flow-step is-agent" :aria-pressed="tab==='Plan'" @click="selectTab('Plan')">
          <span class="material-icons" aria-hidden="true">smart_toy</span>
          <span>Agent Plan</span>
          <span v-if="todo.review_changes" class="td-flow-dot" aria-hidden="true"></span>
        </button>
        <action-button kind="copy" icon-only class="td-prompt-copy"
          :class="{'is-stale': todo.review_changes}"
          :label="promptButtonLabel" :prompt-icon="promptIcon" :done="promptCopied"
          :title="promptButtonTitle"
          @mousedown="editing && $event.preventDefault()"
          @click="copyAgentPrompt"/>
      </div>
      <small v-if="todo.review_changes" class="td-flow-hint td-end">Notes updated · Review plan</small>
    </nav>
    <dialog ref="removeBlock" aria-labelledby="remove-title">
      <h2 id="remove-title">Remove this block?</h2>
      <p>The block will be removed from these notes. This cannot be undone.</p>
      <p v-if="citedRemoval">The plan will keep its reference to the file.</p>
      <div class="td-row">
        <action-button kind="cancel" autofocus @click="$refs.removeBlock.close()"/>
        <action-button kind="delete" label="Confirm removal" @click="confirmRemoval"/>
      </div>
    </dialog>
    <div v-if="!locked && tab==='Notes'" class="td-add" role="group" aria-label="Add to notes">
      <div class="td-row td-add-actions">
        <action-button kind="add" icon-only label="Add text" @click="note"/>
        <icon-button v-if="!stream" class="primary" label="Share tab" icon="screen_share" @click="share"/>
      </div>
      <input ref="files" type="file" hidden multiple accept="image/*,audio/*,video/*,text/plain,.md" @change="importFiles($event.target.files);$event.target.value=''">
      <button type="button" class="td-dropzone" @click="$refs.files.click()">
        <span class="material-icons" aria-hidden="true">upload_file</span>
        <span>Drag &amp; drop images, audio, video, or text files — or click to browse</span>
      </button>
    </div>
    <div>
        <section v-show="tab=='Notes'">
          <dialog ref="sharing" class="td-card td-sharing" aria-label="Screen preview" @cancel.prevent="togglePreview">
            <div class="td-row td-end">
              <icon-button label="Capture frame" icon="photo_camera" class="primary" @click="capture(false)"/>
              <icon-button label="Redact frame" icon="privacy_tip" @click="capture(true)"/>
              <icon-button :label="expanded?'Restore preview':'Expand preview'" :icon="expanded?'fullscreen_exit':'fullscreen'" @click="togglePreview"/>
              <action-button kind="cancel" icon-only label="Stop sharing" @click="stop"/>
            </div>
            <div class="td-live-frame">
              <span class="td-live-badge" aria-label="Live screen sharing active">LIVE</span>
              <video ref="preview" muted autoplay playsinline></video>
            </div>
          </dialog>
          <div class="td-card td-empty" v-if="!todo.blocks.length">
            <h2>Notes &amp; evidence</h2>
            <p>{{locked?'No notes.':'Add text, paste a screenshot or drop images, audio and video here.'}}</p>
          </div>
          <article class="td-card" v-for="(b,i) in todo.blocks" :key="b.id" :id="'td-'+b.id">
            <div class="td-row">
              <small class="td-fill">{{i+1}} / {{todo.blocks.length}} · {{b.path?todo.assets[b.path]:'Text (Markdown)'}}</small>
              <template v-if="!locked">
                <icon-button :disabled="i===0" @click="move(i,i-1)" label="Move up" icon="arrow_upward"/>
                <icon-button :disabled="i===todo.blocks.length-1" @click="move(i,i+1)" label="Move down" icon="arrow_downward"/>
                <icon-button label="Duplicate" icon="library_add" @click="duplicate(i)"/>
                <action-button kind="delete" icon-only label="Remove" @click="remove(i)"/>
              </template>
            </div>
            <template v-if="b.path">
              <div v-if="kind(b)=='image'" class="td-image">
                <img :src="media(b.path)" :alt="altText(b)">
                <span v-if="activePin && activePin.block===b.id" class="td-pin-focus" :style="activePin.style" aria-hidden="true"></span>
                <action-button kind="edit" icon-only v-if="!locked" label="Annotate" @click="annotate(b)"/>
              </div>
              <audio v-else-if="kind(b)=='audio'" controls preload="metadata" :src="media(b.path)"></audio>
              <video v-else controls preload="metadata" :src="media(b.path)"></video>
              <div v-if="kind(b)=='image'" class="td-note td-description">
                <icon-button v-if="!locked || b.alt.trim()" class="td-note-toggle"
                  :aria-pressed="isRaw(b)"
                  :label="isRaw(b) ? 'Show rendered description' : (locked ? 'View raw description' : 'Edit raw description')"
                  :icon="isRaw(b) ? 'visibility' : 'code'"
                  @mousedown.prevent @click="toggleMarkdown(b)"/>
                <div v-if="!isRaw(b)" class="td-note-rendered" v-html="markdown(b.alt)"></div>
                <textarea v-else :id="'note-field-'+b.id" rows="6" :readonly="locked" v-model="b.alt"
                  @focus="keepRaw(b)" @blur="rememberCaret(b, $event)" @input="dirty('edit')"
                  placeholder="Image description" aria-label="Image description"></textarea>
                <div v-if="!locked && pins(b).length" class="td-row td-pin-actions" role="group" aria-label="Insert pin reference">
                  <small>Insert pin</small>
                  <button v-for="pin in pins(b)" :key="pin.number" type="button" class="td-pin-insert"
                    :aria-label="'Insert reference to pin ' + pin.number" :title="pin.text || ('Pin ' + pin.number)"
                    @mousedown.prevent @click="insertPin(b, pin.number)">{{pin.number}}</button>
                </div>
              </div>
              <textarea v-else v-model="b.text" rows="2" :readonly="locked" @input="dirty('edit')"
                aria-label="Caption" placeholder="Add a caption"></textarea>
              <small v-if="kind(b)=='image' && b.text && !isFilename(b)">{{b.text}}</small>
              <small v-for="a in b.annotations.filter(a=>a.text)">{{a.tool==='Pin'?a.number:'Note'}} · {{a.text}}</small>
            </template>
            <div v-else class="td-note" :class="{'is-compact': isCompact(b.id)}">
              <icon-button class="td-note-toggle"
                :aria-pressed="isRaw(b)"
                :label="isRaw(b) ? 'Show rendered Markdown' : (locked ? 'View raw Markdown' : 'Edit raw Markdown')"
                :icon="isRaw(b) ? 'visibility' : 'code'"
                @mousedown.prevent @click="toggleMarkdown(b)"/>
              <div v-if="!isRaw(b)" :id="'note-field-'+b.id" class="td-note-rendered" v-html="markdown(b.text)"></div>
              <textarea v-else :id="'note-field-'+b.id" v-model="b.text" rows="12" :readonly="locked" @input="dirty('edit')"
                aria-label="Text note" placeholder="Write Markdown note…"></textarea>
              <note-size :field-id="'note-field-'+b.id" :compact="isCompact(b.id)" @toggle="toggleNoteSize(b.id)"/>
            </div>
          </article>
        </section>
        <section v-show="tab=='Plan'" class="td-plan">
          <template v-if="todo.plan && !editingPlan">
            <todo-dots v-if="tab==='Plan'" :tasks="planCards" @go="highlightTask"/>
            <article class="td-card td-plan-header" :class="'is-' + (progress?.execution_state || 'pending')">
              <div class="td-row td-plan-head-row">
                <div class="td-fill">
                  <div class="td-row">
                    <h2>Plan · v{{todo.version}}</h2>
                    <span class="td-status-pill" :class="'is-' + (progress?.execution_state || 'pending')">
                      {{statusLabel(progress?.execution_state || 'pending')}}
                    </span>
                    <span v-if="progress?.has_blocked" class="td-status-pill is-blocked">Blocked</span>
                    <span v-if="progress?.has_failures" class="td-status-pill is-failed">Has failures</span>
                  </div>
                  <small class="td-plan-counts">
                    {{progress?.status_counts.done || 0}}/{{progress?.total_tasks || 0}} tasks done ·
                    {{progress?.done_subtasks || 0}}/{{progress?.total_subtasks || 0}} subtasks checked
                    <template v-if="progress?.status_counts.in_progress"> · {{progress.status_counts.in_progress}} in progress</template>
                    <template v-if="progress?.status_counts.blocked"> · {{progress.status_counts.blocked}} blocked</template>
                    <template v-if="progress?.status_counts.failed"> · {{progress.status_counts.failed}} failed</template>
                    <template v-if="progress?.status_counts.cancelled"> · {{progress.status_counts.cancelled}} cancelled</template>
                  </small>
                  <p v-if="todo.completion_blocked" class="td-gate-banner" role="status">{{todo.completion_blocked}}</p>
                </div>
                <div class="td-progress-ring" :class="'is-' + (progress?.execution_state || 'pending')"
                  :style="{'--td-ring-pct': (progress?.progress_pct || 0) + '%'}"
                  role="progressbar" aria-label="Global plan progress"
                  aria-valuemin="0" aria-valuemax="100" :aria-valuenow="progress?.progress_pct || 0">
                  <div class="td-progress-ring-inner">
                    <strong class="td-progress-pct">{{progress?.progress_pct || 0}}%</strong>
                  </div>
                </div>
              </div>
              <div class="td-plan-overview">
                <div><h3>Problem</h3><div class="td-md-inline" v-html="markdown(todo.plan.problem)"></div></div>
                <div><h3>Expected outcome</h3><div class="td-md-inline" v-html="markdown(todo.plan.outcome)"></div></div>
              </div>
              <div v-if="todo.plan.notes" class="td-plan-notes">
                <h3>Notes</h3>
                <div class="td-md-inline" v-html="markdown(todo.plan.notes)"></div>
              </div>
              <div v-if="unassignedEvidence.length" class="td-plan-evidence">
                <small class="td-section-label">Evidence</small>
                <div v-for="(ref,ri) in unassignedEvidence" :key="ref.path + '-' + ri" class="td-row">
                  <a :href="media(ref.path)" target="_blank" rel="noopener">File {{ri+1}} ↗</a>
                  <small class="td-fill">{{ref.caption}}</small>
                </div>
              </div>
              <div class="td-row" v-if="!locked">
                <action-button kind="edit" label="Edit plan" @click="startEditPlan"/>
                <action-button kind="withdraw" label="Withdraw plan" @click="withdraw"/>
              </div>
            </article>
            <article v-for="(task,ti) in todo.plan.tasks" :key="task.id" :id="cardId(task.id)"
              class="td-card td-plan-task" :class="['is-' + task.status, {'is-found': foundTask===task.id}]">
              <div class="td-row td-plan-head-row">
                <div class="td-fill">
                  <div class="td-row">
                    <code class="td-task-id">{{task.id}}</code>
                    <a v-if="task.workflow_id" class="td-wf-chip"
                      :href="'/workflows/' + encodeURIComponent(task.workflow_id)"
                      :title="'Open ' + task.workflow_id + ' workflow blueprint'">{{task.workflow_id}} ↗</a>
                    <a v-if="task.status==='blocked' && task.approval_id" class="td-approval-link" :href="'/approvals/' + task.approval_id">{{task.approval_id}} ↗</a>
                    <a v-for="sid in (task.spec_ids || [])" :key="sid" class="td-spec-chip"
                      :href="'/specs/' + encodeURIComponent(sid)"
                      :title="'Open specification ' + sid">{{sid}} ↗</a>
                    <h3 class="td-fill">{{task.title}}</h3>
                  </div>
                  <p v-if="task.description">{{task.description}}</p>
                </div>
                <div class="td-row td-task-controls">
                  <select v-if="!locked" :aria-label="'Status for ' + task.id" :value="task.status"
                    @change="changeTaskStatus(task, $event.target)">
                    <option v-for="[val,name] in taskStatuses" :value="val">{{name}}</option>
                  </select>
                  <span v-else class="td-status-pill" :class="'is-' + task.status">{{statusLabel(task.status)}}</span>
                  <div class="td-progress-ring is-mini" :class="'is-' + task.status"
                    :style="{'--td-ring-pct': taskMetric(task.id).progress_pct + '%'}"
                    role="progressbar" :aria-label="'Progress for ' + task.id"
                    aria-valuemin="0" aria-valuemax="100" :aria-valuenow="taskMetric(task.id).progress_pct">
                    <div class="td-progress-ring-inner">
                      <strong class="td-progress-pct">{{taskMetric(task.id).progress_pct}}%</strong>
                    </div>
                  </div>
                </div>
              </div>
              <div v-if="task.subtasks && task.subtasks.length" class="td-subtasks">
                <small class="td-section-label">Subtasks ({{taskMetric(task.id).done_subtasks}}/{{taskMetric(task.id).total_subtasks}})</small>
                <label v-for="sub in task.subtasks" :key="sub.id" class="td-subtask-row" :class="{'is-done': sub.done}">
                  <input type="checkbox" :checked="sub.done" :disabled="locked"
                    @change="toggleSubtask(sub, $event.target)">
                  <code>{{sub.id}}</code>
                  <span class="td-fill">{{sub.title}}</span>
                </label>
              </div>
              <div class="td-task-meta">
                <div>
                  <small class="td-section-label">Acceptance criteria</small>
                  <ul><li v-for="ac in task.acceptance">{{ac}}</li></ul>
                </div>
                <div>
                  <small class="td-section-label">Verification</small>
                  <ul><li v-for="vf in task.verification">{{vf}}</li></ul>
                </div>
                <div v-if="task.notes">
                  <small class="td-section-label">Notes</small>
                  <div class="td-md-inline" v-html="markdown(task.notes)"></div>
                </div>
                <div v-if="taskEvidence(task.id, ti).length">
                  <small class="td-section-label">Evidence</small>
                  <div v-for="(ref,ri) in taskEvidence(task.id, ti)" class="td-row">
                    <a :href="media(ref.path)" target="_blank" rel="noopener">File {{ri+1}} ↗</a>
                    <small class="td-fill">{{ref.caption}}</small>
                  </div>
                </div>
              </div>
            </article>
            <details v-if="todo.versions && todo.versions.length" class="td-card">
              <summary>Published version history ({{todo.versions.length}})</summary>
              <details v-for="(p,i) in todo.versions"><summary>Version {{i+1}}</summary><pre>{{JSON.stringify(p,null,2)}}</pre></details>
            </details>
          </template>
          <article v-else class="td-card td-plan-editor">
            <div class="td-row">
              <h2 class="td-fill">{{todo.plan ? 'Edit Plan · v' + todo.version : 'New Plan'}} {{todo.draft && !locked ? ' · Draft' : ''}}</h2>
              <action-button kind="cancel" v-if="todo.plan" label="Cancel edit" @click="cancelEditPlan"/>
            </div>
            <label>Problem
              <textarea rows="4" aria-label="Problem" placeholder="Describe the overall problem" :readonly="locked" v-model="form.problem" @input="dirty('draft')"></textarea>
            </label>
            <label>Expected outcome
              <textarea rows="3" aria-label="Expected outcome" placeholder="Describe the expected macro-task outcome" :readonly="locked" v-model="form.outcome" @input="dirty('draft')"></textarea>
            </label>
            <label>Plan notes (optional)
              <textarea rows="2" aria-label="Plan notes" placeholder="Cross-cutting assumptions or notes" :readonly="locked" v-model="form.notes" @input="dirty('draft')"></textarea>
            </label>
            <div class="td-row">
              <h3 class="td-fill">Tasks ({{form.tasks.length}})</h3>
              <action-button kind="add" v-if="!locked" label="Add task" @click="addTask"/>
            </div>
            <div v-for="(task,ti) in form.tasks" :key="task.id + '-' + ti" class="td-card td-plan-task" :class="'is-' + task.status">
              <div class="td-row">
                <input class="td-task-id-input" aria-label="Task ID" v-model="task.id" :readonly="locked" @input="dirty('draft')">
                <input class="td-fill" aria-label="Task title" placeholder="Task title" v-model="task.title" :readonly="locked" @input="dirty('draft')">
                <select :aria-label="'Workflow for ' + (ti + 1)" v-model="task.workflow_id" :disabled="locked" @change="dirty('draft')">
                  <option v-for="wf in workflows" :value="wf">{{wf}}</option>
                </select>
                <select :aria-label="'Task status ' + (ti + 1)" v-model="task.status" :disabled="locked" @change="dirty('draft')">
                  <option v-for="[val,name] in taskStatuses" :value="val">{{name}}</option>
                </select>
                <input v-if="task.status==='blocked'" class="td-task-id-input" aria-label="Approval ID" placeholder="APR-###" v-model="task.approval_id" :readonly="locked" @input="dirty('draft')">
                <template v-if="!locked">
                  <icon-button :disabled="ti===0" label="Move task up" icon="arrow_upward" @click="moveTask(ti,ti-1)"/>
                  <icon-button :disabled="ti===form.tasks.length-1" label="Move task down" icon="arrow_downward" @click="moveTask(ti,ti+1)"/>
                  <action-button kind="delete" icon-only label="Remove task" @click="form.tasks.splice(ti,1);dirty('draft')"/>
                </template>
              </div>
              <textarea rows="2" aria-label="Task description" placeholder="Task description (optional)" v-model="task.description" :readonly="locked" @input="dirty('draft')"></textarea>
              <label>Target specs (comma-separated)
                <input aria-label="Target specs" placeholder="S002, S043" v-model="task.specIdsText" :readonly="locked" @input="dirty('draft')">
              </label>
              <div class="td-task-meta">
                <label>Acceptance criteria (one per line)
                  <textarea rows="3" aria-label="Acceptance criteria" v-model="task.acceptanceText" :readonly="locked" @input="dirty('draft')"></textarea>
                </label>
                <label>Verification (one per line)
                  <textarea rows="3" aria-label="Verification" v-model="task.verificationText" :readonly="locked" @input="dirty('draft')"></textarea>
                </label>
              </div>
              <label>Task notes
                <textarea rows="2" aria-label="Task notes" v-model="task.notes" :readonly="locked" @input="dirty('draft')"></textarea>
              </label>
              <div class="td-subtasks">
                <div class="td-row">
                  <small class="td-section-label td-fill">Subtasks ({{task.subtasks.length}})</small>
                  <action-button kind="add" v-if="!locked" label="Add subtask" @click="addSubtask(task)"/>
                </div>
                <div v-for="(sub,si) in task.subtasks" :key="sub.id + '-' + si" class="td-row">
                  <input type="checkbox" v-model="sub.done" :disabled="locked" @change="dirty('draft')">
                  <input class="td-subtask-id-input" aria-label="Subtask ID" v-model="sub.id" :readonly="locked" @input="dirty('draft')">
                  <input class="td-fill" aria-label="Subtask title" placeholder="Subtask title" v-model="sub.title" :readonly="locked" @input="dirty('draft')">
                  <action-button kind="delete" icon-only v-if="!locked" label="Remove subtask" @click="task.subtasks.splice(si,1);dirty('draft')"/>
                </div>
              </div>
            </div>
            <div class="td-evidence">
              <div class="td-row">
                <h3 class="td-fill">Evidence</h3>
                <select v-if="!locked" aria-label="Add evidence" @change="cite($event.target.value);$event.target.value=''">
                  <option value="">Add evidence from notes…</option>
                  <option v-for="b in availableEvidence" :value="b.id">{{altText(b)||b.path}}</option>
                </select>
              </div>
              <p v-if="!form.evidence.length">No evidence selected.</p>
              <div v-for="(ref,i) in form.evidence" class="td-row">
                <a :href="media(ref.path)" target="_blank" rel="noopener">File {{i+1}} ↗</a>
                <select :aria-label="'Evidence task ' + (i+1)" v-model="ref.task_id" :disabled="locked" @change="dirty('draft')">
                  <option :value="null">Unassigned</option>
                  <option v-for="t in form.tasks" :value="t.id">{{t.id}}</option>
                </select>
                <input class="td-fill" :readonly="locked" placeholder="Caption" aria-label="Caption" v-model="ref.caption" @input="dirty('draft')">
                <action-button kind="delete" icon-only v-if="!locked" label="Remove evidence" @click="form.evidence.splice(i,1);dirty('draft')"/>
              </div>
            </div>
            <div class="td-row" v-if="!locked">
              <action-button kind="publish" label="Publish plan" @click="publishPlan"/>
              <action-button kind="save" label="Save draft" @click="dirty('draft');flush()"/>
              <action-button kind="withdraw" v-if="todo.plan" label="Withdraw plan" @click="withdraw"/>
            </div>
          </article>
          <div class="td-plan-extras">
            <section class="td-card td-plan-box" aria-labelledby="td-linked-heading">
              <h2 id="td-linked-heading">Linked work</h2>
              <template v-if="!readonly">
                <input v-model.trim="linkId" aria-label="Find task or specification" placeholder="Search tasks and specifications by name or ID">
                <div v-if="linkId" class="td-options">
                  <p v-if="!matches.length" role="status">No matching tasks or specifications.</p>
                  <button v-for="opt in matches" :key="opt.id" class="td-option" :disabled="busy" @click="link(opt)">
                    <code>{{opt.id}}</code> {{opt.name}}
                  </button>
                </div>
              </template>
              <div v-for="k in ['tasks','specs']" :key="k">
                <h3>{{label(k)}}</h3>
                <div class="td-row" v-for="id in todo[k]" :key="id">
                  <a :href="'/'+k+'/'+id">{{id}}</a>
                  <span class="td-fill">{{options.find(o=>o.id===id)?.name}}</span>
                  <icon-button v-if="!readonly" label="Unlink" icon="link_off" @click="act('unlink',{[k]:[id]})"/>
                </div>
                <p v-if="!todo[k].length">None</p>
              </div>
            </section>
            <section class="td-card td-plan-box" aria-labelledby="td-activity-heading">
              <h2 id="td-activity-heading">Activity</h2>
              <div class="td-activity-list">
                <p v-for="(e,i) in [...todo.activity].reverse()" :key="e.at + '-' + i">{{date(e.at)}} · {{e.actor}} · {{label(e.action)}}</p>
              </div>
            </section>
          </div>
        </section>
    </div>
    <todo-editor ref="editor" :save="saveImage" :busy="busy"/>
  </template>
  <a v-else href="/todos">‹ All Todos</a>
</main>`,
  props: { todoid: String, token: String, readonly: Boolean, prompts: String, batch: Number },
  data() {
    return {
      states: ["new", "planned", "failed", "completed"],
      taskStatuses: TASK_STATUSES,
      workflows: DEFAULT_WORKFLOWS,
      todo: null,
      result: { sections: [], count: 0 },
      limits: {}, // Rows wanted for each state; the others get one batch.
      reopened: {}, // Sections opened or closed before the reader left the list.
      query: "",
      mode: "hybrid",
      filter: "",
      priorities: PRIORITIES,
      priorityFilters: PRIORITY_FILTERS,
      priority: "",
      actionError: "", // Kept until dismissed: a list refresh clears only its own errors.
      pollError: "",
      pointerPriority: "", // Row whose select is used by mouse: browsers report its focus as visible.
      notice: "",
      title: "",
      tab: "Notes",
      form: { problem: "", outcome: "", notes: "", tasks: [], evidence: [] },
      editingPlan: false,
      linkId: "",
      busy: false,
      error: "",
      pending: new Set(),
      remote: null,
      comparison: "",
      removal: null,
      copied: false,
      promptCopied: false,
      manualCopyText: "",
      manualCopyTitle: "Copy task",
      failed: null,
      status: "Saved",
      options: [],
      newTitle: "",
      editing: false,
      lastQuery: "",
      searched: false,
      stream: null,
      expanded: false,
      rawNotes: {},
      compactNotes: {},
      carets: {},
      activePin: null,
      foundTask: "",
      dragging: false,
      dragDepth: 0,
    };
  },
  computed: {
    taskReference() {
      return this.todo.id + " — " + this.todo.title;
    },
    promptTemplates() {
      try {
        return JSON.parse(this.prompts || "{}");
      } catch {
        return {};
      }
    },
    promptMode() {
      if (!this.todo?.plan) return "create";
      const nothingToImplement = this.todo.state === "completed";
      return this.todo.review_changes || nothingToImplement ? "modify" : "implement";
    },
    promptIcon() {
      return PROMPT_ACTIONS[this.promptMode].icon;
    },
    promptButtonLabel() {
      return PROMPT_ACTIONS[this.promptMode].label;
    },
    promptButtonTitle() {
      return this.promptButtonLabel + ": " + this.agentPromptText;
    },
    agentPromptText() {
      const template = this.promptTemplates[this.promptMode] || ""; // The server never sends an empty one (S021).
      return template
        .replaceAll("{id}", () => this.todo?.id || "")
        .replaceAll("{title}", () => this.todo?.title || "");
    },
    groups() {
      return this.result.sections.map((section) => {
        const low = section.items.filter((i) => i.priority === "low");
        const others = section.items.filter((i) => i.priority !== "low");
        return { ...section, items: [...others, ...low], loadedLow: low.length };
      });
    },
    priorityApplies() {
      return !this.filter || this.filter === "new";
    },
    filtered() {
      return !!(this.lastQuery || this.filter || this.priority);
    },
    locked() {
      return this.readonly || this.todo?.state === "completed";
    },
    canDrop() {
      return !this.locked && !this.$refs.editor?.isOpen && !!this.todo;
    },
    /* A new array only when a dot changes, not at every saved checkbox. */
    planCards() {
      const next = this.todo.plan.tasks.map(({ id, title }) => ({ id, title }));
      if (JSON.stringify(next) !== JSON.stringify(this.lastCards)) this.lastCards = next;
      return this.lastCards;
    },
    progress() {
      return this.todo?.progress || null;
    },
    allTasksDone() {
      const tasks = (this.todo?.plan?.tasks || []).filter((t) => t.status !== "cancelled");
      return tasks.length > 0 && tasks.every((t) => t.status === "done");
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
    availableEvidence() {
      return this.todo.blocks.filter(
        (b) => b.path && !this.form.evidence.some((r) => r.path === b.path),
      );
    },
    unassignedEvidence() {
      return (this.todo.plan?.evidence || []).filter((ref) => !ref.task_id && !ref.step);
    },
  },
  async mounted() {
    this.queue = Promise.resolve();
    this.leave = (e) => {
      // The list page has nothing to lose: there `busy` only means that rows are loading.
      if (this.pending.size || (this.todoid && this.busy) || this.$refs.editor?.isOpen) {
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
        const priority = params.get("priority");
        if (PRIORITY_FILTERS.some((p) => p.value === priority)) this.priority = priority;
        const view = this.savedView();
        if (view) ({ limits: this.limits, opened: this.reopened } = view);
        await this.load(!!(this.query || this.filter || this.priority || this.mode !== "hybrid"));
        if (view) this.$nextTick(() => this.restoreScroll(view));
        window.addEventListener("pagehide", this.saveView);
      } else {
        await this.reload();
        const anchor = location.hash.slice(1);
        const targetsNoteBlock = !!anchor && this.todo.blocks.some((b) => b.id === anchor);
        if (
          anchor === "plan" ||
          (!targetsNoteBlock && ["planned", "completed", "failed"].includes(this.todo.state))
        ) {
          this.tab = "Plan";
          await this.loadLinkOptions();
        }
        this.$nextTick(() =>
          document.getElementById("td-" + anchor)?.scrollIntoView(),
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
    clearTimeout(this.promptCopyTimer);
    clearTimeout(this.timer);
    clearTimeout(this.pinTimer);
    clearTimeout(this.foundTimer);
    this.stop();
    window.removeEventListener("beforeunload", this.leave);
    window.removeEventListener("pagehide", this.stop);
    window.removeEventListener("pagehide", this.saveView);
  },
  methods: {
    cardId,
    label(s) {
      return s[0].toUpperCase() + s.slice(1).replace(/_/g, " ");
    },
    statusLabel(s) {
      return STATUS_LABELS[s] || this.label(s);
    },
    markdown(text) {
      return renderMarkdown(text, this.hasPin);
    },
    altText(block) {
      return plainText(block.alt) || block.text;
    },
    noteText(block) {
      return block.path ? block.alt : block.text;
    },
    pins(block) {
      return block.annotations.filter((a) => a.tool === "Pin").sort((a, b) => a.number - b.number);
    },
    hasPin(blockId, number) {
      const block = this.todo.blocks.find((b) => b.id === blockId);
      return !!block && this.pins(block).some((pin) => pin.number === number);
    },
    keepRaw(block) {
      this.rawNotes = { ...this.rawNotes, [block.id]: true };
    },
    rememberCaret(block, event) {
      this.carets[block.id] = [event.target.selectionStart, event.target.selectionEnd];
    },
    async insertPin(block, number) {
      this.keepRaw(block);
      await this.$nextTick();
      const field = document.getElementById("note-field-" + block.id);
      const focused = document.activeElement === field;
      const caret = focused ? [field.selectionStart, field.selectionEnd] : this.carets[block.id];
      const [start, end] = caret || [block.alt.length, block.alt.length];
      const before = block.alt.slice(0, start);
      const after = block.alt.slice(end);
      const lead = before && !/\s$/.test(before) ? " " : "";
      const trail = after && !/^[\s.,;:!?)]/.test(after) ? " " : "";
      const inserted = before + lead + pinReference(block.id, number) + trail;
      block.alt = inserted + after;
      this.dirty("edit");
      await this.$nextTick();
      field.focus();
      field.setSelectionRange(inserted.length, inserted.length);
    },
    async followPin(event) {
      const link = event.target.closest("a[data-pin-block]");
      if (!link) return;
      event.preventDefault();
      const { pinBlock, pinNumber } = link.dataset;
      const block = this.todo.blocks.find((b) => b.id === pinBlock);
      if (!block) return;
      await this.selectTab("Notes");
      await this.$nextTick();
      const image = document.getElementById("td-" + pinBlock).querySelector("img");
      const at = pinPosition(block.annotations, Number(pinNumber), {
        width: image.naturalWidth,
        height: image.naturalHeight,
      });
      image.scrollIntoView({ block: "center" });
      this.activePin = {
        block: pinBlock,
        style: at ? { left: at.x * 100 + "%", top: at.y * 100 + "%" } : { display: "none" },
      };
      clearTimeout(this.pinTimer);
      this.pinTimer = setTimeout(() => (this.activePin = null), 2600);
    },
    highlightTask(id) {
      this.foundTask = id;
      clearTimeout(this.foundTimer);
      this.foundTimer = setTimeout(() => (this.foundTask = ""), 2000);
    },
    isRaw(block) {
      if (this.rawNotes[block.id] !== undefined) return this.rawNotes[block.id];
      return !this.noteText(block)?.trim() && !this.locked;
    },
    toggleMarkdown(block) {
      const nextRaw = !this.isRaw(block);
      this.rawNotes = { ...this.rawNotes, [block.id]: nextRaw };
      if (nextRaw && !this.locked) {
        this.$nextTick(() => document.getElementById("note-field-" + block.id)?.focus());
      }
    },
    isCompact(id) {
      return !!this.compactNotes[id];
    },
    toggleNoteSize(id) {
      this.compactNotes = { ...this.compactNotes, [id]: !this.compactNotes[id] };
    },
    taskMetric(taskId) {
      return (
        this.progress?.tasks?.find((t) => t.id === taskId) || {
          progress_pct: 0,
          done_subtasks: 0,
          total_subtasks: 0,
        }
      );
    },
    taskEvidence(taskId, index) {
      return (this.todo.plan?.evidence || []).filter(
        (ref) => ref.task_id === taskId || (!ref.task_id && ref.step === index + 1),
      );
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
      this.query = this.filter = this.priority = "";
      this.mode = "hybrid";
      return this.search(false);
    },
    /* A new search starts again from the first rows of every section. */
    search(submitted = true) {
      this.limits = {};
      this.reopened = {};
      return this.load(!!submitted);
    },
    isOpen(state) {
      return this.reopened[state] ?? (state !== "completed" || !!this.filter || !!this.lastQuery);
    },
    async load(submitted = this.searched) {
      const problem = await this.fetchSections(submitted);
      if (problem) this.error = problem.message;
    },
    /* Ask for a longer section. The rows already shown come first, so nothing repeats or jumps. */
    async loadMore(state) {
      const before = this.limits[state];
      const loaded = this.result.sections.find((s) => s.state === state).items.length;
      this.limits[state] = loaded + this.batch;
      const problem = await this.fetchSections(this.searched);
      if (!problem) return;
      this.limits[state] = before || this.batch;
      throw problem;
    },
    /* Returns the error, unless a later request has replaced this one. */
    async fetchSections(submitted) {
      const seq = (this.sequence = (this.sequence || 0) + 1);
      this.busy = true;
      try {
        const args = {
          query: this.query,
          states: this.filter ? [this.filter] : [],
          priorities: this.priorityApplies && this.priority ? [this.priority] : [],
          mode: this.mode,
          limits: this.limits,
        };
        const result = await this.api("list", args);
        if (seq !== this.sequence) return null;
        this.result = result;
        this.error = this.actionError;
        this.lastQuery = args.query;
        this.searched = submitted;
        history.replaceState(
          null,
          "",
          "?" +
            new URLSearchParams({
              q: args.query,
              state: this.filter,
              priority: this.priority,
              mode: this.mode,
            }),
        );
        return null;
      } catch (e) {
        return seq === this.sequence ? e : null;
      } finally {
        if (seq === this.sequence) this.busy = false;
      }
    },
    saveView() {
      const views = (this.$refs.sections || []).map((s) => [s.state, s.view()]);
      const pick = (key) => Object.fromEntries(views.map(([state, view]) => [state, view[key]]));
      const view = { limits: this.limits, opened: pick("open"), tops: pick("top"), page: window.scrollY };
      sessionStorage.setItem(VIEW_KEY, JSON.stringify({ address: location.search, view }));
    },
    /* The list as it was, when the reader comes back to the same address or reloads it. */
    savedView() {
      if (performance.getEntriesByType("navigation")[0]?.type === "navigate") return null;
      const saved = JSON.parse(sessionStorage.getItem(VIEW_KEY) || "null");
      return saved?.address === location.search ? saved.view : null;
    },
    restoreScroll(view) {
      for (const section of this.$refs.sections || []) section.scrollTo(view.tops[section.state] || 0);
      window.scrollTo(0, view.page);
    },
    setLevel(row, level) {
      const section = this.result.sections.find((s) => s.items.includes(row));
      if (section) section.low_count += (level === "low") - (row.priority === "low");
      row.priority = level;
    },
    /* Move the row at once, then save. A failed save restores the stored level. */
    async setPriority(row, select) {
      const level = select.value;
      const previous = row.priority;
      // After a mouse choice focus is not restored, so the select fades out with the row.
      const keepFocus = this.pointerPriority !== row.id;
      this.setLevel(row, level);
      this.actionError = this.notice = "";
      this.sequence = (this.sequence || 0) + 1; // Ignore lists requested before this change.
      if (keepFocus) this.$nextTick(() => this.keepPriorityFocus(row.id));
      const saved = await this.enqueue(() =>
        this.api("priority", { id: row.id, priority: level }),
      );
      if (saved) {
        await this.load();
      } else {
        this.setLevel(row, previous);
        this.actionError = this.error;
      }
      await this.$nextTick();
      if (keepFocus) this.keepPriorityFocus(row.id);
      if (!saved) return;
      const hidden = !!this.priority && this.priority !== level;
      const name = PRIORITIES.find((p) => p.value === level).label;
      this.notice = `${row.id} priority set to ${name}` + (hidden ? ", hidden by the filter" : "");
    },
    /* Moving or removing a row drops focus: return it to the select, or to the filter. */
    keepPriorityFocus(id) {
      const select = document.getElementById("td-priority-" + id);
      if (document.activeElement === document.body) (select || this.$refs.priorityFilter)?.focus();
    },
    async create() {
      this.busy = true;
      try {
        const data = await this.api("create", { title: this.title });
        this.busy = false;
        location.assign("/todos/" + data.id);
      } catch (e) {
        this.$refs.create.close();
        this.error = this.actionError = e.message;
        this.busy = false;
      }
    },
    async refresh() {
      if (document.hidden || this.busy) return;
      if (!this.todoid) {
        if (!this.query && !this.lastQuery) await this.load();
        return;
      }
      try {
        const latest = await this.api("show");
        if (this.error === this.pollError) this.error = "";
        this.pollError = "";
        if (!this.busy && latest.revision > this.todo.revision) {
          // Without a plan the editor is always open, so only `pending` tells of unsaved work.
          const planOpen = this.editingPlan && !!this.todo.plan;
          if (!this.pending.size && !this.editing && !planOpen) {
            this.todo = latest;
            this.initForm();
            this.remote = null;
          } else {
            this.remote = latest;
          }
        }
      } catch (e) {
        if (!this.error) this.error = this.pollError = e.message;
      }
    },
    initForm() {
      const plan = (!this.locked && this.todo.draft) || this.todo.plan || {};
      const tasks = (plan.tasks || []).map((t) => ({
        id: t.id || "",
        title: t.title || "",
        description: t.description || "",
        workflow_id: t.workflow_id || this.workflows[0] || "feature",
        status: t.status || "pending",
        approval_id: t.approval_id || "",
        specIdsText: (t.spec_ids || []).join(", "),
        acceptanceText: (t.acceptance || []).join("\n"),
        verificationText: (t.verification || []).join("\n"),
        notes: t.notes || "",
        subtasks: clone(t.subtasks || []),
      }));
      this.form = {
        problem: plan.problem || "",
        outcome: plan.outcome || "",
        notes: plan.notes || "",
        tasks,
        evidence: clone(plan.evidence || []).map((r) => ({ task_id: null, ...r })),
      };
      this.editingPlan = !this.todo.plan;
    },
    planData() {
      return {
        problem: this.form.problem,
        outcome: this.form.outcome,
        notes: this.form.notes || "",
        tasks: this.form.tasks.map((t) => ({
          id: t.id.trim(),
          title: t.title,
          description: t.description || "",
          workflow_id: t.workflow_id || this.workflows[0] || "feature",
          status: t.status || "pending",
          ...(t.status === "blocked" && t.approval_id?.trim()
            ? { approval_id: t.approval_id.trim() }
            : { approval_id: null }),
          spec_ids: parseIds(t.specIdsText),
          acceptance: linesOf(t.acceptanceText),
          verification: linesOf(t.verificationText),
          notes: t.notes || "",
          subtasks: (t.subtasks || []).map((s) => ({
            id: s.id.trim(),
            title: s.title,
            done: !!s.done,
          })),
        })),
        evidence: this.form.evidence.map((r) => ({
          path: r.path,
          caption: r.caption || "",
          ...(r.task_id ? { task_id: r.task_id } : {}),
          ...(r.step ? { step: r.step } : {}),
          ...(r.pin ? { pin: r.pin } : {}),
          ...(r.seconds !== undefined && r.seconds !== null ? { seconds: r.seconds } : {}),
        })),
      };
    },
    addTask() {
      const next = this.form.tasks.length + 1;
      let id = `${this.todo.id}-T${next}`;
      const used = new Set(this.form.tasks.map((t) => t.id));
      let n = next;
      while (used.has(id)) id = `${this.todo.id}-T${++n}`;
      this.form.tasks.push({
        id,
        title: "",
        description: "",
        workflow_id: this.workflows[0] || "feature",
        status: "pending",
        approval_id: "",
        specIdsText: "",
        acceptanceText: "",
        verificationText: "",
        notes: "",
        subtasks: [],
      });
      this.dirty("draft");
    },
    moveTask(from, to) {
      if (!this.form.tasks[from]) return;
      this.form.tasks.splice(to, 0, this.form.tasks.splice(from, 1)[0]);
      this.dirty("draft");
    },
    addSubtask(task) {
      const used = new Set(task.subtasks.map((s) => s.id));
      let n = task.subtasks.length + 1;
      let id = `${task.id}-S${n}`;
      while (used.has(id)) id = `${task.id}-S${++n}`;
      task.subtasks.push({ id, title: "", done: false });
      this.dirty("draft");
    },
    startEditPlan() {
      this.editingPlan = true;
    },
    cancelEditPlan() {
      this.initForm();
      this.editingPlan = false;
    },
    async publishPlan() {
      if (await this.act("publish", { plan: this.planData() })) this.editingPlan = false;
    },
    /* A rejected change re-renders nothing, so put the control back to the saved value. */
    async changeTaskStatus(task, select) {
      const status = select.value;
      if (!(await this.act("task_status", { task_id: task.id, status }))) select.value = task.status;
    },
    async toggleSubtask(sub, checkbox) {
      const done = checkbox.checked;
      if (!(await this.act("subtask_toggle", { subtask_id: sub.id, done }))) checkbox.checked = !done;
    },
    async reload() {
      this.todo = await this.api("show");
      try {
        const wfs = await this.api("workflows");
        if (Array.isArray(wfs) && wfs.length) this.workflows = wfs;
      } catch {
        // Keep built-in workflow defaults if read-only or unavailable
      }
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
      this.failed = null;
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
    flush() {
      return this.enqueue();
    },
    async back() {
      if (await this.flush()) {
        // A link opened in a new tab has the list as referrer but no page to go back to.
        const fromList = document.referrer.startsWith(location.origin + "/todos?");
        if (fromList && history.length > 1) history.back();
        else location.assign("/todos");
      }
    },
    act(action, args = {}) {
      return this.enqueue(async () => {
        const result = await this.api(action, args);
        this.commit(result);
        if (
          ["withdraw", "publish", "reopen", "complete"].includes(action) ||
          result.state === "completed"
        )
          this.initForm();
        if (this.locked) this.stop();
      });
    },
    openManualCopy(title, text) {
      this.manualCopyTitle = title;
      this.manualCopyText = text;
      this.$refs.manualCopy.showModal();
      this.$nextTick(() => {
        this.$refs.reference.focus();
        this.$refs.reference.select();
      });
    },
    async copyTask() {
      this.finishTitle();
      clearTimeout(this.copyTimer);
      this.copied = false;
      this.promptCopied = false;
      try {
        await navigator.clipboard.writeText(this.taskReference);
        this.copied = true;
        this.copyTimer = setTimeout(() => (this.copied = false), 2200);
      } catch {
        this.openManualCopy("Copy task", this.taskReference);
      }
    },
    async copyAgentPrompt() {
      this.finishTitle();
      clearTimeout(this.promptCopyTimer);
      this.copied = false;
      this.promptCopied = false;
      const text = this.agentPromptText;
      try {
        await navigator.clipboard.writeText(text);
        this.promptCopied = true;
        this.promptCopyTimer = setTimeout(() => (this.promptCopied = false), 2200);
      } catch {
        this.openManualCopy(this.promptButtonLabel, text);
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
    async loadLinkOptions() {
      if (this.readonly) return;
      try {
        this.options = await this.api("link_options");
      } catch (e) {
        this.error = e.message;
      }
    },
    async selectTab(tab) {
      this.tab = tab;
      if (tab === "Plan") await this.loadLinkOptions();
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
      this.form.evidence.push({ path: b.path, caption: this.altText(b), task_id: null });
      this.dirty("draft");
    },
    note() {
      const id = uid();
      this.todo.blocks.push({ id, text: "", path: "", annotations: [] });
      this.rawNotes = { ...this.rawNotes, [id]: true };
      this.dirty("edit");
      this.$nextTick(() =>
        document
          .getElementById("td-" + id)
          ?.querySelector("textarea")
          ?.focus(),
      );
    },
    move(from, to) {
      if (this.locked || !this.todo.blocks[from]) return;
      this.todo.blocks.splice(to, 0, this.todo.blocks.splice(from, 1)[0]);
      this.dirty("edit");
    },
    duplicate(i) {
      const source = this.todo.blocks[i];
      const id = uid();
      const alt = retargetPins(source.alt, source.id, id);
      this.todo.blocks.splice(i + 1, 0, { ...clone(source), id, alt });
      this.dirty("edit");
    },
    remove(i) {
      this.removal = this.todo.blocks[i];
      if (
        this.removal.path ||
        this.removal.text.trim() ||
        plainText(this.removal.alt) ||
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
    hasFiles(e) {
      return [...(e.dataTransfer?.types || [])].includes("Files");
    },
    dragEnter(e) {
      if (!this.canDrop || !this.hasFiles(e)) return;
      e.preventDefault();
      this.dragDepth += 1;
      this.dragging = true;
    },
    dragOver(e) {
      if (!this.canDrop || !this.hasFiles(e)) return;
      e.preventDefault();
      this.dragging = true;
    },
    dragLeave(e) {
      if (!this.dragging) return;
      this.dragDepth = Math.max(0, this.dragDepth - 1);
      if (this.dragDepth === 0) this.dragging = false;
    },
    paste(e) {
      if (!this.$refs.editor?.isOpen && this.todo && e.clipboardData.files.length && !this.locked) {
        e.preventDefault();
        this.importFiles(e.clipboardData.files);
      }
    },
    dropFiles(e) {
      this.dragDepth = 0;
      this.dragging = false;
      if (this.canDrop && e.dataTransfer?.files?.length) this.importFiles(e.dataTransfer.files);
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
