// The walkthrough: the real page stays usable in one lit spot, and a small tip beside it says what to tap and why.
// gate.js loads it only while the tour is on. The page decides where it starts, so the phone's Back button, a reload or coming back
// tomorrow all just work.
(function(){
  var KEY=document.currentScript.dataset.key, root=document.documentElement, day=/\/days\//.test(location.pathname);
  var page=day?"day":(location.pathname.split("/").pop()||"index.html").replace(".html","");
  var still=!!(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches), GLIDE=400, LOADING=8000;

  // ---------- the steps ----------
  // t: title, p: one sentence on why it helps. see: what to light up. tap: the only part they can use, and using it moves on
  // (without one there is a Next button). max: how much of something tall to show. goes: the tap opens another page.
  // A step with nothing to light up is left out, so a day with no written brief or a finished Daily check still works
  function seen(sel){ return [].filter.call(document.querySelectorAll(sel),function(n){ return n.getClientRects().length>0; }); }
  function one(sel){ return function(){ return seen(sel).slice(0,1); }; }
  function tab(to,p){ var s='.tabbar a[href$="'+to+'.html"]'; return {t:"Tap "+to[0].toUpperCase()+to.slice(1),p:p,see:one(s),tap:one(s),goes:true}; }
  function past(){ var full=seen(".arow:not(.bare)"); return [full[1]||full[0]||seen(".arow")[0]].filter(Boolean); }   // not the newest one
  function path(){ var now=seen(".stop.now")[0]||seen(".stop")[0], out=[]; while(now&&out.length<3){ out.push(now); now=now.nextElementSibling; } return out; }
  function first(){ return !!(window.LevLearn&&LevLearn.first()); }
  var STEPS={
    index:[
      {t:"Tap the top story",p:"It explains one big move, so you're ready when an interviewer asks what's going on.",see:one('.st-h[aria-expanded="false"]'),tap:one('.st-h[aria-expanded="false"]')},
      {t:"What to say",p:"Read this line out loud to turn the news into an interview answer.",see:function(){ var n=seen(".story .fold.open .say"); return (n.length?n:seen(".story .fold.open .st-b")).slice(0,1); }},
      {t:"Today's numbers",p:"Know where markets closed before you walk into an interview.",see:function(){ return seen(".st-h").length?[]:seen(".hero.num,.watch").slice(0,1); }},
      {t:"Tap Start",p:"Three quick questions show you what stuck from the brief.",see:function(){ return seen(".chk button.btn").length?seen(".dcheck").slice(0,1):[]; },tap:one(".chk button.btn")},
      {t:"Pick an answer",p:"A guess is fine, because you'll see why it's right or wrong.",see:one(".chk-step:has(.opt:enabled)"),tap:function(){ return seen(".chk .opt:enabled"); }},
      {t:"Learn from every answer",p:"Finish the other two any time to keep the news fresh for interviews.",see:one(".chk-e:not(:empty)")},
      tab("network","See how you compare with other students.")],
    network:[
      {t:"Your feed",p:"See what friends finish and cheer them on, because it's easier to keep going together.",see:one('#tabbody[aria-labelledby="tab-feed"] .panel'),max:360},
      {t:"Tap League",p:"Every lesson earns XP, and the week's top students move up.",see:one("#tab-league"),tap:one("#tab-league")},
      {t:"This week's league",p:"A little competition helps you practise every day, not just before interviews.",see:one('#tabbody[aria-labelledby="tab-league"] .panel'),max:360},
      {t:"Tap Clubs",p:"Team up with classmates or your finance club.",see:one("#tab-clubs"),tap:one("#tab-clubs")},
      {t:"Your clubs",p:"Start one or join with a code, then see who's ahead each week.",see:one('#tabbody[aria-labelledby="tab-clubs"] .panel'),max:360},
      tab("archive","Every past brief is saved there.")],
    archive:[
      {t:"Tap a past brief",p:"Catch up on what you missed before an interview or a coffee chat.",see:past,tap:past,goes:true},
      tab("learn","This is where your daily lessons are.")],
    day:[
      {t:"That day's brief",p:"Use it to show you follow the markets, not just today's news.",see:one(".hero"),max:360},
      tab("learn","This is where your daily lessons are.")],
    learn:[
      {t:"Your path",p:"Lessons go from the basics to real interview questions, one short step at a time.",see:path},
      {t:"Your streak",p:"One lesson a day builds it, so you're not cramming the night before.",see:one(".daycard")},
      {t:function(){ return first()?"Start your first lesson":"Start your next lesson"; },p:"Five questions, about four minutes.",see:one(".daycard .btn"),tap:one(".daycard .btn"),ends:true},
      {t:"You're all set",p:"You can replay this tour in Settings.",see:one(".daycard"),ends:true}]
  }[page], ORDER=["index","network","archive","learn"];

  // ---------- the parts on the screen ----------
  var box=null, hold, tip, sides=[], corners=[], hole=null, step=-1, els=[], live=[], off=[], raf=0, timer=0, on=true, placed="";
  function saved(){ try{ return JSON.parse(localStorage.getItem(KEY)); }catch(e){ return null; } }
  function el(tag,cls,text){ var n=document.createElement(tag); if(cls) n.className=cls; if(text) n.textContent=text; return n; }
  function build(){
    box=el("div","lv-tour"); var dim=el("div","lt-dim"), i;
    for(i=0;i<4;i++) dim.append(sides[i]=el("i","lt-side"));
    for(i=0;i<4;i++) dim.append(corners[i]=el("i","lt-corner c"+i));
    hold=el("div","lt-hold"); tip=el("div","lt-tip"); tip.tabIndex=-1;
    tip.setAttribute("role","dialog"); tip.setAttribute("aria-labelledby","lt-t"); tip.setAttribute("aria-describedby","lt-d");
    box.append(dim,hold,tip); document.body.append(box);
  }
  // The dark is four sheets and four corners that slide to the edges of the lit spot. They only ever move, so it stays smooth
  function draw(r){
    hole=r; var x2=r.x+r.w, y2=r.y+r.h;
    function at(n,x,y){ n.style.transform="translate3d("+x+"px,"+y+"px,0)"; }
    sides[0].style.transform="translate3d(0,calc(-100% + "+r.y+"px),0)"; at(sides[1],0,y2);
    sides[2].style.transform="translate3d(calc(-100% + "+r.x+"px),0,0)"; at(sides[3],x2,0);
    at(corners[0],r.x-1,r.y-1); at(corners[1],x2-12,r.y-1); at(corners[2],r.x-1,y2-12); at(corners[3],x2-12,y2-12);
  }
  // Everything except the part they can use, and the tip, is switched off for taps, keyboards and screen readers
  function wake(){ off.forEach(function(n){ n.inert=false; }); off=[]; }
  function quiet(){
    wake();
    (function walk(n){ [].forEach.call(n.children,function(c){
      if(c===box||c.inert||/^(SCRIPT|STYLE)$/.test(c.tagName)||live.indexOf(c)>=0) return;
      if(live.some(function(x){ return c.contains(x); })) walk(c); else { c.inert=true; off.push(c); } }); })(document.body);
  }

  // ---------- where things go ----------
  // y0: how far the page was scrolled when the move began. Gives the scroll to end on, the lit spot and the tip's place
  // free: they are scrolling it themselves, so leave the page where it is
  function plan(y0,free){
    var a=1e9,b=1e9,c=-1e9,d=-1e9; els.forEach(function(n){ var r=n.getBoundingClientRect(); a=Math.min(a,r.left); b=Math.min(b,r.top); c=Math.max(c,r.right); d=Math.max(d,r.bottom); });
    var cs=getComputedStyle(box), bar=document.querySelector(".tabbar"), vw=root.clientWidth, vh=innerHeight, gap=16;
    var top=parseFloat(cs.paddingTop)+12, end=vh-parseFloat(cs.paddingBottom)-12, tw=tip.offsetWidth, th=tip.offsetHeight;
    var inBar=bar&&bar.contains(els[0]), pad=inBar||els[0].matches(".seg")?0:8, x=Math.max(4,a-pad), w=Math.min(vw-4,c+pad)-x, h=d-b+pad*2, y, to=y0, under;
    var long=live.length>0&&!inBar&&h>end-top-gap-th; root.classList.toggle("lt-long",long);
    if(STEPS[step]&&STEPS[step].max) h=Math.min(h,STEPS[step].max);
    if(inBar) y=b;
    else if(long){   // something to tap that is taller than the screen: the tip waits at the bottom and they can scroll to the rest
      if(!free) to=Math.max(0,Math.min(root.scrollHeight-vh,b+scrollY-pad-top));
      y=Math.max(top,Math.min(end-th-gap-44,b+scrollY-pad-to)); h=Math.max(44,Math.min(d+scrollY+pad-to,end-th-gap)-y);
    }
    else {
      var doc=b+scrollY-pad, floor=bar?bar.getBoundingClientRect().top-8:end, most=Math.max(0,root.scrollHeight-vh); y=doc-y0;
      function fits(){ return y>=top&&y+h<=floor&&(y+h+gap+th<=end||y-gap-th>=top); }
      if(!fits()){ to=Math.max(0,Math.min(most,doc-top-Math.max(0,(end-top-h-gap-th)/3))); y=doc-to; if(y<top){ h-=top-y; y=top; } h=Math.min(h,floor-y); }
    }
    under=long||y+h+gap+th<=end; if(!under&&y-gap-th<top){ h=Math.max(44,end-th-gap-y); under=true; }   // too tall for both: show its top part
    var mid=x+w/2, tx=Math.max(16,Math.min(vw-16-tw,mid-tw/2));
    return {to:to,x:x,y:y,w:w,h:h,tx:Math.round(tx),ty:Math.round(long?end-th:under?y+h+gap:y-gap-th),under:under,ax:Math.max(20,Math.min(tw-20,mid-tx))};
  }
  function tipAt(g){ tip.style.transform="translate3d("+g.tx+"px,"+g.ty+"px,0)"; tip.style.setProperty("--ax",g.ax+"px"); tip.classList.toggle("under",g.under); }
  // Scrolls and glides in the same frame, so the light and the page never drift apart. It keeps following while the page is still
  // settling (a story unfolding), and a new move starts from wherever the last one got to
  function glide(){
    cancelAnimationFrame(raf); var t0=null, y0=scrollY, from=hole, same=0, there=false;
    function frame(t){
      if(!box||!els.length) return; if(t0===null) t0=t;
      var k=still||!from?1:Math.min(1,(t-t0)/GLIDE), e=k<.5?4*k*k*k:1-Math.pow(2-2*k,3)/2, g=there&&root.classList.contains("lt-long")?plan(scrollY,true):plan(y0);
      function mix(a,b){ return a+(b-a)*e; }
      if(k===1&&!there){ there=true; scrollTo({top:g.to,behavior:"instant"}); } else if(Math.abs(g.to-y0)>.5&&!(there&&root.classList.contains("lt-long"))) scrollTo({top:mix(y0,g.to),behavior:"instant"});
      draw(k===1?{x:g.x,y:g.y,w:g.w,h:g.h}:{x:mix(from.x,g.x),y:mix(from.y,g.y),w:mix(from.w,g.w),h:mix(from.h,g.h)}); tipAt(g);
      if(k>.6) tip.classList.add("on");
      var now=[g.x,g.y,g.w,g.h,g.to].map(Math.round).join(); same=now===placed?same+1:0; placed=now;
      if(k<1||same<8) raf=requestAnimationFrame(frame); else raf=0;
    }
    if(still) frame(0); else raf=requestAnimationFrame(frame);
  }
  function nudge(){ if(box&&els.length&&!raf){ hole=null; glide(); } }   // the screen or the page changed size: straight to the right place

  function follow(){ if(box&&els.length&&!raf&&root.classList.contains("lt-long")){ var g=plan(scrollY,true); draw(g); tipAt(g); } }

  // ---------- the tip ----------
  function say(t,p,next,skipText){
    tip.classList.remove("on"); var bar=el("div","lv-seg"), n=ORDER.indexOf(day?"archive":page), h=el("h2","",t), d=el("p","",p), acts=el("div","lt-acts"), q=el("button","lv-text",skipText||"Skip tour");
    ORDER.forEach(function(x,i){ bar.append(el("i",i<=n?"on":"")); }); bar.setAttribute("role","img"); bar.setAttribute("aria-label","Part "+(n+1)+" of 4");
    h.id="lt-t"; d.id="lt-d"; q.type="button"; q.onclick=skip; if(skipText!=="") acts.append(q);
    if(next){ var b=el("button","btn",next); b.type="button"; b.onclick=function(){ done(); }; acts.append(b); }
    tip.replaceChildren(h,d,acts,bar);
  }

  // ---------- moving through the steps ----------
  function enter(i,since){
    clearTimeout(timer); if(!on) return; var s=STEPS[i], found=s?s.see():[];
    if(!found.length){
      var wait=Date.now()-(since||Date.now());
      if(document.querySelector("#app .skel")&&wait<LOADING){   // the page is still getting this part
        live=[]; hold.hidden=false; if(wait>600&&step!==-2){ step=-2; els=seen(".tabbar a.on"); say("Loading","This part is on its way."); quiet(); glide(); focus(); }
        timer=setTimeout(function(){ enter(i,since||Date.now()); },80); return; }
      if(!s) return end();
      if(since&&wait>=LOADING) i=STEPS.length-2;   // it never came: on to the next page
      return enter(i+1);
    }
    step=i; els=found; live=s.tap?s.tap():[]; hold.hidden=live.length>0;
    say(typeof s.t==="function"?s.t():s.t,s.p,live.length?"":s.ends?"Done":"Next",s.ends?(live.length?"Look around first":""):"Skip tour");
    quiet(); glide(); focus();
  }
  function focus(){ tip.focus({preventScroll:true}); }
  function done(){ var s=STEPS[step]; if(!s) return; if(s.ends) end(); else enter(step+1); }
  function close(){ cancelAnimationFrame(raf); clearTimeout(timer); wake(); root.classList.remove("touring","fade","lt-long"); if(box){ box.remove(); box=null; } }
  function end(){ on=false; try{ localStorage.removeItem(KEY); }catch(e){} close(); }
  function skip(){ var t=saved(), learn=document.querySelector('.tabbar a[href$="learn.html"]'); end(); if(t&&t.fresh&&page!=="learn"&&learn) location.href=learn.href; }
  // Their tap does what it always does. This only moves the light afterwards
  document.addEventListener("click",function(e){
    var s=STEPS&&STEPS[step]; if(!box||!s||!live.some(function(n){ return n.contains(e.target); })) return;
    if(!s.goes) return done();
    var a=live[0]; if(page==="archive"&&a.classList.contains("arow")){ var t=saved()||{}; t.day=true; try{ localStorage.setItem(KEY,JSON.stringify(t)); }catch(x){} }   // the tour carries on inside that brief
    if(root.classList.contains("fade")&&!still&&!(e.metaKey||e.ctrlKey||e.shiftKey)){   // browsers that can't blend two pages get a quick fade
      e.preventDefault(); var w=document.querySelector(".wrap"); w.style.transition="opacity .12s"; w.style.opacity=0; tip.classList.remove("on"); setTimeout(function(){ location.href=a.href; },120); }
  });
  document.addEventListener("keydown",function(e){
    if(!box) return;
    if(e.key==="Escape"){ e.preventDefault(); e.stopImmediatePropagation(); return skip(); }
    if(e.key!=="Tab") return;
    var all=live.concat([].slice.call(tip.querySelectorAll("button"))), n=all.indexOf(document.activeElement); if(!all.length) return;
    e.preventDefault(); all[(n<0?(e.shiftKey?all.length-1:0):n+(e.shiftKey?-1:1)+all.length)%all.length].focus({preventScroll:true});
    var r=document.activeElement.getBoundingClientRect(); if(root.classList.contains("lt-long")&&!tip.contains(document.activeElement)) scrollBy({top:r.bottom>hole.y+hole.h?r.bottom-hole.y-hole.h+8:r.top<hole.y?r.top-hole.y-8:0,behavior:"instant"});
  },true);

  function show(){
    if(box||!on||!root.classList.contains("touring")) return;   // gate.js gave the page back because this took too long
    build();
    // Coming from another page, the light starts on the tab they just tapped. Otherwise it opens up on the first thing
    var mine=page!=="index"&&seen(".tabbar a.on")[0], r=mine?mine.getBoundingClientRect():null;
    if(!r){ var a=STEPS[0].see()[0]; r=a?a.getBoundingClientRect():{left:root.clientWidth/2,top:innerHeight/2,width:0,height:0}; r={left:r.left+r.width/2,top:Math.min(innerHeight*.6,r.top+r.height/2),width:0,height:0}; }
    draw({x:r.left,y:r.top,w:r.width,h:r.height}); enter(0);
    addEventListener("resize",nudge); addEventListener("scroll",follow,{passive:true}); if(window.ResizeObserver) new ResizeObserver(nudge).observe(document.body);
    if(document.fonts&&document.fonts.ready) document.fonts.ready.then(nudge);
    // The page can redraw itself when the account answers. Then find the same thing again
    new MutationObserver(function(){ if(box&&step>=0&&els.length&&!els[0].isConnected) enter(step); }).observe(document.body,{childList:true,subtree:true});
    seen(".tabbar a:not(.on)").concat(page==="archive"?past():[]).forEach(function(x){ var l=el("link"); l.rel="prefetch"; l.href=x.href; document.head.append(l); });
  }
  // Back can bring this page up as it was. If the tour has ended since, it goes away
  addEventListener("pageshow",function(e){ if(!e.persisted) return; var w=document.querySelector(".wrap"); if(w) w.style.opacity=w.style.transition="";
    if(on&&!saved()){ on=false; close(); } else if(box){ tip.classList.add("on"); nudge(); } });
  if(!STEPS||!("inert" in root)) root.classList.remove("touring");
  else if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",show); else show();
})();
