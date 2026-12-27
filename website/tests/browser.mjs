import { chromium } from "playwright-core";
import { reference, rev, repo, url, read } from "../src/snapshot.ts";
import { limit, prefix, stages } from "../src/math.ts";
import { pages, route, terms } from "../src/data.ts";
import assert from "node:assert/strict";
import fs from "node:fs";
const base = process.env.BASE_PATH || "";
const browser = await chromium.launch({
	executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
});
try {
	const page = await browser.newPage({ reducedMotion: "reduce" });
	const errors = [];
	const targets = new Set();
	const sources = new Map();
	function checkLink(href, label = "") {
		if (href.startsWith("/")) {
			assert.ok(href.startsWith(base + "/"), href);
			const [path, anchor] = href.slice(base.length).split("#");
			const html = fs.readFileSync("dist" + path + "index.html", "utf8");
			if (anchor) assert.ok(html.includes('id="' + anchor + '"'), href);
		}
		if (href.startsWith(repo + "/")) {
			if (/^[ECPRT]\d+$/.test(label)) assert.equal(href, reference(label));
			if (href === repo + "/tree/" + rev) return;
			const path = href.split("/" + rev + "/")[1];
			assert.ok(path, href);
			assert.equal(href, url(path));
			const [file, fragment] = path.replace("?plain=1", "").split("#");
			if (fragment && !targets.has(href)) {
				targets.add(href);
				if (!sources.has(file)) sources.set(file, read(file).split("\n"));
				const lines = sources.get(file);
				if (fragment.startsWith("L"))
					assert.ok(lines[Number(fragment.slice(1)) - 1], href);
				else
					assert.ok(
						lines.some(
							(l) =>
								l.startsWith("#") &&
								l
									.replace(/^#+ /, "")
									.toLowerCase()
									.replace(/[^a-z0-9 -]/g, "")
									.replaceAll(" ", "-") === fragment,
						),
						href,
					);
			}
		}
	}
	for (const [title, , href] of JSON.parse(
		fs.readFileSync("dist/search.json", "utf8"),
	))
		checkLink(href, title);
	page.on("console", (msg) => {
		if (msg.type() === "error") errors.push(msg.text());
	});
	await page.addInitScript(() => {
		window.shifts = 0;
		new PerformanceObserver((list) => {
			for (const item of list.getEntries())
				if (!item.hadRecentInput) window.shifts += item.value;
		}).observe({ type: "layout-shift", buffered: true });
	});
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
		for (const [href, label] of await page
			.locator("a[href]")
			.evaluateAll((nodes) =>
				nodes.map((a) => [a.getAttribute("href"), a.textContent.trim()]),
			)) {
			checkLink(href, label);
			if (href.startsWith("#"))
				assert.equal(await page.locator(href).count(), 1);
		}
		assert.deepEqual(
			await page
				.locator("nav a:not(.revision)")
				.evaluateAll((a) => a.map((x) => x.getAttribute("href"))),
			pages.map((_, j) => base + route(j)),
		);
		assert.equal(await page.locator("nav span").count(), 12);
		assert.equal(
			await page.innerText("nav [aria-current] span"),
			String(i + 1).padStart(2, "0"),
		);
		assert.deepEqual(
			await page
				.locator("footer a")
				.evaluateAll((a) => a.map((x) => x.getAttribute("href"))),
			[i - 1, i + 1].filter((j) => pages[j]).map((j) => base + route(j)),
		);
		for (const t of await page
			.locator("[data-term]")
			.evaluateAll((els) => els.map((e) => e.dataset.term)))
			assert.ok(
				terms.some(([name]) => t === name),
				t,
			);
		assert.equal(await page.locator(".katex-error").count(), 0);
		if ([1, 2, 3, 4, 5].includes(i))
			assert.ok(await page.locator(".katex math").count());
		assert.ok(
			await page.evaluate(() => window.shifts < 0.1),
			name + " layout shift",
		);
		for (const width of [1440, 768, 375]) {
			await page.setViewportSize({ width, height: width === 375 ? 812 : 1024 });
			for (const dark of [false, true]) {
				if (dark) await page.click("#theme");
				assert.equal(
					await page.getAttribute("html", "data-theme"),
					dark ? "dark" : "light",
				);
				assert.equal(
					await page
						.locator("#theme")
						.evaluate((el) => getComputedStyle(el).transitionDuration),
					"0s",
				);
				assert.equal(
					await page.evaluate(() => document.documentElement.scrollWidth),
					width,
					name + width,
				);
				if (
					shots &&
					((width === 1440 && !dark) ||
						([0, 1, 3, 4, 5, 8, 9].includes(i) && width !== 1440 && dark))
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
		if (i === 4) {
			await page.getByRole("button", { name: "Maximum" }).click();
			await page.locator("main input").last().fill("4294967167");
			assert.equal(
				await page.evaluate(() => document.documentElement.scrollWidth),
				375,
			);
			assert.match(await page.innerText("#chunk"), /1,099,511,595,008/);
		}
		if (i === 9) {
			await page.locator("#mode button").last().click();
			for (let j = 0; j < 5; j++) await page.click("#advance");
			assert.match(await page.innerText(".gate"), /Saved sum 5/);
			assert.equal(
				await page.evaluate(() => document.documentElement.scrollWidth),
				375,
			);
		}
		await page.click("#menu");
		assert.ok(await page.locator("nav").isVisible());
		await page.keyboard.press("Escape");
		assert.ok(await page.locator("#menu:focus-visible").count());
		await page.setViewportSize({ width: 1280, height: 900 });
		for (const button of await page
			.locator("main button[aria-pressed]")
			.all()) {
			await button.dispatchEvent("click");
			assert.equal(await button.getAttribute("aria-pressed"), "true");
		}
		if (i === 0) {
			for (const button of await page
				.locator("#pipeline")
				.locator("..")
				.locator("button")
				.all()) {
				await button.click();
				checkLink(await page.getAttribute("#pipeline a", "href"));
			}
		}
		if (i === 1) {
			for (const [j, reg] of ["%r1", "%rd4", "%rd11", "%rd2"].entries()) {
				await page.locator(".choices button").nth(j).click();
				assert.ok((await page.innerText("#mapping")).includes(reg));
				assert.equal(await page.locator("pre:has(.lit)").count(), 4);
			}
		}
		if (i === 3) {
			await page.getByRole("button", { name: "Stairs 558" }).click();
			assert.match(await page.innerText("#samples"), /2,507,690/);
			for (const [scene, color] of [
				["Stairs", "52 37 40"],
				["Town", "200 142 86"],
			]) {
				await page
					.getByRole("button", { name: scene, exact: true })
					.first()
					.click();
				await page.waitForFunction(
					(value) =>
						document.querySelector(".lens output").innerText.includes(value),
					color,
				);
			}
			await page
				.locator(".inspect canvas")
				.first()
				.click({ position: { x: 0, y: 0 } });
			assert.match(await page.innerText(".lens"), /0, 0/);
		}
		if (i === 6) {
			await page
				.getByRole("button", { name: "Sum launcher", exact: true })
				.click();
			assert.match(await page.innerText("figure section:visible"), /P22/);
		}
		if (i === 8) {
			assert.match(await page.innerText("#architecture"), /Derivation/);
			await page
				.getByRole("button", { name: "Compilation", exact: true })
				.click();
			assert.match(await page.innerText("#architecture"), /Device/);
		}
		if (i === 0) {
			await page.keyboard.press("Control+k");
			for (const [q, dest] of [
				["E166", reference("E166")],
				["P22", reference("P22")],
				["Future work", base + route(9)],
				["Barrier", base + route(9)],
			]) {
				await page.fill("#query", q);
				await page.waitForSelector(
					'#matches a:first-child[href="' + dest + '"]',
				);
			}
			await page.fill("#query", "AnTT");
			assert.match(await page.innerText("#matches"), /proof assistant/);
			await page.keyboard.press("Escape");
			const term = page.locator("main .term").first();
			const tip = page.getByRole("tooltip");
			const location = page.url();
			await term.evaluate((el) => el.scrollIntoView({ block: "center" }));
			await term.hover();
			assert.equal(await tip.innerText(), terms.find(([t]) => t === "Thread")[1]);
			const box = await tip.boundingBox();
			assert.ok(box.y + box.height <= (await term.boundingBox()).y);
			await page.mouse.move(0, 0);
			assert.equal(await tip.isVisible(), false);
			await term.focus();
			assert.ok(await tip.isVisible());
			await term.click();
			assert.equal(page.url(), location);
			assert.equal(await page.isVisible("dialog"), false);
			await page.keyboard.press("Escape");
			assert.equal(await tip.isVisible(), false);
			await page.click("#search");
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
			const operands = page.locator("main input");
			for (const [x, y, expected] of [
				["2", "21", /distinguishes/],
				["4294967295", "4294967295", /18446744065119617025/],
				["4294967296", "1", /whole numbers/],
				["0", "0", /misses/],
				["2", "2", /misses/],
			]) {
				await operands.first().fill(x);
				await operands.last().fill(y);
				assert.match(await page.innerText("#mutation"), expected);
			}
			assert.match(await page.innerText("#mutation"), /misses/);
		}
		if (i === 4) {
			const size = page.locator("main input").first();
			for (const bad of ["", "-1", "2.5", "1e9", String(limit + 1n)]) {
				await size.fill(bad);
				assert.equal(await page.innerText("#chunk"), "");
			}
			for (const n of [
				1n,
				255n,
				256n,
				257n,
				65536n,
				65537n,
				4294967297n,
				limit,
			]) {
				await size.fill(String(n));
				const plan = stages(n);
				assert.equal(await page.locator(".buffer").count(), plan.length);
				for (const [j, { count }] of plan.entries()) {
					await page.locator("#steps button").nth(j).click();
					const thread = page.locator("main input").last();
					await thread.fill(String(count));
					assert.match(await page.innerText("#chunk"), /Choose thread/);
					await thread.fill(String(count - 1n));
					assert.ok(
						(await page.innerText("#chunk")).includes(
							"Final sum " + prefix(n).toLocaleString("en-US"),
						),
					);
				}
			}
			await size.fill("0");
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
			assert.equal(await page.locator(".window span").count(), 25);
			const grid = await page
				.locator(".window")
				.evaluate((el) =>
					Array.from(el.children, (n) => [
						Number(n.firstChild.textContent),
						Number(n.lastChild.textContent.slice(1)),
					]),
				);
			for (let y = 0; y < 5; y++) {
				const row = grid.slice(y * 6, y * 6 + 6);
				assert.equal(
					row[5][0],
					row.slice(0, 5).reduce((total, [v, w]) => total + v * w, 0),
				);
				assert.equal(row[5][1], [1, 4, 6, 4, 1][y]);
			}
			await page.getByText("Round once", { exact: true }).click();
			assert.match(await page.innerText("#round"), /→ 0/);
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
		if (i === 9) {
			for (const [mode, order, match] of [
				[0, 0, /later launch/],
				[1, 0, /sum is 14/],
				[1, 1, /sum is 14/],
				[2, 0, /saved 5/],
				[2, 1, /Correct by chance/],
			]) {
				await page.locator("#mode button").nth(mode).click();
				await page.locator("#order button").nth(order).click();
				await page.focus("#advance");
				let waited = false;
				for (
					let n = 0;
					n < 8 && (await page.innerText("#advance")) !== "Replay";
					n++
				) {
					await page.keyboard.press("Enter");
					if (await page.locator('[data-state="Waiting"]').count()) {
						waited = true;
						if (shots && mode === 1 && !order) {
							await page
								.locator("figure")
								.evaluate((el) => el.scrollIntoView({ block: "center" }));
							await page
								.locator("figure")
								.screenshot({ path: shots + "/waiting.png" });
						}
					}
				}
				assert.equal(waited, mode === 1);
				assert.match(await page.innerText("#event"), match);
				await page.click("#restart");
				assert.match(await page.innerText("#progress"), /Step 0/);
			}
		}
		if (i === 7) {
			await page.getByRole("button", { name: "Proofs", exact: true }).click();
			assert.equal(
				await page.locator("[data-category=Tests]:visible").count(),
				0,
			);
			await page.getByRole("button", { name: "All", exact: true }).click();
			assert.ok(await page.locator("[data-category=Tests]:visible").count());
		}
		if (i === 11) {
			await page.fill("#filter", "ABI");
			assert.ok(await page.locator('[data-word="ABI"]').isVisible());
		}
		console.log(name, errors);
	}
	if (!process.env.PAGES) {
		await page.locator("nav a").nth(9).click();
		assert.equal(await page.getAttribute("body", "data-page"), "future-work");
		await page.locator("footer a").last().click();
		assert.equal(await page.getAttribute("body", "data-page"), "reproduce");
		await page.locator("footer a").first().click();
		assert.equal(await page.getAttribute("body", "data-page"), "future-work");
	}
	assert.deepEqual(errors, []);
} finally {
	await browser.close();
}
