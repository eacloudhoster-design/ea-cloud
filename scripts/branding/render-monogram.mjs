// Run from the repository root, then run generate-website-icons.py.
import { readFile } from "node:fs/promises";
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
const dir = "artifacts/ea-cloud/public";
const mask = await readFile("scripts/branding/monogram.svg", "utf8");
const source = await readFile(`${dir}/ea-host-logo.png`);
const svg = mask.replace("ea-host-logo.png", "data:image/png;base64," + source.toString("base64"));
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium" });
try {
  const page = await browser.newPage({ viewport: { width: 1000, height: 560 } });
  await page.setContent('<body style="margin:0">' + svg);
  await page.screenshot({ omitBackground: true, path: `${dir}/ea-host-monogram.png` });
  await page.setViewportSize({ width: 1100, height: 1100 });
  await page.evaluate(() => {
    document.body.style.cssText = "margin:0;background:#080808;padding:270px 50px";
  });
  await page.screenshot({ path: `${dir}/ea-host-compact.png` });
} finally {
  await browser.close();
}
