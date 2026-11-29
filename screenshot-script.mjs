import { chromium } from 'playwright';
import fs from 'node:fs';

const BASE_URL = 'http://127.0.0.1:8000';
const OUT_DIR = './assets/screenshots';
const AUTH = {
  loginUrl: `${BASE_URL}/admin/login/`,
  username: 'admin',
  password: 'AdminPass123!',
};

fs.mkdirSync(OUT_DIR, { recursive: true });

async function login(page) {
  await page.goto(AUTH.loginUrl);
  await page.fill('#id_username', AUTH.username);
  await page.fill('#id_password', AUTH.password);
  await page.click('input[type="submit"]');
  await page.waitForURL(/\/admin\/?$/, { timeout: 15000 });
}

async function shoot(page, name) {
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${OUT_DIR}/${name}.png`, fullPage: true });
  console.log(`captured ${name}`);
}

async function main() {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1280, height: 960 },
    deviceScaleFactor: 2,
  });
  const page = await context.newPage();

  await login(page);

  // 1. Night theme, Persian (RTL) dashboard
  await shoot(page, '01-admin-dashboard-fa-night');

  // 2. Documents list (fa/night)
  await page.goto(`${BASE_URL}/admin/documents/document/`);
  await shoot(page, '02-documents-list-fa-night');

  // 3. Document change page with inline chunks
  await page.goto(`${BASE_URL}/admin/documents/document/`);
  const firstDoc = page.locator('table#result_list tbody tr th a').first();
  await firstDoc.click();
  await page.waitForLoadState('networkidle');
  await shoot(page, '03-document-chunks-inline-fa-night');

  // 4. Q&A console (fa/night)
  await page.goto(`${BASE_URL}/admin/qa/console/`);
  await shoot(page, '04-qa-console-fa-night');

  // 5. Switch to English + Day theme via the header switchers
  await page.selectOption('#gozare-lang-select', 'en');
  await page.waitForLoadState('networkidle');
  await page.selectOption('#gozare-theme-select', 'day');
  await page.waitForLoadState('networkidle');
  await page.goto(`${BASE_URL}/admin/`);
  await shoot(page, '05-admin-dashboard-en-day');

  // 6. Documents list (en/day)
  await page.goto(`${BASE_URL}/admin/documents/document/`);
  await shoot(page, '06-documents-list-en-day');

  // 7. Q&A history (read-only, en/day)
  await page.goto(`${BASE_URL}/admin/qa/answer/`);
  await shoot(page, '07-answers-history-en-day');

  // 8. Swagger API docs (en/day)
  await page.goto(`${BASE_URL}/api/docs/`);
  await page.waitForLoadState('networkidle');
  await shoot(page, '08-api-docs-swagger');

  // 9. Mobile viewport (375px) dashboard, fa/night — context is already authenticated
  const mobile = await context.newPage();
  await mobile.setViewportSize({ width: 375, height: 812 });
  await mobile.goto(`${BASE_URL}/admin/`);
  // Reset to fa/night for the mobile shot
  await mobile.selectOption('#gozare-lang-select', 'fa');
  await mobile.waitForLoadState('networkidle');
  await mobile.selectOption('#gozare-theme-select', 'night');
  await mobile.waitForLoadState('networkidle');
  await mobile.goto(`${BASE_URL}/admin/`);
  await mobile.screenshot({ path: `${OUT_DIR}/09-admin-dashboard-fa-night-375.png`, fullPage: true });
  console.log('captured 09-admin-dashboard-fa-night-375');

  await browser.close();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
