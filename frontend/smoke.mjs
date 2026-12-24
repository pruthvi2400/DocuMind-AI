import { chromium } from "playwright-core";
import { strict as assert } from "node:assert";
import { join } from "node:path";
import { tmpdir } from "node:os";

const browser = await chromium.launch({ channel: "msedge", headless: true });
try {
  const page = await browser.newPage({
    viewport: { width: 1360, height: 850 },
  });
  page.setDefaultTimeout(90000);
  page.on("pageerror", (error) => console.error(error.message));
  await page.goto("http://127.0.0.1:18945/app/");
  await page
    .getByText("Opening library", { exact: false })
    .waitFor({ state: "hidden" });
  await page.screenshot({ path: join(tmpdir(), "dm-desktop.png") });
  await page.getByText("Try a sample PDF").click();
  const question = "What is the maximum upload size?";
  await page.getByText(question).click();
  await page.locator("article details").first().waitFor();
  console.log(await page.locator("article").innerText());
  assert.match(await page.locator("article").textContent(), /10 MiB/);
  assert.match(
    await page.locator("article summary").first().innerText(),
    /Page 1/,
  );
  const nextRequest = page.waitForRequest((r) => r.url().endsWith("/chat"));
  await page.getByLabel("Question", {exact: true}).fill("Does that limit apply per PDF?");
  await page.getByLabel("Send question").click();
  const follow = (await nextRequest).postDataJSON();
  assert.equal(follow.history.length, 1);
  assert.equal(follow.history[0].question, question);
  assert.equal(follow.history[0].document_id, follow.document_id);
  await page.locator("article").nth(1).waitFor();
  console.log("Follow-up:", await page.locator("article").nth(1).innerText());
  await page.getByLabel("New chat").click();
  assert.equal(await page.locator("article").count(), 0);
  await page.reload();
  await page.getByText(question).waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByText("Where are text and vectors stored?").click();
  await page.locator("article details").first().waitFor();
  console.log(await page.locator("article").innerText());
  assert.match(await page.locator("article").textContent(), /ChromaDB/);
  assert.match(
    await page.locator("article summary").first().innerText(),
    /Page 2/,
  );
  await page.locator("summary").first().click();
  await page.screenshot({ path: join(tmpdir(), "dm-mobile.png") });
  assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  page.on("dialog", (dialog) => dialog.accept());
  await page.getByLabel("Remove document").click();
  await page.getByText("Try a sample PDF").waitFor();
  await page
    .locator("input[type=file]")
    .setInputFiles("public/Quick guide.pdf");
  await page.getByText(question).waitFor();
  await page.getByLabel("Open library").click();
  await page.locator("nav .selected").waitFor();
  console.log(
    "Edge upload, sample, query, source, reload, deletion, mobile layout passed",
  );
} finally {
  await browser.close();
}
