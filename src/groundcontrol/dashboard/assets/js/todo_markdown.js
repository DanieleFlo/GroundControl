/* Safe HTML-escaped client-side Markdown renderer for Todo text notes. */

const escapeHtml = (text) =>
  String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

/* The URL comes from text that is already escaped. */
const safeUrl = (escaped) => (/^(https?:|mailto:|\/|#)/i.test(escaped) ? escaped : "");

const PIN_LINK = /^#pin-([\w-]+)-(\d+)$/;

/* The reference is unique in a Todo because block IDs are. The CLI returns the same text with each pin. */
export const pinReference = (blockId, number) => `[Pin ${number}](#pin-${blockId}-${number})`;

/* A duplicated image keeps its description, so its references must follow the copy. */
export const retargetPins = (source, fromId, toId) =>
  String(source || "").replaceAll(`](#pin-${fromId}-`, `](#pin-${toId}-`);

/* Readable text for places that cannot show markup, such as an image alternative text. */
export const plainText = (source) =>
  String(source || "")
    .replace(/\[([^\]]+)\]\([^)\s]+\)/g, "$1")
    .replace(/^\s*(?:#{1,6}|>|[-*+])\s+/gm, "")
    .replace(/\*\*|__|~~|`/g, "")
    .replace(/\s+/g, " ")
    .trim();

const renderPin = (label, blockId, number, pinExists) => {
  const dot = `<span class="td-pin-dot" aria-hidden="true">${number}</span>`;
  if (!pinExists(blockId, Number(number)))
    return `<span class="td-pin-ref is-missing" title="This pin is no longer on the image">${dot}${label} (missing)</span>`;
  return `<a class="td-pin-ref" href="#pin-${blockId}-${number}" data-pin-block="${blockId}" data-pin-number="${number}">${dot}${label}</a>`;
};

/* As in CommonMark, marks next to a space and underscores inside a word are plain text. */
const renderEmphasis = (text) =>
  text
    .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(?<![\p{L}\p{N}_])__([^_\n]+)__(?![\p{L}\p{N}_])/gu, "<strong>$1</strong>")
    .replace(/~~([^~\n]+)~~/g, "<del>$1</del>")
    .replace(/(?<!\*)\*(?![\s*])([^*\n]+)(?<!\s)\*/g, "<em>$1</em>")
    .replace(/(?<![\p{L}\p{N}_])_(?![\s_])([^_\n]+)(?<!\s)_(?![\p{L}\p{N}_])/gu, "<em>$1</em>");

const renderInline = (raw, pinExists) => {
  const codes = [];
  const protect = (html) => {
    codes.push(html);
    return `\u0000CODE${codes.length - 1}\u0000`;
  };
  let text = escapeHtml(raw).replace(/`([^`\n]+)`/g, (_, code) =>
    protect(`<code>${code}</code>`),
  );
  text = text.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (match, label, url) => {
    const pin = url.match(PIN_LINK);
    if (pin) return protect(renderPin(label, pin[1], pin[2], pinExists));
    const href = safeUrl(url);
    if (!href) return label;
    const external = /^https?:/i.test(href) ? ' target="_blank" rel="noopener noreferrer"' : "";
    return protect(`<a href="${href}"${external}>${renderEmphasis(label)}</a>`);
  });
  // A protected link may hold protected code in its label.
  const restore = (html) =>
    html.replace(/\u0000CODE(\d+)\u0000/g, (_, index) => restore(codes[Number(index)]));
  return restore(renderEmphasis(text));
};

const splitRow = (line) =>
  line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((cell) => cell.trim());

const isTableSeparator = (line) =>
  /^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$/.test(line);

export function renderMarkdown(source, pinExists = () => true) {
  const inline = (raw) => renderInline(raw, pinExists);
  const lines = String(source || "")
    .replace(/\r\n?/g, "\n")
    .split("\n");
  const out = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Fenced code blocks
    const fence = line.match(/^```([\w-]*)\s*$/);
    if (fence) {
      const lang = fence[1] ? ` class="language-${escapeHtml(fence[1])}"` : "";
      const codeLines = [];
      i++;
      while (i < lines.length && !/^```\s*$/.test(lines[i])) {
        codeLines.push(lines[i]);
        i++;
      }
      if (i < lines.length) i++;
      out.push(`<pre><code${lang}>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
      continue;
    }

    // Blank line
    if (!line.trim()) {
      i++;
      continue;
    }

    // Horizontal rule
    if (/^\s*([-*_])(?:\s*\1){2,}\s*$/.test(line)) {
      out.push("<hr>");
      i++;
      continue;
    }

    // Headings
    const heading = line.match(/^(#{1,6})\s+(.+)$/);
    if (heading) {
      const level = heading[1].length;
      out.push(`<h${level}>${inline(heading[2])}</h${level}>`);
      i++;
      continue;
    }

    // Pipe tables
    if (line.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      const headers = splitRow(line);
      i += 2;
      const bodyRows = [];
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
        bodyRows.push(splitRow(lines[i]));
        i++;
      }
      const thead = `<thead><tr>${headers.map((h) => `<th>${inline(h)}</th>`).join("")}</tr></thead>`;
      const tbody = bodyRows
        .map(
          (row) =>
            `<tr>${headers.map((_, idx) => `<td>${inline(row[idx] || "")}</td>`).join("")}</tr>`,
        )
        .join("");
      out.push(`<table>${thead}<tbody>${tbody}</tbody></table>`);
      continue;
    }

    // Blockquotes
    if (/^\s*>\s?/.test(line)) {
      const quoteLines = [];
      while (i < lines.length && /^\s*>\s?/.test(lines[i])) {
        quoteLines.push(lines[i].replace(/^\s*>\s?/, ""));
        i++;
      }
      out.push(`<blockquote>${renderMarkdown(quoteLines.join("\n"), pinExists)}</blockquote>`);
      continue;
    }

    // Unordered & checklist lists
    if (/^\s*[-*+]\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
        const content = lines[i].replace(/^\s*[-*+]\s+/, "");
        const check = content.match(/^\[( |x|X)\]\s+(.*)$/);
        if (check) {
          const checked = check[1].toLowerCase() === "x" ? " checked" : "";
          items.push(
            `<li class="td-md-check"><input type="checkbox" disabled${checked}> <span>${inline(check[2])}</span></li>`,
          );
        } else {
          items.push(`<li>${inline(content)}</li>`);
        }
        i++;
      }
      out.push(`<ul>${items.join("")}</ul>`);
      continue;
    }

    // Ordered lists, written as "1." or "1)"
    const ordered = line.match(/^\s*(\d+)[.)]\s+/);
    if (ordered) {
      const items = [];
      while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) {
        items.push(`<li>${inline(lines[i].replace(/^\s*\d+[.)]\s+/, ""))}</li>`);
        i++;
      }
      const start = Number(ordered[1]) === 1 ? "" : ` start="${Number(ordered[1])}"`;
      out.push(`<ol${start}>${items.join("")}</ol>`);
      continue;
    }

    // Paragraphs
    const para = [line];
    i++;
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(?:```|#{1,6}\s|\s*>\s?|\s*[-*+]\s+|\s*\d+[.)]\s+|\s*([-*_])(?:\s*\1){2,}\s*$)/.test(
        lines[i],
      ) &&
      !(lines[i].includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
    ) {
      para.push(lines[i]);
      i++;
    }
    out.push(`<p>${para.map(inline).join("<br>")}</p>`);
  }

  return out.join("\n");
}
