// Run by test_match.py. Prints {check: "" if it passed, or what went wrong}
const {chromium} = require("playwright"), BASE = process.argv[2];
const must = (ok, why) => { if (!ok) throw new Error(why); };

(async () => {
  const browser = await chromium.launch(), out = {};
  // a matching question, ready to answer. tap("term", 0) taps the first one on the left, tap("def", 0) its right match
  async function open(how){
    const c = await browser.newContext({viewport: {width: 390, height: 844}, reducedMotion: "reduce", hasTouch: true}), p = await c.newPage(); p.setDefaultTimeout(8000);
    await c.route("**/*", r => r.request().url().startsWith(BASE) ? r.continue() : r.abort());
    await p.goto(BASE + "/terms.html");
    await p.evaluate(() => { localStorage["lev-start"] = "seen"; localStorage["leveraged-learn-v1"] = JSON.stringify({track: "ib", level: "intern", xp: 10, done: {}}); });
    await p.goto(BASE + "/learn.html"); await p.click("text=Later"); await p.waitForSelector(".daycard .btn");   // the notice to make an account
    await p.evaluate(() => { const u = DATA.find(u => u.lessons.some(l => l.questions.some(q => q.type === "match"))), l = u.lessons.find(l => l.questions.some(q => q.type === "match"));
      startLesson(u, l); L.queue = [{q: l.questions.find(q => q.type === "match"), tries: 0, order: [1, 2, 0, 3].filter(i => i < l.questions.find(q => q.type === "match").pairs.length)}]; renderQ(); });
    const n = await p.locator(".match .term").count(), words = await p.evaluate(() => L.queue[0].q.pairs);
    const find = (side, i) => p.locator(".match ." + side).filter({has: p.getByText(words[i][side === "term" ? 0 : 1], {exact: true})});
    const tap = async (side, i) => { const t = find(side, i); if (how === "keyboard") { await t.focus(); await p.keyboard.press("Enter"); } else await t.tap(); };
    const is = async (side, i) => { const t = find(side, i), c = await t.getAttribute("class"); return [/\bpaired\b/.test(c) ? "paired" : "", (await t.getAttribute("aria-pressed")) === "true" ? "picked" : ""].filter(Boolean).join(" "); };
    return {p, n, tap, is, label: (s, i) => find(s, i).getAttribute("aria-label"), ready: () => p.locator(".foot .btn").isEnabled()};
  }
  for (const how of ["touch", "keyboard"]) for (const [name, run] of Object.entries({
    async "tapping a matched item undoes the pair"(m){
      for (const side of ["term", "def"]) {
        const other = side === "term" ? "def" : "term";
        await m.tap("term", 0); must(await m.is("term", 0) === "picked", "the first tap shows as picked"); await m.tap("def", 0);
        must(await m.is("term", 0) === "paired" && await m.is("def", 0) === "paired", "both show as matched");
        await m.tap(side, 0); must(await m.is(side, 0) === "picked" && await m.is(other, 0) === "", side + " undoes the pair and stays picked");
        must(!/matched with/.test(await m.label(other, 0)), "the label still says matched");
        await m.tap(side, 0); must(await m.is(side, 0) === "", "a second tap lets go");
      }
    },
    async "tapping a different item pairs it again"(m){
      await m.tap("term", 0); await m.tap("def", 1); await m.tap("term", 0); await m.tap("def", 0);
      must(await m.is("def", 0) === "paired" && await m.is("def", 1) === "", "moved to the other definition");
      await m.tap("term", 1); await m.tap("def", 0);   // taking one that's in another pair
      must(await m.is("term", 0) === "" && await m.is("term", 1) === "paired", "taken from the first pair");
    },
    async "Check waits for every pair, and then nothing moves"(m){
      for (let i = 0; i < m.n; i++) { must(!await m.ready(), "Check is on too early"); await m.tap("term", i); await m.tap("def", i); }
      must(await m.ready(), "Check is off"); await m.tap("def", 0); must(!await m.ready(), "Check stays on with a pair undone");
      await m.tap("term", 0); must(await m.ready(), "Check is off after pairing again");
      await m.p.click(".foot .btn"); must(/done/.test(await m.p.getAttribute(".foot", "class")) && await m.p.locator(".verdict .gain").count() === 1, "marked right");
      must(await m.p.locator(".match .tile:enabled").count() === 0, "pieces can still be tapped after Check");
    }
  })) try { await run(await open(how)); out[how + ": " + name] = ""; } catch (e) { out[how + ": " + name] = e.message.slice(0, 400); }
  await browser.close(); console.log(JSON.stringify(out));
})();
