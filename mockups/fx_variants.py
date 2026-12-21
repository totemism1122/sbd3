"""최고 기록 팝업 등장 효과 후보 — 실제 앱에 덧씌워 녹화하기 위한 CSS/JS (견본용, 앱 코드 아님)"""
BASE_OFF = ".prcard{animation:none} "
FX = [
 ("1 떠오르기", "", ""),   # 앱 기본: 아래에서 살짝 떠오르며 나타남
 ("2 튀어 오르기", BASE_OFF + ".prcard{animation:fxPop .5s cubic-bezier(.34,1.56,.64,1) both}"
   "@keyframes fxPop{from{opacity:0;transform:scale(.55)}to{opacity:1;transform:none}}", ""),
 ("3 숫자 올라가기", ".prhead span{visibility:hidden}.prchip{animation:fxChip .35s cubic-bezier(.34,1.56,.64,1) 1.05s both}"
   "@keyframes fxChip{from{opacity:0;transform:scale(.4)}}",
  """(function(){var sp=document.querySelector('.prhead span');var to=parseFloat(sp.textContent);var from=parseFloat((document.querySelector('.prbody p').textContent.match(/최고 ([0-9.]+)/)||[0,to])[1]);
  var t0=performance.now()+300;sp.style.visibility='visible';(function f(n){var k=Math.min(1,Math.max(0,(n-t0)/800));var e=1-Math.pow(1-k,3);sp.textContent=(from+(to-from)*e).toFixed(1).replace(/\\.0$/,'')+' kg';if(k<1)requestAnimationFrame(f)})(performance.now())})();"""),
 ("4 빛 지나가기", ".prhead{position:relative;overflow:hidden}.prhead::after{content:'';position:absolute;top:-20%;bottom:-20%;width:40%;left:-60%;"
   "background:linear-gradient(100deg,transparent,rgba(255,255,255,.55),transparent);transform:skewX(-18deg);animation:fxShine .8s ease-in-out .45s both}"
   "@keyframes fxShine{to{left:130%}}", ""),
 ("5 꽃가루", BASE_OFF + ".prcard{animation:fxPop .5s cubic-bezier(.34,1.56,.64,1) both}@keyframes fxPop{from{opacity:0;transform:scale(.55)}}"
   ".fxbit{position:fixed;width:8px;height:12px;border-radius:2px;z-index:95;pointer-events:none;animation:fxFall 1.4s cubic-bezier(.2,.7,.3,1) both}"
   "@keyframes fxFall{from{transform:translate(0,0) rotate(0)}to{transform:translate(var(--dx),var(--dy)) rotate(var(--r));opacity:0}}",
  """(function(){var r=document.querySelector('.prhead').getBoundingClientRect(),cs=['#1F7A44','#E0B10A','#0B4EA2','#E8607A','#4FA97A'];
  for(var i=0;i<28;i++){var b=document.createElement('i');b.className='fxbit';var a=Math.random()*Math.PI*2,d=90+Math.random()*140;
  b.style.left=(r.left+r.width/2)+'px';b.style.top=(r.top+10)+'px';b.style.background=cs[i%5];
  b.style.setProperty('--dx',Math.cos(a)*d*1.2+'px');b.style.setProperty('--dy',(-Math.abs(Math.sin(a))*d-40)+'px');b.style.setProperty('--r',(Math.random()*720-360)+'deg');
  b.style.animationDelay=(0.15+Math.random()*0.15)+'s';document.body.appendChild(b);}})();"""),
]
