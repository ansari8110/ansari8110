// Takes a fresh screenshot of every live site listed in live-sites.json.
// Runs weekly in GitHub Actions (see .github/workflows/screenshots.yml).
import { chromium } from "playwright";
import { readFile, mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const sites = JSON.parse(await readFile(path.join(root, "live-sites.json"), "utf8"));
const outDir = path.join(root, "assets", "screens");
await mkdir(outDir, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
let failed = 0;
for (const [name, { url }] of Object.entries(sites)) {
  try {
    await page.goto(url, { waitUntil: "networkidle", timeout: 45_000 });
    await page.waitForTimeout(2500); // let intro animations settle
    await page.screenshot({ path: path.join(outDir, `${name}.jpg`), type: "jpeg", quality: 75 });
    console.log(`ok   ${name}`);
  } catch (err) {
    failed++;
    console.log(`fail ${name}: ${err.message}`); // keep the previous screenshot
  }
}
await browser.close();
if (failed === Object.keys(sites).length) process.exit(1);
