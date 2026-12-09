// Compose into a plain use_figma script. No account, file, session or page defaults.
function createFigmaSafety(options = {}) {
  const created = new Set(), mutated = new Set(), removed = new Set();
  function number(value, name, positive) {
    if (typeof value !== 'number' || !Number.isFinite(value) || (positive && value <= 0))
      throw new Error('Invalid '+name+': use named finite layout fields before creating nodes.');
    return value;
  }
  function track(node, deep) {
    created.add(node.id);
    if (deep && node.findAll) for (const child of node.findAll(function(){return true;})) created.add(child.id);
    return node;
  }
  function frame(parent, spec) {
    if (!parent || !spec) throw new Error('A parent and named frame specification are required.');
    number(spec.x,'x');number(spec.y,'y');number(spec.width,'width',true);number(spec.height,'height',true);
    const n=figma.createFrame();parent.appendChild(n);mutated.add(parent.id);
    n.name=spec.name || '内容容器';n.resize(spec.width,spec.height);n.x=spec.x;n.y=spec.y;
    n.clipsContent=!!spec.clip;if(spec.fills)n.fills=spec.fills;
    return track(n);
  }
  function clearExcept(parent, keepIds) {
    const nodes=parent.findAll(function(){return true;});
    const byId=new Map(nodes.map(function(n){return [n.id,n];}));
    const keep=new Set(keepIds || []);
    for(const id of keep) if(!byId.has(id))throw new Error('Keep node is not inside the target frame: '+id);
    for(const id of keep) {
      const n=byId.get(id);let a=n.parent,covered=false;
      while(a && a.id!==parent.id){if(keep.has(a.id)){covered=true;break;}a=a.parent;}
      if(!covered && n.parent.id!==parent.id){mutated.add(n.parent.id);parent.appendChild(n);mutated.add(n.id);}
    }
    for(const n of parent.children.slice())if(!keep.has(n.id)){
      removed.add(n.id);if(n.findAll)for(const c of n.findAll(function(){return true;}))removed.add(c.id);n.remove();
    }
    mutated.add(parent.id);
  }
  async function loadFonts(fonts) {
    const seen=new Set();
    for(const font of fonts){
      if(!font || typeof font.family!=='string' || typeof font.style!=='string')throw new Error('Resolve actual text font or mixed runs before loadFontAsync.');
      const key=font.family+'|'+font.style;if(seen.has(key))continue;seen.add(key);await figma.loadFontAsync(font);
    }
  }
  function result(extra) {
    const out=Object.assign({},extra || {},{createdNodeIds:Array.from(created),mutatedNodeIds:Array.from(mutated),removedNodeIds:Array.from(removed)});
    let bytes=0;for(const c of JSON.stringify(out)){const n=c.codePointAt(0);bytes+=n<128?1:n<2048?2:n<65536?3:4;}
    if(bytes>(options.maxReturnBytes || 48000))throw new Error('Result exceeds configured return bytes; return summaries and use a smaller operation batch while keeping affected node IDs.');
    return out;
  }
  return {frame:frame,track:track,clearExcept:clearExcept,loadFonts:loadFonts,result:result,created:created,mutated:mutated,removed:removed};
}
