/* True when less than one screen of rows is left below: the moment to load the next batch. */
export function nearEnd(element) {
  return element.scrollHeight - element.scrollTop - element.clientHeight <= element.clientHeight;
}
