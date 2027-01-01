// Sets dark or light before the page draws. The choice is made in Settings and stays on this device.
(function(){
  var KEY="leveraged-theme", root=document.documentElement, phone=window.matchMedia?matchMedia("(prefers-color-scheme: light)"):null;
  function get(){ try{ var t=localStorage.getItem(KEY); return t==="light"||t==="auto"?t:"dark"; }catch(e){ return "dark"; } }
  function apply(t){
    t=t||get(); var light=t==="light"||(t==="auto"&&!!phone&&phone.matches), m=document.querySelector('meta[name="theme-color"]');
    root.setAttribute("data-theme",light?"light":"dark");
    if(m) m.setAttribute("content",light?"#FFFFFF":"#0B0E14");
  }
  window.LevTheme={get:get,set:function(t){ try{ localStorage.setItem(KEY,t); }catch(e){} apply(t); }};
  apply();
  // Satoshi, the headline font. Its licence says it must come from Fontshare. Added here so a slow reply never holds up the page
  var f=document.createElement("link"); f.rel="stylesheet"; f.referrerPolicy="no-referrer";
  f.href="https://api.fontshare.com/v2/css?f[]=satoshi@500&display=swap"; document.head.appendChild(f);
  if(phone&&phone.addEventListener) phone.addEventListener("change",function(){ apply(); });
  addEventListener("storage",function(e){ if(e.key===KEY) apply(); });
  addEventListener("pageshow",function(e){ if(e.persisted) apply(); });
})();
// Pages slide the way the tabs are ordered: right to go forward, left to go back
(function(){
  var KEY="lev-from", ORDER=["index","learn","network","archive","day","settings","terms","privacy"];
  function place(path){ var f=/\/days\//.test(path)?"day":(path.split("/").pop()||"index").replace(/\.html$/,""); return ORDER.indexOf(f); }
  addEventListener("pagehide",function(){ try{ sessionStorage.setItem(KEY,place(location.pathname)); }catch(e){} });
  addEventListener("pageswap",function(){ try{ sessionStorage.setItem(KEY,place(location.pathname)); }catch(e){} });
  addEventListener("pagereveal",function(e){ var t=e.viewTransition; if(!t) return;
    try{ var from=sessionStorage.getItem(KEY), d=place(location.pathname)-Number(from);
      if(from!==null&&d&&t.types) t.types.add(d>0?"lv-fwd":"lv-back"); }catch(x){} });
})();
