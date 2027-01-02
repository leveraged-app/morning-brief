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

const tip = (p, title) => p.waitForFunction(t => { const h = document.querySelector(".lt-tip.on h2"); return h && h.textContent === t; }, title)
  .catch(async () => { throw new Error(`wanted "${title}", got "${await p.evaluate(() => (document.querySelector(".lt-tip h2") || {}).textContent)}" on ${p.url()}`); });
// every step on a day with a written brief, and the real thing they tap (none: Next)
const WALK = [["Tap the top story", ".st-h:visible >> nth=0"], ["What to say"], ["Tap Start", ".chk:visible .btn"], ["Pick an answer", ".chk:visible .opt >> nth=1"], ["Learn from every answer"], ["Tap Network", ".tabbar >> text=Network"],
  ["Your feed"], ["Tap League", "#tab-league"], ["This week's league"], ["Tap Clubs", "#tab-clubs"], ["Your clubs"], ["Tap Archive", ".tabbar >> text=Archive"],
  ["Tap a past brief", ".arow:not(.bare) >> nth=1"], ["That day's brief"], ["Tap Learn", ".tabbar >> text=Learn"], ["Your path"], ["Your streak"], ["Start your first lesson", ".daycard .btn"]];
// no story and no Daily check: a day with no written brief, for someone whose Daily check is done or has nothing to ask
const BARE = ".story,.dcheck{display:none!important}";

const checks = {
  // (the real thing, from the last set-up question to the first lesson)
  async "the walkthrough moves on when they tap the real thing, and no lesson opens until they start it"(open){
    const p = await open("/start.html", {signed: A, unfinished: true, store: {"lev-setup": {uid: A, step: "school", name: "Jo", username: "jo", terms: "2027-01-01", aim: "ib", level: "intern"}}});
    await p.click("text=Skip for now");
    for (const [title, tap] of WALK) {
      await tip(p, title); must(!await p.$(".q"), "a lesson is open at " + title);
      const r = await p.evaluate(() => {
        const box = s => document.querySelector(s).getBoundingClientRect(), t = box(".lt-tip"), s = [...document.querySelectorAll(".lt-side")].map(x => x.getBoundingClientRect());
        return {covers: t.top < s[1].top - 1 && t.bottom > s[0].bottom + 1, off: t.top < 0 || t.left < 0 || t.right > innerWidth || t.bottom > innerHeight, skip: !!t.height && /Skip tour|Look around first/.test(document.querySelector(".lt-tip").innerText)};
      });
      must(!r.covers && !r.off && r.skip, title + ": " + JSON.stringify(r)); await p.click(tap || ".lt-tip .btn");
    }
    await p.waitForSelector(".q"); must(await gone(p) && !await p.$("[inert]"), "the page isn't free again");
  },
  async "set-up asks for a username, and ends at the school"(open){
    const p = await open("/start.html", {signed: A, unfinished: true, taken: ["jo", "sam"], store: {"lev-setup": {uid: A, step: "username", name: "Jo Lee", terms: "2027-01-01"}}});
    const main = ".a-f .btn", said = t => p.waitForFunction(t => document.querySelector("#username-m").textContent === t, t);
    await p.waitForSelector("#username"); await said("Available"); must(await p.inputValue("#username") === "jolee", "suggested " + await p.inputValue("#username"));
    await p.fill("#username", "Sam"); await said("Taken. Try another."); must(await p.isDisabled(main), "a taken one can be used");
    await p.fill("#username", "a!"); await said("Use 3 to 20 letters, numbers or underscores."); must(await p.inputValue("#username") === "a" && await p.isDisabled(main), "bad ones get through");
    await p.fill("#username", "Jo_Lee 7"); await said("Available"); must(await p.inputValue("#username") === "jo_lee7", "not tidied");
    await p.click(main); await p.click("input[value=pe]"); await p.click(main); await p.click("input[value=intern]"); await p.click(main);
    await p.fill("[type=search]", "nait"); await p.click("input[value^='Northern Alberta']"); must(await p.$("text=Other / not listed"), "no way to say it isn't listed");
    await p.click(main); await p.waitForURL("**/index.html"); must(p.saved.p_school === "Northern Alberta Institute of Technology" && p.saved.p_step === "done", JSON.stringify(p.saved));
  },
  async "a taken name gets a few digits added"(open){
    const p = await open("/start.html", {signed: A, unfinished: true, taken: ["jolee"], store: {"lev-setup": {uid: A, step: "username", name: "Jo Lee", terms: "2027-01-01"}}});
    await p.waitForFunction(() => (document.querySelector("#username-m") || {}).textContent === "Available");
    must(/^jolee\d\d$/.test(await p.inputValue("#username")), "suggested " + await p.inputValue("#username"));
  },
  async "set-up still works before sql/08 is run, and a school that isn't listed can be typed"(open){
    const p = await open("/start.html", {signed: A, unfinished: true, noNames: true, store: {"lev-setup": {uid: A, step: "username", name: "Jo", terms: "2027-01-01", level: "intern"}}});
    await p.waitForSelector("text=Pick your track"); await p.click("input[value=consulting]"); await p.click(".a-f .btn"); await p.click("input[value=intern]"); await p.click(".a-f .btn");
    await p.fill("[type=search]", "Zzyzx College"); await p.click("label:has-text('not listed') input"); await p.click(".a-f .btn"); await p.waitForURL("**/index.html");
    must(p.saved.p_school === "Zzyzx College", JSON.stringify(p.saved));
  },
  async "a club invite opens the club's code on Network after set-up, with the tour waiting on Today"(open){
    const p = await open("/start.html?join=abc234", {signed: A, unfinished: true, store: {"lev-setup": {uid: A, step: "school", name: "Jo", username: "jo", terms: "2027-01-01", aim: "ib", level: "intern"}}});
    await p.click("text=Skip for now"); await p.waitForURL("**/network.html?join=ABC234"); await p.waitForSelector("#clcode"); await sleep(300);
    must(await p.inputValue("#clcode") === "ABC234" && await gone(p), "the code isn't ready to use"); await p.click(".tabbar >> text=Today"); await p.waitForSelector(".lt-tip.on");
  },
  async "a day with no written brief, and a Network that can't load, still lead on"(open){
    const p = await open("/index.html", {signed: A, tour: [A], css: BARE, block: /rest\/v1/});
    await tip(p, "Today's numbers"); await p.click(".lt-tip .btn"); await tip(p, "Tap Network"); await p.click(".tabbar >> text=Network"); await tip(p, "Tap Archive");
  },
  async "nothing outside the lit spot can be used"(open){
    const p = await open("/index.html", {signed: A, tour: [A]}); await p.waitForSelector(".lt-tip.on"); await sleep(200);
    await p.mouse.click(40, 815); await sleep(200); must(/index\.html$/.test(p.url()), "a dimmed tab worked");
    must(await p.evaluate(() => !!document.querySelector(".tabbar").closest("[inert]")), "keyboards can still reach the tab bar");
  },
  async "someone who has done every lesson gets a plain ending"(open){
    const p = await open("/learn.html", {signed: A, tour: [A], css: ".daycard .btn{display:none!important}"});
    await tip(p, "Your path"); await p.click(".lt-tip .btn"); await tip(p, "Your streak"); await p.click(".lt-tip .btn"); await tip(p, "You're all set"); await p.click(".lt-tip .btn"); must(await gone(p), "still there");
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
    await p.waitForSelector(".lt-tip.on");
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
      const p = await open("/index.html", {signed: A, tour: [A], known: false, down}); await p.waitForSelector(".lt-tip.on"); await p.context().close();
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
      // css goes into the page itself, so it applies before any script runs, however fast tour.js loads
      if (o.css && url === BASE + path) { const page = await r.fetch(); return r.fulfill({response: page, body: (await page.text()).replace("</head>", `<style>${o.css}</style></head>`)}); }
      if (url.startsWith(BASE)) return r.continue();
      if (!/supabase\.co/.test(url)) return r.abort();
      const headers = {"access-control-allow-origin": "*", "access-control-allow-headers": "*"};
      if (r.request().method() === "OPTIONS") return r.fulfill({status: 200, headers});
      if (o.down) return r.abort();
      if (/save_onboarding/.test(url) && JSON.parse(r.request().postData()).p_step === "done") finished = true;
      if (o.slow) await sleep(o.slow);
      if (/\/(username_available|choose_username)$/.test(url)) {
        if (o.noNames) return r.fulfill({status: 404, headers, contentType: "application/json", body: JSON.stringify({code: "PGRST202", message: "Could not find the function"})});
        return r.fulfill({headers, contentType: "application/json", body: JSON.stringify(!(o.taken || []).includes(JSON.parse(r.request().postData()).p_username))});
      }
      if (/save_onboarding/.test(url)) p.saved = {...p.saved, ...JSON.parse(r.request().postData())};
      if (/\/(league_room|friends_today)$/.test(url)) return r.fulfill({status: 404, headers, contentType: "application/json", body: JSON.stringify({code: "PGRST202", message: "Could not find the function"})});
      const profile = {id: o.signed, display_name: "Jo", username: "jo", track: "ib", level: "intern", xp_total: 0, streak: 0, best_streak: 0, freezes: 0};
      if (/\/auth\/v1\/user/.test(url)) return r.fulfill({headers, contentType: "application/json", body: JSON.stringify(session(o.signed).user)});
      if (/\/rest\/v1\/profiles/.test(url)) return r.fulfill({headers, contentType: "application/json", body: JSON.stringify(/object/.test(r.request().headers().accept) ? profile : [profile])});
      return r.fulfill({headers, contentType: "application/json", body: /onboarding/.test(url) ? JSON.stringify({new: !finished, step: "school", track: "ib", level: "intern"}) : "[]"});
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
