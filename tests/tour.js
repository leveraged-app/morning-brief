// Run by test_tour.py. Prints {check: "" if it passed, or what went wrong}
const {chromium} = require("playwright"), BASE = process.argv[2], TOKEN = "sb-dhgkaxebqwqoqdjmrkqi-auth-token", LEARN = "leveraged-learn-v1";
const b64 = o => Buffer.from(JSON.stringify(o)).toString("base64url"), sleep = ms => new Promise(r => setTimeout(r, ms));
function session(id){
  const exp = Math.floor(Date.now() / 1000) + 3600, user = {id, aud: "authenticated", email: id + "@example.com", user_metadata: {}, app_metadata: {}};
  return {access_token: b64({alg: "HS256"}) + "." + b64({sub: id, exp}) + ".x", token_type: "bearer", expires_in: 3600, expires_at: exp, refresh_token: "r", user};
}
const must = (ok, why) => { if (!ok) throw new Error(why); };
const gone = p => p.evaluate(() => !document.querySelector(".lv-tour") && !document.documentElement.classList.contains("touring"));
const A = "aaaa", B = "bbbb", ready = {track: "ib", level: "intern"};

const checks = {
  // (the real thing, from the last set-up question to the first lesson)
  async "no lesson opens until they tap the button"(open){
    const p = await open("/start.html", {signed: A, unfinished: true, store: {"lev-setup": {uid: A, step: "club", name: "Jo", terms: "2027-01-01", aim: "ib", level: "intern"}}});
    await p.click("text=Skip for now");
    for (const page of ["index", "network", "archive"]) {
      await p.waitForURL("**/" + page + ".html"); await p.waitForSelector(".lv-tour[open]");
      must(!await p.$(".q"), "a lesson is open on " + page); await p.click(".lv-tour .btn");
    }
    await p.waitForURL("**/learn.html"); await p.waitForSelector(".lv-tour[open]"); await sleep(700);
    must(!await p.$(".q"), "a lesson opened by itself on Learn");
    await p.click(".lv-tour .btn"); await p.waitForSelector(".q");
  },
  async "skipping the tour leaves Learn with no lesson open"(open){
    const p = await open("/index.html", {signed: A, tour: [A]});
    await p.click("text=Skip tour"); await p.waitForURL("**/learn.html"); await p.waitForSelector(".daycard"); await sleep(700);
    must(!await p.$(".q") && await gone(p), "something opened by itself");
  },
  async "someone else using the phone doesn't end a waiting tour"(open){
    const p = await open("/index.html", {signed: B, tour: [A]}); await sleep(500);
    must(await gone(p), "B sees A's tour");
    await p.evaluate(([k, s]) => localStorage.setItem(k, s), [TOKEN, JSON.stringify(session(A))]); await p.goto(BASE + "/index.html");
    await p.waitForSelector(".lv-tour[open]");
  },
  async "the start button always opens a lesson"(open){
    for (const how of ["level finished", "everything finished", "unknown level"]) {
      const p = await open("/learn.html", {signed: A, store: {[LEARN]: {...ready, owner: A}}});
      await p.evaluate(how => {
        if (how === "unknown level") S.level = "nobody";
        else unitsFor(S.track).filter(u => how !== "level finished" || u.level === S.level).forEach(u => u.lessons.forEach(l => { S.done[l.id] = 1; }));
        LevLearn.start();
      }, how);
      must(await p.$(".q"), how + ": nothing opened"); await p.context().close();
    }
  },
  async "Replay the tour says so if the gate didn't load"(open){
    const p = await open("/settings.html", {block: /gate\.js/});
    await p.click("#tour"); await p.waitForSelector(".toast"); must(/Couldn't start the tour/.test(await p.innerText(".toast")), "wrong message");
  },
  async "a stalled tour file gives the page back"(open){
    const p = await open("/index.html", {signed: A, tour: [A], stall: /tour\.js/, soon: true});
    must(await p.evaluate(() => document.documentElement.classList.contains("touring")), "never dimmed, so nothing was tested");
    await sleep(4600); must(await gone(p), "still dimmed");
    p.release(); await sleep(400); must(await gone(p), "the tour popped up late");
  },
  async "a broken tour file gives the page back"(open){
    const p = await open("/index.html", {signed: A, tour: [A], block: /tour\.js/}); await sleep(300); must(await gone(p), "still dimmed");
  },
  async "unfinished set-up comes before the tour"(open){
    const p = await open("/index.html", {signed: A, tour: [A], known: false, unfinished: true, slow: 600, soon: true}); await sleep(200);
    must(await gone(p), "the tour started before the account answered");
    await p.waitForURL("**/start.html");
  },
  async "the tour starts once the account says set-up is finished, or can't be reached"(open){
    for (const down of [false, true]) {
      const p = await open("/index.html", {signed: A, tour: [A], known: false, down}); await p.waitForSelector(".lv-tour[open]"); await p.context().close();
    }
  },
};

(async () => {
  const browser = await chromium.launch(), out = {};
  async function open(path, o){
    const c = await browser.newContext({viewport: {width: 390, height: 844}, reducedMotion: "reduce"}), p = await c.newPage(); p.setDefaultTimeout(8000);
    let finished = !o.unfinished, release; const held = new Promise(r => { release = r; }); p.release = release;
    await c.route("**/*", async r => {
      const url = r.request().url();
      if (o.block && o.block.test(url)) return r.abort();
      if (o.stall && o.stall.test(url)) { await held; return r.continue(); }
      if (url.startsWith(BASE)) return r.continue();
      if (!/supabase\.co/.test(url)) return r.abort();
      const headers = {"access-control-allow-origin": "*", "access-control-allow-headers": "*"};
      if (r.request().method() === "OPTIONS") return r.fulfill({status: 200, headers});
      if (o.down) return r.abort();
      if (/save_onboarding/.test(url) && JSON.parse(r.request().postData()).p_step === "done") finished = true;
      if (o.slow) await sleep(o.slow);
      const profile = {id: o.signed, display_name: "Jo", username: "jo", track: "ib", level: "intern", xp_total: 0, streak: 0, best_streak: 0, freezes: 0};
      if (/\/auth\/v1\/user/.test(url)) return r.fulfill({headers, contentType: "application/json", body: JSON.stringify(session(o.signed).user)});
      if (/\/rest\/v1\/profiles/.test(url)) return r.fulfill({headers, contentType: "application/json", body: JSON.stringify(/object/.test(r.request().headers().accept) ? profile : [profile])});
      return r.fulfill({headers, contentType: "application/json", body: /onboarding/.test(url) ? JSON.stringify({new: !finished, step: "club", track: "ib", level: "intern"}) : "[]"});
    });
    const store = {"lev-start": "seen", ...o.store};
    if (o.signed) store[TOKEN] = session(o.signed);
    if (o.signed && o.known !== false) store["lev-ok"] = o.signed;
    if (!store[LEARN]) store[LEARN] = o.signed ? {...ready, owner: o.signed} : {...ready, xp: 10, done: {}};
    for (const id of o.tour || []) store["lev-tour:" + id] = {fresh: true};
    await p.goto(BASE + "/terms.html");
    await p.evaluate(s => { for (const k in s) localStorage.setItem(k, typeof s[k] === "string" ? s[k] : JSON.stringify(s[k])); }, store);
    await p.goto(BASE + path, {waitUntil: o.soon ? "commit" : "load"}); if (o.soon) await p.waitForSelector("body", {state: "attached"});
    return p;
  }
  await Promise.all(Object.entries(checks).map(async ([name, run]) => { try { await run(open); out[name] = ""; } catch (e) { out[name] = e.message.slice(0, 400); } }));
  await browser.close(); console.log(JSON.stringify(out));
})();
