/* Button of one catalog kind (S064). The catalog comes from Python; `actions.py` makes the same button in NiceGUI. */

export const ActionButton = {
  props: {
    kind: { type: String, required: true },
    label: String,
    iconOnly: Boolean,
    /* Shows a check mark while a copy is confirmed. */
    done: Boolean,
    /* Copies of an agent prompt show the icon of that prompt. */
    promptIcon: String,
  },
  computed: {
    action() {
      return window.GC_ACTIONS[this.kind];
    },
    text() {
      return this.label || this.action.label;
    },
    icon() {
      return this.done ? "check" : this.promptIcon || this.action.icon;
    },
  },
  template: `<button type="button" class="gc-action" :class="['gc-action-' + action.role, {'gc-action-compact': iconOnly}]"
    :aria-label="iconOnly ? text : null" :title="iconOnly ? text : null">
    <span class="material-icons" aria-hidden="true">{{icon}}</span>
    <span v-if="!iconOnly">{{text}}</span>
  </button>`,
};
