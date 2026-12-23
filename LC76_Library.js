/* LC76 LIBRARY — shared script (Design Guidelines v2.0).
   Section menu: lights the section you are reading and slides the menu
   sideways so that item is always in view. Works with every menu pattern
   in the library (onclick getElementById, data-target, go('…')). */
(function(){
  function bar(){return document.querySelector('.toc-bar,#tocBar,.toc')}
  function targetOf(el){
    var d=el.getAttribute('data-target'); if(d) return d;
    var on=el.getAttribute('onclick')||'', m=on.match(/(?:getElementById|go|scrollToSection)\(\s*['"]([^'"]+)['"]/);
    if(m) return m[1];
    var h=el.getAttribute('href')||''; if(h.charAt(0)==='#'&&h.length>1) return h.slice(1);
    return null;
  }
  function setup(){
    var b=bar(); if(!b) return;
    var items=[].slice.call(b.querySelectorAll('a,button,span')).map(function(el){
      var id=targetOf(el), sec=id&&document.getElementById(id); return sec?{el:el,sec:sec}:null;
    }).filter(Boolean);
    if(!items.length) return;
    var current=null, ticking=false;
    function pinnedHeight(){
      var u=b.closest('.sticky-nav-unit,.sticky-wrap,#sticky-nav')||b; return u.getBoundingClientRect().bottom;
    }
    function update(){
      ticking=false;
      var line=pinnedHeight()+24, active=items[0];
      for(var i=0;i<items.length;i++){ if(items[i].sec.getBoundingClientRect().top<=line) active=items[i]; }
      if((window.innerHeight+window.scrollY)>=document.documentElement.scrollHeight-4) active=items[items.length-1];
      if(active===current) return;
      if(current){ current.el.classList.remove('lc-active'); current.el.removeAttribute('aria-current'); }
      current=active; active.el.classList.add('lc-active'); active.el.setAttribute('aria-current','true');
      var left=active.el.offsetLeft-(b.clientWidth-active.el.offsetWidth)/2;
      try{ b.scrollTo({left:Math.max(0,left),behavior:'smooth'}); }catch(e){ b.scrollLeft=Math.max(0,left); }
    }
    window.addEventListener('scroll',function(){ if(!ticking){ ticking=true; requestAnimationFrame(update);} },{passive:true});
    window.addEventListener('resize',update);
    update();
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',setup); else setup();
})();

/* Print type: fetch the print faces up front, so a PDF made straight away
   never falls back to a system font. */
(function(){
  if(!document.fonts||!document.fonts.load) return;
  ['400 10pt Oswald','500 10pt Oswald','600 10pt Oswald','700 10pt Oswald','400 10pt "Bebas Neue"','400 10pt "IBM Plex Mono"','500 10pt "IBM Plex Mono"','600 10pt "IBM Plex Mono"']
    .forEach(function(f){ try{ document.fonts.load(f); }catch(e){} });
})();

/* Wide tables: on a phone, a table wider than its box scrolls sideways
   inside it (class lc-scroll, styled in LC76_Library.css). Re-checked when
   the screen turns or a hidden section opens.
   Where a phone squeezes a column of long text (notes, descriptions) under
   140 px, that table's columns are marked once by the length of their
   longest cell — lc-col-long (120+ characters), lc-col-wide (60+) or
   lc-col-mid (28+) — so they keep a readable width and the table scrolls
   instead of squeezing them to a few words a line (13 Oct 2026). Since
   23 Dec 2026 (owner) this holds for the phone-standard tables (lc-table)
   too; there a shorter cell that runs to five or more lines also counts, and
   columns of 12-27 characters keep a small minimum (lc-col-short). Tables
   that stack on the phone are left alone. A box with more to the right
   carries an amber edge on that side (lc-more). */
(function(){
  var pending=false;
  function lineCount(cell){                                   // lines of text a reader sees in a cell
    var r=document.createRange(), ys=[], b, i, m; r.selectNodeContents(cell); b=r.getClientRects();
    for(i=0;i<b.length;i++){ if(b[i].width<1) continue; m=(b[i].top+b[i].bottom)/2;
      if(!ys.some(function(y){return Math.abs(y-m)<6;})) ys.push(m); }
    return ys.length;
  }
  function more(e){                                           // more columns off the right edge of this box?
    if(e&&e.classList&&e.classList.contains('lc-table-wrap')) e.classList.toggle('lc-more',e.scrollWidth-e.clientWidth-e.scrollLeft>4);
  }
  function eachCell(t,fn){                                    // every single-column cell with its true column (colspan and rowspan counted)
    var held=[], r, k, c, x, y, cell, cs, rs;
    for(r=0;r<t.rows.length;r++){ c=0;
      for(k=0;k<t.rows[r].cells.length;k++){ cell=t.rows[r].cells[k]; cs=cell.colSpan||1; rs=cell.rowSpan||1;
        while(held[r]&&held[r][c]) c++;
        if(cs===1) fn(cell,c);
        for(y=1;y<rs;y++){ held[r+y]=held[r+y]||[]; for(x=0;x<cs;x++) held[r+y][c+x]=true; }
        c+=cs; } }
  }
  function widen(t){
    if(t.getAttribute('data-lc-cols')||window.innerWidth>767||!t.offsetWidth) return;
    var mx=[], w=[], c, tight=false, std=t.classList.contains('lc-table'), lead=t.classList.contains('lc-table--lead');
    eachCell(t,function(cell,c){
      var L=cell.textContent.replace(/\s+/g,' ').trim().length, cw=cell.getBoundingClientRect().width;
      if(!(mx[c]>=L)) mx[c]=L; if(cw&&!(w[c]<=cw)) w[c]=cw;
      if(std&&!tight&&L>=12&&cw&&cw<120){ var n=lineCount(cell); if(n>=5&&L/n<=16) tight=true; }
    });
    for(c=0;c<mx.length;c++) if(mx[c]>=60&&w[c]<140) tight=true;
    t.setAttribute('data-lc-cols',tight?'1':'0'); if(!tight) return;
    eachCell(t,function(cell,c){
      if(lead&&c<mx.length-1) return;                         // lc-table--lead: the figures stay on screen, only the last column widens
      if(mx[c]>=120) cell.classList.add('lc-col-long');
      else if(mx[c]>=60) cell.classList.add('lc-col-wide');
      else if(mx[c]>=28) cell.classList.add('lc-col-mid');
      else if(std&&mx[c]>=12) cell.classList.add('lc-col-short');
    });
    t.classList.add('lc-cols');
  }
  function check(){
    pending=false;
    [].forEach.call(document.querySelectorAll('table'),function(t){
      if(t.classList.contains('lc-table')){           // a phone-standard table scrolls in its own wrap (DG S12.4)
        if(!/lc-table--stack|lc-ledger--/.test(t.className)) widen(t);
        more(t.parentElement); return;
      }
      widen(t);
      t.classList.remove('lc-scroll');
      var box=t.parentElement; if(!box||!t.offsetWidth) return;
      if(/auto|scroll/.test(getComputedStyle(box).overflowX)) return;   // its box already scrolls: a second scroller inside it hid the last column (calculators, 23 Dec 2026)
      if(t.scrollWidth>box.clientWidth+1||t.offsetWidth>box.clientWidth+1) t.classList.add('lc-scroll');
    });
  }
  function soon(){ if(!pending){ pending=true; setTimeout(check,60); } }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',check); else check();
  window.addEventListener('load',soon); window.addEventListener('resize',soon);
  document.addEventListener('scroll',function(e){ more(e.target); },true);
  document.addEventListener('click',soon,true); document.addEventListener('toggle',soon,true);
  // the columns are measured again once the library's fonts arrive (9 Dec 2026): a
  // first visit, before the fonts are stored, then lays out like every later one
  // only when a face arrived after the first measure, and in the same task, so the
  // table is never drawn unmarked (independent review, 9 Dec 2026)
  function remeasure(){
    [].forEach.call(document.querySelectorAll('table[data-lc-cols]'),function(t){
      t.removeAttribute('data-lc-cols'); t.classList.remove('lc-cols');
      [].forEach.call(t.querySelectorAll('.lc-col-long,.lc-col-wide,.lc-col-mid,.lc-col-short'),function(c){ c.classList.remove('lc-col-long','lc-col-wide','lc-col-mid','lc-col-short'); });
    });
    check();
  }
  if(document.fonts&&document.fonts.addEventListener) document.fonts.addEventListener('loadingdone',remeasure);
})();

/* Rows (Design Guidelines v2.1, S12.5): a label and its value share a
   line when the value's main line fits beside the label; otherwise the
   value goes under the label, as an iPhone does with long text. A second
   part of the fact (.lc-sub) always sits on its own line; if that line
   itself wraps beside the label, the value goes under the label too. All rows are reset, then all read, then all
   written, so the page is laid out once. Re-fitted when the screen turns,
   the fonts arrive, a hidden section opens or a card's content changes. */
(function(){
  var pending=false;
  function fit(){
    pending=false;
    var rows=[].slice.call(document.querySelectorAll('.lc-row'));
    if(!rows.length) return;
    rows.forEach(function(r){ r.classList.remove('lc-row--stack'); r.classList.add('lc-measure'); });
    var stack=rows.map(function(r){
      var v=r.querySelector('.lc-row-value'), l=r.querySelector('.lc-row-label');
      if(!v||!l||!v.offsetParent) return false;                 // hidden: decided when it is shown
      var lh=parseFloat(getComputedStyle(v).lineHeight)||20;
      return v.getBoundingClientRect().height>lh*1.5;           // main line wrapped beside the label
    });
    rows.forEach(function(r){ r.classList.remove('lc-measure'); });
    // a second line (.lc-sub) that wraps beside the label also sends the value under it
    var subWraps=rows.map(function(r,i){
      if(stack[i]) return false;
      var sub=r.querySelector('.lc-row-value .lc-sub'); if(!sub||!sub.offsetParent) return false;
      var lh=parseFloat(getComputedStyle(sub).lineHeight)||17;
      return sub.getBoundingClientRect().height>lh*1.5;
    });
    rows.forEach(function(r,i){ if(stack[i]||subWraps[i]) r.classList.add('lc-row--stack'); });
  }
  function later(){ if(!pending){ pending=true; requestAnimationFrame(fit); } }
  function start(){
    fit();
    if(window.ResizeObserver){
      var ro=new ResizeObserver(later);
      [].forEach.call(document.querySelectorAll('.lc-card-body,.lc-cards,.lc-content'),function(e){ ro.observe(e); });
    }
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',start); else start();
  window.addEventListener('resize',later);
  window.addEventListener('load',later);
  document.addEventListener('toggle',later,true);
  document.addEventListener('click',function(){ setTimeout(later,60); },true);
  if(document.fonts&&document.fonts.ready) document.fonts.ready.then(later);
  window.addEventListener('beforeprint',function(){
    [].forEach.call(document.querySelectorAll('.lc-row--stack'),function(r){ r.classList.remove('lc-row--stack'); });
  });
  window.addEventListener('afterprint',later);
})();

/* Phone-standard pages (S12): the menu jumps stop just below what stays
   pinned — masthead and menu, or on a short screen the menu alone — and
   the masthead height is handed to the stylesheet for that short-screen
   rule. */
(function(){
  function set(){
    var u=document.querySelector('.lc-sticky'); if(!u) return;
    var mh=u.querySelector('.lc-mh'), m=mh?mh.offsetHeight:0, root=document.documentElement;
    root.style.setProperty('--lc-mh-h',m+'px');
    // on a short screen only the menu stays pinned, so a jump stops below the menu alone
    // a masthead taller than a quarter of the screen (a large iPhone Text Size) scrolls
    // away too, and only the menu stays pinned, as on a short screen (9 Dec 2026)
    var tall=u.offsetHeight>window.innerHeight*0.25;   // the whole pinned bar, masthead and menu, keeps under a quarter (S12; batch 6)
    root.classList.toggle('lc-mh-scroll',tall);
    var short=tall||(window.matchMedia&&window.matchMedia('(max-height:500px)').matches);
    root.style.setProperty('--lc-sticky-h',((short?u.offsetHeight-m:u.offsetHeight)+6)+'px');
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',set); else set();
  window.addEventListener('resize',set);
  window.addEventListener('load',set);
  if(document.fonts&&document.fonts.ready) document.fonts.ready.then(set);
})();

/* Disclosure cards (DG S12.4): every one prints open, then each goes back
   as it was (9 Dec 2026). */
(function(){
  var shut=[];
  window.addEventListener('beforeprint',function(){
    shut=[].slice.call(document.querySelectorAll('details:not([open])'));
    shut.forEach(function(d){ d.setAttribute('open',''); });
  });
  window.addEventListener('afterprint',function(){
    shut.forEach(function(d){ d.removeAttribute('open'); }); shut=[];
  });
})();

/* calculators: a masthead taller than a quarter of the screen scrolls away and
   only the tab bar below it stays pinned (9 Dec 2026, batch 2 review) */
(function(){
  function set(){
    if(!document.body||!document.body.classList.contains('lc-calc')) return;
    var w=document.querySelector('.sticky-wrap'), h=w&&w.querySelector('.calc-masthead'); if(!h) return;
    var root=document.documentElement, tall=w.offsetHeight>window.innerHeight*0.25;
    root.classList.toggle('lc-calc-tall',tall);
    root.style.setProperty('--lc-calc-top',(-h.offsetHeight)+'px');
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',set); else set();
  window.addEventListener('resize',set);
  window.addEventListener('load',set);
  if(document.fonts&&document.fonts.ready) document.fonts.ready.then(set);
})();
