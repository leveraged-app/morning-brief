// Decides who needs to log in or join before using a page, and keeps each person's progress apart on a shared phone.
// It runs before the page draws. Load it in the head after theme.js and ui.js. Terms and Privacy don't load it.
(function(){
  var LEARN="leveraged-learn-v1", START="lev-start", SETUP="lev-setup", NOTICE="lev-notice", DONE="lev-ok", NEXT="lev-next", TOUR="lev-tour", DAYS=14, WAIT=4000;
  var here=document.currentScript.src, root=new URL("../",here), page=(location.pathname.split("/").pop()||"index.html");
  function get(k){ try{ return JSON.parse(localStorage.getItem(k)); }catch(e){ return null; } }
  function put(k,v){ try{ if(v===null) localStorage.removeItem(k); else localStorage.setItem(k,typeof v==="string"?v:JSON.stringify(v)); return true; }catch(e){ return false; } }
  function flag(k){ try{ return localStorage.getItem(k); }catch(e){ return null; } }
  // Who is signed in here, or null. Supabase keeps it in this phone's storage
  function user(){ var s=get("sb-dhgkaxebqwqoqdjmrkqi-auth-token"); return s&&s.user&&typeof s.user.id==="string"?s.user.id:null; }

  // Shared phones: if the progress here belongs to someone else, put it away under their name and bring out this person's.
  // Nothing is deleted. Progress with no name on it was made without an account, so it goes to whoever joins first
  function use(id){
    var s=get(LEARN); if(!s||!s.owner||s.owner===id) return;
    if(!put(LEARN+":"+s.owner,s)) return;
    put(LEARN,get(LEARN+":"+id)||{owner:id}); put(LEARN+":"+id,null);
  }
  function own(id){ use(id); var s=get(LEARN)||{}; if(s.owner!==id){ s.owner=id; put(LEARN,s); } }
  // Set-up is finished (or was never needed), so this phone doesn't have to ask the account again
  function done(id){ own(id); put(SETUP,null); put(DONE,id); }
  // The account was deleted. Lessons stay on the phone and go to whoever joins next
  function forget(){ var s=get(LEARN), owner=s&&s.owner; if(owner){ delete s.owner; put(LEARN,s); } put(TOUR+":"+(owner||flag(DONE)||""),null); put(DONE,null); put(SETUP,null); put(START,"seen"); }
  // The app tour (tour.js) is on for this person until they finish or skip it. Set-up turns it on, and set-up is finished once per
  // account, so it shows once. Settings can replay it. fresh: straight from set-up, so skipping goes to Learn.
  // It is kept under each person's name, so someone else using this phone never ends it
  function tour(fresh){ return put(TOUR+":"+(user()||""),{fresh:!!fresh}); }
  window.LevGate={use:use,own:own,done:done,forget:forget,tour:tour};
  if(page==="start.html") return;

  var id=user(), setup=get(SETUP), s=get(LEARN)||{};
  function start(q){ var j=new URLSearchParams(location.search).get("join"); if(j) put("lev-join",j.toUpperCase().replace(/[^A-Z0-9]/g,"").slice(0,6)); 
    try{ if(!auth) sessionStorage.setItem(NEXT,location.href.split("?")[0].split("#")[0]); }catch(e){}   // log in, then carry on to the page they opened
    location.replace(new URL("start.html"+(q||""),root)); }
  // An emailed sign-in link can land on any page. Only start.html handles it
  var auth=/[#&?](access_token|error|error_code|error_description)=/.test(location.search+location.hash);
  if(auth) return start(location.search+location.hash);
  if(id){ if(setup&&setup.uid===id) return start();   // still has set-up questions to answer
    put(START,"member"); own(id); ask4(id,touring);   // the tour waits until set-up is known to be finished
    addEventListener("pageshow",function(e){ if(e.persisted&&user()!==id) location.reload(); });   // signed out, then Back
    return; }
  var used=s.xp>0||s.track||s.check||Object.keys(s.done||{}).length;
  if(flag(START)==="member") return start("?login");
  if(!used) return start();

  // Mid-tour: dim the page before it draws, then let tour.js take over
  function touring(){
    var key=TOUR+":"+(id||""), t=get(key); if(!t||!(/^(index|learn|network|archive)\.html$/.test(page)||t.day&&/\/days\//.test(location.pathname))) return;   // day: the walkthrough opened that brief
    if(page==="network.html"&&/[?&]join=/.test(location.search)) return;   // a club invite comes first. The tour starts when they open Today
    var dim=document.documentElement.classList; dim.add("touring"); if(!("onpagereveal" in window)) dim.add("fade");   // can't blend two pages into each other
    function undim(){ if(!document.querySelector(".lv-tour")) dim.remove("touring","fade"); }
    var x=document.createElement("script"); x.src=here.replace("gate.js","tour.js"); x.dataset.key=key; x.onerror=undim; document.head.append(x);
    setTimeout(undim,WAIT);   // too slow: give the page back. tour.js then stays away, and the next page tries again
  }

  // Signed in, but this phone doesn't know if set-up was finished: ask the account once, without holding up the page.
  // If it can't answer, nothing happens and the next page asks again. then: runs unless they still have set-up to do. After a slow
  // answer it doesn't run, so nothing pops up once they are using the page
  function ask4(id,then){
    var k=get("sb-dhgkaxebqwqoqdjmrkqi-auth-token"); if(flag(DONE)===id||!k.access_token||!(k.expires_at*1000>Date.now())) return then();
    var t0=Date.now(); function go(){ if(user()===id&&Date.now()-t0<WAIT) then(); }
    fetch("https://dhgkaxebqwqoqdjmrkqi.supabase.co/rest/v1/rpc/onboarding_state",{method:"POST",body:"{}",headers:{"Content-Type":"application/json",apikey:"sb_publishable_vXGHGR5nhC8sl6qeEr0rKw_339O-zOh",Authorization:"Bearer "+k.access_token}})
      .then(function(r){ return r.ok?r.json():null; }).then(function(d){ if(user()!==id) return; if(d&&d["new"]===true) return start(); if(d&&d["new"]===false) put(DONE,id); go(); },go);
  }

  // ---------- used the app without an account: 14 days to save the progress, asked at most once a day ----------
  function iso(d){ return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0"); }
  var n=get(NOTICE), today=iso(new Date());
  if(!n||!/^\d{4}-\d{2}-\d{2}$/.test(n.from)) n={from:today};
  var end=new Date(n.from+"T12:00"); end.setDate(end.getDate()+DAYS); var over=today>=iso(end);
  if(!over&&n.seen===today) return touring();
  function ask(){
    var U=window.LevUI, days=U?U.liveStreak(s):0, d=document.createElement("dialog"), css=document.createElement("style");
    css.textContent=".lev-save{width:100%;max-width:none;height:100svh;max-height:none;margin:0;padding:calc(16px + env(safe-area-inset-top)) 16px calc(24px + env(safe-area-inset-bottom));border:0;background:var(--bg);color:var(--ink)}"
      +".lev-save>div{display:flex;flex-direction:column;max-width:448px;min-height:100%;margin:0 auto}.lev-save .brand{min-height:48px}"
      +".lev-save h1{margin-top:auto;outline:none}.lev-save p{margin:16px 0 32px;text-wrap:pretty}.lev-save .btn{margin-top:auto}.lev-save .lv-text{margin:8px auto 0;min-height:48px}.lev-save[open]{animation:lv-in var(--mid) var(--ease)}";
    d.className="lev-save"; d.setAttribute("aria-labelledby","lev-save-t");
    d.innerHTML='<div><div class="brand"><span class="mark" aria-hidden="true"></span>Leveraged</div><h1 class="lv-title" id="lev-save-t" tabindex="-1" autofocus></h1><p></p><a class="btn">Save my progress</a></div>';
    var h=d.querySelector("h1"), b1=document.createElement("span"); b1.style.whiteSpace="nowrap"; b1.textContent=days+"-day";
    if(days>1) h.append("Keep your ",b1," streak"); else h.textContent=s.xp>0?"Keep your "+Number(s.xp).toLocaleString("en-CA")+" XP":"Keep your progress";
    d.querySelector("p").textContent=over?"You now need a free account to keep learning. Everything on this phone comes with you."
      :"Make a free account by "+end.toLocaleDateString("en-CA",{month:"short",day:"numeric"})+" to keep learning. Everything on this phone comes with you.";
    d.querySelector("a").href=new URL("start.html?save",root);
    d.addEventListener("cancel",function(e){ if(over) e.preventDefault(); });
    d.addEventListener("close",function(){ if(over) d.showModal(); else d.remove(); });
    if(!over){ var b=document.createElement("button"); b.className="lv-text"; b.type="button"; b.textContent="Later"; b.onclick=function(){ d.close(); }; d.firstChild.append(b); }
    document.head.append(css); document.body.append(d); d.showModal(); n.seen=today; put(NOTICE,n);
  }
  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",ask); else ask();
})();
