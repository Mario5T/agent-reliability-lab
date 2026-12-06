// Copies the study's own outputs from ../docs into public/ so the site serves them:
// the offline results explorer and the SVG figures. Runs before `dev` and `build`.
import { cpSync, existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const site = join(dirname(fileURLToPath(import.meta.url)), "..");
const docs = join(site, "..", "docs");
const model = "ollama_qwen2.5_7b";

const copies = [
  [join(docs, `explorer_${model}.html`), join(site, "public", "explorer", "index.html")],
  [join(docs, "figures", `results_${model}`), join(site, "public", "figures")],
];

for (const [from, to] of copies) {
  if (!existsSync(from)) {
    console.error(`missing ${from}: run the study report first (see README)`);
    process.exit(1);
  }
  mkdirSync(dirname(to), { recursive: true });
  cpSync(from, to, { recursive: true });
  console.log(`copied ${from.replace(site + "/..", "")}`);
}
