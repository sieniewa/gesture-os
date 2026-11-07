// Turn dist-single/index.html into a body fragment for Claude Artifact publishing
// (the Artifact host supplies its own <!doctype>/<html>/<head>/<body> skeleton).
import { readFileSync, writeFileSync } from "node:fs";
const html = readFileSync(new URL("../dist-single/index.html", import.meta.url), "utf8");
const head = html.match(/<head>([\s\S]*?)<\/head>/)[1];
const body = html.match(/<body>([\s\S]*?)<\/body>/)[1];
const keep = head
  .replace(/<meta charset[^>]*>/i, "")
  .replace(/<meta name="viewport"[^>]*>/i, "");
writeFileSync(new URL("../dist-single/artifact.html", import.meta.url), keep.trim() + "\n" + body.trim() + "\n");
console.log("wrote dist-single/artifact.html");
