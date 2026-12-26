import { chromium } from "playwright-core";
import { pages, route } from "../src/data.ts";
import assert from "node:assert/strict";
import fs from "node:fs";
const base = process.env.BASE_PATH || "";
const browser = await chromium.launch({
	executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
});
try {
	const page = await browser.newPage({ reducedMotion: "reduce" });
	const errors = [];
	page.on("pageerror", (e) => errors.push(e.message));
	page.on("response", (r) => {
		if (r.status() >= 400) errors.push(r.url());
	});
	page.setDefaultTimeout(30000);
	const shots = process.env.SHOTS;
	if (shots) fs.mkdirSync(shots, { recursive: true });
	for (const i of pages.keys()) {
		const name = pages[i][0] || "intro";
		if (process.env.PAGES && !process.env.PAGES.split(",").includes(name))
			continue;
		await page.setViewportSize({ width: 1440, height: 1024 });
		await page.goto(
			(process.env.SITE_ORIGIN || "http://127.0.0.1:3000") + base + route(i),
			{ timeout: 60000 },
		);
		await page.evaluate(() => document.fonts.ready);
		if (await page.locator("canvas").count())
			await page.waitForFunction(
				() => document.querySelector("output").textContent.length > 1,
			);
		assert.ok(await page.locator("h1").isVisible());
		for (const link of await page
			.locator("a[href]")
			.evaluateAll((a) => a.map((x) => x.getAttribute("href")))) {
			if (link.startsWith("/")) {
				assert.ok(link.startsWith(base + "/"), link);
				assert.ok(
					fs.existsSync("dist" + link.slice(base.length) + "index.html"),
					link,
				);
			}
			if (link.startsWith("#"))
				assert.equal(await page.locator(link).count(), 1, link);
		}
		for (const width of [1440, 768, 375]) {
			await page.setViewportSize({ width, height: width === 375 ? 812 : 1024 });
			for (const dark of [false, true]) {
				if (dark) await page.locator("#theme").dispatchEvent("click");
				assert.equal(
					await page.evaluate(() => document.documentElement.scrollWidth),
					width,
					name + width,
				);
				if (
					shots &&
					((width === 1440 && !dark) ||
						([0, 3, 4].includes(i) && width !== 1440 && dark))
				) {
					await page.screenshot({
						path: shots + "/" + name + "-" + width + ".png",
						fullPage: true,
						animations: "disabled",
						timeout: 60000,
					});
				}
				if (dark) await page.locator("#theme").dispatchEvent("click");
			}
		}
		await page.click("#menu");
		assert.ok(await page.locator("nav").isVisible());
		await page.keyboard.press("Escape");
		await page.setViewportSize({ width: 1280, height: 900 });
		for (const button of await page
			.locator("main button[aria-pressed]")
			.all()) {
			await button.dispatchEvent("click");
			assert.equal(await button.getAttribute("aria-pressed"), "true");
		}
		if (i === 0) {
			await page.keyboard.press("Control+k");
			await page.fill("#query", "AnTT");
			assert.match(await page.innerText("#matches"), /proof assistant/);
			await page.keyboard.press("Escape");
			await page.click("main .term");
			assert.match(await page.innerText("#matches"), /Thread/);
			await page.fill("#query", "64-entry");
			await page.waitForSelector('#matches a[href*="tree-is-wrong"]');
			await page.keyboard.press("Escape");
			await page.focus("canvas:first-of-type");
			const before = await page.innerText("output");
			await page.keyboard.press("ArrowRight");
			assert.notEqual(await page.innerText("output"), before);
		}
		if (i === 3 || i === 5) {
			await page.focus("input[type=range]");
			await page.keyboard.press("Home");
			assert.equal(
				await page.inputValue("input[type=range]"),
				i === 3 ? "-55" : "0",
			);
		}
		if (i === 2) {
			for (const summary of await page.locator("summary").all()) {
				await summary.click();
				assert.match(
					await summary.evaluate((el) => el.parentElement.innerText),
					/TypeMismatch/,
				);
			}
		}
		if (i === 2) {
			await page.locator("main input").last().fill("2");
			assert.match(await page.innerText("#mutation"), /misses/);
		}
		if (i === 4) {
			await page.locator("main input").first().fill("0");
			assert.match(await page.innerText("#chunk"), /Final sum 0/);
			await page.locator("main input").first().fill("257");
			await page.locator("main input").last().fill("1");
			assert.match(await page.innerText("#chunk"), /\[256, 257\)/);
		}
		if (i === 5) {
			await page.locator("#blur").focus();
			await page.keyboard.press("ArrowLeft");
			assert.match(await page.innerText("main output"), /Column/);
			assert.match(await page.innerText("#round"), /→ 1/);
		}
		if (i === 8) {
			assert.match(await page.innerText("#entry"), /offset 1040/);
			await page.focus("#lane");
			await page.keyboard.press("ArrowRight");
			assert.match(await page.innerText("#entry"), /without writing/);
			await page.focus("#count");
			await page.keyboard.press("Home");
			assert.match(await page.innerText("#entry"), /outside the grid/);
		}
		if (i === 10) {
			await page.fill("#filter", "ABI");
			assert.ok(await page.locator('[data-word="ABI"]').isVisible());
		}
		console.log(name, errors);
	}
	assert.deepEqual(errors, []);
} finally {
	await browser.close();
}
