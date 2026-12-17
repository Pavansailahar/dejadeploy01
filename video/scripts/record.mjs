// Captures real footage of the locally running DéjàDeploy console (http://localhost:3000).
// Uses the system Microsoft Edge via playwright-core; records only the page viewport.
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.APP_URL || "http://localhost:3000";
const OUT = path.resolve("public/footage");
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ executablePath: EDGE, headless: true });

// 1) Crisp 2x stills of PR #412 with Memory OFF (used for zoom/pan shots).
{
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
  await ctx.addInitScript(() => localStorage.setItem("dejadeploy_memory_enabled", "false"));
  const page = await ctx.newPage();
  await page.goto(`${BASE}/pr/412`, { waitUntil: "networkidle" });
  await page.getByText("payments: increase DB_POOL_MAX to 200").waitFor();
  await page.mouse.move(1900, 1070);
  await page.waitForTimeout(800);
  await page.screenshot({ path: path.join(OUT, "pr412-memory-off.png") });
  // Hover state on the Analyze button so the CTA reads as "about to be clicked".
  await page.getByRole("button", { name: /Analyze \(Memory OFF\)/ }).hover();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, "pr412-analyze-hover.png") });
  await ctx.close();
}

await browser.close();
console.log("Footage written to", OUT, fs.readdirSync(OUT));
