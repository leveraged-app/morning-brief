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
  if(phone&&phone.addEventListener) phone.addEventListener("change",function(){ apply(); });
  addEventListener("storage",function(e){ if(e.key===KEY) apply(); });
  addEventListener("pageshow",function(e){ if(e.persisted) apply(); });
})();
