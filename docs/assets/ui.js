// Shared behaviour for every page: sliding tab indicator, numbers that count up, panels that grow out of what you tapped,
// undo messages and human dates. Every animation is short, can be interrupted, and is skipped with reduced motion.
(function(){
  "use strict";
  var EASE="cubic-bezier(.2,.8,.2,1)", still=!!(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches)||!Element.prototype.animate;
  function num(n){ return Number(n).toLocaleString("en-CA"); }
  function make(cls,text){ var n=document.createElement("span"); n.className=cls; if(text!=null) n.textContent=text; return n; }

  // ---------- dates people say out loud ----------
  function isoDay(d){ return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0"); }
  function day(iso,noYear){  // noYear: where a heading above already says the year
    var d=new Date(iso+"T12:00:00"), now=new Date(), y=new Date(); y.setDate(now.getDate()-1);
    if(iso===isoDay(now)) return "Today"; if(iso===isoDay(y)) return "Yesterday";
    var o={weekday:"short",month:"short",day:"numeric"}; if(noYear!==true&&d.getFullYear()!==now.getFullYear()) o.year="numeric";
    return d.toLocaleDateString("en-US",o);
  }
  function ago(ts){
    var t=new Date(ts), s=Math.round((Date.now()-t)/1000);
    if(s<60) return "Just now"; if(s<3600) return Math.floor(s/60)+"m ago"; if(s<43200||isoDay(t)===isoDay(new Date())) return Math.floor(s/3600)+"h ago";
    return day(isoDay(t));
  }

  // ---------- XP and streak saved on this device (S = "leveraged-learn-v1"). Learn and Today share these rules ----------
  function gap(a,b){ return Math.round((new Date(b+"T12:00:00")-new Date(a+"T12:00:00"))/864e5); }
  function liveStreak(S){ if(!S.last||!S.streak) return 0; return gap(S.last,isoDay(new Date()))<=1+(S.freezes||0)?S.streak:0; }
  function addXP(S,n){ var t=isoDay(new Date()); S.xp=(S.xp||0)+n; if(!S.daily||S.daily.date!==t) S.daily={date:t,xp:0}; S.daily.xp+=n; }
  // Same rules as the database: a freeze covers each missed day; every 7-day milestone earns one (max 2)
  function bumpStreak(S){
    var t=isoDay(new Date()); if(S.last===t) return {newDay:false};
    var old=liveStreak(S)?S.streak:0, g=S.last?gap(S.last,t):null, used=0, earned=false;
    if(g!==null&&g>=1&&g-1<=(S.freezes||0)&&S.streak>0){ used=g-1; S.freezes=(S.freezes||0)-used; S.streak=S.streak+1; } else S.streak=1;
    if(S.streak%7===0&&(S.freezes||0)<2){ S.freezes=(S.freezes||0)+1; earned=true; }
    S.best=Math.max(S.best||0,S.streak); S.last=t; return {newDay:true,used:used,earned:earned,old:old};
  }
  // XP never goes down. The account's streak and freezes win unless this device has a newer day the account hasn't seen yet
  function applyProfile(S,p){ S.xp=Math.max(S.xp||0,p.xp_total||0); if(p.last_active&&(!S.last||p.last_active>=S.last)){ S.streak=p.streak; S.last=p.last_active; if(p.freezes!=null) S.freezes=p.freezes; } if(p.best_streak!=null) S.best=Math.max(S.best||0,p.best_streak); }

  // ---------- numbers that count up. o: {from, pre, suf, dp: decimals}. Only ever writes a finished, formatted number ----------
  function roll(node,to,o){
    o=o||{}; to=Number(to)||0; var from=Number(o.from)||0, id=node._roll=(node._roll||0)+1, t0=null, MS=300, dp=o.dp||0, unit=Math.pow(10,dp);
    function put(v){ node.textContent=(o.pre||"")+(dp?v.toLocaleString("en-CA",{minimumFractionDigits:dp,maximumFractionDigits:dp}):num(v))+(o.suf||""); }
    if(still||from===to){ put(to); return; }
    put(from);
    requestAnimationFrame(function step(t){
      if(node._roll!==id) return; if(t0===null) t0=t;
      var k=Math.min(1,(t-t0)/MS); put(k===1?to:Math.round((from+(to-from)*(1-Math.pow(1-k,3)))*unit)/unit); if(k<1) requestAnimationFrame(step);
    });
  }

  // ---------- the pill that slides under the chosen tab. Returns a function that moves it ----------
  function pill(box,sel){
    var ind=make("ind"); ind.setAttribute("aria-hidden","true"); box.classList.add("has-ind"); box.prepend(ind);
    function put(jump){
      var t=box.querySelector(sel); ind.hidden=!t; if(!t||!t.offsetWidth) return;
      if(jump) ind.style.transition="none";
      ind.style.width=t.offsetWidth+"px"; ind.style.height=t.offsetHeight+"px"; ind.style.transform="translate("+t.offsetLeft+"px,"+t.offsetTop+"px)";
      if(jump){ void ind.offsetWidth; ind.style.transition=""; }
      if(box.scrollWidth>box.clientWidth) box.scrollTo({left:t.offsetLeft-(box.clientWidth-t.offsetWidth)/2,behavior:still||jump?"auto":"smooth"});
    }
    put(true); if(window.ResizeObserver) new ResizeObserver(function(){ put(true); }).observe(box);
    if(document.fonts&&document.fonts.ready) document.fonts.ready.then(function(){ put(true); });
    return put;
  }

  // ---------- panels that grow out of the thing you tapped and shrink back into it ----------
  function shape(panel,el){
    if(!el||!el.isConnected) return null; var r=el.getBoundingClientRect(), p=panel.getBoundingClientRect();
    if(!r.width||r.bottom<=0||r.top>=innerHeight) return null;
    var rad=getComputedStyle(el).borderTopLeftRadius; if(/%/.test(rad)) rad=r.width/2+"px";
    return "inset("+[r.top-p.top,p.right-r.right,p.bottom-r.bottom,r.left-p.left].map(function(v){ return Math.max(0,v)+"px"; }).join(" ")+" round "+rad+")";
  }
  // open: true to grow, false to shrink. Calling it again mid-way turns the same animation around
  function morph(panel,el,open,done){
    var m=panel._morph; panel.style.pointerEvents=open?"":"none"; if(still){ if(done) done(); return; }
    if(m){ m.done=done; if(m.open!==open){ m.open=open; m.a.reverse(); } return; }
    var clip=shape(panel,el), small=clip?{clipPath:clip,opacity:0}:{transform:"translateY(16px)",opacity:0},
      full=clip?{clipPath:"inset(0px 0px 0px 0px round 0px)",opacity:1}:{transform:"none",opacity:1};
    m=panel._morph={open:open,done:done};
    var solid={opacity:1,offset:open?.2:.8};  // see-through only for a moment, so two texts never overlap
    m.a=panel.animate(open?[small,solid,full]:[full,solid,small],{duration:open?300:240,easing:EASE,fill:"both"});
    m.a.onfinish=function(){ var d=m.done; panel._morph=null; if(d) d(); m.a.cancel(); };
  }

  // ---------- swap an icon: the old one shrinks away while the new one turns in ----------
  function swap(node,html){
    if(still||!node.firstElementChild){ node.innerHTML=html; return; }
    var old=node.firstElementChild.cloneNode(true), r=node.firstElementChild.getBoundingClientRect(), p=node.getBoundingClientRect(), cs=getComputedStyle(node);
    node.innerHTML=html; var now=node.firstElementChild;
    old.style.cssText="position:absolute;width:"+r.width+"px;height:"+r.height+"px;left:"+(r.left-p.left-parseFloat(cs.borderLeftWidth))+"px;top:"+(r.top-p.top-parseFloat(cs.borderTopWidth))+"px"; node.append(old);
    old.animate([{transform:"none",opacity:1},{transform:"scale(.4) rotate(45deg)",opacity:0}],{duration:160,fill:"both"}).onfinish=function(){ old.remove(); };
    if(now) now.animate([{transform:"scale(.4) rotate(-45deg)",opacity:0},{transform:"none",opacity:1}],{duration:240,easing:EASE,delay:60,fill:"backwards"});
  }

  // ---------- rows that slide to their new places. change() reorders the children of box ----------
  function reorder(box,change){
    var was=new Map(); Array.prototype.forEach.call(box.children,function(c){ was.set(c,c.offsetTop); });
    change(); if(still) return;
    Array.prototype.forEach.call(box.children,function(c){ var d=was.has(c)?was.get(c)-c.offsetTop:0;
      if(d) c.animate([{transform:"translateY("+d+"px)"},{transform:"none"}],{duration:300,easing:EASE}); });
  }

  // ---------- one message at a time. undo: adds an Undo button and stays for 5 seconds ----------
  var cur=null;
  function toast(text,undo,after){
    if(cur) cur(false);
    var t=document.createElement("div"), msg=make("toast-m",text), timer; t.className="toast"; t.setAttribute("role","status"); t.append(msg);
    function end(undone){ if(!t.isConnected) return; clearTimeout(timer); cur=null; t.remove(); if(undone){ if(undo) undo(); } else if(after) after(); }
    if(undo){ var b=document.createElement("button"); b.type="button"; b.textContent="Undo"; b.addEventListener("click",function(){ end(true); }); t.append(b); }
    document.body.append(t); cur=end; timer=setTimeout(function(){ end(false); },undo?5000:2600);
  }
  // Leaving the page counts as "didn't undo"
  addEventListener("pagehide",function(){ if(cur) cur(false); });

  // ---------- drag a sheet down by its top to close it ----------
  function swipe(handle,sheet,close){
    var y0=null, dy=0; handle.style.touchAction="none";
    handle.addEventListener("pointerdown",function(e){ if(e.target.closest("button,a")) return; y0=e.clientY; dy=0; handle.setPointerCapture(e.pointerId); sheet.style.transition="none"; });
    handle.addEventListener("pointermove",function(e){ if(y0===null) return; dy=Math.max(0,e.clientY-y0); sheet.style.transform="translateY("+dy+"px)"; });
    function up(){ if(y0===null) return; y0=null; sheet.style.transition=""; if(dy>88) close(); else sheet.style.transform=""; }
    handle.addEventListener("pointerup",up); handle.addEventListener("pointercancel",up);
  }

  // Things that act as buttons work with Enter and Space too
  document.addEventListener("keydown",function(e){ if((e.key==="Enter"||e.key===" ")&&e.target.matches&&e.target.matches('[role="button"]:not(button):not(a)')){ e.preventDefault(); e.target.click(); } });
  // Keep fixed buttons above the phone's keyboard: --kb is the height it covers
  var vv=window.visualViewport;
  if(vv){ var fit=function(){ var k=vv.scale>1.05?0:Math.round(innerHeight-vv.height-vv.offsetTop); document.documentElement.style.setProperty("--kb",(k>80?k:0)+"px"); }; vv.addEventListener("resize",fit); vv.addEventListener("scroll",fit); }

  // ---------- schools: every university and college in Canada and the US, fetched once and only when a page asks ----------
  // Returns a promise of search(text, how many), which gives [[name to save, province or state], …], best first. Nothing typed: the usual ones
  var here=document.currentScript&&document.currentScript.src, list=null;
  function bare(t){ return t.normalize("NFD").replace(/[\u0300-\u036f'’.]/g,"").toLowerCase().replace(/&/g," and ").replace(/[^a-z0-9]+/g," ").trim(); }
  function schools(){
    return list=list||fetch(new URL("schools.json"+(here.match(/\?.*/)||[""])[0],here)).then(function(r){ if(!r.ok) throw Error("schools "+r.status); return r.json(); }).then(function(d){
      var n=d.top.length, all=d.top.concat(d.list).map(function(x,i){ var name=bare(x[0]), place=d.places[x[1]], more=bare(x[2]||"");
        return {out:[x[0],x[0].slice(-place.length-2)==="("+place+")"?"":place],i:i,name:name.replace(/^(the )?(university of |universite de )?/,""),short:" "+(i<n?more+" "+name:more)+" ",own:" "+name+" "+more,find:" "+name+" "+more+" "+bare(place)}; });
      return function(text,many){
        var q=bare(text), words=q.split(" ").filter(function(w,i,a){ return a.length===1||!/^(university|of|the)$/.test(w); }), key=words.join(" ");
        if(!q) return all.slice(0,many).map(function(s){ return s.out.slice(); });
        function has(t){ return words.every(function(w){ return t.indexOf(" "+w)>=0; }); }
        // First an exact short name ("nait") or one of the usual ones, then names that start with it, then names that have it. A province or state comes last. Ties: bigger schools
        function rank(s){ return (s.short.indexOf(" "+q+" ")>=0?0:s.i<n?1:s.name.indexOf(key)===0?2:has(s.own)?3:4)*1e5+s.i; }
        return all.filter(function(s){ return has(s.find); }).sort(function(a,b){ return rank(a)-rank(b); }).slice(0,many).map(function(s){ return s.out.slice(); });
      };
    }).catch(function(e){ list=null; throw e; });
  }

  window.LevUI={schools:schools,liveStreak:liveStreak,addXP:addXP,bumpStreak:bumpStreak,applyProfile:applyProfile,still:still,num:num,day:day,ago:ago,isoDay:isoDay,roll:roll,pill:pill,morph:morph,swap:swap,reorder:reorder,toast:toast,swipe:swipe};
})();
