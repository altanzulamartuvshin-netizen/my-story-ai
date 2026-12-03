/** Local fixture browser E2E. Not a live-AI acceptance. */
import pw from '/workspace/node_modules/playwright-core/index.js';
const { chromium } = pw;
import { spawn, execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import net from 'node:net';
import http from 'node:http';

const ROOT = new URL('..', import.meta.url).pathname;
const SHOT = join(ROOT, 'evidence/exec07');
const CHROME = '/opt/pw-browsers/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell';
mkdirSync(SHOT, { recursive: true });
mkdirSync('/workspace/screenshots', { recursive: true });

function port() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => resolve(p)); });
    s.on('error', reject);
  });
}
function waitHealth(base) {
  return new Promise((resolve, reject) => {
    let n = 0;
    const tick = () => {
      http.get(base + '/api/health', res => { res.resume(); if (res.statusCode === 200) resolve(); else retry(); }).on('error', retry);
    };
    const retry = () => { if (++n > 80) reject(new Error('server')); else setTimeout(tick, 100); };
    tick();
  });
}
const checks = [];
const errors = [];
const data = mkdtempSync(join(tmpdir(), 'story07-'));
const pnum = await port();
const base = `http://127.0.0.1:${pnum}`;
const env = { ...process.env, STORY_DATA_DIR: data, STORY_ENABLE_AI: '0', STORY_PAYMENT_SANDBOX: '1', STORY_BANK_INSTRUCTIONS: 'ЛОКАЛ ТУРШИЛТ. Бодит данс биш. DEMO-TEST 0000000000. Мөнгө бүү шилжүүл.', STORY_PREVIEW: '0', PYTHONDONTWRITEBYTECODE: '1' };
execFileSync('python3', ['-c', "import studio;studio.init();studio.create_user('pilot_admin','synthetic-admin-pass','admin')"], { cwd: ROOT, env });
execFileSync('python3', ['-c', 'from PIL import Image,ImageDraw;im=Image.new("RGB",(768,768),(220,210,190));d=ImageDraw.Draw(im);d.ellipse((180,80,588,488),fill=(70,50,45));d.ellipse((215,135,553,470),fill=(220,170,120));d.ellipse((320,270,350,300),fill=(20,20,20));d.ellipse((420,270,450,300),fill=(20,20,20));d.rounded_rectangle((210,470,560,740),radius=40,fill=(40,110,120));im.save("/tmp/story07-ref.png")'], { cwd: ROOT });
const child = spawn('python3', ['studio.py', '--port', String(pnum)], { cwd: ROOT, env, stdio: ['ignore', 'pipe', 'pipe'] });
let log = '';
child.stdout.on('data', d => { log += d; });
child.stderr.on('data', d => { log += d; });
const browser = await chromium.launch({ executablePath: CHROME, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
try {
  await waitHealth(base);
  checks.push('HTTP health PASS');
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true });
  const page = await ctx.newPage();
  const signIn = async (user, pass) => {
    if (await page.locator('#logout').isVisible()) {
      await page.locator('#logout').click();
      await page.waitForFunction(() => location.hash.includes('home'));
    }
    await page.goto(base + '/#/login');
    await page.locator('#username').waitFor();
    await page.locator('#username').fill(user);
    await page.locator('#password').fill(pass);
    await page.getByRole('button', { name: 'Нэвтрэх', exact: true }).click();
    await page.waitForFunction(isAdmin => location.hash.includes(isAdmin ? 'admin' : 'create'), user === 'pilot_admin');
  };
  page.on('pageerror', e => errors.push(String(e)));
  page.on('dialog', d => d.accept());
  await page.goto(base + '/#/home');
  await page.getByRole('heading', { name: 'Миний хүүхэд, миний үлгэр.' }).waitFor();
  await page.screenshot({ path: join(SHOT, 'home-desktop.png'), fullPage: true });
  await page.screenshot({ path: '/workspace/screenshots/home-desktop.png', fullPage: true });
  checks.push('Home renders PASS');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(200);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  if (!overflow) throw new Error('mobile overflow ' + await page.evaluate(() => document.documentElement.scrollWidth));
  await page.screenshot({ path: join(SHOT, 'home-mobile.png'), fullPage: true });
  await page.screenshot({ path: '/workspace/screenshots/home-mobile.png', fullPage: true });
  checks.push('Mobile home no horizontal overflow PASS');
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto(base + '/#/login');
  await page.locator('#username').waitFor();
  await page.locator('#username').fill('pilot_user');
  await page.locator('#password').fill('synthetic-user-pass');
  await page.getByRole('button', { name: 'Бүртгүүлэх', exact: true }).click();
  await page.locator('#nickname').waitFor();
  checks.push('Browser signup PASS');
  await page.locator('#subjectType').selectOption('synthetic');
  await page.locator('#profileMode').selectOption('photo');
  await page.locator('#nickname').fill('Туяа');
  await page.locator('#ageMonths').fill('48');
  await page.locator('#goal').fill('тусламж хүсэх');
  await page.locator('#consent').check();
  await page.locator('#localConsent').check();
  await page.getByRole('button', { name: 'Мэдээлэл хадгалах' }).click();
  await page.locator('#photoFiles').waitFor();
  await page.locator('#singleChild').check();
  await page.locator('#photoFiles').setInputFiles('/tmp/story07-ref.png');
  await page.getByRole('button', { name: 'Зураг оруулах' }).click();
  await page.locator('#photoList img').waitFor();
  await page.getByText('BLOCKED').first().waitFor();
  checks.push('Synthetic photo upload stored, AI order blocked PASS');
  await page.locator('#subjectType').selectOption('synthetic');
  await page.locator('#profileMode').selectOption('description');
  await page.locator('#nickname').fill('Наран');
  await page.locator('#ageMonths').fill('36');
  await page.locator('#consent').check();
  await page.locator('#localConsent').check();
  await page.getByRole('button', { name: 'Мэдээлэл хадгалах' }).click();
  await page.locator('#generateIdeas').waitFor();
  await page.locator('#generateIdeas').click();
  await page.getByRole('button', { name: 'Энэ санааг сонгох' }).first().waitFor();
  if (await page.getByRole('button', { name: 'Энэ санааг сонгох' }).count() !== 3) throw new Error('expected 3 ideas');
  checks.push('Three template ideas PASS');
  await page.getByRole('button', { name: 'Энэ санааг сонгох' }).first().click();
  await page.getByRole('button', { name: 'Сонгох B', exact: true }).waitFor({ timeout: 60000 });
  const imgs = page.locator('img[src*="/asset/style"]');
  if (await imgs.count() !== 3) throw new Error('styles ' + await imgs.count());
  await page.screenshot({ path: join(SHOT, 'styles.png'), fullPage: true });
  checks.push('Three fixture style previews PASS');
  await page.getByRole('button', { name: 'Сонгох B', exact: true }).click();
  await page.getByRole('button', { name: 'Мастер дүр ба загварыг батлах' }).waitFor({ timeout: 60000 });
  await page.getByRole('button', { name: 'Мастер дүр ба загварыг батлах' }).click();
  await page.getByRole('button', { name: 'Sandbox нэхэмжлэх' }).waitFor();
  if (await page.getByRole('button', { name: 'Sandbox батлах' }).count()) throw new Error('customer can see settle');
  if (await page.getByRole('button', { name: 'Банк батлах' }).count()) throw new Error('customer can see bank settle');
  await page.getByRole('button', { name: 'Sandbox нэхэмжлэх' }).click();
  await page.getByText(/SANDBOX/).waitFor();
  checks.push('Customer invoice without self-settle PASS');
  const oid = await page.locator('[data-order]').getAttribute('data-order');
  await signIn('pilot_admin', 'synthetic-admin-pass');
  await page.getByRole('heading', { name: 'Админ' }).waitFor();
  await page.screenshot({ path: join(SHOT, 'admin.png'), fullPage: true });
  await page.screenshot({ path: '/workspace/screenshots/admin.png', fullPage: true });
  await page.getByRole('button', { name: 'Sandbox батлах' }).first().click();
  await page.getByText('SANDBOX_PAID').first().waitFor({ timeout: 15000 });
  checks.push('Admin sandbox attestation PASS');
  await signIn('pilot_user', 'synthetic-user-pass');
  await page.locator('#nickname').waitFor();
  await page.goto(base + '/#/orders/' + oid);
  await page.getByRole('button', { name: '10 хуудаст ном бүтээх' }).waitFor();
  await page.getByRole('button', { name: '10 хуудаст ном бүтээх' }).click();
  await page.getByText('BOOK_REVIEW').waitFor({ timeout: 90000 });
  const early = await ctx.request.get(base + '/api/orders/' + oid + '/asset/book');
  if (early.status() !== 403) throw new Error('book leaked before review ' + early.status());
  checks.push('Unpaid-gate already passed and review gate holds book PASS');
  await signIn('pilot_admin', 'synthetic-admin-pass');
  await page.getByRole('heading', { name: 'Админ' }).waitFor();
  await page.getByRole('button', { name: 'Техникийн fixture ном гаргах' }).click();
  await page.getByText('READY').first().waitFor({ timeout: 20000 });
  await signIn('pilot_user', 'synthetic-user-pass');
  await page.goto(base + '/#/library');
  await page.locator('a[href*="/asset/book"]').waitFor();
  const pdf = await ctx.request.get(base + '/api/orders/' + oid + '/asset/book');
  if (!pdf.ok() || (await pdf.body()).length < 1000) throw new Error('pdf missing');
  checks.push('Private library download PASS');
  await page.goto(base + '/#/orders/' + oid);
  await page.getByPlaceholder('Буцаалтын шалтгаан').fill('fixture буцаалт');
  await page.getByRole('button', { name: 'Буцаалт хүсэх' }).click();
  await page.getByText('REFUND_REQUESTED').waitFor();
  await signIn('pilot_admin', 'synthetic-admin-pass');
  await page.getByRole('button', { name: 'Буцаалт бүртгэх' }).click();
  await page.getByText('REFUNDED').first().waitFor();
  checks.push('Refund record PASS');
  await signIn('pilot_user', 'synthetic-user-pass');
  const denied = await ctx.request.get(base + '/api/orders/' + oid + '/asset/book');
  if (denied.status() !== 403) throw new Error('refunded book still open ' + denied.status());
  checks.push('Refund revokes download PASS');
  const other = await browser.newContext();
  const op = await other.newPage();
  op.on('pageerror', e => errors.push('other ' + e));
  await op.goto(base + '/#/login');
  await op.locator('#username').fill('other_user');
  await op.locator('#password').fill('synthetic-other-pass');
  await op.getByRole('button', { name: 'Бүртгүүлэх', exact: true }).click();
  await op.locator('#nickname').waitFor();
  const iso = await other.request.get(base + '/api/orders/' + oid);
  const isoBook = await other.request.get(base + '/api/orders/' + oid + '/asset/book');
  if (iso.status() !== 403 || isoBook.status() !== 403) throw new Error('isolation ' + iso.status() + ' ' + isoBook.status());
  checks.push('Second user isolation PASS');
  await other.close();
  await signIn('pilot_user', 'synthetic-user-pass');
  await page.goto(base + '/#/profile');
  const wiped = Promise.all([
    page.waitForResponse(r => r.url().includes('withdraw-consent') && r.ok()),
    page.waitForResponse(r => r.url().includes('withdraw-consent') && r.ok())
  ]);
  await page.getByRole('button', { name: 'Бүх хүүхдийн мэдээллийг устгах' }).click();
  await wiped;
  await page.goto(base + '/#/children');
  await page.getByText('Одоогоор бүртгэл алга').waitFor({ timeout: 15000 });
  checks.push('Consent withdrawal from the site PASS');
  if (errors.length) throw new Error(errors.join('\n'));
  checks.push('No browser JS exceptions PASS');
  const out = { status: 'LOCAL_FIXTURE_E2E_PASS', live_ai: 'NOT_RUN', checks };
  writeFileSync(join(SHOT, 'BROWSER_RESULTS.json'), JSON.stringify(out, null, 2));
  console.log(checks.join('\n'));
} catch (err) {
  checks.push('FAIL ' + err.message);
  writeFileSync(join(SHOT, 'BROWSER_RESULTS.json'), JSON.stringify({ status: 'FAIL', checks, errors, log: log.slice(-2000) }, null, 2));
  try { const pages = browser.contexts().flatMap(c => c.pages()); if (pages[0]) await pages[0].screenshot({ path: join(SHOT, 'failure.png'), fullPage: true }); } catch {}
  console.error(err);
  process.exitCode = 1;
} finally {
  await browser.close();
  child.kill('SIGTERM');
  rmSync(data, { recursive: true, force: true });
}
if (process.exitCode) process.exit(process.exitCode);
