// The app tour: one sentence about each tab, shown over the real page with its tab lit up. gate.js loads it only while a tour is on.
// The page decides the step, so the phone's Back button, a reload or coming back tomorrow all just work.
(function(){
  var STEPS=[["index","Today","Read a 5-minute market brief every weekday, then try the Daily check."],
    ["network","Network","Climb a weekly league, follow friends and join clubs."],
    ["archive","Archive","Catch up on past briefs and see how stocks moved each day."],
    ["learn","Learn","Do one 5-question lesson a day to build your streak."]];
  var KEY=document.currentScript.dataset.key, root=document.documentElement, page=(location.pathname.split("/").pop()||"index.html").replace(".html","");
  var at=STEPS.findIndex(function(s){ return s[0]===page; }), last=at===STEPS.length-1, d=null, on=true;
  function saved(){ try{ return JSON.parse(localStorage.getItem(KEY)); }catch(e){ return null; } }
  function el(tag,cls,text){ var n=document.createElement(tag); if(cls) n.className=cls; if(text) n.textContent=text; return n; }
  function close(){ root.classList.remove("touring"); removeEventListener("resize",place); if(d){ d.close(); d.remove(); d=null; } }
  function end(){ on=false; try{ localStorage.removeItem(KEY); }catch(e){} close(); }
  function skip(){ var t=saved(); end(); if(t&&t.fresh&&!last) location.href="learn.html"; }
  // The light sits on the real tab, and the card just above it points there
  function place(){
    var bar=document.querySelector(".tabbar").getBoundingClientRect(), r=document.querySelector('.tabbar a[href$="'+page+'.html"]').getBoundingClientRect(), h=root.clientHeight, s=d.style;
    s.setProperty("--x",r.left+r.width/2+"px"); s.setProperty("--y",r.top+"px"); s.setProperty("--w",r.width+"px"); s.setProperty("--h",r.height+"px"); s.setProperty("--b",Math.max(innerHeight,h)-bar.top+16+"px");
  }
  function show(){
    if(d||!on||!root.classList.contains("touring")) return;   // gate.js gave the page back because this took too long
    var s=STEPS[at], first=last&&window.LevLearn&&LevLearn.first(), card=el("div","lt-card"), bar=el("div","lv-seg"), h=el("h2","",s[1]), go=el("button","btn",first?"Start your first lesson":last?"Done":"Next");
    d=el("dialog","lv-tour"); d.setAttribute("aria-labelledby","lt-t"); d.setAttribute("aria-describedby","lt-d");
    bar.setAttribute("role","img"); bar.setAttribute("aria-label","Step "+(at+1)+" of "+STEPS.length);
    STEPS.forEach(function(x,i){ bar.append(el("i",i<=at?"on":"")); });
    h.id="lt-t"; h.tabIndex=-1; h.autofocus=true; var p=el("p","",s[2]); p.id="lt-d"; go.type="button";
    go.onclick=function(){ if(!last){ location.href=STEPS[at+1][0]+".html"; return; } end(); if(first) LevLearn.start(); };
    card.append(bar,h,p,go);
    if(!last||first){ var q=el("button","lv-text",last?"Look around first":"Skip tour"); q.type="button"; q.onclick=skip; card.append(q); }
    d.append(el("div","lt-light"),card); d.addEventListener("cancel",function(e){ e.preventDefault(); skip(); });
    document.body.append(d); place(); d.showModal(); addEventListener("resize",place);
    if(document.fonts&&document.fonts.ready) document.fonts.ready.then(function(){ if(d) place(); });
    if(!last){ var l=document.createElement("link"); l.rel="prefetch"; l.href=STEPS[at+1][0]+".html"; document.head.append(l); }
  }
  // Steps change in place: no page slide while the tour is on
  addEventListener("pageswap",function(e){ if(on&&e.viewTransition) e.viewTransition.skipTransition(); });
  // Back can bring this page up as it was. If the tour has ended since, it goes away
  addEventListener("pageshow",function(e){ if(e.persisted&&on&&!saved()){ on=false; close(); } });
  if(at<0||!window.HTMLDialogElement) root.classList.remove("touring");
  else if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",show); else show();
})();
