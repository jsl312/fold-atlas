/* Fold Atlas showroom: parts of the atlas page (07_site/index.html) the simulator panel reuses, copied verbatim:
   the pattern geometry (GEOMETRY blocks, kflat, kpeak, kiriFlat, hcFlat), the CUTTING block and the element-sheet drawings.
   Regenerate from 07_site/index.html when those change; do not edit here. Exposes window.ATLAS_PARTS. */
(function(){
"use strict";
/* showroom only: drawing labels in the page language (i18n.js); the Miura curtain drawings are not shown and stay Korean */
const KE=(ko,en)=>window.LANG==="ko"?ko:en;
const EDGE=4.15, PENDANT_TOP=3.0, MIURA_WALL=6.0, MIURA_TOP=2.94, MIURA_OFF=0.12, LOUVER_BASE=0.10, LOUVER_REACH=3.07;
/* GEOMETRY:yoshimura:start  (07_site/check_geometry.py compares this against foldatlas_core.py) */
function build(p,phiDeg){
  const n=p.n,m=p.m,a=p.a,b=(a/2)*Math.tan(p.alpha*Math.PI/180),W=n*a,L=m*b;
  const Phi=phiDeg*Math.PI/180, th=Phi/n, flat=phiDeg<0.5;
  const R=flat?Infinity:a/(2*Math.sin(th/2)), s=flat?0:(a/2)*Math.tan(th/4), d=Math.sqrt(b*b-s*s);
  const lines=[],faces=[];
  for(let j=0;j<m;j++){
    const y0=j*b,y1=(j+1)*b,Z=[];
    for(let i=0;i<=2*n;i++) Z.push([i*a/2,((i+j)%2===0)?y0:y1]);
    for(let i=0;i<2*n;i++) lines.push({p:Z[i],q:Z[i+1],t:'M'});
    for(let i=1;i<2*n;i++) faces.push([Z[i-1],Z[i],Z[i+1]]);
    faces.push([Z[0],[0,Z[1][1]],Z[1]]); faces.push([Z[2*n],[W,Z[2*n-1][1]],Z[2*n-1]]);
    lines.push({p:[0,y0],q:[0,y1],t:'B'},{p:[W,y0],q:[W,y1],t:'B'});
  }
  for(let j=0;j<=m;j++){
    const xs=[]; if(j%2===0){for(let k=0;k<=n;k++)xs.push(k*a);} else {xs.push(0);for(let k=0;k<n;k++)xs.push((k+0.5)*a);xs.push(W);}
    const t=(j===0||j===m)?'B':'V'; for(let k=0;k<xs.length-1;k++) lines.push({p:[xs[k],j*b],q:[xs[k+1],j*b],t});
  }
  const y00=flat?0:R*Math.cos(Phi/2);
  const map=pt=>{const x=pt[0],j=Math.round(pt[1]/b),z=j*d; if(flat)return [x-W/2,0,z];
    const edge=(x<1e-9||x>W-1e-9), r=(j%2===1&&edge)?R*Math.cos(th/2):R, ph=(x/a-n/2)*th;
    return [r*Math.sin(ph),r*Math.cos(ph)-y00,z];};
  const span=flat?W:2*R*Math.sin(Phi/2), rise=flat?0:R*(1-Math.cos(Phi/2)), clear=flat?0:R*Math.cos(th/2)-R*Math.cos(Phi/2);
  return {n,m,a,b,W,L,flat,R,s,d,lines,faces,map,span,rise,clear,length:m*d,panels:m*(2*n+1),phi:phiDeg};
}
/* GEOMETRY:yoshimura:end */
/* GEOMETRY:kresling:start  (same as foldatlas_core.kresling_design / build_kresling; Z up, bottom ring on Z = 0) */
function kdesign(p){
  const n=Math.round(p.n),R=p.R,phi1=p.phi1_deg*Math.PI/180,h0=p.h0;
  const phi0=Math.PI-2*Math.PI/n-phi1;
  const b2=h0*h0+4*R*R*Math.sin(phi0/2)**2;
  const h1=Math.sqrt(Math.max(0,b2-4*R*R*Math.sin(phi1/2)**2));
  const c=Math.sqrt(h1*h1+4*R*R*Math.sin(phi1/2+Math.PI/n)**2);
  return {n,R,layers:Math.round(p.layers),a:2*R*Math.sin(Math.PI/n),b:Math.sqrt(b2),c,phi0,phi1,h0,h1};
}
function buildKresling(p,foldPercent,first){   // first: which end of the build closes first, "top" (default) or "bottom" (foldatlas_core)
  const d=kdesign(p), n=d.n, R=d.R, L=d.layers;
  const t=Math.max(0,Math.min(100,foldPercent))/100*L;
  const bot=first==='bottom', layerF=[]; for(let l=0;l<L;l++) layerF.push(Math.max(0,Math.min(1,t-(bot?l:L-1-l))));
  const z=[0], th=[0];
  for(let l=0;l<L;l++){const f=layerF[l]; z.push(z[l]+(d.h1+(d.h0-d.h1)*f)); th.push(th[l]+(d.phi1+(d.phi0-d.phi1)*f));}
  const V=(k,i)=>{const ang=2*Math.PI*i/n+th[k]; return [R*Math.cos(ang),R*Math.sin(ang),z[k]]};
  const panels=[], creases=[];
  for(let l=0;l<L;l++) for(let i=0;i<n;i++){
    panels.push([V(l,i),V(l,i+1),V(l+1,i+1)]); panels.push([V(l,i),V(l+1,i+1),V(l+1,i)]);
    creases.push({p:V(l,i),q:V(l+1,i),t:'M'}); creases.push({p:V(l,i),q:V(l+1,i+1),t:'V'});
  }
  for(let k=0;k<=L;k++) for(let i=0;i<n;i++) creases.push({p:V(k,i),q:V(k,i+1),t:(k===0||k===L)?'B':'M'});
  const heights=[]; for(let k=0;k<=L;k++) heights.push((L-k)*d.h1+k*d.h0);
  return {d,panels,creases,height:z[L],heights,layerF,closed:layerF.filter(f=>f>=1).length};
}
/* The product is the core shape turned upside down by a mirror, (x, y, H - z), as in Revit (stool_parts, pendant_parts) and
   Blender: left-handed twist. The stool closes its lower layers first; the pendant builds with first "bottom" (kfirst), so
   its upper layers close first. kview only turns Z up into the viewer's Y up (a rotation). */
const kplace=(q,H)=>[q[0],q[1],H-q[2]], kview=q=>[q[0],q[2],-q[1]];
const kfirstFor=pose=>pose==='pendant'?'bottom':'top';   // which build end closes first, as foldatlas_pendant.FIRST
/* GEOMETRY:kresling:end */
/* GEOMETRY:kirigami:start  (same as foldatlas_core.kirigami_theta / build_kirigami; Z up, bottom edge on Z = 0, Y outward) */
function kiriTheta(p,foldPercent){
  const th=p.theta_max_deg*Math.PI/180*Math.max(0,Math.min(100,foldPercent))/100;
  return Math.min(th,Math.atan(p.l/p.w)*0.999);
}
function buildKirigami(p,foldPercent){
  const n=Math.round(p.n), m=Math.round(p.m), w=p.w, l=p.l, t=kiriTheta(p,foldPercent), s=Math.sin(t), c=Math.cos(t);
  const pitch=w/c, d=w*s*Math.tan(t), lx=Math.sqrt(Math.max(0,l*l-(w*Math.tan(t))**2)), x0=-n*lx/2;
  const bx=0, by=-s*w/2, bz=c*w/2;
  const node=(j,k)=>{const up=(j+k)%2===0, sg=up?1:-1; return [[x0+k*lx,sg*s*w/2,(j+0.5)*pitch+sg*d/2],up]};
  const lo=q=>[q[0]-bx,q[1]-by,q[2]-bz], hi=q=>[q[0]+bx,q[1]+by,q[2]+bz];
  const panels=[], creases=[];
  for(let j=0;j<m;j++){
    for(let k=0;k<n;k++){
      const a=node(j,k)[0], b=node(j,k+1)[0], A=lo(a), B=lo(b), C=hi(b), D=hi(a);
      panels.push([A,B,C]); panels.push([A,C,D]);
      creases.push({p:A,q:B,t:j===0?'B':'C'}); creases.push({p:D,q:C,t:j===m-1?'B':'C'});
    }
    for(let k=0;k<=n;k++){const [q,up]=node(j,k); creases.push({p:lo(q),q:hi(q),t:(k===0||k===n)?'B':(up?'M':'V')});}
  }
  return {panels,creases,theta:t,pitch,lx,height:m*pitch,width:n*lx,flatH:m*w,flatW:n*l,strain:1/c-1,openFront:s*s};
}
/* GEOMETRY:kirigami:end */
/* GEOMETRY:honeycomb:start  (same as foldatlas_core.honeycomb_profile / build_honeycomb: one-sheet kirigami honeycomb, Z up, base on Z = 0) */
function hcProfile(p,phi){
  const F=Math.round(p.F), N=Math.round(p.N), a=p.a, b=p.b, h=b*Math.sin(phi), cx=b*Math.cos(phi), width=F*a+(F+1)*cx, rows=[];
  for(let i=0;i<N;i++){
    const zA=h*(i+i%2), zB=h*(i+1-i%2), lev=k=>k%2===0?zA:zB; let x=-width/2; const pts=[[x,lev(1)]];
    for(let k=0;k<F;k++){x+=cx; pts.push([x,lev(k)]); x+=a; pts.push([x,lev(k)]);}
    x+=cx; pts.push([x,lev(F)]); rows.push(pts);
  }
  return {rows,h,width};
}
function buildHoneycomb(p,foldPercent){
  const F=Math.round(p.F), N=Math.round(p.N), a=p.a, b=p.b, d=p.d;
  const phi=p.phi_max_deg*Math.PI/180*Math.max(0,Math.min(100,foldPercent))/100;
  const {rows,h,width}=hcProfile(p,phi), ref=hcProfile(p,Math.PI/4).rows, y0=-d/2, y1=d/2, P=(q,y)=>[q[0],y,q[1]];
  const panels=[], creases=[];
  rows.forEach((pts,i)=>{
    for(let s=0;s+1<pts.length;s++){const A=P(pts[s],y0),B=P(pts[s+1],y0),C=P(pts[s+1],y1),D=P(pts[s],y1); panels.push([A,B,C],[A,C,D]);}
    const r=ref[i];
    for(let s=0;s<pts.length;s++){let t='B';
      if(s>0&&s<pts.length-1){const din=[r[s][0]-r[s-1][0],r[s][1]-r[s-1][1]], dout=[r[s+1][0]-r[s][0],r[s+1][1]-r[s][1]];
        t=((din[0]*dout[1]-din[1]*dout[0]>0)===(i%2===0))?'M':'V';}
      creases.push({p:P(pts[s],y0),q:P(pts[s],y1),t});}
    const [upY,downY]=i%2===0?[y1,y0]:[y0,y1];
    for(const [y,joint] of [[upY,i+1<N?i+1:null],[downY,i>0?i-1:null]]){
      if(joint!==null&&joint<i) continue;
      for(let s=0;s+1<pts.length;s++){const k=s%2===1?(s>>1):null;
        const t=joint===null?'B':(k!==null&&(k%2===1)===(i%2===0))?(i%2===0?'MB':'VB'):'C';
        creases.push({p:P(pts[s],y),q:P(pts[s+1],y),t});}
    }
  });
  return {panels,creases,phi,h,height:N*h,width,flatW:F*a+(F+1)*b,flatH:N*d};
}
/* GEOMETRY:honeycomb:end */
/* GEOMETRY:miura:start  (same as foldatlas_core.miura_cell / build_miura: a rigid Miura-ori hung like a curtain, Z up, lowest point on Z = 0, Y toward the room) */
function miuraCell(p,th){
  const g=p.gamma_deg*Math.PI/180, k=Math.sqrt(1+(Math.cos(th)*Math.tan(g))**2);
  return {H:p.a*Math.sin(th)*Math.sin(g), L:p.a*Math.sqrt(1-(Math.sin(th)*Math.sin(g))**2), S:p.b*Math.cos(th)*Math.tan(g)/k, V:p.b/k};
}
function buildMiura(p,foldPercent){
  const n=Math.round(p.n), m=Math.round(p.m), th=p.theta_max_deg*Math.PI/180*Math.max(0,Math.min(100,foldPercent))/100;
  const {H,L,S,V}=miuraCell(p,th), top=m*L+V, P=(i,j)=>[(i-n)*S,(j%2)*H,top-j*L-(i%2)*V];
  const panels=[], creases=[];
  for(let j=0;j<m;j++) for(let i=0;i<2*n;i++){const A=P(i,j),B=P(i+1,j),C=P(i+1,j+1),D=P(i,j+1); panels.push([A,B,C],[A,C,D]);}
  for(let j=0;j<=m;j++) for(let i=0;i<2*n;i++) creases.push({p:P(i,j),q:P(i+1,j),t:(j===0||j===m)?'B':(j%2===1?'M':'V')});
  for(let i=0;i<=2*n;i++) for(let j=0;j<m;j++) creases.push({p:P(i,j),q:P(i,j+1),t:(i===0||i===2*n)?'B':((i+j)%2===0?'M':'V')});
  const g=p.gamma_deg*Math.PI/180;
  return {panels,creases,theta:th,depth:H,L,S,V,width:2*n*S,height:top,pitch:2*S,flatW:2*n*p.b*Math.sin(g),flatH:m*p.a+p.b*Math.cos(g)};
}
/* GEOMETRY:miura:end */
/* the flat strip (crease pattern) and the largest strain on the least-strain path, as in 03_tools/kresling-tower-studio.html */
function kflat(d){
  const n=d.n,a=d.a,u=(d.c*d.c-d.b*d.b-a*a)/(2*a),v=Math.sqrt(Math.max(0,d.b*d.b-u*u)),L=d.layers;
  const P=(l,i)=>[i*a+l*u,l*v], lines=[];
  for(let l=0;l<=L;l++) for(let i=0;i<n;i++) lines.push({p:P(l,i),q:P(l,i+1),t:(l===0||l===L)?'B':'M'});
  for(let l=0;l<L;l++){for(let i=0;i<=n;i++) lines.push({p:P(l,i),q:P(l+1,i),t:(i===0||i===n)?'B':'M'}); for(let i=0;i<n;i++) lines.push({p:P(l,i),q:P(l+1,i+1),t:'V'});}
  return lines;
}
const kStrainCache={};
function kpeak(d){
  const key=[d.n,d.R,d.phi1,d.h0].join('|'); if(kStrainCache[key]!=null) return kStrainCache[key];
  let peak=0;
  for(let s=1;s<40;s++){const h=d.h0+(d.h1-d.h0)*s/40; let best=null;
    for(let k=0;k<=300;k++){const ph=d.phi1+(d.phi0-d.phi1)*k/300;
      const lb=Math.sqrt(h*h+4*d.R*d.R*Math.sin(ph/2)**2), lc=Math.sqrt(h*h+4*d.R*d.R*Math.sin(ph/2+Math.PI/d.n)**2);
      const eb=(lb-d.b)/d.b, ec=(lc-d.c)/d.c, E=eb*eb+ec*ec; if(!best||E<best.E) best={E,s:Math.max(Math.abs(eb),Math.abs(ec))};}
    peak=Math.max(peak,best.s);}
  return kStrainCache[key]=peak;
}
/* the flat kirigami sheet seen from outside (y down): cuts between strips with the ligaments left standing, folds across each strip */
function kiriFlat(p){
  const n=Math.round(p.n), m=Math.round(p.m), w=p.w, l=p.l, U=k=>(n-k)*l, Y=r=>(m-r)*w, gap=0.08*l, lines=[];
  for(let r=1;r<m;r++){                                     // cut row between strip r-1 and strip r
    const stops=[0]; for(let k=0;k<=n;k++) if((r-1+k)%2===0&&k>0&&k<n) stops.push(k); stops.push(n);
    for(let i=0;i<stops.length-1;i++){const a=stops[i], b=stops[i+1];
      lines.push({p:[U(a)-(a>0?gap:0),Y(r)],q:[U(b)+(b<n?gap:0),Y(r)],t:'C'});}
  }
  for(let j=0;j<m;j++) for(let k=1;k<n;k++) lines.push({p:[U(k),Y(j)],q:[U(k),Y(j+1)],t:(j+k)%2===0?'M':'V'});
  lines.push({p:[0,0],q:[n*l,0],t:'B'},{p:[n*l,0],q:[n*l,m*w],t:'B'},{p:[n*l,m*w],q:[0,m*w],t:'B'},{p:[0,m*w],q:[0,0],t:'B'});
  return lines;
}

/* the flat honeycomb sheet seen from face S (y down): ribbon i is the strip i d ... (i + 1) d; between two strips the slit
   (C) runs everywhere except along the shared flats, which are the 180° folds; folds across the strips at the flat ends */
function hcFlat(p){
  const F=Math.round(p.F), N=Math.round(p.N), a=p.a, b=p.b, d=p.d, U=[0], lines=[];
  for(let k=0;k<F;k++){U.push(U[U.length-1]+b,U[U.length-1]+b+a);} U.push(U[U.length-1]+b);
  const W=U[U.length-1], ref=hcProfile(p,Math.PI/4).rows;
  for(let i=0;i<N;i++){const r=ref[i];
    for(let s=1;s<U.length-1;s++){const din=[r[s][0]-r[s-1][0],r[s][1]-r[s-1][1]], dout=[r[s+1][0]-r[s][0],r[s+1][1]-r[s][1]];
      lines.push({p:[U[s],i*d],q:[U[s],(i+1)*d],t:((din[0]*dout[1]-din[1]*dout[0]>0)===(i%2===0))?'M':'V'});}
    if(i+1<N) for(let s=0;s+1<U.length;s++){const k=s%2===1?(s>>1):null, bond=k!==null&&(k%2===1)===(i%2===0);
      lines.push({p:[U[s],(i+1)*d],q:[U[s+1],(i+1)*d],t:bond?(i%2===0?'M':'V'):'C',bond});}
  }
  lines.push({p:[0,0],q:[W,0],t:'B'},{p:[W,0],q:[W,N*d],t:'B'},{p:[W,N*d],q:[0,N*d],t:'B'},{p:[0,N*d],q:[0,0],t:'B'});
  return lines;
}

/* CUTTING:start  (07_site/check_cutting.py runs this block headless and measures the files)
   Cutting sheets from the same numbers as the 3D model. Every piece is drawn as seen from OUTSIDE the folded form,
   y up, so M folds toward the reader. The Kresling product mirrors the core (kplace), so its strip leans the other way and
   row 1 is the bottom layer; Yoshimura's flat sheet shows the inside, so its y is mirrored. Sizes are zero-thickness; no kerf. Glue tabs lie inside the triangle the neighbouring
   panel occupies in the flat pattern, so a tab never reaches past that panel's creases. */
const CUT_SCALES=[1,2,5,10,20,50], CUT_M=10, CUT_GAP=5;      // scales 1:n, sheet margin and gap between pieces (mm)
const CUT_SHEETS={one:null,a4:[297,210],a3:[420,297],s600:[600,400],s900:[900,600],s2440:[2440,1220],s3000:[3000,1500]};
const CUT_LAYERS={CUT:['#000000',7,''],MOUNTAIN:['#e0271b',1,'6 1.5 1 1.5'],VALLEY:['#1450e0',5,'3 2'],GUIDE:['#0a8f4c',3,''],LABEL:['#808080',8,'']};
const cutMix=(p,q,t)=>[p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t], cutLen=(p,q)=>Math.hypot(q[0]-p[0],q[1]-p[1]);
function cutTab(P,Q,T,w,tip){
  const h=Math.abs((Q[0]-P[0])*(T[1]-P[1])-(Q[1]-P[1])*(T[0]-P[0]))/cutLen(P,Q), t=Math.min(w/h,0.45);
  const p=cutMix(P,T,t), q=cutMix(Q,T,t), s=Math.min(tip/cutLen(p,q),0.15);
  return {pts:[cutMix(p,q,s),cutMix(q,p,s)],depth:t*h};
}
function cutValid(pat,p){
  if(pat!=='kresling') return true;
  const d=kdesign(p), u=(d.c*d.c-d.b*d.b-d.a*d.a)/(2*d.a);
  return d.phi0>0&&d.h1>d.h0+1e-6&&d.b*d.b-u*u>1e-9;       // two real stable states and a flat panel with area
}
/* Kirigami louver sheet (05_models/calc/kirigami_louver.py): ligament left between cut ends, wire hole for the 3 mm cable,
   strips of the short panel over the door. The ligament is widened to 1.5 mm on the sheet for small models (at most l / 2);
   holes are left out when they would be under 1 mm on the sheet. */
const KIRI_LIG=0.010, KIRI_HOLE=0.004, KIRI_DOOR_M=14, KIRI_HOLE_SIDES=16;
const kiriLig=(p,mm)=>Math.min(Math.max(KIRI_LIG,1.5*mm),0.5*p.l), kiriHole=(mm,on)=>on&&KIRI_HOLE>=mm-1e-12?KIRI_HOLE:0;
/* one flat sheet of m strips seen from outside, y up, strip 0 at the bottom, x mirrored like kiriFlat: the outline, the cuts
   between strips (type C, stopped at the ligaments; a ligament on the sheet edge keeps its full width inside the sheet),
   the folds across the strips and a wire hole in every ligament */
function kiriPiece(p,m,id,lig,hole){
  const n=Math.round(p.n), w=p.w, l=p.l, W=n*l, U=k=>(n-k)*l, lines=[], holes=[];
  for(let r=1;r<m;r++){
    const y=r*w, lg=[]; for(let k=0;k<=n;k++) if((r-1+k)%2===0) lg.push(k);
    const mid=k=>k===0?W-lig/2:k===n?lig/2:U(k), keep=lg.map(k=>[mid(k)-lig/2,mid(k)+lig/2]).sort((a,b)=>a[0]-b[0]);
    let x=0; for(const [a,b] of keep){if(a>x+1e-12) lines.push({p:[x,y],q:[a,y],t:'C'}); x=b}
    if(x<W-1e-12) lines.push({p:[x,y],q:[W,y],t:'C'});
    if(hole) for(const k of lg) holes.push(Array.from({length:KIRI_HOLE_SIDES},(_,i)=>{const a=2*Math.PI*i/KIRI_HOLE_SIDES; return [mid(k)+hole/2*Math.cos(a),y+hole/2*Math.sin(a)]}));
  }
  for(let j=0;j<m;j++) for(let k=1;k<n;k++) lines.push({p:[U(k),j*w],q:[U(k),(j+1)*w],t:(j+k)%2===0?'M':'V'});
  return {id,cut:[[0,0],[W,0],[W,m*w],[0,m*w]],lines,holes,labels:[{at:[U(n>>1)+l/2,(Math.floor(m/2)+0.5)*w],text:id}]};
}
/* Kirigami shelf sheet (05_models/calc/kirigami_shelf.py), cut pattern 'honeycomb': seen from face S (the underside of
   ribbon 0), y up, ribbon 0 at the bottom, so x runs from the right (x = W - U). Between two ribbons the slit (C) runs
   everywhere except along the shared flats, which are the 180° folds (M or V like the folds inside a ribbon). Rivet holes
   on both layers of every double wall: rows HC_PITCH apart about the depth centre (at least HC_EDGE from the strip edges),
   HC_END from the flat ends (one column in the middle for short flats); mirrored about the fold, so they meet when folded.
   Split into Nr pieces of whole ribbons for a stock sheet: the edge between two pieces is cut, and the riveted double
   walls there hold them together. Holes under 1 mm on the sheet are left out. */
const HC_HOLE=0.005, HC_PITCH=0.10, HC_END=0.06, HC_EDGE=0.03;
const hcHole=(mm,on)=>on&&HC_HOLE>=mm-1e-12?HC_HOLE:0;
function hcPiece(p,i0,i1,id,hole){
  const F=Math.round(p.F), N=Math.round(p.N), a=p.a, b=p.b, d=p.d, U=[0], lines=[], holes=[];
  for(let k=0;k<F;k++){U.push(U[U.length-1]+b,U[U.length-1]+b+a);} U.push(U[U.length-1]+b);
  const W=U[U.length-1], X=s=>W-U[s], S=U.length-1, ref=hcProfile(p,Math.PI/4).rows;
  const bond=(i,s)=>s%2===1&&((s>>1)%2===1)===(i%2===0);
  const circle=(x,y)=>Array.from({length:KIRI_HOLE_SIDES},(_,j)=>{const t=2*Math.PI*j/KIRI_HOLE_SIDES; return [x+hole/2*Math.cos(t),y+hole/2*Math.sin(t)]});
  const rows=[]; for(let o=0;o<=d/2-HC_EDGE+1e-9;o+=HC_PITCH){rows.push(d/2-o); if(o>1e-9) rows.push(d/2+o);}
  for(let i=i0;i<i1;i++){const r=ref[i];
    for(let s=1;s<S;s++){const din=[r[s][0]-r[s-1][0],r[s][1]-r[s-1][1]], dout=[r[s+1][0]-r[s][0],r[s+1][1]-r[s][1]];
      lines.push({p:[X(s),i*d],q:[X(s),(i+1)*d],t:((din[0]*dout[1]-din[1]*dout[0]>0)===(i%2===0))?'M':'V'});}
    if(i+1<i1){const y=(i+1)*d; let s0=null;
      for(let s=0;s<=S;s++){const cut=s<S&&!bond(i,s);
        if(cut&&s0===null) s0=s;
        if(!cut&&s0!==null){lines.push({p:[X(s0),y],q:[X(s),y],t:'C'}); s0=null;}
        if(s<S&&bond(i,s)) lines.push({p:[X(s),y],q:[X(s+1),y],t:i%2===0?'M':'V'});}}
  }
  if(hole) for(let i=Math.max(0,i0-1);i<Math.min(N-1,i1);i++){const y=(i+1)*d;      // the double walls of joint i | i + 1
    for(let s=1;s<S;s+=2) if(bond(i,s)){const cols=a>=2*HC_END+0.04?[U[s]+HC_END,U[s+1]-HC_END]:[(U[s]+U[s+1])/2];
      for(const u of cols) for(const e of rows){if(i>=i0) holes.push(circle(W-u,y-e)); if(i+1<i1) holes.push(circle(W-u,y+e));}}}
  return {id,cut:[[0,i0*d],[W,i0*d],[W,i1*d],[0,i1*d]],lines,holes,labels:[{at:[X(S>>1),(i0+i1)/2*d],text:id}]};
}
/* Miura acoustic curtain (05_models/revit/FoldAtlas.extension/lib/foldatlas_curtain.py, 05_models/calc/miura_acoustic.py):
   seen from the room (the felt side), y up, x to the right as seen from the room, so column i runs right to left.
   Piece F is the backing fabric: its outline, the creases (mountain/valley as seen from the room) and, on GUIDE, where
   each felt tile goes. The felt tiles are the core facets moved in from each crease by half its gap (valley: the largest
   fold rotation at the stacked angle x felt thickness; mountain 2 mm; sheet edge 2 mm), laid out as on the fabric and cut
   in blocks of whole tiles (T1, T2, ...) that fit the stock sheet. Max fold angle is capped where the felt fits, as in Revit.
   The fabric is always a page of its own (another material); when it is larger than the sheet it is drawn at its size
   (cut from a fabric roll). */
const MIURA_FELT=0.009, MIURA_MGAP=0.002, MIURA_EDGE=0.002, MIURA_RAD=Math.PI/180;
function miuraStack(p){
  const g=p.gamma_deg*MIURA_RAD; let th=30.0;
  while(th<89.9){const c=miuraCell(p,th*MIURA_RAD), nx=c.V*c.H/(p.a*p.b*Math.sin(g)); if(2*c.S*nx<2*MIURA_FELT) return th-0.1; th+=0.1;}
  return 89.9;
}
function miuraGap(p){
  const tm=Math.max(30,Math.min(88,miuraStack(p),p.theta_max_deg)), c=miuraCell(p,tm*MIURA_RAD);
  const P=(i,j)=>[i*c.S,(j%2)*c.H,-j*c.L-(i%2)*c.V], sub=(u,w)=>[u[0]-w[0],u[1]-w[1],u[2]-w[2]];
  const cr=(u,w)=>[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]], un=u=>{const l=Math.hypot(...u); return u.map(x=>x/l)};
  const nrm=(i,j)=>un(cr(sub(P(i+1,j),P(i,j)),sub(P(i,j+1),P(i,j)))), ang=(u,w)=>Math.acos(Math.max(-1,Math.min(1,u[0]*w[0]+u[1]*w[1]+u[2]*w[2])));
  return {valley:Math.max(ang(nrm(0,0),nrm(0,1)),ang(nrm(0,0),nrm(1,0)))*MIURA_FELT,mountain:MIURA_MGAP,thmax:tm};
}
function miuraInset(q,ds){       // a convex polygon moved in by ds[k] along edge k (q[k] -> q[k + 1])
  const N=q.length, c=[0,1].map(k=>q.reduce((s,v)=>s+v[k],0)/N);
  const L=q.map((p,k)=>{const r=q[(k+1)%N], dx=r[0]-p[0], dy=r[1]-p[1], l=Math.hypot(dx,dy);
    let nx=-dy/l, ny=dx/l; if(nx*(c[0]-p[0])+ny*(c[1]-p[1])<0){nx=-nx;ny=-ny}
    return {o:[p[0]+nx*ds[k],p[1]+ny*ds[k]],u:[dx/l,dy/l]}});
  return q.map((_,k)=>{const a=L[(k+N-1)%N], b=L[k], det=a.u[0]*(-b.u[1])-a.u[1]*(-b.u[0]);
    const s=((b.o[0]-a.o[0])*(-b.u[1])-(b.o[1]-a.o[1])*(-b.u[0]))/det; return [a.o[0]+s*a.u[0],a.o[1]+s*a.u[1]]});
}
function miuraSheet(p){           // the flat sheet in metres: corners, tiles, crease kinds
  const n=Math.round(p.n), m=Math.round(p.m), g=p.gamma_deg*MIURA_RAD, sx=p.b*Math.sin(g), dv=p.b*Math.cos(g), top=m*p.a+dv;
  const P=(i,j)=>[(2*n-i)*sx,top-j*p.a-(i%2)*dv], gap=miuraGap(p);
  const row=j=>j===0||j===m?'B':j%2===1?'M':'V', col=(i,j)=>i===0||i===2*n?'B':(i+j)%2===0?'M':'V';
  const ins={B:MIURA_EDGE,M:gap.mountain/2,V:gap.valley/2}, tiles=[];
  for(let j=0;j<m;j++) for(let i=0;i<2*n;i++)
    tiles.push({i,j,q:miuraInset([P(i,j),P(i+1,j),P(i+1,j+1),P(i,j+1)],[ins[row(j)],ins[col(i+1,j)],ins[row(j+1)],ins[col(i,j)]])});
  return {n,m,P,row,col,tiles,gap,W:2*n*sx,H:top,lh:0.25*Math.min(p.a,sx)};
}
const miuraLabel=(t,h)=>({at:[0,1].map(k=>t.q.reduce((s,v)=>s+v[k],0)/4),text:(t.j+1)+'-'+(t.i+1),h});
function miuraPieces(S,Nc,Nr,felt){     // Nc: tile columns per block (the last block takes the rest), Nr: bands of whole rows
  const {n,m,P,row,col}=S, cut=[], lines=[];
  for(let i=0;i<=2*n;i++) cut.push(P(i,0));
  for(let i=2*n;i>=0;i--) cut.push(P(i,m));
  for(let j=1;j<m;j++) for(let i=0;i<2*n;i++) lines.push({p:P(i,j),q:P(i+1,j),t:row(j)});
  for(let i=1;i<2*n;i++) for(let j=0;j<m;j++) lines.push({p:P(i,j),q:P(i,j+1),t:col(i,j)});
  for(const t of S.tiles) for(let k=0;k<4;k++) lines.push({p:t.q[k],q:t.q[(k+1)%4],t:'G'});
  const out=[{id:'F',fabric:true,cut,lines,labels:S.tiles.map(t=>miuraLabel(t,S.lh))}];
  if(felt){const part=(N,k,x)=>Math.round(x*N/k);
    for(let r=0;r<Nr;r++) for(let i0=0;i0<2*n;i0+=Nc){
      const i1=Math.min(2*n,i0+Nc), j0=part(m,Nr,r), j1=part(m,Nr,r+1);
      const ts=S.tiles.filter(t=>t.i>=i0&&t.i<i1&&t.j>=j0&&t.j<j1);
      out.push({id:'T'+(out.length),cut:[],holes:ts.map(t=>t.q),lines:[],labels:ts.map(t=>miuraLabel(t,S.lh))});
    }}
  return out;
}
/* pieces in model metres: Nc x Nr blocks of whole modules (columns) and rows or layers.
   Kirigami is one sheet (and the panel over the door with plates): no blocks, no glue tabs; tip is one sheet mm in metres.
   The Kirigami shelf ('honeycomb') is Nr pieces of whole ribbons, no tabs */
function cutPieces(pat,p,Nc,Nr,w,tip,plates,holes){
  if(pat==='miura') return miuraPieces(miuraSheet(p),Nc,Nr,plates);
  if(pat==='honeycomb'){const N=Math.round(p.N), h=hcHole(tip,holes), part=i=>Math.round(i*N/Nr), out=[];
    for(let r=0;r<Nr;r++) out.push(hcPiece(p,part(r),part(r+1),Nr>1?String.fromCharCode(65+r):'S',h)); return out;}
  if(pat==='kirigami'){const m=Math.round(p.m), lig=kiriLig(p,tip), h=kiriHole(tip,holes), out=[kiriPiece(p,m,'S',lig,h)];
    if(plates&&m>KIRI_DOOR_M) out.push(kiriPiece(p,KIRI_DOOR_M,'D',lig,h)); return out;}
  const K=pat==='kresling', d=K?kdesign(p):null, n=K?d.n:Math.round(p.n), m=K?d.layers:Math.round(p.m);
  const id=(r,c)=>(r+1)+'-'+(c+1), part=(N,k,i)=>Math.round(i*N/k), out=[];
  let P,a,b;
  if(K){const u=(d.c*d.c-d.b*d.b-d.a*d.a)/(2*d.a), v=Math.sqrt(d.b*d.b-u*u); a=d.a; P=(l,i)=>[i*a-l*u,l*v];}
  else {a=p.a; b=(a/2)*Math.tan(p.alpha*Math.PI/180);}
  const ap=K?d.R*Math.cos(Math.PI/n):0;
  for(let r=0;r<Nr;r++) for(let c=0;c<Nc;c++){
    const c0=part(n,Nc,c), c1=part(n,Nc,c+1), r0=part(m,Nr,r), r1=part(m,Nr,r+1);
    const cut=[], lines=[], labels=[];
    const side=(A,B,T,root,to)=>{cut.push(A); if(!(w>0&&T)) return;
      const t=cutTab(A,B,T,w,tip); cut.push(t.pts[0],t.pts[1]); lines.push({p:A,q:B,t:root});
      labels.push({at:[0,1].map(k=>(A[k]+B[k]+t.pts[0][k]+t.pts[1][k])/4),text:to,tab:t.depth});};
    if(K){
      const end=(A,B,s)=>plates?[(A[0]+B[0])/2,A[1]+s*ap]:null;
      for(let i=c0;i<c1;i++){const A=P(r0,i),B=P(r0,i+1); side(A,B,r0===0?end(A,B,-1):null,'M','P1');}
      for(let l=r0;l<r1;l++) side(P(l,c1),P(l+1,c1),P(l,c1+1),'M',id(r,(c+1)%Nc));        // the last column closes the tube
      for(let i=c1;i>c0;i--){const A=P(r1,i),B=P(r1,i-1); side(A,B,r1===m?end(A,B,1):P(r1+1,i-1),'M',r1===m?'P2':id(r+1,c));}
      for(let l=r1;l>r0;l--) side(P(l,c0),P(l-1,c0),null);
      for(let l=r0;l<r1;l++){
        for(let i=c0+1;i<c1;i++) lines.push({p:P(l,i),q:P(l+1,i),t:'M'});
        for(let i=c0;i<c1;i++) lines.push({p:P(l,i+1),q:P(l+1,i),t:'V'});
        if(l>r0) for(let i=c0;i<c1;i++) lines.push({p:P(l,i),q:P(l,i+1),t:'M'});
      }
      const ci=(c0+c1)>>1, cl=(r0+r1)>>1, A=P(cl,ci),B=P(cl,ci+1),C=P(cl+1,ci);
      labels.push({at:[(A[0]+B[0]+C[0])/3,(A[1]+B[1]+C[1])/3],text:id(r,c)});
    } else {
      const x0=c0*a, x1=c1*a;
      const xs=j=>{const o=[x0]; for(let k=c0;k<c1;k++) o.push(j%2===0?(k+1)*a:(k+0.5)*a); if(j%2) o.push(x1); return o};
      cut.push([x0,r0*b]);
      for(let j=r0;j<r1;j++){const x=x1;
        side([x,j*b],[x,(j+1)*b],c1<n?[x+a/2,(j%2===0?j+1:j)*b]:null,'G',id(r,c+1));}        // flat joint: a guide, not a fold
      const top=xs(r1);
      for(let k=top.length-1;k>0;k--){const A=[top[k],r1*b],B=[top[k-1],r1*b], half=cutLen(A,B)<0.75*a;
        const tx=!half?(A[0]+B[0])/2:(k===1?x0:x1);
        side(A,B,r1<m?[tx,(r1+1)*b]:null,'V',r1<m?id(r+1,c):'');}
      cut.push([x0,r1*b]);
      for(let j=r0;j<r1;j++){
        const Z=i=>[i*a/2,((i+j)%2===0?j:j+1)*b];
        for(let i=2*c0;i<2*c1;i++) lines.push({p:Z(i),q:Z(i+1),t:'M'});
        if(j>r0){const q=xs(j); for(let k=0;k+1<q.length;k++) lines.push({p:[q[k],j*b],q:[q[k+1],j*b],t:'V'});}
      }
      const i=c0+c1, j=(r0+r1)>>1, y=k=>((k+j)%2===0?j:j+1)*b;
      labels.push({at:[i*a/2,(y(i-1)+y(i)+y(i+1))/3],text:id(r,c)});
      const flip=q=>[q[0],-q[1]];
      for(let k=0;k<cut.length;k++) cut[k]=flip(cut[k]);
      for(const l of lines){l.p=flip(l.p);l.q=flip(l.q)} for(const l of labels) l.at=flip(l.at);
    }
    out.push({id:id(r,c),cut,lines,labels});
  }
  if(K&&plates) for(const name of ['P1','P2'])
    out.push({id:name,plate:true,cut:Array.from({length:n},(_,i)=>{const t=2*Math.PI*(i+0.5)/n-Math.PI/2; return [d.R*Math.cos(t),d.R*Math.sin(t)]}),lines:[],labels:[{at:[0,0],text:name}]});
  return out;
}
function cutBox(pc){let a=1e9,b=1e9,c=-1e9,d=-1e9; for(const q of [...pc.cut,...(pc.holes||[]).flat()]){a=Math.min(a,q[0]);b=Math.min(b,q[1]);c=Math.max(c,q[0]);d=Math.max(d,q[1])} return [a,b,c-a,d-b]}
function cutTurn(pc){const f=q=>[-q[1],q[0]]; return {...pc,cut:pc.cut.map(f),holes:(pc.holes||[]).map(h=>h.map(f)),lines:pc.lines.map(l=>({...l,p:f(l.p),q:f(l.q)})),labels:pc.labels.map(l=>({...l,at:f(l.at)}))}}
/* place the pieces on sheets, in mm, tallest first.Returns the sheets, or null when a piece does not fit */
function cutPack(pieces,k,sheet){
  const items=pieces.map(pc=>{let q=pc, B=cutBox(q);
    const fits=B=>!sheet||(B[2]*k<=sheet[0]-2*CUT_M+1e-6&&B[3]*k<=sheet[1]-2*CUT_M+1e-6);
    if(!fits(B)||(sheet&&B[3]>B[2]+1e-9)){const t=cutTurn(pc), T=cutBox(t); if(fits(T)){q=t;B=T} else if(!fits(B)) return null;}
    return {pc:q,x0:B[0],y0:B[1],w:B[2]*k,h:B[3]*k}});
  if(items.includes(null)) return null;
  const W=sheet?sheet[0]-2*CUT_M:Math.max(60,...items.map(i=>i.w)), H=sheet?sheet[1]-2*CUT_M:Infinity, pages=[];
  for(const it of items.slice().sort((p,q)=>q.h-p.h)){
    let done=false;
    for(const pg of pages){                                   // the lowest, then leftmost free corner
      const xs=[0,...pg.map(q=>q.x+q.w+CUT_GAP)].sort((p,q)=>p-q), ys=[0,...pg.map(q=>q.y+q.h+CUT_GAP)].sort((p,q)=>p-q);
      const free=(x,y)=>x+it.w<=W+1e-6&&y+it.h<=H+1e-6&&pg.every(q=>x>=q.x+q.w+CUT_GAP-1e-6||q.x>=x+it.w+CUT_GAP-1e-6||y>=q.y+q.h+CUT_GAP-1e-6||q.y>=y+it.h+CUT_GAP-1e-6);
      for(const y of ys){const x=xs.find(x=>free(x,y)); if(x!==undefined){it.x=x;it.y=y;pg.push(it);done=true;break;}}
      if(done) break;
    }
    if(!done){it.x=0;it.y=0;pages.push([it]);}
  }
  return pages.map(pg=>{
    const w=sheet?sheet[0]:W+2*CUT_M, h=sheet?sheet[1]:Math.max(...pg.map(q=>q.y+q.h))+2*CUT_M;
    return {w,h,pieces:pg.map(it=>{const f=q=>[CUT_M+it.x+(q[0]-it.x0)*k,CUT_M+it.y+(q[1]-it.y0)*k];
      return {id:it.pc.id,plate:!!it.pc.plate,fabric:!!it.pc.fabric,cut:it.pc.cut.map(f),holes:(it.pc.holes||[]).map(h=>h.map(f)),lines:it.pc.lines.map(l=>({p:f(l.p),q:f(l.q),t:l.t})),
        labels:it.pc.labels.map(l=>({at:f(l.at),text:l.text,size:l.tab?Math.min(3,l.tab*k*0.5):l.h?Math.min(5,l.h*k):5,tab:l.tab?l.tab*k:0}))}})};
  });
}
/* opt: {scale (0 = the largest that fits on one sheet), sheet, tab (mm on the sheet), plates, holes (kirigami)} */
function cutPlan(pat,p,opt){
  if(!cutValid(pat,p)) return {ok:false,error:'shape'};
  const sheet=CUT_SHEETS[opt.sheet];
  if(pat==='honeycomb'){const N=Math.round(p.N);
    const at=(s,Nr)=>{const k=1000/s, pcs=cutPieces(pat,p,1,Nr,0,1/k,false,opt.holes), pages=cutPack(pcs,k,sheet);
      return pages&&{ok:true,scale:s,Nc:1,Nr,pages,pieces:pcs.length,minTab:Infinity,hole:hcHole(1/k,opt.holes)*k,
        holes:pcs.reduce((a,q)=>a+q.holes.length,0),slits:pcs.reduce((a,q)=>a+q.lines.filter(l=>l.t==='C').length,0),
        bonds:pcs.reduce((a,q)=>a+q.lines.filter(l=>l.t!=='C'&&Math.abs(l.p[1]-l.q[1])<1e-12).length,0)}};
    const best=s=>{for(let r=1;r<=(sheet?N:1);r++){const q=at(s,r); if(q) return q;} return null};
    if(!opt.scale) for(const s of CUT_SCALES){const r=at(s,1); if(r&&r.pages.length===1) return r;}
    const s=opt.scale||CUT_SCALES[CUT_SCALES.length-1];
    return best(s)||{ok:false,error:'small',scale:s,next:CUT_SCALES.find(z=>z>s&&best(z))||0};
  }
  if(pat==='miura'){
    const S=miuraSheet(p), N=2*S.n, M=S.m;
    const at=(s,Nc,Nr,roll)=>{const k=1000/s, pcs=miuraPieces(S,Nc,Nr,opt.plates);
      let fab=cutPack([pcs[0]],k,sheet), onRoll=false;
      if(!fab){if(!roll) return null; fab=cutPack([pcs[0]],k,null); onRoll=true;}
      const felt=pcs.length>1?cutPack(pcs.slice(1),k,sheet):[]; if(!felt) return null;
      fab.forEach(g=>{g.kind='fabric';g.roll=onRoll}); felt.forEach(g=>{g.kind='felt'});
      return {ok:true,scale:s,Nc,Nr,pages:[...fab,...felt],pieces:pcs.length,blocks:pcs.length-1,felt:felt.length,roll:onRoll,minTab:Infinity,
        tiles:opt.plates?S.tiles.length:0,gapV:S.gap.valley*1000,gapM:S.gap.mountain*1000,thmax:S.gap.thmax,flatW:S.W,flatH:S.H}};
    const fits=(s,c,r)=>{if(!sheet) return true; const k=1000/s, w=sheet[0]-2*CUT_M+1e-6, h=sheet[1]-2*CUT_M+1e-6;
      const part=x=>Math.round(x*M/r);
      for(let b=0;b<r;b++) for(let i0=0;i0<N;i0+=c){let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let j=part(b);j<part(b+1);j++) for(let i=i0;i<Math.min(N,i0+c);i++) for(const q of S.tiles[j*N+i].q){
          x0=Math.min(x0,q[0]);x1=Math.max(x1,q[0]);y0=Math.min(y0,q[1]);y1=Math.max(y1,q[1]);}
        const bw=(x1-x0)*k, bh=(y1-y0)*k; if(!(bw<=w&&bh<=h||bh<=w&&bw<=h)) return false;}
      return true};
    const best=(s,roll)=>{if(!opt.plates) return at(s,N,1,roll); let b=null;      // per band count, the widest blocks that fit
      for(let r=1;r<=M;r++){let c=N; while(c>0&&!fits(s,c,r)) c--; if(!c) continue;
        const q=at(s,c,r,roll); if(q&&(!b||q.felt<b.felt||q.felt===b.felt&&q.pieces<b.pieces)) b=q;}
      return b};
    if(!opt.scale) for(const s of CUT_SCALES){const r=at(s,N,1,false); if(r&&r.felt<=1) return r;}
    const s=opt.scale||CUT_SCALES[CUT_SCALES.length-1];
    return best(s,true)||{ok:false,error:'small',scale:s,next:CUT_SCALES.find(z=>z>s&&best(z,true))||0};
  }
  const K=pat==='kresling', KI=pat==='kirigami', n=Math.round(p.n), m=Math.round(K?p.layers:p.m);
  const at=(s,Nc,Nr)=>{const k=1000/s, pcs=cutPieces(pat,p,Nc,Nr,KI?0:opt.tab/k,1/k,opt.plates&&(K||KI),opt.holes), pages=cutPack(pcs,k,sheet);
    return pages&&{ok:true,scale:s,Nc,Nr,pages,pieces:pcs.length,
      minTab:Math.min(...pages.flatMap(g=>g.pieces.flatMap(q=>q.labels.filter(l=>l.tab).map(l=>l.tab)))),
      ...(KI?{lig:kiriLig(p,1/k)*k,hole:kiriHole(1/k,opt.holes)*k,holes:pcs.reduce((a,q)=>a+q.holes.length,0),
        slits:pcs.reduce((a,q)=>a+q.lines.filter(l=>l.t==='C').length,0)}:{})}};
  if(!opt.scale) for(const s of CUT_SCALES){const r=at(s,1,1); if(r&&r.pages.length===1) return r;}
  const s=opt.scale||CUT_SCALES[CUT_SCALES.length-1];
  if(!sheet||KI) return at(s,1,1)||{ok:false,error:'small',scale:s,next:CUT_SCALES.find(z=>z>s&&at(z,1,1))||0};
  if(at(s,n,m)){
    const tries=[]; for(let c=1;c<=n;c++) for(let r=1;r<=m;r++) tries.push([c,r]);
    tries.sort((x,y)=>x[0]*x[1]-y[0]*y[1]||x[1]-y[1]);
    for(const [c,r] of tries){const q=at(s,c,r); if(q) return q;}
  }
  return {ok:false,error:'small',scale:s,next:CUT_SCALES.find(z=>z>s&&at(z,n,m))||0};
}
const cutN=v=>String(+v.toFixed(4));
const cutLayer=t=>t==='M'?'MOUNTAIN':t==='V'?'VALLEY':t==='C'?'CUT':'GUIDE';
const cutBar=pg=>pg.w>=70+2*CUT_M?50:10;                     // a bar of known length in the bottom margin, to check the print
function cutSVG(pg){
  const y=v=>cutN(pg.h-v), L={CUT:[],MOUNTAIN:[],VALLEY:[],GUIDE:[],LABEL:[]}, bar=cutBar(pg);
  const line=(p,q)=>'<line x1="'+cutN(p[0])+'" y1="'+y(p[1])+'" x2="'+cutN(q[0])+'" y2="'+y(q[1])+'"/>';
  const text=(p,t,s)=>'<text x="'+cutN(p[0])+'" y="'+cutN(pg.h-p[1]+s*0.35)+'" font-size="'+cutN(s)+'">'+t+'</text>';
  for(const pc of pg.pieces){
    for(const c of [pc.cut,...(pc.holes||[])]) if(c.length) L.CUT.push('<path d="M'+c.map(q=>cutN(q[0])+' '+y(q[1])).join('L')+'Z"/>');
    for(const l of pc.lines) L[cutLayer(l.t)].push(line(l.p,l.q));
    for(const l of pc.labels) L.LABEL.push(text(l.at,l.text,l.size));
  }
  L.GUIDE.push(line([CUT_M,5],[CUT_M+bar,5]),line([CUT_M,4],[CUT_M,6]),line([CUT_M+bar,4],[CUT_M+bar,6]));
  L.LABEL.push(text([CUT_M+bar+9,5],bar+' mm',3));
  return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="'+cutN(pg.w)+'mm" height="'+cutN(pg.h)+'mm" viewBox="0 0 '+cutN(pg.w)+' '+cutN(pg.h)+'">\n'
    +Object.keys(L).map(k=>'<g id="'+k+'" inkscape:groupmode="layer" inkscape:label="'+k+'" '+(k==='LABEL'
      ?'fill="'+CUT_LAYERS[k][0]+'" stroke="none" font-family="Arial,sans-serif" text-anchor="middle"'
      :'fill="none" stroke="'+CUT_LAYERS[k][0]+'" stroke-width="0.2"'+(CUT_LAYERS[k][2]?' stroke-dasharray="'+CUT_LAYERS[k][2]+'"':''))+'>\n'+L[k].join('\n')+'\n</g>').join('\n')+'\n</svg>\n';
}
/* ASCII DXF R12, 1 unit = 1 mm */
function cutDXF(pg){
  const o=[], g=(...a)=>{for(let i=0;i<a.length;i+=2) o.push(a[i],a[i+1])}, bar=cutBar(pg);
  const line=(p,q,l)=>g(0,'LINE',8,l,10,cutN(p[0]),20,cutN(p[1]),30,0,11,cutN(q[0]),21,cutN(q[1]),31,0);
  const text=(p,t,s)=>g(0,'TEXT',8,'LABEL',10,cutN(p[0]-t.length*s*0.35),20,cutN(p[1]-s/2),30,0,40,cutN(s),1,t);
  g(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1009',9,'$EXTMIN',10,0,20,0,30,0,9,'$EXTMAX',10,cutN(pg.w),20,cutN(pg.h),30,0,0,'ENDSEC');
  g(0,'SECTION',2,'TABLES',0,'TABLE',2,'LTYPE',70,1,0,'LTYPE',2,'CONTINUOUS',70,0,3,'Solid line',72,65,73,0,40,0,0,'ENDTAB');
  g(0,'TABLE',2,'LAYER',70,Object.keys(CUT_LAYERS).length);
  for(const k in CUT_LAYERS) g(0,'LAYER',2,k,70,0,62,CUT_LAYERS[k][1],6,'CONTINUOUS');
  g(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES');
  for(const pc of pg.pieces){
    for(const c of [pc.cut,...(pc.holes||[])]){if(!c.length) continue;
      g(0,'POLYLINE',8,'CUT',66,1,10,0,20,0,30,0,70,1);
      for(const q of c) g(0,'VERTEX',8,'CUT',10,cutN(q[0]),20,cutN(q[1]),30,0);
      g(0,'SEQEND',8,'CUT');}
    for(const l of pc.lines) line(l.p,l.q,cutLayer(l.t));
    for(const l of pc.labels) text(l.at,l.text,l.size);
  }
  line([CUT_M,5],[CUT_M+bar,5],'GUIDE'); line([CUT_M,4],[CUT_M,6],'GUIDE'); line([CUT_M+bar,4],[CUT_M+bar,6],'GUIDE');
  text([CUT_M+bar+9,5],bar+' mm',3);
  g(0,'ENDSEC',0,'EOF');
  return o.join('\r\n')+'\r\n';
}
/* a zip with stored (uncompressed) files; names are ASCII */
function cutZip(files){
  const te=new TextEncoder(), parts=[], dir=[]; let off=0, dirLen=0;
  const crc=u=>{let c=-1; for(const x of u){c^=x; for(let k=0;k<8;k++) c=c&1?(c>>>1)^0xEDB88320:c>>>1} return (c^-1)>>>0};
  const rec=(size,set)=>{const v=new DataView(new ArrayBuffer(size)); set(v); return new Uint8Array(v.buffer)};
  for(const [name,txt] of files){
    const nm=te.encode(name), data=te.encode(txt), c=crc(data), at=off;
    const common=(v,o)=>{v.setUint16(o,20,true);v.setUint16(o+8,0x21,true);v.setUint32(o+10,c,true);v.setUint32(o+14,data.length,true);v.setUint32(o+18,data.length,true);v.setUint16(o+22,nm.length,true)};
    parts.push(rec(30,v=>{v.setUint32(0,0x04034b50,true);common(v,4)}),nm,data); off+=30+nm.length+data.length;
    dir.push(rec(46,v=>{v.setUint32(0,0x02014b50,true);v.setUint16(4,20,true);common(v,6);v.setUint32(42,at,true)}),nm); dirLen+=46+nm.length;
  }
  const end=rec(22,v=>{v.setUint32(0,0x06054b50,true);v.setUint16(8,files.length,true);v.setUint16(10,files.length,true);v.setUint32(12,dirLen,true);v.setUint32(16,off,true)});
  const all=[...parts,...dir,end], u=new Uint8Array(all.reduce((s,x)=>s+x.length,0)); let i=0;
  for(const x of all){u.set(x,i);i+=x.length} return u;
}
/* CUTTING:end */
const DIAGRAMS={};
DIAGRAMS.yoshimura_groove_section='<svg viewBox="0 0 340 172" role="img" aria-label="'+KE("판의 단면. 펴진 상태와 접힌 상태","Panel section, open and folded")+'">'
 +'<g fill="#2b5a73" stroke="var(--fg)" stroke-width="1"><rect x="10" y="54" width="68" height="60"/><rect x="92" y="54" width="68" height="60"/></g><rect x="78" y="106" width="14" height="8" fill="var(--accent)" stroke="var(--fg)" stroke-width="1"/>'
 +'<path d="M78 46v-8m14 8v-8M78 42h14" stroke="var(--accent)" stroke-width="1" fill="none"/><text class="em" x="85" y="32" text-anchor="middle">'+KE("홈 2.8 mm","Groove 2.8 mm")+'</text>'
 +'<path d="M4 54v60" stroke="var(--muted)" stroke-width="1"/><text x="2" y="50">12 mm</text>'
 +'<path d="M85 116v14" stroke="var(--muted)" stroke-width="1"/><text x="85" y="142" text-anchor="middle">'+KE("남긴 층 1.5 mm = 힌지","1.5 mm left = hinge")+'</text>'
 +'<text class="em" x="85" y="164" text-anchor="middle">'+KE("펴진 상태","Open")+'</text>'
 +'<path d="M163 84h14m-6-5l6 5-6 5" fill="none" stroke="var(--muted)" stroke-width="1.5"/>'
 +'<g fill="#2b5a73" stroke="var(--fg)" stroke-width="1"><rect x="180" y="54" width="68" height="60" transform="rotate(7.65 255 110)"/><rect x="262" y="54" width="68" height="60" transform="rotate(-7.65 255 110)"/></g>'
 +'<polygon points="247.5,113 262.5,113 261.4,105.1 248.6,105.1" fill="var(--accent)" stroke="var(--fg)" stroke-width="1"/>'
 +'<circle cx="255" cy="56" r="9" fill="none" stroke="var(--accent)" stroke-width="1.5"/><text class="em" x="255" y="36" text-anchor="middle">'+KE("홈이 닫혀 멈춤","Groove closes and stops")+'</text>'
 +'<path d="M255 116v10" stroke="var(--muted)" stroke-width="1"/><text x="255" y="138" text-anchor="middle">'+KE("힌지가 휘어 15.3° 꺾임","Hinge bends 15.3°")+'</text>'
 +'<text class="em" x="255" y="164" text-anchor="middle">'+KE("접힌 상태","Folded")+'</text></svg>';
/* left: the flat sheet cut into four equal rectangles by vertical seams; right: section through a seam (flat butt joint) */
DIAGRAMS.yoshimura_four_pieces=(function(){
  const a=17,b=13,n=8,m=6; let o='<svg viewBox="0 0 340 150" role="img" aria-label="'+KE("수직 이음선으로 나눈 네 조각과 이음 단면","Four pieces split along vertical joints, and a joint section")+'"><g transform="translate(6,26)">';
  o+='<rect x="0" y="0" width="'+n*a+'" height="'+m*b+'" fill="#2b5a73" stroke="var(--fg)" stroke-width="1"/>';
  for(let j=0;j<m;j++) for(let i=0;i<2*n;i++){const x0=i*a/2,x1=(i+1)*a/2,y0=((i+j)%2===0?j:j+1)*b,y1=((i+j)%2===0?j+1:j)*b; o+='<line x1="'+x0+'" y1="'+y0+'" x2="'+x1+'" y2="'+y1+'" stroke="#3f7f9f" stroke-width="0.7"/>';}
  for(let j=1;j<m;j++) o+='<line x1="0" y1="'+j*b+'" x2="'+n*a+'" y2="'+j*b+'" stroke="#3f7f9f" stroke-width="0.7"/>';
  for(let k=1;k<4;k++) o+='<line x1="'+k*2*a+'" y1="-4" x2="'+k*2*a+'" y2="'+(m*b+4)+'" stroke="var(--accent)" stroke-width="2.4"/>';
  for(let k=0;k<4;k++) o+='<text class="em" x="'+(k*2*a+a)+'" y="'+(m*b+16)+'" text-anchor="middle">'+(k+1)+'</text>';
  o+='</g><text x="74" y="14" text-anchor="middle">'+KE("수직선으로 네 조각","Four pieces, vertical joints")+'</text>';
  o+='<g fill="#2b5a73" stroke="var(--fg)" stroke-width="1"><rect x="180" y="62" width="68" height="34"/><rect x="252" y="62" width="68" height="34"/></g>';
  o+='<rect x="218" y="76" width="64" height="6" fill="var(--accent)" stroke="var(--fg)" stroke-width="0.8"/>';
  o+='<g fill="#d7dbe0" stroke="var(--fg)" stroke-width="0.8"><rect x="240" y="65" width="8" height="8"/><rect x="252" y="65" width="8" height="8"/><rect x="240" y="85" width="8" height="8"/><rect x="252" y="85" width="8" height="8"/></g>';
  o+='<text class="em" x="250" y="46" text-anchor="middle">'+KE("날개판과 자석이 판 안에","Fin plate and magnets inside")+'</text><path d="M250 98v12" stroke="var(--muted)" stroke-width="1"/><text x="250" y="122" text-anchor="middle">'+KE("겉에는 실선만 보인다","Only a hairline shows outside")+'</text><text class="em" x="250" y="144" text-anchor="middle">'+KE("이음 단면","Joint section")+'</text>';
  return o+'</svg>';
})();
/* canopy section across the span: ceiling, the two edges hung by wires, the sheet bulging down; 120° solid, 90° dashed (scale 60 px/m, numbers from 05_models/calc/yoshimura_canopy.py) */
DIAGRAMS.yoshimura_canopy_hanging='<svg viewBox="0 0 340 196" role="img" aria-label="'+KE("캐노피 단면. 두 가장자리를 줄로 걸고 가운데가 아래로 볼록, 아치 120도와 90도","Canopy section: hung by its two edges, sagging in the middle; arch 120 and 90 degrees")+'">'
 +'<path d="M14 20H326" stroke="var(--muted)" stroke-width="2"/><text x="326" y="14" text-anchor="end">'+KE("천장 4.5 m","Ceiling 4.5 m")+'</text>'
 +'<g stroke="#c9ccd1" stroke-width="1"><path d="M50.5 20V41M289.5 20V41"/></g>'
 +'<g stroke="#c9ccd1" stroke-width="1" stroke-dasharray="3 3"><path d="M40.1 20V41M299.9 20V41"/></g>'
 +'<path d="M40.1 41A183.7 183.7 0 0 0 299.9 41" fill="none" stroke="var(--muted)" stroke-width="1.6" stroke-dasharray="4 3"/>'
 +'<path d="M50.5 41A137.9 137.9 0 0 0 289.5 41" fill="none" stroke="#2b5a73" stroke-width="5"/><path d="M50.5 41A137.9 137.9 0 0 0 289.5 41" fill="none" stroke="var(--fg)" stroke-width="0.8"/>'
 +'<circle cx="50.5" cy="41" r="3.5" fill="var(--accent)"/><circle cx="289.5" cy="41" r="3.5" fill="var(--accent)"/>'
 +'<text class="em" x="58" y="35">'+KE("가장자리 줄 · 양쪽 3개씩","Edge wires · 3 per side")+'</text><text x="282" y="35" text-anchor="end">4.15 m</text>'
 +'<path d="M170 114V128M165 123l5 5 5-5" fill="none" stroke="var(--accent)" stroke-width="1.5"/>'
 +'<text x="170" y="144" text-anchor="middle">'+KE("무게로 더 접히다가 홈이 닫히면 멈춘다","Folds further under its weight until the grooves close")+'</text>'
 +'<text x="170" y="160" text-anchor="middle">'+KE("실선 120° · 가장 낮은 곳 3.00 m　점선 90° · 3.25 m","Solid 120° · lowest 3.00 m　Dotted 90° · 3.25 m")+'</text>'
 +'<text class="em" x="170" y="182" text-anchor="middle">'+KE("가로 단면","Cross section")+'</text></svg>';
/* left: the flat sheet, the seam along the lowest line and the six hanging points on the edges; right: hidden T-plate in the felt */
DIAGRAMS.yoshimura_canopy_plan=(function(){
  const a=26,n=8,m=12,b=a/2*Math.tan(35*Math.PI/180),W=n*a,L=m*b; let o='<svg viewBox="0 0 340 168" role="img" aria-label="'+KE("펼친 판의 두 조각과 가장자리 걸이 위치, 숨은 걸이판 단면","The flat sheet in two pieces with the edge hangers, and the hidden hanger plate in section")+'"><g transform="translate(8,26)">';
  o+='<rect x="0" y="0" width="'+W+'" height="'+L.toFixed(1)+'" fill="#2b5a73" stroke="var(--fg)" stroke-width="1"/>';
  for(let j=0;j<m;j++) for(let i=0;i<2*n;i++){const x0=i*a/2,x1=(i+1)*a/2,y0=((i+j)%2===0?j:j+1)*b,y1=((i+j)%2===0?j+1:j)*b; o+='<line x1="'+x0+'" y1="'+y0.toFixed(1)+'" x2="'+x1+'" y2="'+y1.toFixed(1)+'" stroke="#3f7f9f" stroke-width="0.6"/>';}
  for(let j=1;j<m;j++) o+='<line x1="0" y1="'+(j*b).toFixed(1)+'" x2="'+W+'" y2="'+(j*b).toFixed(1)+'" stroke="#3f7f9f" stroke-width="0.6"/>';
  o+='<line x1="'+W/2+'" y1="-4" x2="'+W/2+'" y2="'+(L+4).toFixed(1)+'" stroke="var(--accent)" stroke-width="2.4"/>';
  [2,6,10].forEach(j=>[0,W].forEach(x=>{o+='<circle cx="'+x+'" cy="'+(j*b).toFixed(1)+'" r="4" fill="var(--accent)" stroke="var(--fg)" stroke-width="0.8"/>'}));
  o+='<text class="em" x="'+W/4+'" y="'+(L+16).toFixed(1)+'" text-anchor="middle">1</text><text class="em" x="'+3*W/4+'" y="'+(L+16).toFixed(1)+'" text-anchor="middle">2</text>';
  o+='</g><text x="112" y="14" text-anchor="middle">'+KE("두 조각, 가장 낮은 줄에서 이음 · ● 걸이 6곳","Two pieces joined at the lowest row · ● 6 hangers")+'</text>';
  o+='<rect x="238" y="72" width="94" height="22" fill="#2b5a73" stroke="var(--fg)" stroke-width="1"/>';
  o+='<rect x="262" y="81" width="46" height="4" fill="var(--accent)" stroke="var(--fg)" stroke-width="0.6"/><rect x="283" y="72" width="4" height="13" fill="var(--accent)" stroke="var(--fg)" stroke-width="0.6"/>';
  o+='<path d="M285 72V40" stroke="#c9ccd1" stroke-width="1.2"/><text class="em" x="285" y="34" text-anchor="middle">'+KE("와이어","Wire")+'</text>';
  o+='<path d="M232 72v22" stroke="var(--muted)" stroke-width="1"/><text x="230" y="88" text-anchor="end">9 mm</text>';
  o+='<text x="285" y="112" text-anchor="middle">'+KE("판 두께 안의 T자 걸이판","T-plate inside the panel")+'</text><text x="285" y="126" text-anchor="middle">'+KE("아랫면에는 아무것도 없다","Nothing on the underside")+'</text>';
  o+='<text class="em" x="285" y="150" text-anchor="middle">'+KE("걸이 단면","Hanger section")+'</text>';
  return o+'</svg>';
})();
/* Kresling pendant elevation: the four resting lengths side by side, top ring at 3.0 m, table at 0.75 m
   (numbers from 05_models/calc/kresling_pendant.py; 48 px per metre, floor at y 182) */
DIAGRAMS.kresling_pendant_steps=(function(){
  const Y=h=>182-48*h, h1=0.454, h0=0.075, w=0.6*48, top=3.0, labels=['1.64','2.02','2.40','2.77'];
  let o='<svg viewBox="0 0 340 214" role="img" aria-label="'+KE("펜던트의 네 가지 길이. 위 고리 3.0 m, 가장 낮은 곳 1.64, 2.02, 2.40, 2.77 m","The four pendant lengths. Top ring 3.0 m, lowest point 1.64, 2.02, 2.40, 2.77 m")+'">';
  o+='<path d="M10 182H330" stroke="var(--muted)" stroke-width="1.5"/><text x="330" y="196" text-anchor="end">'+KE("바닥","Floor")+'</text>';
  o+='<path d="M20 '+Y(0.75)+'H330" stroke="var(--muted)" stroke-width="1" stroke-dasharray="4 3"/><text x="22" y="'+(Y(0.75)-4)+'">'+KE("테이블 0.75 m","Table 0.75 m")+'</text>';
  for(let k=0;k<4;k++){
    const cx=78+k*70, x0=cx-w/2, x1=cx+w/2;
    o+='<path d="M'+(x0+4)+' 4V'+Y(top)+'M'+(x1-4)+' 4V'+Y(top)+'" stroke="#c9ccd1" stroke-width="1"/>';
    let z=top;
    for(let l=0;l<3;l++){                                   // layers from the top; the top k layers are closed
      const closed=l<k, h=closed?h0:h1, ya=Y(z), yb=Y(z-h);
      o+='<polygon points="'+x0+','+ya+' '+x1+','+ya+' '+x1+','+yb+' '+x0+','+yb+'" fill="#ece7dc" stroke="var(--fg)" stroke-width="0.6"/>';
      if(!closed) o+='<path d="M'+x0+' '+ya+'L'+cx+' '+yb+'M'+cx+' '+ya+'L'+x1+' '+yb+'" stroke="var(--valley)" stroke-width="0.8" fill="none"/>';
      o+='<path d="M'+(x0-2)+' '+yb+'H'+(x1+2)+'" stroke="#9aa3ad" stroke-width="2"/>';
      z-=h;
    }
    o+='<path d="M'+(x0-2)+' '+Y(top)+'H'+(x1+2)+'" stroke="#9aa3ad" stroke-width="2.4"/><circle cx="'+cx+'" cy="'+(Y(top)+3)+'" r="2.4" fill="var(--accent)"/>';
    o+='<path d="M'+cx+' '+(Y(z)+2)+'V'+(Y(z)+10)+'" stroke="var(--accent)" stroke-width="1" opacity="0.7"/>';
    o+='<text class="em" x="'+cx+'" y="'+(Y(z)+22)+'" text-anchor="middle">'+labels[k]+' m</text>';
    o+='<text x="'+cx+'" y="210" text-anchor="middle">'+KE("접힌 층 ","Folded ")+''+k+'</text>';
  }
  o+='<text x="10" y="'+(Y(top)-6)+'">'+KE("위 고리 3.0 m","Top ring 3.0 m")+'</text>';
  return o+'</svg>';
})();
/* one layer seen from above: lower ring fixed, upper ring turned by the twist; open 20°, closed 100° (hexagon) */
DIAGRAMS.kresling_pendant_twist=(function(){
  const hex=(cx,cy,r,rot)=>{const p=[];for(let i=0;i<6;i++){const a=(rot+60*i-90)*Math.PI/180;p.push([cx+r*Math.cos(a),cy+r*Math.sin(a)]);}return p};
  const poly=pts=>pts.map(q=>q[0].toFixed(1)+','+q[1].toFixed(1)).join(' ');
  let o='<svg viewBox="0 0 340 176" role="img" aria-label="'+KE("한 층을 위에서 본 모습. 펼침은 위 고리가 20도, 접힘은 100도 돌아가 있다","One layer from above: the top ring is turned 20 degrees when open, 100 when folded")+'">';
  [[85,''+KE("펼침 · 비틀림 20°","Open · twist 20°")+'',''+KE("층 높이 0.45 m","Layer 0.45 m high")+'',20],[255,''+KE("접힘 · 비틀림 100°","Folded · twist 100°")+'',''+KE("층 높이 0.075 m","Layer 0.075 m high")+'',100]].forEach(([cx,t1,t2,tw])=>{
    const lo=hex(cx,80,52,0), up=hex(cx,80,52,tw);
    o+='<polygon points="'+poly(lo)+'" fill="none" stroke="#9aa3ad" stroke-width="3"/>';
    for(let i=0;i<6;i++){o+='<path d="M'+lo[i][0].toFixed(1)+' '+lo[i][1].toFixed(1)+'L'+up[i][0].toFixed(1)+' '+up[i][1].toFixed(1)+'" stroke="var(--mountain)" stroke-width="0.9"/>';
      o+='<path d="M'+lo[i][0].toFixed(1)+' '+lo[i][1].toFixed(1)+'L'+up[(i+1)%6][0].toFixed(1)+' '+up[(i+1)%6][1].toFixed(1)+'" stroke="var(--valley)" stroke-width="0.9"/>';}
    o+='<polygon points="'+poly(up)+'" fill="none" stroke="var(--fg)" stroke-width="2"/>';
    o+='<text class="em" x="'+cx+'" y="152" text-anchor="middle">'+t1+'</text><text x="'+cx+'" y="168" text-anchor="middle">'+t2+'</text>';
  });
  o+='<path d="M150 80h30m-6-5l6 5-6 5" fill="none" stroke="var(--accent)" stroke-width="1.5"/><text x="165" y="68" text-anchor="middle">'+KE("80° 돈다","Turns 80°")+'</text>';
  o+='<text x="170" y="14" text-anchor="middle">'+KE("회색 아래 고리 · 검은 위 고리 · 빨강 산 · 파랑 골","Grey bottom ring · black top ring · red mountain · blue valley")+'</text>';
  return o+'</svg>';
})();
/* Kirigami louver section through the middle of the facets: closed flat sheet (0°) and slats at 45°, top edge leaning in.
   Rays: level view passes 50 %, winter noon sun (29°) partly, summer noon sun (76°) is stopped (05_models/calc/kirigami_louver.py; 0.735 px per mm) */
DIAGRAMS.kirigami_louver_section=(function(){
  let o='<svg viewBox="0 0 340 214" role="img" aria-label="'+KE("루버 단면. 왼쪽은 닫힌 평판, 오른쪽은 45도로 기운 날개. 수평 시선과 낮은 해는 지나가고 높은 해는 막힌다","Louver section: the closed flat sheet at left, slats tilted 45 degrees at right. Level views and low sun pass, high sun is blocked")+'">';
  o+='<text x="12" y="100">'+KE("안","In")+'</text><text x="334" y="126" text-anchor="end">'+KE("바깥","Out")+'</text>';
  o+='<path d="M42 28V168" stroke="#ece7dc" stroke-width="3"/>';
  for(let y=28;y<=168;y+=36.8) o+='<path d="M36 '+y.toFixed(1)+'H48" stroke="var(--muted)" stroke-width="0.8"/>';
  o+='<text x="42" y="188" text-anchor="middle" class="em">'+KE("0° · 닫힌 판","0° · closed sheet")+'</text><text x="42" y="204" text-anchor="middle">'+KE("띠 폭 50 mm","Strip 50 mm")+'</text>';
  o+='<path d="M240 22V170" stroke="var(--muted)" stroke-width="0.8" stroke-dasharray="3 3"/>';
  [40,92,144].forEach(y=>{o+='<path d="M253 '+(y+13)+'L227 '+(y-13)+'" stroke="#ece7dc" stroke-width="3" stroke-linecap="round"/>'});
  o+='<path d="M318 66H170" stroke="var(--accent)" stroke-width="1.2"/><path d="M176 62l-6 4 6 4" fill="none" stroke="var(--accent)" stroke-width="1.2"/>';
  o+='<text x="168" y="62" text-anchor="end">'+KE("수평 시선 50%","Level view 50%")+'</text>';
  o+='<path d="M320 21.7L175 102" stroke="#f2c14e" stroke-width="1.2"/><text x="168" y="112" text-anchor="end">'+KE("동지 정오 29° · 22%","Winter solstice noon 29° · 22%")+'</text>';
  o+='<path d="M255.7 7.2L246 46" stroke="#f2c14e" stroke-width="1.2"/><path d="M242 42l8 8M250 42l-8 8" stroke="var(--mountain)" stroke-width="1.4"/>';
  o+='<text x="264" y="12">'+KE("하지 정오 76°","Summer solstice noon 76°")+'</text><text x="264" y="26">'+KE("막힘","Blocked")+'</text>';
  o+='<path d="M300 40V92" stroke="var(--muted)" stroke-width="0.8"/><path d="M296 40h8M296 92h8" stroke="var(--muted)" stroke-width="0.8"/><text x="306" y="84">71 mm</text>';
  o+='<text x="240" y="188" text-anchor="middle" class="em">'+KE("45° · 위 끝이 안으로","45° · top edge inward")+'</text><text x="240" y="204" text-anchor="middle">'+KE("45°보다 높은 해는 모두 막는다","Blocks all sun above 45°")+'</text>';
  return o+'</svg>';
})();
/* Kirigami facade, one panel of one storey: the same sheet at 0°, 22.5° and 45°. The bottom bar is fixed 0.10 m above the
   floor; the top bar rises up the fins from 2.20 to 3.07 m and covers the spandrel (numbers from 05_models/calc/kirigami_louver.py;
   50 px per metre high, 40 px per metre wide, floor at y 182, next floor 3.30 m) */
DIAGRAMS.kirigami_louver_steps=(function(){
  const Y=h=>196-50*h, B=0.10, S=[[0,2.100,1.200,0,'2.20',''+KE("닫힘","Closed")+''],[22.5,2.273,1.194,0.146,'2.37',''+KE("15% 열림","15% open")+''],[45,2.970,1.162,0.5,'3.07',''+KE("50% 열림","50% open")+'']];
  let o='<svg viewBox="0 0 340 228" role="img" aria-label="'+KE("같은 판을 0도, 22.5도, 45도로 늘인 입면. 아래 막대는 0.10 m에 고정되고 위 막대가 2.20, 2.37, 3.07 m로 올라간다","Elevation of the same sheet stretched to 0, 22.5 and 45 degrees. The bottom bar stays at 0.10 m; the top bar rises to 2.20, 2.37, 3.07 m")+'">';
  o+='<path d="M6 196H334" stroke="var(--muted)" stroke-width="1.5"/><text x="334" y="210" text-anchor="end">'+KE("바닥","Floor")+'</text>';
  o+='<path d="M6 '+Y(3.3)+'H334" stroke="var(--muted)" stroke-width="1" stroke-dasharray="5 3"/>';
  S.forEach(([th,H,W,op,topv,lab],i)=>{
    const cx=62+i*108, w=W*40, x0=cx-w/2, top=Y(B+H), b=Y(B);
    o+='<rect x="'+(cx-30)+'" y="'+Y(B+2.1)+'" width="60" height="'+(50*2.1)+'" fill="none" stroke="var(--muted)" stroke-width="0.8" stroke-dasharray="3 3"/>';   // glass band 0.10-2.20
    o+='<rect x="'+(cx-30)+'" y="'+Y(3.3)+'" width="60" height="'+(50*1.1)+'" fill="#2a2f36"/>';                                                      // spandrel
    o+='<path d="M'+(cx-33)+' '+Y(3.3)+'V196M'+(cx+33)+' '+Y(3.3)+'V196" stroke="#9aa3ad" stroke-width="2.4"/>';                                    // fins
    o+='<rect x="'+x0.toFixed(1)+'" y="'+top.toFixed(1)+'" width="'+w.toFixed(1)+'" height="'+(b-top).toFixed(1)+'" fill="#ece7dc" fill-opacity="'+(1-0.75*op).toFixed(2)+'" stroke="var(--fg)" stroke-width="0.6"/>';
    if(op>0) for(let y=top+6;y<b-2;y+=6) o+='<path d="M'+x0.toFixed(1)+' '+y.toFixed(1)+'h'+w.toFixed(1)+'" stroke="#9aa3ad" stroke-width="'+(0.4+1.6*op).toFixed(2)+'"/>';
    o+='<path d="M'+(cx-36)+' '+top.toFixed(1)+'H'+(cx+36)+'" stroke="var(--accent)" stroke-width="3"/><path d="M'+(cx-36)+' '+b+'H'+(cx+36)+'" stroke="var(--muted)" stroke-width="3"/>';
    if(i>0) o+='<path d="M'+(cx+42)+' '+(Y(B+2.1)-2)+'V'+(top+4).toFixed(1)+'m-3 5l3-5 3 5" fill="none" stroke="var(--accent)" stroke-width="1.2"/>';
    o+='<text class="em" x="'+cx+'" y="'+(Y(3.3)-8)+'" text-anchor="middle">'+th+'° · '+lab+'</text>';
    o+='<text x="'+cx+'" y="224" text-anchor="middle">'+KE("위 막대 ","Top bar ")+''+topv+' m</text>';
  });
  o+='<text x="6" y="10">'+KE("점선 유리 0.10–2.20 m · 어두운 띠 층 사이 벽 · 파선 위층 바닥 3.30 m","Dotted: glass 0.10–2.20 m · dark band: spandrel · dashed: upper floor 3.30 m")+'</text>';
  return o+'</svg>';
})();
/* the whole entrance facade (7 columns x 2 storeys, door in the middle) in three modes, drawn from the same rules as
   05_models/calc/kirigami_louver.py: sun tracking on a winter morning, summer (45° all day), the evening wave.
   A pattern sets the top bar height (rise r), the slat angle follows from it. 10 px per metre, ground at y 168 */
const KIRI_FACADE={cols:7,pitch:1.26,storey:3.3,base:0.10,flat:2.10,doorCol:3,doorBase:2.30,doorFlat:0.70,parapet:6.9,thMax:45};
function kiriFacadeTops(mode){
  const F=KIRI_FACADE, th=Math.PI/180, out=[];
  const rise=(c,t)=>mode==='wave'?0.5+0.5*Math.sin(2*Math.PI*(c/7-0.07*t)):null;
  for(let t=0;t<2;t++) for(let c=0;c<F.cols;c++){
    let theta;
    if(mode==='wave'){const H=F.flat+rise(c,t)*(F.flat/Math.cos(F.thMax*th)-F.flat); theta=Math.acos(F.flat/H);}
    else theta=(mode==='winter9'?19:45)*th;
    const door=t===0&&c===F.doorCol, base=door?F.doorBase:t*F.storey+F.base, flat=door?F.doorFlat:F.flat;
    out.push({c,t,base,top:base+flat/Math.cos(theta),open:Math.sin(theta)**2,door});
  }
  return out;
}
DIAGRAMS.kirigami_facade_modes=(function(){
  const F=KIRI_FACADE, S=10, G=94, W=F.cols*F.pitch*S, Y=h=>G-S*h;
  const M=[['winter9',''+KE("해 따라 · 동지 9시","Sun tracking · winter, 9:00")+'',''+KE("날개 19°","Slats 19°")+''],['summer',''+KE("해 따라 · 여름 낮","Sun tracking · summer day")+'',''+KE("모두 45°","All 45°")+''],['wave',''+KE("물결 · 저녁, 행사","Wave · evenings, events")+'',''+KE("위 막대가 선을 그림","Top bars draw a line")+'']];
  let o='<svg viewBox="0 0 340 136" role="img" aria-label="'+KE("입구 외벽 전체를 세 가지 상태로 그린 입면. 동지 아침 해 따라 19도, 여름 낮 모두 45도, 저녁 물결 패턴","The whole entrance facade in three states: winter morning sun tracking at 19 degrees, summer day all at 45, evening wave pattern")+'">';
  o+='<path d="M4 '+G+'H336" stroke="var(--muted)" stroke-width="1.5"/>';
  M.forEach(([mode,t1,t2],i)=>{
    const cx=57+i*113, x0=cx-W/2;
    o+='<rect x="'+(x0-3).toFixed(1)+'" y="'+Y(F.parapet).toFixed(1)+'" width="'+(W+6).toFixed(1)+'" height="'+(S*F.parapet).toFixed(1)+'" fill="#2a2f36"/>';
    kiriFacadeTops(mode).forEach(p=>{
      const px=x0+p.c*F.pitch*S+0.03*S, pw=1.2*S;
      o+='<rect x="'+px.toFixed(1)+'" y="'+Y(p.top).toFixed(1)+'" width="'+pw.toFixed(1)+'" height="'+(S*(p.top-p.base)).toFixed(1)+'" fill="#ece7dc" fill-opacity="'+(1-0.8*p.open).toFixed(2)+'"/>';
      o+='<path d="M'+px.toFixed(1)+' '+Y(p.top).toFixed(1)+'h'+pw.toFixed(1)+'" stroke="var(--accent)" stroke-width="1.2"/>';
    });
    for(let c=0;c<=F.cols;c++){const x=x0+c*F.pitch*S; o+='<path d="M'+x.toFixed(1)+' '+Y(6.5).toFixed(1)+'V'+G+'" stroke="#9aa3ad" stroke-width="0.8"/>';}
    const dx=x0+(F.doorCol+0.5)*F.pitch*S;
    o+='<rect x="'+(dx-5.5).toFixed(1)+'" y="'+Y(2.25).toFixed(1)+'" width="11" height="22.5" fill="#11161c" stroke="#9aa3ad" stroke-width="0.6"/>';
    o+='<text class="em" x="'+cx+'" y="112" text-anchor="middle">'+t1+'</text><text x="'+cx+'" y="127" text-anchor="middle">'+t2+'</text>';
  });
  o+='<text x="4" y="14">'+KE("흰 판이 진할수록 닫힘 · 판 위 끝의 선이 위 막대 · 문은 가운데","Whiter sheet = more closed · line at the top = top bar · door in the middle")+'</text>';
  return o+'</svg>';
})();
/* slat angle over a day under the sun-tracking rule (angle = sun profile angle - 2°, 45° when the sun is off the facade),
   Seoul, solar time; the same formulas as 05_models/calc/kirigami_louver.py */
DIAGRAMS.kirigami_facade_day=(function(){
  const r=Math.PI/180, LAT=37.5;
  const sunPos=(decl,h)=>{const la=LAT*r,de=decl*r,ha=15*(h-12)*r;
    const alt=Math.asin(Math.sin(la)*Math.sin(de)+Math.cos(la)*Math.cos(de)*Math.cos(ha));
    const az=Math.atan2(Math.sin(ha),Math.cos(ha)*Math.sin(la)-Math.tan(de)*Math.cos(la)); return [alt/r,az/r]};
  const slat=(decl,h,facing)=>{const [alt,az]=sunPos(decl,h); if(alt<=0.5) return null; const rel=az-facing;
    if(Math.abs(rel)>=89.5) return 45; const pr=Math.atan(Math.tan(alt*r)/Math.cos(rel*r))/r; return Math.max(0,Math.min(45,pr-2))};
  const X=h=>40+20*(h-5), Y=d=>170-3.1*d;
  let o='<svg viewBox="0 0 340 214" role="img" aria-label="'+KE("해 따라 조절할 때 하루 동안의 날개 각도. 남향은 여름과 춘추분에 하루 종일 45도, 동지에는 10도에서 27도. 서향은 여름 오후 3시부터 내려간다","Slat angle over a day in sun tracking. Facing south: 45 degrees all day in summer and at the equinoxes, 10 to 27 at the winter solstice. Facing west: lowers from 3 pm in summer")+'">';
  [0,15,30,45].forEach(d=>{o+='<path d="M40 '+Y(d)+'H320" stroke="var(--muted)" stroke-width="'+(d?0.5:1.2)+'" opacity="0.6"/><text x="34" y="'+(Y(d)+4)+'" text-anchor="end">'+d+'°</text>';});
  [6,9,12,15,18].forEach(h=>{o+='<text x="'+X(h)+'" y="186" text-anchor="middle">'+h+''+KE("시",":00")+'</text>';});
  const L=[[-23.44,0,'#f2c14e',''+KE("남향 동지","South, winter solstice")+''],[23.44,90,'var(--valley)',''+KE("서향 하지","West, summer solstice")+''],[0,90,'#7fb08a',''+KE("서향 춘추분","West, equinox")+'']];
  L.forEach(([decl,facing,col,lab],i)=>{
    let d='';
    for(let k=0;k<=56;k++){const h=5+k*0.25, s=slat(decl,h,facing); if(s===null){continue} d+=(d?'L':'M')+X(h).toFixed(1)+' '+Y(s).toFixed(1);}
    o+='<path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="1.8"/>';
    o+='<path d="M'+(48+i*92)+' 204h14" stroke="'+col+'" stroke-width="2"/><text x="'+(66+i*92)+'" y="208">'+lab+'</text>';
  });
  o+='<text x="44" y="'+(Y(45)-6)+'">'+KE("남향 여름·춘추분: 하루 종일 45° (해가 늘 45°보다 높다)","South, summer and equinox: 45° all day (the sun stays above 45°)")+'</text>';
  return o+'</svg>';
})();
/* Kirigami shelf, front view of the ribbons (hcProfile, the same as foldatlas_core) at 15°, 60° and 90°: the stack
   lifting into hexagons and then rectangles (05_models/calc/kirigami_shelf.py; 95 px per metre) */
/* Miura curtain: elevations from the room (covering / stacked) and plan sections at 1.5 m, drawn from buildMiura */
DIAGRAMS.miura_curtain_modes=(function(){
  const p={n:21,m:12,a:0.25,b:0.25,gamma_deg:45,theta_max_deg:85}, S=24, PS=110, ST=[[54,'회의 · 벽을 덮음'],[100,'강의 · 한쪽으로 모음']];
  let o='<svg viewBox="0 0 340 216" role="img" aria-label="방에서 본 벽 6 × 3 m. 회의 때는 판이 벽을 모두 덮고, 강의 때는 왼쪽 끝에 0.91 m로 모인다. 아래는 높이 1.5 m의 평면 단면으로, 판이 벽에서 0.12 m부터 0.25 m까지 지그재그로 나온다">';
  const col={M:'var(--mountain)',V:'var(--valley)',B:'var(--fg)'};
  ST.forEach(([f,name],k)=>{
    const g=buildMiura(p,f), x0=10+k*168, y0=20, vx=q=>-q[0]+g.width/2-MIURA_WALL/2, vz=q=>q[2]+MIURA_TOP-g.height;
    const X=q=>(x0+(vx(q)+3)*S).toFixed(1), Y=q=>(y0+(3-vz(q))*S).toFixed(1);
    o+='<rect x="'+x0+'" y="'+y0+'" width="'+6*S+'" height="'+3*S+'" fill="var(--panel)" stroke="var(--muted)" stroke-width="0.8"/>';
    o+='<path d="M'+(x0-3)+' '+y0+'h'+(6*S+6)+'" stroke="var(--fg)" stroke-width="2"/>';
    for(const l of g.creases) o+='<line x1="'+X(l.p)+'" y1="'+Y(l.p)+'" x2="'+X(l.q)+'" y2="'+Y(l.q)+'" stroke="'+col[l.t]+'" stroke-width="'+(l.t==='B'?0.8:0.35)+'"/>';
    o+='<text class="em" x="'+x0+'" y="12">'+name+'</text>';
    o+='<text x="'+x0+'" y="'+(y0+3*S+12)+'">'+g.width.toFixed(2)+' × '+g.height.toFixed(2)+' m · 골 '+(g.depth*1000).toFixed(0)+' mm</text>';
    o+='<text x="'+x0+'" y="'+(y0+3*S+24)+'">'+(k===0?'바닥에서 '+(MIURA_TOP-g.height).toFixed(2)+' m, 벽 전체 앞에 펠트':'벽 '+(MIURA_WALL-g.width).toFixed(1)+' m가 드러나 소리를 되돌림')+'</text>';
    // plan section at 1.5 m above the floor: the stack end of the wall, wall at the top, room below
    const z0=1.5-(MIURA_TOP-g.height), py0=150, w=k===0?1.2:1.1;
    o+='<path d="M'+x0+' '+py0+'h'+(w*PS)+'" stroke="var(--fg)" stroke-width="1.5"/>';
    o+='<path d="M'+x0+' '+(py0+MIURA_OFF*PS)+'h'+(w*PS)+'" stroke="var(--muted)" stroke-width="0.6" stroke-dasharray="3 2"/>';
    let d='';
    for(const t of g.panels){const pts=[];
      for(let e=0;e<3;e++){const A=t[e],B=t[(e+1)%3]; if((A[2]-z0)*(B[2]-z0)<0){const s=(z0-A[2])/(B[2]-A[2]); pts.push([A[0]+s*(B[0]-A[0]),A[1]+s*(B[1]-A[1])]);}}
      if(pts.length===2){const ok=pts.every(q=>vx([q[0]])+3<=w); if(ok) d+='M'+pts.map(q=>(x0+(vx([q[0]])+3)*PS).toFixed(1)+' '+(py0+(MIURA_OFF+q[1])*PS).toFixed(1)).join('L');}}
    o+='<path d="'+d+'" fill="none" stroke="var(--accent)" stroke-width="1.6" stroke-linejoin="round"/>';
    o+='<text x="'+x0+'" y="'+(py0-5)+'">벽</text>';
    o+='<text x="'+(x0+w*PS+3)+'" y="'+(py0+MIURA_OFF*PS+3)+'">레일</text>';
    o+='<text x="'+x0+'" y="'+(py0+(MIURA_OFF+0.18)*PS+14)+'">평면 단면, 높이 1.5 m (벽의 왼쪽 '+w.toFixed(1)+' m)</text>';
    o+='<text x="'+x0+'" y="'+(py0+(MIURA_OFF+0.18)*PS+26)+'">'+(k===0?'벽에서 0.12 ~ '+(MIURA_OFF+g.depth).toFixed(2)+' m, 그 사이가 공기층':'판 42장이 '+g.width.toFixed(2)+' m 안에 모임')+'</text>';
  });
  return o+'</svg>';
})();
/* section through the felt tiles and the backing fabric (thickness drawn larger): the gaps are the hinges */
DIAGRAMS.miura_felt_hinge='<svg viewBox="0 0 340 204" role="img" aria-label="펠트 조각과 뒤쪽 천의 단면. 방 쪽에서 산인 주름은 틈 2 mm, 골인 주름은 틈 27 mm. 골이 닫히면 천이 판 두께만큼 둥글게 감기고, 산이 닫히면 천끼리 맞닿는다">'
 +'<text class="em" x="8" y="14">펼친 판의 단면 (위가 방 쪽, 두께 과장)</text>'
 +'<g fill="#7d8a72" stroke="var(--fg)" stroke-width="0.8"><rect x="8" y="52" width="58" height="12"/><rect x="69" y="52" width="58" height="12"/><rect x="163" y="52" width="58" height="12"/><rect x="224" y="52" width="58" height="12"/></g>'
 +'<path d="M8 65.5H282" stroke="var(--accent)" stroke-width="2"/>'
 +'<path d="M67.5 46v-14M145 46v-14" stroke="var(--muted)" stroke-width="0.8"/>'
 +'<text x="67" y="28" text-anchor="middle">산: 틈 2 mm</text><text x="145" y="28" text-anchor="middle">골: 틈 27 mm</text>'
 +'<text x="286" y="68">천</text><text x="286" y="58">펠트 9 mm</text>'
 +'<text class="em" x="8" y="96">접힐 때</text>'
 +'<g fill="#7d8a72" stroke="var(--fg)" stroke-width="0.8"><rect x="30" y="112" width="12" height="50" transform="rotate(-6 42 162)"/><rect x="54" y="112" width="12" height="50" transform="rotate(6 54 162)"/></g>'
 +'<path d="M30.5 112.5L29 158 A19 19 0 0 0 67 158L65.5 112.5" fill="none" stroke="var(--accent)" stroke-width="2"/>'
 +'<text x="80" y="126">골이 닫힘: 펠트끼리 마주 보고,</text><text x="80" y="138">천이 판 두께만큼 둥글게 감긴다.</text><text x="80" y="150">틈 = 꺾이는 각(170°) × 두께 = 27 mm</text>'
 +'<g fill="#7d8a72" stroke="var(--fg)" stroke-width="0.8"><rect x="226" y="112" width="12" height="50" transform="rotate(5 238 112)"/><rect x="240" y="112" width="12" height="50" transform="rotate(-5 240 112)"/></g>'
 +'<path d="M238 112.5h2" stroke="var(--accent)" stroke-width="3"/><path d="M238.5 113l-4 49M239.5 113l4 49" stroke="var(--accent)" stroke-width="1.2"/>'
 +'<text x="262" y="126">산이 닫힘:</text><text x="262" y="138">천끼리 맞닿아</text><text x="262" y="150">틈 2 mm면 된다</text>'
 +'<text x="8" y="198">천은 벽 쪽 면 한 장. 조각을 모두 붙이고, 조각 사이의 틈이 경첩이다</text></svg>';
DIAGRAMS.kirigami_shelf_steps=(function(){
  const p={F:7,N:6,a:0.25,b:0.15,d:0.3}, S=95, ST=[[15,''+KE("15° · 들어 올리는 중","15° · being lifted")+''],[60,''+KE("60° · 육각형","60° · hexagons")+''],[90,''+KE("90° · 직사각형, 핀으로 잠금","90° · rectangles, pinned")+'']];
  let o='<svg viewBox="0 0 340 262" role="img" aria-label="'+KE("선반을 앞에서 본 모습. 15도에서는 거의 납작하고 길이 2.9 m, 60도에서 정육각형 칸, 90도에서 직사각형 칸이 되고 폭 1.75 m, 높이 0.90 m","The shelf from the front: almost flat and 2.9 m long at 15 degrees, regular hexagonal cells at 60, rectangular cells at 90, then 1.75 m wide and 0.90 m high")+'">';
  let y=8;
  ST.forEach(([deg,lab],i)=>{
    const g=hcProfile(p,deg*Math.PI/180), H=p.N*g.h, base=y+18+S*H, cx=170;
    o+='<text class="em" x="6" y="'+(y+10)+'">'+lab+'</text><text x="334" y="'+(y+10)+'" text-anchor="end">'+g.width.toFixed(2)+' × '+H.toFixed(2)+' m</text>';
    if(deg===90){o+='<rect x="'+(cx-S*g.width/2-2).toFixed(1)+'" y="'+(base).toFixed(1)+'" width="'+(S*g.width+4).toFixed(1)+'" height="3" fill="#c9a46b"/>';
      o+='<rect x="'+(cx-S*g.width/2-2).toFixed(1)+'" y="'+(base-S*H-3).toFixed(1)+'" width="'+(S*g.width+4).toFixed(1)+'" height="3" fill="#c9a46b"/>';}
    g.rows.forEach(r=>{o+='<path d="M'+r.map(q=>(cx+S*q[0]).toFixed(1)+' '+(base-S*q[1]).toFixed(1)).join('L')+'" fill="none" stroke="'+(deg===90?'var(--fg)':'#ece7dc')+'" stroke-width="1.3"/>';});
    if(deg===60){const r=g.rows[0], q=g.rows[1], k=2, s=2*k+1;      // shade one hexagonal cell: over an A flat between ribbons 0 and 1
      const pts=[r[s-1],r[s],r[s+1],r[s+2],q[s+2],q[s+1],q[s],q[s-1]];
      o+='<polygon points="'+pts.map(v=>(cx+S*v[0]).toFixed(1)+','+(base-S*v[1]).toFixed(1)).join(' ')+'" fill="var(--accent)" fill-opacity="0.35"/>';}
    y=base+8+(deg===90?6:0);
  });
  o+='<text x="6" y="'+(y+8)+'">'+KE("겹친 선이 겹벽 · 90°의 갈색 띠가 위판과 밑판","Doubled lines = double walls · brown bands at 90° = top and bottom boards")+'</text>';
  return o+'</svg>';
})();
/* Kirigami shelf, the flat sheet (hcFlat): six ribbons, slits between them, the 180° folds where two ribbons share a flat
   (thick), the folds across each ribbon. 105 px per metre */
DIAGRAMS.kirigami_shelf_sheet=(function(){
  const p={F:7,N:6,a:0.25,b:0.15,d:0.3}, S=105, X=v=>14+S*v, Y=v=>22+S*v, L=hcFlat(p);
  let o='<svg viewBox="0 0 340 244" role="img" aria-label="'+KE("펼친 판. 띠 6줄 사이에 칼집이 있고, 두 띠가 겹벽을 이루는 자리만 180도로 접혀 이어져 있다","The flat sheet: slits between the 6 ribbons, joined only where two ribbons form a double wall, folded 180 degrees")+'">';
  o+='<rect x="'+X(0)+'" y="'+Y(0)+'" width="'+(S*2.95).toFixed(1)+'" height="'+(S*1.8).toFixed(1)+'" fill="#ece7dc" fill-opacity="0.12"/>';
  for(const l of L){const col=l.t==='C'?'var(--fg)':l.t==='M'?'var(--mountain)':l.t==='V'?'var(--valley)':'var(--muted)', w=l.bond?3:l.t==='C'?1.4:0.8;
    o+='<path d="M'+X(l.p[0]).toFixed(1)+' '+Y(l.p[1]).toFixed(1)+'L'+X(l.q[0]).toFixed(1)+' '+Y(l.q[1]).toFixed(1)+'" stroke="'+col+'" stroke-width="'+w+'"'+(l.t==='V'&&!l.bond?' stroke-dasharray="3 2"':'')+'/>';}
  o+='<text x="6" y="12">'+KE("펼친 판 2.95 × 1.80 m, 띠 6줄 (깊이 0.30 m)","Flat sheet 2.95 × 1.80 m, 6 ribbons (0.30 m deep)")+'</text>';
  o+='<text x="6" y="'+(Y(1.8)+16)+'">'+KE("흰 선 칼집 · 굵은 선 180° 접힘(겹벽) · 가는 선 띠 안의 접는 선","White: slits · thick: 180° folds (double walls) · thin: folds within a ribbon")+'</text>';
  o+='<text x="6" y="'+(Y(1.8)+30)+'">'+KE("가운데(3줄과 4줄 사이)에서 판 두 장을 잇는다","Two sheets join in the middle (between ribbons 3 and 4)")+'</text>';
  return o+'</svg>';
})();
/* Kresling stool table elevation: the four resting heights side by side, base disc, three layers (the top ones open
   first), top plate and the steel core on the axis (numbers from 05_models/calc/kresling_stool.py; 140 px per metre, floor at y 182) */
DIAGRAMS.kresling_stool_steps=(function(){
  const S=140, Y=h=>182-S*h, h1=0.3367, h0=0.1367, base=0.015, top=0.025, w=0.40*S, wb=0.50*S, wt=0.44*S;
  const H=['0.45','0.65','0.85','1.05'], U=[''+KE("스툴","Stool")+'',''+KE("사이드 테이블","Side table")+'',''+KE("전시 좌대","Display plinth")+'',''+KE("하이 테이블","High table")+''];
  let o='<svg viewBox="0 0 340 214" role="img" aria-label="'+KE("스툴 테이블의 네 높이. 0.45, 0.65, 0.85, 1.05 m. 위 층부터 펴지고 가운데 강관 심이 늘어난다","The four stool-table heights: 0.45, 0.65, 0.85, 1.05 m. Layers open from the top and the steel core extends")+'">';
  o+='<path d="M6 182H334" stroke="var(--muted)" stroke-width="1.5"/>';
  for(let k=0;k<4;k++){                                     // k = open layers
    const cx=48+k*81, x0=cx-w/2, x1=cx+w/2;
    o+='<rect x="'+(cx-wb/2)+'" y="'+(Y(base)-1)+'" width="'+wb+'" height="'+(S*base+1)+'" fill="#9aa3ad" stroke="var(--fg)" stroke-width="0.6"/>';
    let z=base;
    const zTop=base+(3-k)*h0+k*h1;
    o+='<rect x="'+(cx-3)+'" y="'+Y(zTop)+'" width="6" height="'+(S*(zTop-base))+'" fill="#c9ccd1" stroke="#7d868f" stroke-width="0.5"/>';   // core
    for(let l=0;l<3;l++){                                   // from the bottom: closed layers, then the open ones
      const open=l>=3-k, h=open?h1:h0, ya=Y(z), yb=Y(z+h);
      o+='<polygon points="'+x0+','+ya+' '+x1+','+ya+' '+x1+','+yb+' '+x0+','+yb+'" fill="#ece7dc" fill-opacity="0.78" stroke="var(--fg)" stroke-width="0.6"/>';
      if(open) o+='<path d="M'+x0+' '+yb+'L'+cx+' '+ya+'M'+cx+' '+yb+'L'+x1+' '+ya+'" stroke="var(--valley)" stroke-width="0.8" fill="none"/>';
      else o+='<path d="M'+x0+' '+yb+'L'+x1+' '+ya+'" stroke="var(--valley)" stroke-width="0.8" fill="none"/>';
      o+='<path d="M'+(x0-2)+' '+ya+'H'+(x1+2)+'" stroke="#b08a5a" stroke-width="2"/>';
      z+=h;
    }
    o+='<path d="M'+(x0-2)+' '+Y(z)+'H'+(x1+2)+'" stroke="#b08a5a" stroke-width="2"/>';
    o+='<rect x="'+(cx-wt/2)+'" y="'+Y(z+top)+'" width="'+wt+'" height="'+(S*top)+'" fill="#d9b98c" stroke="var(--fg)" stroke-width="0.6"/>';
    o+='<text class="em" x="'+cx+'" y="'+(Y(z+top)-6)+'" text-anchor="middle">'+H[k]+' m</text>';
    o+='<text x="'+cx+'" y="198" text-anchor="middle">'+U[k]+'</text><text x="'+cx+'" y="211" text-anchor="middle">'+KE("펴진 층 ","Open layers ")+''+k+'</text>';
  }
  o+='<text x="6" y="14">'+KE("갈색 합판 고리와 위판 · 회색 강판 바닥판 · 가운데 강관 심","Brown: plywood rings and top · grey: steel base plate · centre: steel tube core")+'</text>';
  return o+'</svg>';
})();
/* left: section through the core (not to scale): top plate, three nested steel tubes, a groove at every stop and the
   spring latch, base disc. right: a closed layer seen from above at true scale (300 px per metre): the diagonal
   creases pass 30 mm from the axis, the 38 mm core fits inside with 9.6 mm to spare */
DIAGRAMS.kresling_stool_core=(function(){
  let o='<svg viewBox="0 0 340 196" role="img" aria-label="'+KE("심의 단면과 접힌 층의 평면. 강관 세 개가 겹쳐 늘어나고 단마다 홈에 걸쇠가 걸린다. 판은 축에서 30 mm까지 들어오고 심은 지름 38 mm","Core section and plan of a folded layer. Three nested steel tubes extend, a latch catching a notch at each stop. The panels come within 30 mm of the axis; the core is 38 mm across")+'">';
  o+='<rect x="20" y="20" width="110" height="9" fill="#d9b98c" stroke="var(--fg)" stroke-width="0.8"/><text x="134" y="28">'+KE("위판 25 mm","Top 25 mm")+'</text>';
  o+='<rect x="66" y="29" width="18" height="62" fill="#c9ccd1" stroke="var(--fg)" stroke-width="0.8"/>';
  o+='<rect x="62" y="74" width="26" height="62" fill="#b5bbc2" stroke="var(--fg)" stroke-width="0.8"/>';
  o+='<rect x="57" y="120" width="36" height="46" fill="#9aa3ad" stroke="var(--fg)" stroke-width="0.8"/>';
  [44,58,100,112].forEach(y=>{o+='<path d="M'+(y<74?66:62)+' '+y+'h3M'+(y<74?84:88)+' '+y+'h-3" stroke="var(--fg)" stroke-width="1.4"/>';});
  o+='<circle cx="93" cy="126" r="3.4" fill="var(--accent)" stroke="var(--fg)" stroke-width="0.6"/><path d="M96 126h8" stroke="var(--accent)" stroke-width="1.5"/>';
  o+='<path d="M92 80h12" stroke="var(--accent)" stroke-width="1.5"/><circle cx="89" cy="80" r="3" fill="var(--accent)" stroke="var(--fg)" stroke-width="0.6"/>';
  o+='<text class="em" x="108" y="83">'+KE("스프링 걸쇠","Spring latch")+'</text><text class="em" x="108" y="129">'+KE("걸쇠","Latch")+'</text>';
  o+='<text x="8" y="56" text-anchor="start">25 mm</text><text x="8" y="104">31 mm</text><text x="8" y="146">38 mm</text>';
  o+='<path d="M40 52h24M40 100h20M40 142h15" stroke="var(--muted)" stroke-width="0.8"/>';
  o+='<text x="108" y="104">'+KE("단마다 멈춤 홈","Notch at each stop")+'</text><path d="M106 101H90" stroke="var(--muted)" stroke-width="0.8"/>';
  o+='<rect x="20" y="166" width="110" height="7" fill="#7d868f" stroke="var(--fg)" stroke-width="0.8"/><text x="134" y="173">'+KE("바닥판 12 mm","Base plate 12 mm")+'</text>';
  o+='<text class="em" x="75" y="192" text-anchor="middle">'+KE("심 단면 (비율 아님)","Core section (not to scale)")+'</text>';
  const cx=262,cy=88,r=60,hex=rot=>{const p=[];for(let i=0;i<6;i++){const a=(rot+60*i-90)*Math.PI/180;p.push([cx+r*Math.cos(a),cy+r*Math.sin(a)]);}return p};
  const lo=hex(0), up=hex(103), poly=pts=>pts.map(q=>q[0].toFixed(1)+','+q[1].toFixed(1)).join(' ');
  o+='<polygon points="'+poly(lo)+'" fill="none" stroke="#b08a5a" stroke-width="3"/>';
  for(let i=0;i<6;i++){o+='<path d="M'+lo[i][0].toFixed(1)+' '+lo[i][1].toFixed(1)+'L'+up[i][0].toFixed(1)+' '+up[i][1].toFixed(1)+'" stroke="var(--mountain)" stroke-width="0.9"/>';
    o+='<path d="M'+lo[i][0].toFixed(1)+' '+lo[i][1].toFixed(1)+'L'+up[(i+1)%6][0].toFixed(1)+' '+up[(i+1)%6][1].toFixed(1)+'" stroke="var(--valley)" stroke-width="0.9"/>';}
  o+='<polygon points="'+poly(up)+'" fill="none" stroke="var(--fg)" stroke-width="1.6"/>';
  o+='<circle cx="'+cx+'" cy="'+cy+'" r="8.9" fill="none" stroke="var(--muted)" stroke-width="0.8" stroke-dasharray="2 2"/>';
  o+='<circle cx="'+cx+'" cy="'+cy+'" r="5.7" fill="var(--accent)" stroke="var(--fg)" stroke-width="0.6"/>';
  o+='<text x="'+cx+'" y="14" text-anchor="middle">'+KE("접힌 층을 위에서 · 비틀림 103°","Folded layer from above · twist 103°")+'</text>';
  o+='<text x="'+cx+'" y="168" text-anchor="middle">'+KE("점선: 판이 들어오는 한계 30 mm","Dotted: closest panel reach 30 mm")+'</text><text x="'+cx+'" y="181" text-anchor="middle">'+KE("심 38 mm, 판과 9.6 mm","Core 38 mm, 9.6 mm clear of the panels")+'</text>';
  o+='<text class="em" x="'+cx+'" y="194" text-anchor="middle">'+KE("실제 비율","To scale")+'</text>';
  return o+'</svg>';
})();
window.ATLAS_PARTS={build,kdesign,buildKresling,kiriTheta,buildKirigami,hcProfile,buildHoneycomb,kpeak,cutPlan,cutSVG,cutDXF,cutZip,CUT_LAYERS,CUT_SCALES,DIAGRAMS};
})();
