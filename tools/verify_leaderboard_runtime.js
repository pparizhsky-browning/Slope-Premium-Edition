const crypto = require('crypto');

const { chromium } = require('playwright');

const baseUrl = process.env.SLOPE_BASE_URL || 'http://127.0.0.1:8001/';
const timeoutMs = Number(process.env.SLOPE_VERIFY_TIMEOUT_MS || 90000);

function digest(buffer) {
  return crypto.createHash('sha1').update(buffer).digest('hex');
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function captureCanvasSignature(page) {
  const canvas = page.locator('#gameContainer canvas');
  await canvas.waitFor({ state: 'visible', timeout: timeoutMs });
  const shot = await canvas.screenshot();
  return digest(shot);
}

async function main() {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const bridgeLogs = [];
  const warnings = [];
  const networkHits = [];

  page.on('console', (msg) => {
    const text = msg.text();
    if (/\[(STATE|ACTION|SM|CC|LB)/.test(text)) {
      bridgeLogs.push(text);
    }
    if (msg.type() === 'warning' || /\[(ACTION✗|SM✗|CC✗)/.test(text) || /SendMessage/i.test(text)) {
      warnings.push(text);
    }
  });

  page.on('pageerror', (error) => {
    warnings.push('PAGEERROR ' + error.message);
  });

  page.on('requestfinished', (request) => {
    const url = request.url();
    if (/(leaderboard|highscores|scores|id\.net|playtomic)/i.test(url)) {
      networkHits.push('REQUEST ' + request.method() + ' ' + url);
    }
  });

  page.on('response', (response) => {
    const url = response.url();
    if (/(leaderboard|highscores|scores|id\.net|playtomic)/i.test(url)) {
      networkHits.push('RESPONSE ' + response.status() + ' ' + url);
    }
  });

  await page.goto(baseUrl, { waitUntil: 'domcontentloaded', timeout: timeoutMs });
  await page.waitForFunction(() => window.gameLoaded === true, null, { timeout: timeoutMs });
  await page.waitForTimeout(1200);

  const initialView = await page.evaluate(() => window.bridgeState && window.bridgeState.currentView);
  const beforeLeaderboard = await captureCanvasSignature(page);

  await page.locator('#btn-leaderboard').click();
  await page.waitForTimeout(2200);

  const afterLeaderboardView = await page.evaluate(() => window.bridgeState && window.bridgeState.currentView);
  const afterLeaderboard = await captureCanvasSignature(page);

  await page.reload({ waitUntil: 'domcontentloaded', timeout: timeoutMs });
  await page.waitForFunction(() => window.gameLoaded === true, null, { timeout: timeoutMs });
  await page.waitForTimeout(1200);

  const beforeReloadLeaderboard = await captureCanvasSignature(page);
  await page.locator('#btn-leaderboard').click();
  await page.waitForTimeout(2200);
  const afterReloadView = await page.evaluate(() => window.bridgeState && window.bridgeState.currentView);
  const afterReloadLeaderboard = await captureCanvasSignature(page);

  await page.reload({ waitUntil: 'domcontentloaded', timeout: timeoutMs });
  await page.waitForFunction(() => window.gameLoaded === true, null, { timeout: timeoutMs });
  await page.waitForTimeout(1200);

  await page.locator('.btn-primary').click();
  await page.waitForTimeout(1800);
  const afterPlayView = await page.evaluate(() => window.bridgeState && window.bridgeState.currentView);

  const summary = {
    baseUrl,
    initialView,
    afterLeaderboardView,
    afterReloadView,
    afterPlayView,
    leaderboardCanvasChanged: beforeLeaderboard !== afterLeaderboard,
    reloadLeaderboardCanvasChanged: beforeReloadLeaderboard !== afterReloadLeaderboard,
    bridgeLogs,
    warnings,
    networkHits,
  };

  console.log(JSON.stringify(summary, null, 2));

  const hasLeaderboardTraffic = networkHits.some((entry) => /(leaderboard|highscores|scores|id\.net|playtomic)/i.test(entry));
  const hasBridgeWarnings = warnings.some((entry) => /\[(ACTION✗|SM✗|CC✗)/.test(entry));

  await browser.close();

  if (afterLeaderboardView !== 'leaderboard') {
    throw new Error('bridge view did not transition to leaderboard on first click');
  }
  if (afterReloadView !== 'leaderboard') {
    throw new Error('bridge view did not transition to leaderboard after reload');
  }
  if (!summary.leaderboardCanvasChanged || !summary.reloadLeaderboardCanvasChanged) {
    throw new Error('canvas signature did not change after leaderboard action');
  }
  if (!hasLeaderboardTraffic) {
    throw new Error('no leaderboard-related network traffic was observed');
  }
  if (hasBridgeWarnings) {
    throw new Error('bridge warnings were observed during runtime verification');
  }
  if (afterPlayView !== 'in-run') {
    throw new Error('play action did not keep its in-run bridge transition');
  }
}

main().catch((error) => {
  console.error(error.stack || error.message || String(error));
  process.exitCode = 1;
});