package main

import "strings"

// 브라우저에 띄우는 메모장 화면. 외부 파일·글꼴·스크립트를 불러오지 않는다.
const pageHTML = `<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MIA 메모장</title>
<style>
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:#fff;color:#1b1b1b;
 font-family:"Malgun Gothic","Noto Sans CJK KR","Noto Sans KR","NanumGothic",sans-serif}
body{display:flex;flex-direction:column}
#tabs{background:#f0f0f0;height:40px;display:flex;align-items:flex-end;padding-left:8px;flex:none}
#tab{background:#fff;padding:8px 16px;min-width:210px;font-size:13px;display:flex;gap:10px;align-items:center;border-radius:6px 6px 0 0}
#tab i{width:12px;height:15px;border:1.5px solid #5a5a64;border-top:4px solid #4682c8;display:inline-block}
#menu{display:flex;padding:0 6px;border-bottom:1px solid #e5e5e5;flex:none;position:relative}
#menu>div{position:relative}
#menu button{background:none;border:0;font:inherit;font-size:14px;padding:6px 12px;cursor:default;border-radius:4px}
#menu button:hover,#menu button.on{background:#e6e6e6}
.drop{display:none;position:absolute;top:32px;left:0;background:#f9f9f9;min-width:230px;padding:4px;
 box-shadow:0 6px 18px #0002;border-radius:6px;z-index:5}
.drop.on{display:block}
.drop button{display:flex!important;justify-content:space-between;width:100%;text-align:left}
.drop kbd{font:inherit;color:#777}
#page{flex:1;overflow:auto;padding:10px 18px 160px}
#body,#reply{font:inherit;font-size:16px;line-height:1.55;white-space:pre-wrap;word-break:break-all;margin:0}
#body{user-select:text}
#reply{display:block;width:100%;border:0;outline:0;resize:none;padding:0;overflow:hidden;background:transparent;color:inherit;min-height:3em}
#status{background:#f3f3f3;height:30px;display:flex;align-items:center;padding:0 14px;font-size:12px;color:#4a4a4a;flex:none;gap:26px}
#status .l{min-width:120px}#status .n{flex:1}
#status .bad{color:#c42b1c}
#dlg{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#0003;align-items:center;justify-content:center}
#dlg.on{display:flex}#dlg>div{margin:15% auto 0}
#dlg>div{background:#fff;padding:22px 28px;width:440px;border-radius:8px;box-shadow:0 10px 30px #0003}
#dlg p{margin:0 0 22px;font-size:17px}#dlg small{display:block;color:#4a4a4a;margin-bottom:22px}
#dlg nav{display:flex;justify-content:flex-end;gap:8px}
#dlg nav button{font:inherit;font-size:14px;padding:7px 18px;min-width:96px;border:1px solid #d0d0d0;background:#fbfbfb;border-radius:4px}
#dlg nav button.p{background:#005fb8;color:#fff;border-color:#005fb8}
#lock{display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#f3f3f3}
#lock.on{display:block}
#lock>div{background:#fff;width:440px;margin:12% auto 0;padding:26px 28px;border-radius:8px;box-shadow:0 10px 30px #0002}
#lock p{margin:0 0 14px;font-size:17px}#lock small{display:block;color:#4a4a4a;margin-bottom:16px}
#lock input{width:100%;font:inherit;font-size:17px;padding:8px 10px;border:1px solid #c8c8c8;border-radius:4px}
#lock em{display:block;font-style:normal;color:#c42b1c;font-size:13px;min-height:20px;margin-top:8px}
#lock nav{display:flex;justify-content:flex-end;margin-top:10px}
#lock nav button{font:inherit;font-size:14px;padding:7px 18px;border:0;background:#005fb8;color:#fff;border-radius:4px}
#seal.ok{color:#0f7b0f}#seal.bad{color:#c42b1c}
</style></head>
<body>
<div id="tabs"><div id="tab"><i></i><span id="tabname">언니에게.mia</span></div></div>
<div id="menu">
 <div><button data-m="file">파일</button>
  <div class="drop" id="m-file">
   <button data-a="save">저장<kbd>Ctrl+S</kbd></button>
   <button data-a="quit">끝내기<kbd>Ctrl+W</kbd></button></div></div>
 <div><button data-m="edit">편집</button>
  <div class="drop" id="m-edit">
   <button data-a="clear">답장 지우기</button>
   <button data-a="revert">되돌리기 (마지막 저장)</button></div></div>
 <div><button data-m="view">보기</button>
  <div class="drop" id="m-view">
   <button data-a="zin">확대<kbd>Ctrl++</kbd></button>
   <button data-a="zout">축소<kbd>Ctrl+-</kbd></button>
   <button data-a="z0">기본 크기<kbd>Ctrl+0</kbd></button></div></div>
</div>
<div id="page"><pre id="body"></pre><textarea id="reply" spellcheck="false" rows="1"></textarea></div>
<div id="lock"><div><small>MIA 메모장</small><p>%%WORD_TEXT%%</p>
 <input id="word" type="text" autocomplete="off" autocapitalize="off" spellcheck="false"><em id="lockmsg"></em><nav><button id="open">열기</button></nav></div></div>
<div id="status"><span class="l" id="pos">줄 1, 열 1</span><span class="n" id="note"></span><span id="seal"></span>
 <span id="zoom">100%</span><span>MIA 서신 형식</span><span>S-07</span></div>
<div id="dlg"><div><small>MIA 메모장</small><p id="dlgq"></p><nav>
 <button class="p" data-d="save">저장</button><button data-d="nosave">저장 안 함</button><button data-d="cancel">취소</button></nav></div></div>
<script>
/* 오래된 브라우저에서도 돌도록 ES5 + XMLHttpRequest 만 쓴다 */
(function(){
"use strict";
var m=/[?&]t=([0-9a-f]+)/.exec(location.search),T=m?m[1]:"";
function $(i){return document.getElementById(i)}
function each(sel,f){var l=document.querySelectorAll(sel);for(var i=0;i<l.length;i++)f(l[i])}
function cls(e,c,on){var a=(" "+e.className+" ").replace(" "+c+" "," ");e.className=(on?a+" "+c:a).replace(/^\s+|\s+$/g,"")}
function has(e,c){return (" "+e.className+" ").indexOf(" "+c+" ")>=0}
function req(method,url,body,done,sync){var x=new XMLHttpRequest();x.open(method,url,!sync);x.setRequestHeader("X-Mia-Token",T);
 if(body!=null)x.setRequestHeader("Content-Type","text/plain;charset=utf-8");
 x.onreadystatechange=function(){if(x.readyState===4&&done){var j=null;try{j=JSON.parse(x.responseText)}catch(e){}done(x.status,j)}};
 try{x.send(body)}catch(e){if(done)done(0,null)}}
var body=$("body"),rep=$("reply");
var name="언니에게.mia",saved="",zoom=100,bodyLines=1,closed=false;
function crlf(s){return s.replace(/\r\n/g,"\n")}
function dirty(){return rep.value!==saved}
function grow(){rep.style.height="auto";rep.style.height=rep.scrollHeight+"px"}
function title(){var t=(dirty()?"*":"")+name;$("tabname").innerHTML="";$("tabname").appendChild(document.createTextNode(t));document.title=t+" - MIA 메모장"}
function note(t,bad){var n=$("note");n.innerHTML="";n.appendChild(document.createTextNode(t||""));n.className="n"+(bad?" bad":"")}
function pos(){var b=rep.value.slice(0,rep.selectionStart||0).split("\n");
 $("pos").innerHTML="줄 "+(bodyLines+b.length-1)+", 열 "+(b[b.length-1].length+1)}
function setZoom(z){zoom=Math.max(70,Math.min(250,z));var px=(16*zoom/100)+"px";body.style.fontSize=px;rep.style.fontSize=px;$("zoom").innerHTML=zoom+"%";grow()}
function save(after){req("POST","/api/save",rep.value,function(st,j){var ok=!!(j&&j.ok);
 if(ok){saved=rep.value;note(j.signed?"저장됨 · 언니의 서명을 찍었습니다":"저장됨")}else note("저장하지 못했습니다.",true);title();if(after)after(ok)})}
function ping(){if(!closed)req("GET","/api/ping",null,function(st){if(st===0)note("메모장 프로그램이 꺼졌습니다.",true)})}
function sendQuit(){var u="/api/quit?t="+T;if(navigator.sendBeacon){navigator.sendBeacon(u)}else{req("POST",u,"",null,true)}}
function bye(){closed=true;sendQuit();
 document.body.innerHTML='<p style="margin:40px;font-size:15px;color:#4a4a4a">메모장을 닫았습니다. 이 탭을 닫아도 됩니다.</p>';
 try{window.close()}catch(e){}}
function quit(){if(!dirty())return bye();$("dlgq").innerHTML="";$("dlgq").appendChild(document.createTextNode(name+"의 변경 내용을 저장하시겠습니까?"));cls($("dlg"),"on",true)}
function setReply(v){rep.value=v;grow();title();pos()}
function closeMenus(){each(".drop.on,#menu button.on",function(e){cls(e,"on",false)})}
var acts={save:function(){save()},quit:quit,clear:function(){setReply("")},revert:function(){setReply(saved)},
 zin:function(){setZoom(zoom+10)},zout:function(){setZoom(zoom-10)},z0:function(){setZoom(100)}};
each("#menu>div>button",function(b){b.onclick=function(e){var d=$("m-"+b.getAttribute("data-m")),open=has(d,"on");closeMenus();
 if(!open){cls(d,"on",true);cls(b,"on",true)}(e||window.event).cancelBubble=true}});
each("[data-a]",function(b){b.onclick=function(){closeMenus();acts[b.getAttribute("data-a")]();rep.focus()}});
document.onclick=closeMenus;
each("[data-d]",function(b){b.onclick=function(){var d=b.getAttribute("data-d");cls($("dlg"),"on",false);
 if(d==="save")save(function(ok){if(ok)bye()});else if(d==="nosave")bye();else rep.focus()}});
document.onkeydown=function(e){e=e||window.event;var k=(e.key||String.fromCharCode(e.keyCode||0)).toLowerCase(),c=e.keyCode;
 if(k==="escape"||c===27){closeMenus();cls($("dlg"),"on",false);return}
 if(!(e.ctrlKey||e.metaKey)){var lk=$("lock");if(document.activeElement!==rep&&!has(lk,"on")&&(e.key&&e.key.length===1||c===229))rep.focus();return}var hit=true;
 if(k==="s"||c===83)save();else if(k==="w"||c===87)quit();
 else if(k==="="||k==="+"||c===187||c===107)setZoom(zoom+10);else if(k==="-"||c===189||c===109)setZoom(zoom-10);
 else if(k==="0"||c===48)setZoom(100);else hit=false;
 if(hit){if(e.preventDefault)e.preventDefault();e.returnValue=false;return false}};
// 편지 본문을 누르거나 그 위에서 글자를 치면 답장 칸으로 간다
$("page").onclick=function(){var sel=window.getSelection?String(window.getSelection()):"";if(!sel)rep.focus()};
body.onmouseup=function(){var sel=window.getSelection?String(window.getSelection()):"";if(!sel)rep.focus()};
document.onkeypress=function(e){e=e||window.event;if(document.activeElement!==rep&&!e.ctrlKey)rep.focus()};
var onEdit=function(){grow();title();pos();note("")};
rep.oninput=onEdit;rep.onpropertychange=onEdit;rep.onkeyup=pos;rep.onclick=pos;rep.onselect=pos;
window.onbeforeunload=function(e){if(dirty()&&!closed){(e||window.event).returnValue="";return ""}};
if("onpagehide" in window)window.addEventListener("pagehide",function(){if(!closed)sendQuit()});
else window.onunload=function(){if(!closed)sendQuit()};
window.onresize=grow;
// 둘만 아는 말: 한글을 조합하는 중에 Enter 를 누르면 브라우저에 따라 keydown 이 229(조합 중)로 오거나 두 번 오고,
// 그때 읽은 칸에는 마지막 글자가 빠져 있다. → 조합 중이 아닌 keydown 의 Enter 에서 열고, 조합 중이었으면
// 조합이 끝난 뒤 오는 keyup 의 Enter 에서 연다. 답을 기다리는 동안은 다시 보내지 않는다(busy).
var busy=false,composing=false,sentOnDown=false,wordBox=$("word");
function tryWord(){var w=wordBox.value;if(!w||busy)return;busy=true;
 req("POST","/api/word",w,function(st,j){busy=false;if(j&&j.ok){if(j.repair){try{alert(j.repair)}catch(e){}}cls($("lock"),"on",false);loadLetter()}
  else{$("lockmsg").innerHTML="";$("lockmsg").appendChild(document.createTextNode((j&&j.error)||"%%WRONG_WORD_TEXT%%"));wordBox.select()}})}
$("open").onclick=tryWord;
if(wordBox.addEventListener){
 wordBox.addEventListener("compositionstart",function(){composing=true});
 wordBox.addEventListener("compositionend",function(){composing=false})}
wordBox.onkeydown=function(e){e=e||window.event;var k=e.keyCode||0;
 if(k===229||e.isComposing||composing)return;
 if(k===13){sentOnDown=true;tryWord()}};
wordBox.onkeyup=function(e){e=e||window.event;if((e.keyCode||0)!==13)return;
 if(!sentOnDown&&!composing)tryWord();sentOnDown=false};
function loadLetter(){
req("GET","/api/letter",null,function(st,d){if(st!==200||!d){note("편지를 불러오지 못했습니다.",true);return}
 name=d.name;title();
 if(d.locked){cls($("lock"),"on",true);try{$("word").focus()}catch(e){}ping();return}
 var sl=$("seal");sl.className=d.seal||"";sl.innerHTML=(d.seal==="ok"?"미아의 인장 확인됨":(d.seal==="bad"?"인장이 맞지 않음":""))+(d.rsig==="ok"?" · 언니의 서명 확인됨":(d.rsig==="bad"?" · 답장에 서명 없음":""));var b=crlf(d.body);body.appendChild(document.createTextNode(b));bodyLines=b.split("\n").length;
 saved=crlf(d.reply);rep.value=saved;grow();title();pos();try{rep.focus()}catch(e){}$("page").scrollTop=0;
 ping()})}
loadLetter();setInterval(ping,10000);
})();
</script></body></html>`

// pageFilled 는 화면 글자(%%…%%)를 상수로 채운 메모장 화면. 글자는 sealed.go 한 곳에서만 고친다.
var pageFilled = strings.NewReplacer("%%WORD_TEXT%%", wordText, "%%WRONG_WORD_TEXT%%", wrongWordText).Replace(pageHTML)
