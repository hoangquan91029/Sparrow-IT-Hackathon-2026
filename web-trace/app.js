'use strict'
const $=id=>document.getElementById(id)
const icons={help:'M12 22a10 10 0 1 0 0-20 10 10 0 1 0 0 20 M9 9a3 3 0 1 1 4 3q-1 .5-1 2 M12 17h.01',info:'M12 22a10 10 0 1 0 0-20 10 10 0 1 0 0 20 M12 11v6 M12 7h.01',down:'M6 9l6 6 6-6',file:'M5 3h9l5 5v13H5Z M14 3v6h5 M8 13h8 M8 17h5',minus:'M5 12h14',plus:'M5 12h14 M12 5v14',expand:'M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6',download:'M4 16v4h16v-4 M12 3v12 M7 10l5 5 5-5',palette:'M20 15q-1 1-4 0t-2 3q1 4-3 4a10 10 0 1 1 9-7 M7 11h.1 M10 7h.1 M15 7h.1 M18 11h.1',prev:'M16 5l-7 7 7 7',next:'M8 5l7 7-7 7',start:'M6 5v14 M18 5l-8 7 8 7Z',end:'M18 5v14 M6 5l8 7-8 7Z',play:'M6 4l13 8-13 8Z',pause:'M6 4h4v16H6Z M14 4h4v16h-4Z',log:'M4 6h.2 M8 6h13 M4 12h.2 M8 12h13 M4 18h.2 M8 18h13',close:'M6 6l12 12 M6 18 18 6',tick:'M4 12l5 5L20 6'}
const icon=k=>'<i><svg viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="'+(['play','pause'].includes(k)?'currentColor':'none')+'" aria-hidden="true"><path d="'+icons[k]+'"/></svg></i>'
document.querySelectorAll('[data-i]').forEach(x=>x.outerHTML=icon(x.dataset.i))
const stages=['Đầu vào','Đặt mảnh','Tối ưu','Nhân khối','Kiểm tra']
const fmt=(x,n=2)=>Number(x).toLocaleString('vi-VN',{maximumFractionDigits:n}), mm=v=>fmt(v)+' mm', pct=v=>fmt(v*100)+'%', ang=v=>fmt((v%360+360)%360,2)+'°'
const names={Start:'Khởi tạo',ExplFeas:'Khám phá',CmprFeas:'Nén khối',Final:'Chốt khối'}
const palette=['#3a9fa1','#8396db','#ec9272','#65c5aa','#cb92c8','#56abd9','#c1c977','#5885c0','#b68dd7','#e2b05e','#51b8c9','#939fc8','#cf828b','#87c985','#739fbc','#b1a1c5']
const index=window.sparrowIndex
let data,mode='D',k=1,run,block,unit,steps=[],starts=[],cursor=0,playing=false,timer,preview=true,bySet=false,pin=null
let zoom=1,pan=[0,0],hits=[],drag,version=0,query='',matches=[],highlight=0,loadedTag=''
const current=()=>steps[cursor], winner=()=>run.choice.k
const cache=new Map()
function load(group,key){
  if(!index[group]?.includes(key))return
  stop()
  const token=++version,tag=group+'/'+key
  hideList();$('group').value=group;$('key').value='set_'+key+'.json'
  $('error').hidden=true
  if(cache.has(tag))return openData(cache.get(tag))
  const script=document.createElement('script')
  script.src='data/'+tag+'.js'
  script.onload=()=>{script.remove();if(token===version)openData(cache.get(tag))}
  script.onerror=()=>{if(token===version){$('error').hidden=false;$('error').textContent='Không tìm thấy dữ liệu. Hãy mở index.html trong thư mục đã giải nén cùng thư mục data.'}}
  document.head.appendChild(script)
}
window.sparrowData=d=>{
  if(cache.size>=8)cache.delete(cache.keys().next().value)
  cache.set(d.group+'/'+d.key,d)
}
function openData(d){
  data=d;loadedTag=d.group+'/'+d.key;$('key').value='set_'+d.key+'.json'
  $('app').hidden=false
  unit=d.parts.reduce((s,p)=>s+p.quantity,0)
  for(const p of d.parts){
    const path=new Path2D()
    p.vertices.forEach(([x,y],i)=>i?path.lineTo(x,y):path.moveTo(x,y));path.closePath()
    p.path=path
  }
  setMode(mode)
}
function setMode(m){
  stop();mode=m;run=data[m];k=winner()
  for (const x of 'AD')$(x).setAttribute('aria-pressed',String(mode===x))
  $('result').innerHTML=run.n+' bộ · <em>'+pct(run.util)+'</em>'
  $('schedule').textContent=(m==='D'?'Chạy song song':'Chạy tuần tự')+' · Chọn một khối để xem cách xếp'
  $('origin').textContent=({recorded:'Ghi riêng ở 10% ngân sách. Bước đặt mảnh lấy từ Sparrow, các mốc tối ưu được lấy mẫu. Nhân khối phát lại từ JSON cuối.',standard:'Benchmark 12 / 18 / 25 giây. Phát lại bố cục đầu và cuối từ dữ liệu đã lưu, không có tọa độ trung gian.',train1000:'Thử nhanh 24 / 36 / 50 ms. Phát lại bố cục đầu và cuối từ dữ liệu đã lưu, không có tọa độ trung gian.'})[data.group]
  setup('preview')
}
function setup(where,progress){
  stop();block=run.blocks[k-1];steps=[];starts=[]
  const add=(phase,s)=>{if(starts[phase]===undefined)starts[phase]=steps.length;steps.push({phase,...s})}
  add(0,{})
  let n=0
  if(block.tries.length)for(const [id,width,ev,loss,boundary] of block.tries){
    if(loss!==null)n++
    add(1,{id,width,ev,loss,boundary,n})
  }else block.init.forEach(([id],i)=>add(1,{n:i+1,width:block.iw,id}))
  block.frames.forEach(([label,t,width,poses],i)=>add(2,{label,t:t??block.log.at(-1)?.[0],width,poses,i}))
  const choice=run.choice
  add(3,{n:0,decision:true})
  if($('fine').checked){
    for(let i=1;i<=run.poses.length;i++)add(3,{n:i})
  }else{
    for(let i=1;i<=choice.copies;i++)add(3,{n:i*choice.k*unit})
    if(choice.tail)add(3,{n:run.poses.length})
  }
  add(4,{n:run.poses.length})
  $('steps').innerHTML=stages.map((label,i)=>'<button data-step="'+i+'"><b></b>'+label+'</button>').join('')
  $('steps').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>go(starts[i]))
  $('seek').max=steps.length-1
  $('marks').innerHTML=starts.slice(1,-1).map(i=>'<b style="left:'+100*i/(steps.length-1)+'%"></b>').join('')
  renderBlocks()
  preview=where==='preview'
  if(preview)cursor=steps.findIndex(s=>s.phase===3&&s.n>=run.poses.length*.64)
  else if(where==='progress')cursor=steps.findIndex(s=>s.phase===3&&s.n>=progress)
  else cursor=starts[where]
  if(cursor<0)cursor=steps.length-1
  resetView();render()
}
function resetView(){pan=[0,0];zoom=1;pin=null;$('tip').hidden=true}
function go(i,auto=false){
  if(!auto)stop()
  const to=Math.max(0,Math.min(steps.length-1,i))
  if(current().phase!==steps[to].phase)resetView()
  cursor=to;preview=false;pin=null;$('tip').hidden=true;render()
}
function controls(){
  $('play').innerHTML=icon(playing?'pause':'play')+(playing?'Tạm dừng':preview?'Phát từ đầu':cursor===steps.length-1?'Phát lại':'Phát')
  $('prev').disabled=$('first').disabled=!cursor
  $('next').disabled=$('last').disabled=cursor===steps.length-1
}
function stop(){clearTimeout(timer);playing=false;if(steps.length)controls()}
function play(){
  if(playing)return stop()
  playing=true
  if(preview||cursor===steps.length-1)go(0,true)
  else {pin=null;render()}
  advance()
}
function advance(){
  clearTimeout(timer)
  if(!playing)return
  if(cursor===steps.length-1)return stop()
  const s=current()
  const ms=s.decision?1300:[1200,480,390,$('fine').checked?120:680,0][s.phase]
  timer=setTimeout(()=>{go(cursor+1,true);advance()},ms/Number($('speed').value))
}
function render(){
  const s=current(),p=s.phase
  $('steps').querySelectorAll('button').forEach((b,i)=>{
    b.className=i===p?'active':i<p?'past':''
    b.setAttribute('aria-current',i===p?'step':'false')
    b.firstChild.innerHTML=i<p?icon('tick'):i+1
  })
  $('viewTitle').textContent=['Các loại rập','Xếp khối '+k+' bộ','Tối ưu khối '+k+' bộ','Sơ đồ cắt','Sơ đồ hoàn tất'][p]
  $('dimensions').textContent=p===0?unit+' mảnh / bộ':p<3?fmt(s.width,1)+' × '+fmt(data.W+2.04)+' mm':'6.000 × 1.500 mm'
  $('seek').value=cursor
  $('seek').style.setProperty('--seen',(100*cursor/(steps.length-1))+'%')
  $('counter').textContent=preview?'Xem trước':'Bước '+(cursor+1)+' / '+steps.length
  $('color').hidden=p<3
  $('color').querySelector('span').textContent=bySet?'Theo bộ':'Theo loại'
  $('color').title=bySet?'Đổi sang màu theo loại rập':'Đổi sang màu theo bộ'
  $('legend').innerHTML=p===0?'Chọn hình để xem đặc trưng':p===4?'<span><b class="good"></b>Đã kiểm tra cục bộ</span>':p===3?'<span><b></b>Đã xếp</span><span><b class="focus"></b>'+(s.decision?'Khối mẫu':$('fine').checked?'Mảnh mới':'Khối mới')+'</span><span><b class="empty"></b>Vải trống</span>':p===2?'Mốc '+(s.i+1)+' / '+block.frames.length+' · '+names[s.label]:'<span><b></b>Đã đặt</span><span><b class="focus"></b>Mảnh mới</span>'
  controls();describe();draw()
}
function describe(){
  const s=current(),p=s.phase,c=run.choice,record=data.group==='recorded'
  let name,body,rows=[],note='',part,pose,graph=false
  const count=unit*k
  if(p===0){
    name=mode==='D'?'Ưu tiên theo hình học':'Thứ tự gốc của Sparrow'
    body=mode==='D'?'Sparrow ưu tiên mảnh lớn, khó xếp và có cạnh thẳng phù hợp với biên. Các góc gợi ý vẫn cho phép xoay tự do.':'Sparrow xếp theo tích diện tích bao lồi và đường kính, từ lớn đến nhỏ.'
    rows=[['Loại rập',data.parts.length],['Số mảnh mỗi bộ',unit],['Khối đang xem',k+' bộ · '+count+' mảnh'],['Khe cắt tối thiểu','1 mm']]
    note='Các hình cùng tỷ lệ. Số lần xuất hiện tính cho một bộ.'
  }else if(p===1){
    const fail=s.loss===null
    part=data.parts[s.id];pose=fail?null:block.init[s.n-1]
    name=fail?'Nới dải vải thêm 20%':'Đặt mảnh '+s.n+' / '+count
    body=fail?'Chưa tìm được chỗ hợp lệ cho '+part.id+'. Sparrow nới dải tìm kiếm rồi thử lại mảnh này.':record?(mode==='D'&&s.boundary?'Sparrow thử thêm '+fmt(s.boundary)+' vị trí gần mép, sau đó tinh chỉnh các ứng viên. Mảnh mới có viền cam.':'Sparrow chọn vị trí hợp lệ, ưu tiên phía trái và dưới rồi tinh chỉnh góc xoay.'):'Phát lại từng mảnh theo thứ tự trong bố cục khởi tạo đã lưu.'
    if(pose)rows.push(['Góc xoay',ang(pose[1])],['Đỉnh đầu (x, y)',point(pose)])
    if(record)rows.push(['Lượt đánh giá',fmt(s.ev)],...(fail?[['Chiều dài kế tiếp',mm(s.width*1.2)]]:[['Điểm LBF',fmt(s.loss)]]))
    rows.push(['Đã đặt',s.n+' / '+count])
    if(!record)note='Thứ tự phát lại lấy từ JSON. Lượt này không lưu từng lần thử.'
  }else if(p===2){
    const short=block.iw-s.width
    name={ExplFeas:'Tìm bố cục ngắn hơn',CmprFeas:'Nén khoảng trống',Final:'Chốt bố cục khối'}[s.label]
    body=record?'Mỗi mốc là một bố cục khả thi Sparrow đã ghi. Theo dõi chiều dài dải khi các mảnh đổi vị trí.':'Chuyển từ bố cục đầu sang bố cục cuối. Nhật ký lưu chiều dài trung gian nhưng không lưu hình ở các mốc đó.'
    rows=[['Ban đầu',mm(block.iw)],['Hiện tại',mm(s.width)],['Đã rút ngắn',mm(short)],['Thời gian trong khối',fmt(s.t,3)+' s']]
    graph=true
  }else if(p===3){
    const tail=s.n>c.copies*c.k*unit
    const i=Math.ceil(s.n/(c.k*unit))
    name=s.decision?'Chọn khối '+c.k+' bộ':tail?'Ghép phần vải dư':'Nhân khối '+i+' / '+c.copies
    body=s.decision?'Phương án được lưu dùng khối '+c.k+' bộ. Mỗi lần lặp dịch '+mm(c.pitch)+' theo chiều dài.':tail?'Sau '+c.copies+' khối chính, phần còn lại xếp thêm được '+c.tail+' bộ đầy đủ.':(c.alternate?'Xoay xen kẽ 180° giữa hai khối liên tiếp.':'Các khối lặp cùng chiều trên tấm vải.')+' '+(c.tail?'Chừa phần cuối để ghép thêm '+c.tail+' bộ.':'Mỗi khối có '+c.k+' bộ hoàn chỉnh.')
    const placed=run.poses.slice(0,s.n),sum=placed.reduce((a,v)=>a+data.parts[v[0]].area,0)
    const groups=new Map()
    for(const v of placed)groups.set(v[4],(groups.get(v[4])||0)+1)
    const sets=[...groups.values()].filter(x=>x===unit).length
    if($('fine').checked&&s.n){pose=run.poses[s.n-1];part=data.parts[pose[0]]}
    rows=[['Khối được chọn',c.k+' bộ'],['Bước dịch',mm(c.pitch)],['Mảnh đã đặt',s.n+' / '+run.poses.length],['Bộ hoàn chỉnh',sets+' / '+run.n],['Diện tích đã xếp',pct(sum/(data.L*data.W))]]
    note=preview?'Nhấn “Phát từ đầu” để xem từ bước chọn mảnh.':s.decision?'Khung nét đứt là vị trí khối mẫu, chưa tính vào số bộ.':'Các bản sao được phát lại theo tọa độ của nghiệm cuối.'
  }else{
    name='Đủ '+run.n+' bộ hợp lệ'
    body='Bộ kiểm tra cục bộ đã đối chiếu hình gốc, số lượng từng loại, biên vải và khoảng cách giữa các mảnh.'
    rows=[['Tổng số mảnh',run.poses.length],['Khe nhỏ nhất',mm(run.gap)],['Sử dụng vải',pct(run.util)],['Vải thừa',fmt(run.waste/1e6,3)+' m²'],['Thời gian giải',fmt(run.wall,3)+' s']]
    note='Cùng đầu vào · A đạt '+data.A.n+' bộ, D đạt '+data.D.n+' bộ. Chưa qua bộ chấm BTC.'
  }
  if(pin){
    part=data.parts[pin.id];pose=pin.pose;name='Chi tiết '+part.id
    body=pose?'Tọa độ tính từ góc trái dưới, trước khi xoay góc nhìn.':'Đặc trưng hình học của một mảnh rập đầu vào.'
    rows=[['Số đỉnh',part.vertices.length],['Diện tích',fmt(part.area/100,2)+' cm²'],['Cạnh dài nhất',mm(part.longest)]]
    if(pose)rows.push(['Góc xoay',ang(pose[1])],['Đỉnh đầu (x, y)',point(pose)]);else rows.push(['Số lượng mỗi bộ',part.quantity],['Góc gợi ý cho D',part.angles.length])
    note='';graph=false
  }
  $('eyebrow').textContent=pin?'Mảnh đang chọn':(preview?'Xem trước':'Giai đoạn '+(p+1)+' / 5')+'  ·  '+stages[p]
  $('title').textContent=name;$('explain').textContent=body
  $('inspect').innerHTML=part?'<div class="piece"><canvas width="180" height="138" id="part"></canvas><div><strong>'+part.id+'</strong>'+(pose?.[4]?'Bộ '+pose[4]:part.vertices.length+' đỉnh')+'</div>'+(pin?'<button id="unpin" title="Bỏ chọn">'+icon('close')+'</button>':'')+'</div>':''
  if(part){mini($('part'),[pose||[data.parts.indexOf(part),0,0,0]],true);if(pin)$('unpin').onclick=()=>{pin=null;render()}}
  $('readings').innerHTML=rows.map(([a,b])=>'<div><span>'+a+'</span><b>'+b+'</b></div>').join('')
  $('history').innerHTML=note?'<div class="note">'+note+'</div>':''
  if(graph){
    const log=block.log.filter(x=>x[0]<=s.t+.00001)
    const values=[block.iw,...log.map(x=>x[2]),s.width],lo=Math.min(...values),hi=Math.max(...values)
    const path=values.map((v,i)=>[4+240*i/(values.length-1),6+48*(hi-v)/(hi-lo||1)].join(',')).join(' ')
    $('history').innerHTML='<svg viewBox="0 0 248 62"><path stroke="#dce6eb" d="M4 55H244"/><polyline points="'+path+'" stroke="#008776" stroke-width="2.5" fill="none"/></svg>Chiều dài theo mốc ghi nhận'
  }
}
// Draw from source vertices. All transforms in millimetres, y up, positive angles CCW.
function ring(pose){
 const [id,a,tx,ty]=pose,t=a*Math.PI/180,c=Math.cos(t),s=Math.sin(t)
 return data.parts[id].vertices.map(([x,y])=>[c*x-s*y+tx,s*x+c*y+ty])
}
function point(pose){return ring(pose)[0].map(x=>fmt(x,1)).join(' · ')}
function bounds(points){
 let x=Infinity,y=Infinity,X=-Infinity,Y=-Infinity
 for(const [u,v] of points){x=Math.min(x,u);y=Math.min(y,v);X=Math.max(X,u);Y=Math.max(Y,v)}
 return [x,y,X-x,Y-y]
}
function outline(ctx,pose,toScreen,highlight=false,hit=false,ghost=false){
 const path=new Path2D()
 ring(pose).forEach((pt,i)=>{const [a,b]=toScreen(...pt);i?path.lineTo(a,b):path.moveTo(a,b)})
 path.closePath()
 const selected=hit&&pin?.pose===pose
 if(hit)hits.push({path,pose,id:pose[0]})
 ctx.save()
 ctx.fillStyle=selected?'#ffce6c':highlight?'#ffb74e':palette[(bySet&&pose[4]?pose[4]-1:pose[0])%palette.length]
 ctx.strokeStyle=selected?'#8a3e0d':highlight?'#bd560d':'#153c5599'
 ctx.lineJoin='round';ctx.lineWidth=selected?2.3:highlight?1.4:hit?.8:.9
 if(ghost){ctx.globalAlpha=.55;ctx.setLineDash([3,2])}
 ctx.fill(path);ctx.stroke(path);ctx.restore()
 return path
}
function mini(canvas,poses,single=false){
 const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height
 ctx.clearRect(0,0,w,h)
 let [a,b,W,H]=bounds(poses.flatMap(ring))
 let rot=!single&&H>W,scale=Math.min((w-12)/(rot?H:W),(h-12)/(rot?W:H))
 const map=(x,y)=>rot?[w/2+(y-b-H/2)*scale,h/2+(x-a-W/2)*scale]:[w/2+(x-a-W/2)*scale,h/2-(y-b-H/2)*scale]
 for(const pose of poses)outline(ctx,pose,map,single)
}
function renderBlocks(){
 $('blocks').innerHTML=run.blocks.map((b,i)=>'<button aria-pressed="'+(k===i+1)+'"><canvas width="330" height="180"></canvas><div><strong>Khối '+(i+1)+' bộ</strong>'+(winner()===i+1?'<em>Đã chọn</em>':'')+'<small>'+unit*(i+1)+' mảnh · '+mm(b.width)+'</small><small>Độ phủ '+pct(b.density)+' · '+fmt(b.seconds)+' s</small></div></button>').join('')
 $('blocks').querySelectorAll('button').forEach((b,i)=>{
  mini(b.firstChild,run.blocks[i].frames.at(-1)[3])
  b.title='Xem cách đặt '+unit*(i+1)+' mảnh trong khối này'
  b.onclick=()=>{k=i+1;setup(1);if(innerWidth<=960)$('steps').scrollIntoView({block:'start'})}
 })
}
function draw(){
 if(!data||!current())return
 const canvas=$('canvas'),w=canvas.clientWidth,h=canvas.clientHeight
 if(!w||!h)return
 const ratio=Math.max(2,devicePixelRatio)
 canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio)
 const ctx=canvas.getContext('2d'),s=current(),p=s.phase
 ctx.scale(ratio,ratio);hits=[]
 ctx.fillStyle='#f3f7f9';ctx.fillRect(0,0,w,h)
 ctx.fillStyle='#d7e1e8'
 for(let x=8;x<w;x+=16)for(let y=8;y<h;y+=16)ctx.fillRect(x,y,1.3,1.3)
 ctx.font='12px Lato, sans-serif'
 $('fit').textContent=Math.round(zoom*100)+'%';$('minus').disabled=zoom<=1;$('plus').disabled=zoom>=12
 if(!p){
   const n=data.parts.length,cols=Math.ceil(Math.sqrt(n*w/h)),rows=Math.ceil(n/cols),cw=w/cols,ch=h/rows
   const dims=data.parts.map(q=>bounds(q.vertices)),scale=Math.min(...dims.map(([x,y,W,H])=>Math.min((cw-22)/W,(ch-28)/H)))
   data.parts.forEach((q,i)=>{
     const cx=(.5+i%cols)*cw,cy=(.5+Math.floor(i/cols))*ch,[x,y,W,H]=dims[i]
     const path=outline(ctx,[i,0,0,0],(u,v)=>[cx+(u-x-W/2)*scale,cy-8-(v-y-H/2)*scale],pin?.id===i)
     hits.push({path,id:i})
     ctx.fillStyle='#26465e';ctx.textAlign='center';ctx.font='bold '+(w<520?10:12)+'px Lato, sans-serif'
     ctx.fillText(q.id+' × '+q.quantity,cx,cy+ch/2-6)
   })
   $('minus').disabled=$('plus').disabled=true;return
 }
 const local=p<3,rot=local&&w>h*1.12,W=local?s.width:data.L,H=local?data.W+2.04:data.W
 const dw=rot?H:W,dh=rot?W:H,margin=w<520?26:47
 const base=Math.min((w-margin*2)/dw,(h-72)/dh),sc=base*zoom
 const x0=(w-dw*sc)/2+pan[0],y0=(h-dh*sc)/2+pan[1]
 const map=(x,y)=>rot?[x0+sc*y,y0+sc*x]:[x0+sc*x,y0+sc*(H-y)]
 ctx.save();ctx.shadowColor='#15334b1c';ctx.shadowBlur=10;ctx.shadowOffsetY=3;ctx.fillStyle='#fff';ctx.fillRect(x0,y0,dw*sc,dh*sc);ctx.restore()
 function line(x,y,X,Y,c='#dae6eb',dash=[]){
   ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(X,Y);ctx.strokeStyle=c;ctx.setLineDash(dash);ctx.lineWidth=1;ctx.stroke();ctx.setLineDash([])
 }
 function interval(){return [1,2,5,10,20,25,50,100,200,250,500,1000,1500,2000].find(v=>v*sc>=56)||3000}
 const step=interval()
 ctx.save();ctx.beginPath();ctx.rect(x0,y0,dw*sc,dh*sc);ctx.clip()
 for(let i=step/5;i<dw;i+=step/5)if(x0+i*sc>=0&&x0+i*sc<=w)line(x0+i*sc,y0,x0+i*sc,y0+dh*sc,Math.abs(i/step-Math.round(i/step))<.01?'#dfe9ef':'#f1f5f7')
 for(let j=step/5;j<dh;j+=step/5)if(y0+j*sc>=0&&y0+j*sc<=h)line(x0,y0+j*sc,x0+dw*sc,y0+j*sc,'#ecf2f5')
 const c=run.choice
 const layer=local?(p===1?block.init.slice(0,s.n):s.poses):run.poses.slice(0,s.decision?unit*c.k:s.n)
 let latest=local?(p===1&&s.loss!==null?1:0):p===4?0:$('fine').checked&&!s.decision?1:s.n>c.copies*c.k*unit?unit*c.tail:unit*c.k
 const first=layer.length-latest
 layer.forEach((v,i)=>outline(ctx,v,map,i>=first,true,s.decision))
 if(pin?.pose&&layer.includes(pin.pose))outline(ctx,pin.pose,map,true,true)
 if(p===3){
    for(let i=1;i<c.copies;i++){
      const x=x0+c.pitch*sc*i
      line(x,y0,x,y0+dh*sc,'#2449674d',[3,4])
    }
    if(latest){
      const [a,b,B,J]=bounds(layer.slice(first).flatMap(ring))
      ctx.strokeStyle='#a84a0b';ctx.setLineDash([5,3]);ctx.lineWidth=1.4
      ctx.strokeRect(x0+a*sc,y0+(H-b-J)*sc,B*sc,J*sc);ctx.setLineDash([])
    }
 }
 ctx.restore()
 ctx.lineWidth=1;ctx.strokeStyle='#7691a5';ctx.strokeRect(x0,y0,dw*sc,dh*sc)
 ctx.fillStyle='#506b7d';ctx.textAlign='center';ctx.font=(w<500?'10':'11')+'px Lato, sans-serif'
 const top=y0-10,tx=x0-10
 for(let i=0;i<dw-step*.55;i+=step){
   const x=x0+i*sc;line(x,y0-5,x,y0,'#89a0b0');ctx.fillText(fmt(i,0),x,top)
 }
 ctx.fillText(fmt(dw,0),x0+dw*sc,top)
 ctx.textAlign='right'
 for(let j=0;j<dh-step*.47;j+=step){
   const y=y0+(rot?j:dh-j)*sc;line(tx+5,y,x0,y,'#89a0b0');ctx.fillText(fmt(j,0),tx,y+4)
 }
 ctx.textAlign='center';ctx.fillStyle='#456174';ctx.font='bold '+(w<500?'11':'12')+'px Lato, sans-serif'
 if(zoom===1)ctx.fillText(rot?'Y →    ·    X ↓    ·    mm':local?'X →    ·    Y ↑    ·    mm':'6.000 × 1.500 mm',w/2,y0+dh*sc+22)
}
function scaleView(factor,x=$('canvas').clientWidth/2,y=$('canvas').clientHeight/2){
 if(!current().phase)return
 const z=Math.max(1,Math.min(12,zoom*factor)),cx=$('canvas').clientWidth/2,cy=$('canvas').clientHeight/2
 pan=z===1?[0,0]:[x-cx-(x-cx-pan[0])*z/zoom,y-cy-(y-cy-pan[1])*z/zoom]
 zoom=z;draw()
}
function pick(e){
 const ctx=$('canvas').getContext('2d'),rect=$('canvas').getBoundingClientRect()
 const x=(e.clientX-rect.left)*ctx.canvas.width/rect.width,y=(e.clientY-rect.top)*ctx.canvas.height/rect.height
 return hits.findLast(h=>ctx.isPointInPath(h.path,x,y))
}
function interactions(){
 const canvas=$('canvas')
 canvas.onpointerdown=e=>{drag={x:e.clientX,y:e.clientY,base:pan.slice(),moved:false};canvas.setPointerCapture(e.pointerId)}
 canvas.onpointermove=e=>{
   const t=$('tip');t.hidden=true
   if(drag){
     const dx=e.clientX-drag.x,dy=e.clientY-drag.y
     if(Math.hypot(dx,dy)>4)drag.moved=true
     if(zoom>1&&drag.moved){
       const maxX=canvas.clientWidth*(zoom-1)/2,maxY=canvas.clientHeight*(zoom-1)/2
       pan=[Math.max(-maxX,Math.min(maxX,drag.base[0]+dx)),Math.max(-maxY,Math.min(maxY,drag.base[1]+dy))];draw()
     }
   }else if(!playing){
     const h=pick(e)
     if(h){
       t.textContent=data.parts[h.id].id+(h.pose?' · '+ang(h.pose[1]):'')+(h.pose?.[4]?' · Bộ '+h.pose[4]:'')
       t.hidden=false;t.style.left=Math.max(0,Math.min(e.offsetX+12,canvas.clientWidth-t.offsetWidth-5))+'px';t.style.top=Math.max(4,e.offsetY-40)+'px'
     }
   }
 }
 canvas.onpointerleave=()=>$('tip').hidden=true
 canvas.onpointercancel=()=>drag=null
 canvas.onpointerup=e=>{
   if(drag&&!drag.moved){
     stop();pin=pick(e)||null;$('tip').hidden=true;render()
   }
   drag=null
 }
 canvas.onwheel=e=>{if(current().phase&&(e.ctrlKey||zoom>1||document.body.classList.contains('full'))){e.preventDefault();scaleView(e.deltaY<0?1.25:.8,e.offsetX,e.offsetY)}}
 $('minus').onclick=()=>scaleView(1/1.4);$('plus').onclick=()=>scaleView(1.4)
 $('fit').onclick=()=>{resetView();render()}
 $('expand').onclick=()=>{document.body.classList.toggle('full');resetView();render();$('expand').title=document.body.classList.contains('full')?'Thu gọn (Esc)':'Mở rộng sơ đồ'}
 $('download').onclick=()=>{stop();const a=document.createElement('a');a.href=canvas.toDataURL('image/png');a.download='Sparrow-'+data.key+'-'+mode+'-buoc-'+(cursor+1)+'.png';a.click()}
 $('seek').oninput=e=>go(+e.target.value)
 $('speed').onchange=()=>{if(playing)advance()}
 $('first').onclick=()=>go(0);$('last').onclick=()=>go(steps.length-1)
 $('prev').onclick=()=>go(cursor-1);$('next').onclick=()=>go(cursor+1)
 $('play').onclick=play
 $('color').onclick=()=>{bySet=!bySet;renderBlocks();render()}
 $('fine').onchange=()=>{
   const s=current(),pos=cursor
   if(s.phase===3)setup('progress',s.n)
   else{setup(s.phase);if(s.phase!==4)go(pos)}
 }
 for(const m of 'AD')$(m).onclick=()=>{if(data)setMode(m)}
 document.onkeydown=e=>{
   if(e.key==='Escape'&&document.body.classList.contains('full')&&!$('modal').open){$('expand').click();return}
   if(!data||$('modal').open||/SELECT|TEXTAREA/.test(e.target.tagName)||e.target.id==='key')return
   if(['ArrowLeft','ArrowRight','Home','End',' '].includes(e.key)){
     e.preventDefault()
     if(e.key===' ')play()
     else go({ArrowLeft:cursor-1,ArrowRight:cursor+1,Home:0,End:steps.length-1}[e.key])
   }
 }
 new ResizeObserver(draw).observe($('stage'))
}
function hideList(){
 $('options').hidden=true;$('key').setAttribute('aria-expanded','false')
 if(data)$('key').value='set_'+data.key+'.json'
}
function list(q){
 const el=$('options')
 query=q.replace(/set_|\.json/gi,'').trim()
 matches=index[$('group').value].filter(s=>s.includes(query))
 highlight=Math.max(0,matches.indexOf(query.padStart(6,'0')))
 el.innerHTML=matches.map((id,i)=>'<button role="option" data-id="'+id+'" class="'+(i===highlight?'current':'')+'">set_'+id+'.json</button>').join('')||'<p>Không có tệp này</p>'
 el.hidden=false;$('key').setAttribute('aria-expanded','true')
 el.scrollTop=0
}
$('options').onclick=e=>{if(e.target.dataset.id)load($('group').value,e.target.dataset.id)}
$('key').onfocus=e=>{stop();e.target.select();list('')}
$('key').onclick=e=>{if($('options').hidden){e.target.select();list('')}}
$('key').oninput=e=>list(e.target.value)
$('key').onkeydown=e=>{
 if(e.key==='Escape'){hideList();$('key').blur()}
 if(e.key==='Enter'&&matches[highlight]){load($('group').value,matches[highlight]);$('key').blur()}
 if(matches.length&&['ArrowUp','ArrowDown'].includes(e.key)){
  e.preventDefault();highlight=(matches.length+highlight+(e.key==='ArrowUp'?-1:1))%matches.length
  $('options').querySelector('.current')?.classList.remove('current')
  const b=$('options').children[highlight];b.classList.add('current');b.scrollIntoView({block:'nearest'})
 }
}
$('toggleList').onclick=()=>{if(!$('options').hidden)hideList();else{$('key').focus();list('')}}
document.addEventListener('click',e=>{if(!e.target.closest('.chooser')&&!$('options').hidden)hideList()})
$('group').onchange=e=>{const g=e.target.value;load(g,index[g].includes(data?.key)?data.key:index[g][0])}
function dialog(title,html){
 stop();$('dialogTitle').textContent=title;$('body').innerHTML=html;$('modal').showModal()
}
$('close').onclick=()=>$('modal').close()
$('help').onclick=()=>dialog('Cách xem từng bước',`
<p><b>1. Chọn một tệp và bản A hoặc D.</b> A dùng thứ tự gốc và chạy tuần tự. D tính thêm đặc trưng hình học, thử vị trí sát mép và chạy ba khối song song.</p>
<p><b>2. Nhấn Phát từ đầu.</b> Dùng phím cách để dừng hoặc phát tiếp, ← và → để đi từng bước, Home và End để về đầu hoặc cuối. Bạn có thể chọn thẳng giai đoạn trên thanh phía trên.</p>
<p><b>3. Xem từng khối.</b> Bấm một trong ba thẻ phía dưới để theo dõi một nhánh riêng. Trong lúc đặt và tối ưu, góc nhìn có thể xoay 90° để dễ thấy dải hẹp. Trục được ghi ngay dưới hình. Chiều cao dải tìm kiếm đã bù khe cắt. Tấm vải cuối vẫn là 6.000 × 1.500 mm.</p>
<p><b>4. Nhân khối và kiểm tra.</b> Phần này luôn dùng khối thắng được lưu, kể cả khi vừa xem một nhánh khác. Bật “Từng mảnh khi nhân” để tách mỗi lần sao chép thành từng mảnh theo thứ tự JSON. Nhấn một mảnh để xem góc và tọa độ. Phóng to bằng nút + rồi kéo để di chuyển.</p>
<p><b>Dữ liệu thực nghiệm.</b> “Ghi từng bước” là các lượt mới dùng 1,2 / 1,8 / 2,5 giây tìm kiếm. Có số lần đánh giá, lần phải nới dải và các mốc khả thi cách nhau tối thiểu khoảng 55 ms, trừ mốc cuối. Điểm LBF thấp hơn được ưu tiên giữa các vị trí hợp lệ của cùng mảnh.</p>
<p>Hai nguồn benchmark cũ lưu bố cục đầu và cuối của khối. Trang chỉ phát lại các mảnh đã lưu, không nội suy chuyển động. Kết quả có thể khác giữa các nguồn do thời gian tìm kiếm khác nhau. Tốc độ phát chỉ điều khiển giao diện.</p>
<p><b>Thư mục train</b> chứa 1.000 bộ rập JSON của đề thi. Công cụ này dùng thuật toán hình học Sparrow, không huấn luyện mô hình AI.</p>`)
$('details').onclick=()=>{
 const rows=steps.map((s,i)=>{
  const txt=['Đọc '+data.parts.length+' loại rập',s.loss===null?'Nới dải · '+data.parts[s.id]?.id:'Đặt '+data.parts[s.id]?.id,names[s.label],s.decision?'Chọn khối '+winner()+' bộ':'Nhân · '+s.n+' mảnh','Kiểm tra kết quả'][s.phase]
  const more=s.phase===1?(s.ev?fmt(s.ev)+' lượt thử':'Phát lại'):s.phase===2?mm(s.width):s.phase===3?(s.decision?mm(run.choice.pitch):Math.round(100*s.n/run.poses.length)+'%'):s.phase===4?run.n+' bộ':''
  return '<tr><td><button data-jump="'+i+'">'+(i+1)+'</button></td><td>'+txt+'</td><td>'+more+'</td></tr>'
 }).join('')
 dialog('Nhật ký · '+mode+' / '+data.key,'<p>Chọn số bước để tua. Đang theo dõi khối '+k+' bộ. Số lượt thử là số lần hàm đánh giá được gọi.</p><table><tr><th>Bước</th><th>Thao tác</th><th>Chi tiết</th></tr>'+rows+'</table><h3>Chiều dài dải trong nhật ký Sparrow</h3><table><tr><th>Giây</th><th>Giai đoạn</th><th>Chiều dài</th></tr>'+block.log.map(([t,event,width])=>'<tr><td>'+fmt(t,3)+'</td><td>'+names[event]+'</td><td>'+mm(width)+'</td></tr>').join('')+'</table>')
 $('body').querySelectorAll('[data-jump]').forEach(b=>b.onclick=()=>{$('modal').close();go(+b.dataset.jump)})
}
interactions()
load('recorded','000831')
