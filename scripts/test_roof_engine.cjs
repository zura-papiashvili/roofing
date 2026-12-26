const assert = require('node:assert/strict');
const fs = require('node:fs');
const source = fs.readFileSync('blog/templates/public/roof_engine.html','utf8').replace(/^<script>\s*/,'').replace(/\s*<\/script>\s*$/,'');
const window = {};
new Function('window',source)(window);
const E=window.Limona3D;
const d={length:10,width:8,height:3,pitch:30,overhang:.3,wingWidth:4,wingLength:3};
const approx=(a,b)=>assert.ok(Math.abs(a-b)<1e-8, a+' != '+b);
const shed=E.measure({...d,type:'shed'});approx(shed.gutter,10.6);approx(shed.ridge,0);
const gable=E.measure({...d,type:'gable'});approx(gable.ridge,10.6);approx(gable.gutter,21.2);
const hip=E.measure({...d,type:'hip'});approx(hip.gutter,38.4);assert.equal(hip['gutter-corner'],4);
assert.ok(E.measure({...d,type:'cross'}).valley>0);
const slugs=['ridge','valley','verge','eaves','parapet','gutter','pipe','elbow','funnel','gutter-end','gutter-bracket','gutter-corner','pipe-bracket','chimney-cap','window-sill','vent-cap','custom'];
const validate=mesh=>{assert.ok(mesh.length);for(const f of mesh){assert.ok(f.p.length>=3);for(const p of f.p)assert.ok(p.every(Number.isFinite));assert.match(f.c,/^#[0-9a-fA-F]{6}$/)}};
const parts=Object.fromEntries(slugs.map(s=>[s,{on:true,qty:1,color:'#a5a8a7'}]));
for(const type of ['shed','gable','hip','cross'])for(const dims of [d,{...d,length:6,width:10},{...d,length:60,width:60,pitch:60,height:12,overhang:1.5}]){let model={...dims,type};validate(E.roofMesh(model,parts));const m=E.measure(model);assert.ok(m.plans && typeof m.plans==='object');assert.ok(Object.entries(m).filter(([k])=>k!=='plans').every(([,x])=>Number.isFinite(x)&&x>=0));}
assert.equal(new Set(slugs.map(s=>JSON.stringify(E.productMesh(s)))).size,17);
for(const slug of slugs)validate(E.productMesh(slug,'#5e202c'));
console.log('Roof geometry, quantities and 17 technical models passed.');
