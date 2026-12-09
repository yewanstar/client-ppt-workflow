// In use_figma, first await figma.setCurrentPageAsync(currentAuthorizedPage).
// Then append: return exportFrame(await figma.getNodeByIdAsync(currentFrameId));
function round(x){return Math.round(x*10000)/10000;}
function paint(p){if(p.visible===false)return null;if(p.type==='SOLID')return{t:'s',c:[p.color.r,p.color.g,p.color.b].map(round),a:p.opacity===undefined?1:p.opacity};if(p.type==='IMAGE')return{t:'i',hash:p.imageHash,mode:p.scaleMode,a:p.opacity===undefined?1:p.opacity};if(p.type.startsWith('GRADIENT'))return{t:'g',kind:p.type,transform:p.gradientTransform,stops:p.gradientStops.map(s=>({p:s.position,c:[s.color.r,s.color.g,s.color.b],a:s.color.a})),a:p.opacity===undefined?1:p.opacity};return null;}
function paints(p){return Array.isArray(p)?p.map(paint).filter(Boolean):[];}
function inter(a,b){if(!a)return b;const x=Math.max(a[0],b[0]),y=Math.max(a[1],b[1]);return[x,y,Math.max(0,Math.min(a[0]+a[2],b[0]+b[2])-x),Math.max(0,Math.min(a[1]+a[3],b[1]+b[3])-y)];}
function exportFrame(f){const elements=[],clips=[],unsupported=[],origin=f.absoluteTransform;
function walk(n,clip,opacity=1){if(n.visible===false||n.opacity===0)return;const m=n.absoluteTransform;const x=m[0][2]-origin[0][2],y=m[1][2]-origin[1][2];const rot=Math.atan2(m[1][0],m[0][0])*180/Math.PI;
if(Math.abs(rot)>.01||Math.abs(Math.hypot(m[0][0],m[1][0])-1)>.001||Math.abs(Math.hypot(m[0][1],m[1][1])-1)>.001)unsupported.push({id:n.id,reason:'normalize rotated/scaled node transforms or map the visual module explicitly'});
if('children'in n&&n.clipsContent&&typeof n.cornerRadius==='number'&&n.cornerRadius>0)clips.push({x:round(x),y:round(y),w:n.width,h:n.height,r:n.cornerRadius,empty:!n.fills?.length,fx:n.effects||[]});
if(n.type==='TEXT'&&(typeof n.fontName!=='object'||typeof n.fontSize!=='number'||!['Regular','Bold'].includes(n.fontName.style)))unsupported.push({id:n.id,reason:'mixed/unsupported text style: map runs or split native text before export'});
if(Array.isArray(n.fills))for(const pp of n.fills){if(pp.type.startsWith('GRADIENT')&&pp.type!=='GRADIENT_LINEAR')unsupported.push({id:n.id,reason:'non-linear gradient needs supported mapping or a visual module'});if(pp.type==='IMAGE'&&!['FILL','FIT'].includes(pp.scaleMode))unsupported.push({id:n.id,reason:'image crop/tile transform needs explicit mapping'});}
const fill=paints(n.fills),stroke=paints(n.strokes),op=opacity*(n.opacity===undefined?1:n.opacity),hasChildren='children' in n;
if(n.type==='TEXT'||fill.length||stroke.length){const z={id:n.id,t:n.type,n:n.name.slice(0,80),x:round(x),y:round(y),w:round(n.width),h:round(n.height),rot:round(rot),o:round(op),fill,stroke,sw:n.strokeWeight||0};
if(typeof n.cornerRadius==='number'&&n.cornerRadius)z.r=n.cornerRadius;
if(clip)z.clip=clip.map(round);
if(Array.isArray(n.effects)){const fx=n.effects.filter(e=>e.visible!==false&&e.type==='DROP_SHADOW').map(e=>({r:e.radius,dx:e.offset.x,dy:e.offset.y,c:e.color}));if(fx.length)z.fx=fx;}
if(n.type==='TEXT'){z.text=n.characters;z.font=n.fontName;z.size=n.fontSize;z.lh=n.lineHeight;z.align=n.textAlignHorizontal;z.ls=n.letterSpacing;z.ps=n.paragraphSpacing;}
if(n.type==='VECTOR'){z.paths=n.vectorPaths;if(n.vectorNetwork?.vertices?.some(v=>v.strokeCap&&!['NONE','ROUND','SQUARE'].includes(v.strokeCap)))unsupported.push({id:n.id,reason:'map arrow endpoint decorations into editable paths before export'});}if(n.dashPattern?.length)z.dash=n.dashPattern;if(typeof n.strokeCap==='string')z.cap=n.strokeCap;
elements.push(z);}
let nextClip=clip;if(hasChildren&&n.clipsContent)nextClip=inter(clip,[x,y,n.width,n.height]);
if(hasChildren)for(const c of n.children)walk(c,nextClip,op);}
for(const c of f.children)walk(c,[0,0,f.width,f.height]);return{id:f.id,name:f.name,width:f.width,height:f.height,elements,clips,unsupported};}

