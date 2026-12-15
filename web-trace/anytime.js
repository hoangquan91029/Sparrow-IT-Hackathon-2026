"use strict";
const $ = id => document.getElementById(id);
const fmt = (x,k=2) => Number.isFinite(x) ? x.toLocaleString("vi-VN",{minimumFractionDigits:k,maximumFractionDigits:k}) : "–";
const sec = x => fmt(x)+" s";
const labels = {start:"Khởi động",launch:"Mở worker",restart:"Đổi seed",extend:"Cấp thêm vòng GLS",compress:"Chuyển sang nén",stop:"Dừng worker",exit:"Trả CPU",feasible:"Block khả thi",validated:"Đã xác nhận",mixed:"Ghép nhiều block",tail:"Xếp phần dư",reject:"Loại ứng viên",finish:"Kết thúc"};
const explain = {
  global:"Bắt đầu tính giờ chung cho tất cả worker và bộ kiểm tra.",
  complexity:"Chọn số bộ dựa trên số mảnh, số đỉnh và giới hạn diện tích.",
  ranking:"Chọn lại kích thước block và seed theo lợi ích dự kiến trên mỗi giây.",
  progress:"Block vẫn cải thiện. Cấp thêm vòng theo chi phí đo được.",
  sample:"Tiếp tục quan sát trước khi quyết định đổi giai đoạn.",
  plateau:"Tiến độ chậm lại. Thử nén block khả thi hiện tại.",
  stale:"Nén chưa mang lại tiến bộ đủ nhanh. Nhường CPU để thử phương án khác.",
  soft:"Đã qua mốc mềm và không còn đủ tín hiệu cải thiện.",
  budget:"Giữ thời gian để dừng, kiểm tra và ghi kết quả.",
  exhausted:"Không còn tác vụ phù hợp trong ngân sách an toàn.",
  area:"Đã chạm cận trên diện tích.",quota:"Điều chỉnh theo giới hạn CPU.",
  block:"Đã kiểm tra riêng block. Bộ điều phối sẽ thử nhân và ghép trên tấm vải.",
  prefix:"So sánh ghép thẳng, xoay 180° và thay đổi số bản sao.",
  holes:"Thử chèn đủ mảnh cho từng bộ vào phần dư và các khoảng trống.",
  repeat:"Kế hoạch nhân block đã qua kiểm tra hình học.",
  mixed:"Kế hoạch ghép các block đã qua kiểm tra hình học.",
  tail:"Đã kiểm tra toàn bộ phương án sau khi chèn thêm mảnh.",
  heartbeat:"Worker ngừng cập nhật tiến độ.",ok:"Worker đã kết thúc và nhường CPU.",
  crash:"Worker gặp lỗi. Giữ kết quả đã xác nhận.",timeout:"Worker vượt thời gian chờ.",
  errors:"Dữ liệu worker không hợp lệ."
};
const initNames={warm:"khởi tạo từ block đã lưu",original:"khởi tạo gốc",boundary:"đặt sát biên"};
const tag = e => e.action==="feasible"?"feasible":e.action==="validated"||e.action==="finish"?"valid":"search";
const nameOf = e => (e.id?"W"+e.id+" · ":"")+labels[e.action]+(e.gain?" · "+e.n+" bộ":"")+(e.action==="restart"?" "+e.seed:"");
let data,events,mode="D",cursor=0,playing=false,epoch=0,origin=0,lastFrame=null,request=0;
window.runs={};
function load(){
  pause();
  const key=$("file").value+"-"+mode;
  const token=++request;
  for(const m of ["C","D"])$(m).setAttribute("aria-pressed",m===mode);
  $("view").hidden=true;$("error").hidden=true;
  function ready(){
    if(token!==request)return;
    data=window.runs[key];events=data.events;
    $("seek").max=events[0].hard; $("seek").step="0.0001";
    $("limits").textContent=events[0].soft+" / "+events[0].hard+" s";
    $("dim").textContent=data.d.L+" × "+data.d.W+" mm";
    $("view").hidden=false;
    lastFrame=null;
    show(Math.max(0,events.findLastIndex(e=>e.gain)));
  }
  if(window.runs[key])return ready();
  const el=document.createElement("script");
  el.src="anytime-data/"+key+".js";
  el.onload=ready;
  el.onerror=()=>{$("error").hidden=false;$("error").textContent="Không đọc được bản ghi "+key;};
  document.head.appendChild(el);
}
function cloth(key){
  if(lastFrame===key)return;
  lastFrame=key;
  const el=$("cloth"),ctx=el.getContext("2d"),d=data.d;
  ctx.setTransform(el.width/d.L,0,0,el.height/d.W,0,0);ctx.clearRect(0,0,d.L,d.W);
  const palette=["#0c9786","#4982ce","#de9142","#8464be","#428891","#d46d6a","#678e51"];
  for(const [i,set,x,y,a] of data.frames[key]||[]){
    const p=d.pieces[i];
    ctx.save();ctx.translate(x,y);ctx.rotate(a);ctx.beginPath();
    if(p.radius)ctx.arc(0,0,p.radius,0,Math.PI*2);
    else {
      const [u,v]=p.vertices[0];
      for(const [px,py] of p.vertices)ctx.lineTo(px-u,py-v);
      ctx.closePath();
    }
    ctx.fillStyle=palette[(set-1)%palette.length];ctx.fill();
    ctx.strokeStyle="#153345";ctx.lineWidth=1.65;ctx.stroke();ctx.restore();
  }
}
function graph(row){
  const w=Math.max(235,$("graph").clientWidth),h=100,hard=events[0].hard,soft=events[0].soft;
  const gains=events.filter(e=>e.gain),lo=Math.max(0,(gains[0]?.n||1)-1),hi=events.at(-1).best+1;
  const x=t=>28+(w-48)*t/hard, y=n=>70-55*(n-lo)/(hi-lo);
  let s='<svg aria-label="Lịch sử số bộ theo thời gian" viewBox="0 0 '+w+' '+h+'">';
  let curve="",dots="";
  for(const n of [lo,hi-1]){
    s+='<text x="0" y="'+(y(n)+4)+'" fill="#587183" font-size="12">'+n+'</text><path d="M28 '+y(n)+'H'+(w-20)+'" stroke="#e4ebee"/>';
  }
  for(let t=0;t<=hard;t+=30){
    s+='<path d="M'+x(t)+' 7V78" stroke="'+(t===soft?"#b0721c":"#c7d6dc")+'" stroke-dasharray="4 3"/><text x="'+x(t)+'" y="94" text-anchor="middle" font-size="11" fill="#526b7d">'+t+' s</text>';
  }
  for(const e of gains){
    curve+=(curve?"H"+x(e.t)+"V":"M"+x(e.t)+" ")+y(e.n);
    dots+='<circle cx="'+x(e.t)+'" cy="'+y(e.n)+'" r="3" fill="'+(e.t<=row.t?"#087c6b":"#a8bdc8")+'"/>';
  }
  if(curve)s+='<path d="'+curve+'H'+x(events.at(-1).t)+'" stroke="#92b4b7" fill="none" stroke-width="2"/>';
  s+=dots+'<path d="M'+x(row.t)+' 2V79" stroke="#183e57" stroke-width="2"/>';
  if(row.best)s+='<circle cx="'+x(row.t)+'" cy="'+y(row.best)+'" r="5" stroke="white" stroke-width="2" fill="#087c6b"/>';
  $("graph").innerHTML=s+"</svg>";
}
function jumpButton(index,history=false){
  const e=events[index],b=document.createElement("button"),s=document.createElement("span");
  s.textContent=sec(e.t);b.className=tag(e)+(index===cursor?" now":"");
  b.append(s,history?e.n+" bộ":nameOf(e));
  b.onclick=()=>jump(index);return b;
}
function show(i){
  cursor=Math.max(0,Math.min(events.length-1,i));
  const row=events[cursor],first=events[0],final=row.action==="finish";
  $("seek").value=row.t;
  $("step").textContent=(cursor+1)+" / "+events.length;
  $("prev").disabled=$("first").disabled=cursor===0;
  $("next").disabled=$("end").disabled=final;
  $("elapsed").textContent=sec(row.t);$("left").textContent=sec(Math.max(0,first.hard-row.t));
  $("reserve").textContent="Dự phòng "+sec(row.reserve);
  $("n").textContent=row.best+" bộ";$("cpu").textContent=row.active+" / "+row.cpu;
  $("action").textContent=nameOf(row);$("action").className=tag(row);
  let why=explain[row.reason]||row.reason;
  if(row.action==="start")why+=" Cận diện tích "+row.upper+" bộ.";
  if(row.action==="tail")why+=" Từ "+row.prefix+" đến "+row.target+" bộ, seed "+row.seed+".";
  if(row.action==="launch"||row.action==="restart")why+=" W"+row.id+" dùng "+initNames[row.init]+".";
  if(row.work_s)why+=" Đợt này dự kiến "+sec(row.work_s)+".";
  if(row.action==="validated")why+=" Dài "+fmt(row.length)+" mm, cách nhau ít nhất "+fmt(row.gap,4)+" mm.";
  $("why").textContent=why;
  const workers=new Map(),decisions=new Map(),log=[],hist=[];
  const filter=$("filter").value;
  let stamp=0;
  for(let j=0;j<events.length;j++){
    const e=events[j];
    if(e.gain)hist.push(jumpButton(j,true));
    if(j>cursor)continue;
    if(e.gain)stamp=e.t;
    if(e.id){
      workers.set(e.id,e);
      if(e.action!=="feasible")decisions.set(e.id,e);
    }
    if(filter==="all"||filter==="gain"&&e.gain||filter==="restart"&&e.action==="restart"||filter==="decide"&&!["extend","feasible"].includes(e.action))log.push(j);
  }
  $("history").replaceChildren(...hist);
  $("log").replaceChildren(...log.reverse().slice(0,60).map(j=>jumpButton(j)));
  if(!log.length)$("log").textContent="Chưa có sự kiện loại này.";
  $("log").scrollTop=0;
  $("summary").textContent=workers.size+" lượt · "+[...workers.values()].filter(w=>w.trial).length+" lần đổi seed";
  const rows=[];
  for(const w of [...workers.values()].sort((a,b)=>(a.action==="exit")-(b.action==="exit")||a.id-b.id)){
    const tr=document.createElement("tr"),e=decisions.get(w.id),done=w.action==="exit";
    tr.className=w.id===row.id?"focus":done?"past":"";
    const cells=["W"+w.id,w.k,w.seed,done?"Đã dừng":w.action==="stop"?"Đang dừng":w.phase===2?"Nén":w.phase===1?"Khám phá":"Khởi tạo",fmt(w.iters,0),done?"–":fmt(w.depth,0),fmt(w.cost*1000,3),fmt(w.width||null),fmt(w.pitch||null),w.density?fmt(100*w.density,1)+"%":"–",fmt(w.rate,3),fmt(w.estimate,1),labels[e.action]];
    for(const value of cells){const td=document.createElement("td");td.textContent=value;tr.append(td);}
    tr.title=initNames[w.init]+" · "+(explain[e.reason]||e.reason);
    rows.push(tr);
  }
  $("workers").replaceChildren(...rows);
  $("caption").textContent=final?"Kết quả cuối đã kiểm tra":row.best?"Lần đầu đạt "+row.best+" bộ lúc "+sec(stamp):"Đang chờ phương án đầu tiên";
  cloth(final?"final":row.best);graph(row);
}
function pause(){playing=false;$("play").textContent="▶ Phát";}
function jump(i){pause();show(i);}
function tick(){
  if(!playing)return;
  const t=origin+(performance.now()-epoch)/1000*parseFloat($("speed").value);
  let i=cursor;
  while(i+1<events.length&&events[i+1].t<=t)i++;
  if(i!==cursor)show(i);
  if(cursor===events.length-1)pause();else requestAnimationFrame(tick);
}
function resetClock(){epoch=performance.now();origin=events[cursor].t;}
$("play").onclick=()=>{
  if(playing)return pause();
  if(cursor===events.length-1)show(0);
  playing=true;$("play").textContent="Ⅱ Dừng";resetClock();tick();
};
$("first").onclick=()=>jump(0);$("end").onclick=()=>jump(events.length-1);
$("prev").onclick=()=>jump(cursor-1);$("next").onclick=()=>jump(cursor+1);
$("speed").onchange=resetClock;$("filter").onchange=()=>show(cursor);
$("seek").oninput=e=>jump(Math.max(0,events.findLastIndex(row=>row.t<=Number(e.target.value))));
$("file").onchange=load;
for(const m of ["C","D"])$(m).onclick=()=>{mode=m;load();};
window.onresize=()=>{if(events)graph(events[cursor]);};
document.addEventListener("keydown",e=>{
  if(!events||["SELECT","INPUT"].includes(e.target.tagName))return;
  if(e.key==="ArrowLeft")jump(cursor-1);else if(e.key==="ArrowRight")jump(cursor+1);
});
for(const key of window.files)$("file").add(new Option(key+".json",key));
if(window.files.length)load();
