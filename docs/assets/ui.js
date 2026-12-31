// Shared behaviour for every page: sliding tab indicator, rolling numbers, panels that grow out of what you tapped,
// undo messages and human dates. Every animation is short, can be interrupted, and is skipped with reduced motion.
(function(){
  "use strict";
  var EASE="cubic-bezier(.2,.8,.2,1)", still=!!(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches)||!Element.prototype.animate;
  function num(n){ return Number(n).toLocaleString("en-CA"); }
  function make(cls,text){ var n=document.createElement("span"); n.className=cls; if(text!=null) n.textContent=text; return n; }

  // ---------- dates people say out loud ----------
  function isoDay(d){ return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0"); }
  function day(iso){
    var d=new Date(iso+"T12:00:00"), now=new Date(), y=new Date(); y.setDate(now.getDate()-1);
    if(iso===isoDay(now)) return "Today"; if(iso===isoDay(y)) return "Yesterday";
    var o={weekday:"short",month:"short",day:"numeric"}; if(d.getFullYear()!==now.getFullYear()) o.year="numeric";
    return d.toLocaleDateString("en-US",o);
  }
  function ago(ts){
    var t=new Date(ts), s=Math.round((Date.now()-t)/1000);
    if(s<60) return "Just now"; if(s<3600) return Math.floor(s/60)+"m ago"; if(s<43200||isoDay(t)===isoDay(new Date())) return Math.floor(s/3600)+"h ago";
    return day(isoDay(t));
  }

  // ---------- numbers that roll like an odometer. o: {from, pre, suf} ----------
  function roll(node,to,o){
    o=o||{}; var from=o.from||0, pre=o.pre||"", suf=o.suf||"", text=pre+num(to)+suf, id=node._roll=(node._roll||0)+1;
    if(still||from===to){ node.textContent=text; return; }
    var a=num(from).replace(/\D/g,"").split("").reverse(), end=num(to), left=end.replace(/\D/g,"").length, strips=[];
    node.textContent=pre;
    end.split("").forEach(function(ch){
      if(!/\d/.test(ch)){ node.append(ch); return; }
      var i=--left, s=+(a[i]||0), e=+ch, n=(e-s+10)%10; if(!n&&i<a.length){ node.append(ch); return; }
      var cell=make("od"), strip=make("od-s"); strip.setAttribute("aria-hidden","true");
      for(var k=0;k<=n;k++) strip.append(make("",String((s+k)%10)));
      cell.append(make("od-f",ch),strip); node.append(cell); strips.push([strip,n/(n+1)*100]);
    });
    node.append(suf);
    var last=null; strips.forEach(function(x){ last=x[0].animate([{transform:"none"},{transform:"translateY(-"+x[1]+"%)"}],{duration:480,easing:EASE,fill:"both"}); });
    var done=function(){ if(node._roll===id) node.textContent=text; };
    if(last) last.onfinish=done; else done();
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
    m.a=panel.animate(open?[small,solid,full]:[full,solid,small],{duration:open?320:240,easing:EASE,fill:"both"});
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
      if(d) c.animate([{transform:"translateY("+d+"px)"},{transform:"none"}],{duration:400,easing:EASE}); });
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

  window.LevUI={still:still,num:num,day:day,ago:ago,isoDay:isoDay,roll:roll,pill:pill,morph:morph,swap:swap,reorder:reorder,toast:toast,swipe:swipe};
})();
