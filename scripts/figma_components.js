// Load with figma-use in an already authorized Design frame. No file/account/session IDs.
async function createPresentationToolkit(parent, options = {}) {
  const family = options.fontFamily || 'Noto Sans SC';
  await figma.loadFontAsync({family, style:'Regular'});
  await figma.loadFontAsync({family, style:'Bold'});
  const ids = [], mutatedIds = [], C = Object.assign({blue:'#1268ED',navy:'#153B76',ink:'#18385F',muted:'#677D99',pale:'#F1F6FD',line:'#DCE7F5',teal:'#2098B3',pay:'#6481AD',white:'#FFFFFF'}, options.colors);
  const rgb = s => ({r:parseInt(s.slice(1,3),16)/255,g:parseInt(s.slice(3,5),16)/255,b:parseInt(s.slice(5,7),16)/255});
  const paint = c => [{type:'SOLID',color:rgb(c)}];
  const gradient = (a,b,vertical=false) => [{type:'GRADIENT_LINEAR',gradientTransform:vertical?[[0,1,0],[-1,0,1]]:[[1,0,0],[0,1,0]],gradientStops:[{position:0,color:{...rgb(a),a:1}},{position:1,color:{...rgb(b),a:1}}]}];
  function own(n,p,name,x,y){p.appendChild(n);if(!mutatedIds.includes(p.id))mutatedIds.push(p.id);n.name=name;n.x=x;n.y=y;ids.push(n.id);return n;}
  function panel(name,x,y,w,h,o={}){const n=own(figma.createFrame(),o.parent||parent,name,x,y);n.resize(w,h);n.fills=o.fill===null?[]:paint(o.fill||C.pale);n.cornerRadius=o.radius===undefined?12:o.radius;n.clipsContent=!!o.clip;return n;}
  function text(s,x,y,w,o={}){const n=own(figma.createText(),o.parent||parent,s.slice(0,50),x,y);n.fontName={family,style:o.bold?'Bold':'Regular'};n.fontSize=o.size||28;n.lineHeight={unit:'PERCENT',value:o.lineHeight||128};n.characters=s;n.textAutoResize='HEIGHT';n.resize(w,n.height);n.fills=paint(o.color||C.ink);n.textAlignHorizontal=o.align||'LEFT';return n;}
  function vector(name,d,x,y,o={}){const n=own(figma.createVector(),o.parent||parent,name,x,y);n.vectorPaths=[{windingRule:o.fill?'NONZERO':'NONE',data:d}];n.fills=o.fill?(Array.isArray(o.fill)?o.fill:paint(o.fill)):[];n.strokes=o.stroke?paint(o.stroke):[];n.strokeWeight=o.width||6;n.strokeCap='NONE';n.strokeJoin='ROUND';if(o.dash)n.dashPattern=o.dash;return n;}
  function tip(x,y,dir,col,len=16,p=parent){const half=len/2;const d=dir==='right'?`M0 0L${len} ${half}L0 ${len}Z`:dir==='left'?`M${len} 0L0 ${half}L${len} ${len}Z`:dir==='down'?`M0 0L${half} ${len}L${len} 0Z`:`M0 ${len}L${half} 0L${len} ${len}Z`;return vector('固定比例尖头',d,dir==='right'?x-len:dir==='left'?x:x-half,dir==='down'?y-len:dir==='up'?y:y-half,{parent:p,fill:col});}
  function information(x1,y1,x2,y2,o={}){
    if(x1!==x2&&y1!==y2)throw new Error('Use a routed polyline for turns; information() is axis-aligned.');
    if(Math.hypot(x2-x1,y2-y1)<(o.head||16)+8)throw new Error('Reserve more connector clearance.');
    const dir=x1===x2?(y2>y1?'down':'up'):(x2>x1?'right':'left'),col=o.color||(o.return?C.teal:C.blue),width=o.width||6,len=o.head||16;
    let ex=x2,ey=y2;if(dir==='right')ex-=len-1;if(dir==='left')ex+=len-1;if(dir==='down')ey-=len-1;if(dir==='up')ey+=len-1;
    const x=Math.min(x1,ex),y=Math.min(y1,ey);
    const line=vector(o.name||'信息传输',`M${x1-x} ${y1-y}L${ex-x} ${ey-y}`,x,y,{parent:o.parent||parent,stroke:col,width,dash:o.dash===null?null:(o.dash||[12,8])});
    tip(x2,y2,dir,col,len,o.parent||parent);return line;
  }
  function mainArrow(x,y,length=120,dir='right',o={}){
    if(length<44)throw new Error('Reserve a wider gap for a main arrow.');
    const L=length,h=22;let d;
    if(dir==='right')d=`M0 10H${L-h}V0L${L} 20L${L-h} 40V30H0Z`;
    if(dir==='left')d=`M${L} 10H${h}V0L0 20L${h} 40V30H${L}Z`;
    if(dir==='down')d=`M10 0H30V${L-h}H40L20 ${L}L0 ${L-h}H10Z`;
    if(dir==='up')d=`M10 ${L}H30V${h}H40L20 0L0 ${h}H10Z`;
    if(!d)throw new Error('Unknown arrow direction.');
    return vector('主流程',d,x,y,{parent:o.parent||parent,fill:gradient('#71B0FF',C.blue,dir==='down'||dir==='up')});
  }
  function converge(x,y,width=140,o={}){
    const n=vector('曲边宽尾汇聚','M0 0L140 0C112 20 102 40 100 68L130 68L70 128L10 68L40 68C38 40 28 20 0 0Z',0,0,{parent:o.parent||parent,fill:[{type:'GRADIENT_LINEAR',gradientTransform:[[0,1,0],[-1,0,1]],gradientStops:[{position:0,color:{...rgb('#A8CDFF'),a:.4}},{position:.53,color:{...rgb('#679FEE'),a:.9}},{position:1,color:{...rgb('#1765D5'),a:1}}]}]});
    n.rescale(width/140);n.x=x;n.y=y;return n;
  }
  function routed(points,o={}){
    if(points.length<3)throw new Error('A turn needs at least three points.');
    for(let i=1;i<points.length;i++)if(points[i][0]!==points[i-1][0]&&points[i][1]!==points[i-1][1])throw new Error('Use orthogonal segments.');
    const col=o.color||C.blue,len=o.head||16,end=points[points.length-1],prev=points[points.length-2],dir=end[0]===prev[0]?(end[1]>prev[1]?'down':'up'):(end[0]>prev[0]?'right':'left');
    if(Math.hypot(end[0]-prev[0],end[1]-prev[1])<len+8)throw new Error('Reserve more end clearance.');
    const pts=points.map(p=>p.slice());if(dir==='right')pts.at(-1)[0]-=len-1;if(dir==='left')pts.at(-1)[0]+=len-1;if(dir==='down')pts.at(-1)[1]-=len-1;if(dir==='up')pts.at(-1)[1]+=len-1;
    const x=Math.min(...pts.map(p=>p[0])),y=Math.min(...pts.map(p=>p[1]));let d=`M${pts[0][0]-x} ${pts[0][1]-y}`;
    for(let i=1;i<pts.length-1;i++){const a=pts[i-1],b=pts[i],c=pts[i+1],la=Math.hypot(a[0]-b[0],a[1]-b[1]),lc=Math.hypot(c[0]-b[0],c[1]-b[1]),r=Math.min(o.radius||24,la/2,lc/2);if(!la||!lc)throw new Error('Repeated route point.');const A=[b[0]+(a[0]-b[0])*r/la,b[1]+(a[1]-b[1])*r/la],B=[b[0]+(c[0]-b[0])*r/lc,b[1]+(c[1]-b[1])*r/lc];d+=`L${A[0]-x} ${A[1]-y}Q${b[0]-x} ${b[1]-y} ${B[0]-x} ${B[1]-y}`;}
    d+=`L${pts.at(-1)[0]-x} ${pts.at(-1)[1]-y}`;
    const n=vector('圆角转折',d,x,y,{parent:o.parent||parent,stroke:col,width:o.width||6,dash:o.dash});tip(end[0],end[1],dir,col,len,o.parent||parent);return n;
  }
  return {ids,mutatedIds,colors:C,panel,text,information,mainArrow,converge,routed};
}
