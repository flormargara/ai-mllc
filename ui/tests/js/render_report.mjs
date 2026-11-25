// Helper for test_notebook_report_template.py (not a test itself): parses a markdown
// report with the vendored `marked`, exactly as the page does, and prints the panel
// URL each of its images resolves to.
//
//   input (stdin, JSON):  { "text": "<markdown>", "artifact": { "path", "content_url" } }
//   output (stdout, JSON): { "html": "<marked output>", "images": [{ "alt", "src", "url" }] }

import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

import { installFakeDom } from "./fake_dom.mjs";

const require = createRequire(import.meta.url);
const STATIC = new URL("../../src/mllc_ui/static/", import.meta.url);

installFakeDom();
const marked = require(new URL("vendor/marked.js", STATIC).pathname);
const { imageUrl } = await import("../../src/mllc_ui/static/js/markdown_renderer.js");

const { text, artifact } = JSON.parse(readFileSync(0, "utf8"));
const html = marked.parse(text, { async: false, gfm: true });
const images = [...html.matchAll(/<img\b[^>]*>/g)].map(([tag]) => {
  const src = /\ssrc="([^"]*)"/.exec(tag)?.[1] ?? null;
  const alt = /\salt="([^"]*)"/.exec(tag)?.[1] ?? null;
  return { alt, src, url: imageUrl(artifact, src) };
});
process.stdout.write(JSON.stringify({ html, images }));
