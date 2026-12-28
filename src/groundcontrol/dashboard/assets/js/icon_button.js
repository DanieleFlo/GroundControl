/* Accessible icon-only button shared by the Todo and Project Flow components. */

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
