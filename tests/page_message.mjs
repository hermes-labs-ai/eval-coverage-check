/** Submit local files to browser/app.mjs and print the message the page shows.
 *
 * Usage: node page_message.mjs roster.json scorer log.json [after.json]
 * A small stand-in for the document runs the page's own code without a browser.
 */
import { readFile } from "node:fs/promises";

const [roster, scorer, log, after] = process.argv.slice(2);
const nodes = new Map();
function element() {
  return {
    listeners: {}, dataset: {}, style: {}, files: [], options: [], children: [],
    hidden: true, disabled: true, checked: false, value: "", textContent: "",
    elements: new Proxy({}, { get: (known, name) => known[name] ??= element() }),
    classList: { toggle() {} },
    addEventListener(name, handler) { this.listeners[name] = handler; },
    append(...items) { this.children.push(...items); },
    replaceChildren(...items) { this.children = items; this.textContent = ""; },
    focus() {}, scrollIntoView() {}, reset() {},
  };
}
function get(id) {
  if (!nodes.has(id)) nodes.set(id, element());
  return nodes.get(id);
}
globalThis.document = { getElementById: get, createElement: element };
globalThis.window = { addEventListener() {} };
globalThis.location = { hash: "", pathname: "/", search: "" };

await import("../browser/app.mjs");
const file = async path => new Blob([await readFile(path)]);
get("log-file").files = [await file(log)];
get("roster-file").files = [await file(roster)];
get("scorer").value = scorer;
if (after) {
  get("paired").checked = true;
  get("after-file").files = [await file(after)];
}
get("check-form").listeners.submit({ preventDefault() {} });
while (get("check").disabled) await new Promise(resolve => setTimeout(resolve, 5));
if (!get("input-error").hidden) console.log(get("input-error").textContent);
else if (!get("result").hidden) console.log("RESULT " + get("result-title").textContent);
else throw new Error("The page showed neither a result nor an error.");
