/* Exercise pure comparison/ZIP framing helpers from the actual browser source.
   No browser, network or third-party packages required. */
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const app=fs.readFileSync("web/app.js","utf8");
const extract=(a,b)=>{const i=app.indexOf(a),j=app.indexOf(b,i);assert(i>=0&&j>i);return app.slice(i,j)};
const context=vm.createContext({TextEncoder,TextDecoder,Blob,console});
vm.runInContext(extract("const VERSION=","const reasonEnglish=")+
 "const maxBatch=128*1024*1024; const t=k=>k;"+extract("function countFindings","function bucket")+
 extract("function cellCoordinate","function coordinateMap")+extract("function validComparison","async function getCleaned")+extract("function safeCopyName","async function cleanCopy")+extract("const crcTable","async function cleanBatch"),context);
(async()=>{
 const fixture=vm.runInContext(`(()=>{
  const findings=[{code:"AUTHOR",count:2,severity:"review",title:"Metadata",title_ru:"Свойства"},
    {code:"PII_EMAIL",count:1,severity:"review",title:"Email",title_ru:"Почта"},
    {code:"HIDDEN_TEXT",count:1,severity:"high",title:"Hidden",title_ru:"Скрыто"}];
  const report={status:"review",sha256:"a".repeat(64),findings};
  const meta={schema:"cybshield-comparison-v1",version:VERSION,original_sha256:report.sha256,copy_sha256:"b".repeat(64),
   original_status:"review",copy_status:"review",groups:["identity"],verified:["selected_property_nodes","unchanged_other_part_payloads","copy_reinspection","copy_sha256"],
   removed:1,before:4,remaining:2,before_locations:3,remaining_locations:2,before_pii:1,remaining_pii:0,
   removed_fields:[{part:"docProps/core.xml",field:"creator",group:"identity",count:1}],
   rules:findings.map(({code,severity,title,title_ru,count},i)=>({code,severity,title,title_ru,before:count,after:[1,0,1][i],before_locations:1,after_locations:[1,0,1][i]}))};
  return {report,meta,groups:["identity"]};
 })()`,context);
 const valid=context.validComparison;
 assert(valid(fixture.meta,fixture.report,fixture.groups));
 for(const mutate of [
  m=>m.original_sha256="c".repeat(64),
  m=>m.removed_fields[0].count=2,
  m=>m.removed_fields[0].field="arbitrary-value",
  m=>m.rules[2].after=0,
  m=>m.remaining=0,
  m=>m.copy_status="no_findings",
  m=>m.verified.pop(),
  m=>m.unexpected="SYNTHETIC_IGNORED_FIELD",
  m=>m.removed_fields[0].value="SYNTHETIC_IGNORED_FIELD",
  m=>m.rules[0].value="SYNTHETIC_IGNORED_FIELD",
  m=>m.verified.push("unexpected_check"),
  m=>m.verified.push("copy_sha256"),
  m=>m.groups.push("unexpected_group"),
  m=>m.groups[0]={name:"identity"},
  m=>m.verified[0]={name:"selected_property_nodes"},
  m=>m.removed_fields[0]=null,
  m=>m.rules[0]=null,
 ]){
   const meta=JSON.parse(JSON.stringify(fixture.meta));mutate(meta);assert(!valid(meta,fixture.report,fixture.groups))
 }
 const good=vm.runInContext('[{name:"001_пример.docx",bytes:new Uint8Array([1,2,3])},{name:"cybshield-comparison.json",bytes:new Uint8Array([123,125])}]',context);
 assert.equal(context.zipStore(good).size,context.zipSize(good));
 const raw=new Uint8Array(await context.zipStore(good).arrayBuffer());
 assert.equal(new DataView(raw.buffer).getUint32(raw.length-22,true),0x06054b50);
 const large=vm.runInContext('Array.from({length:4},(_,i)=>({name:"copy"+i,length:MAX_FILE_BYTES}))',context);
 assert(context.zipSize(large)>128*1024*1024);
 assert.throws(()=>context.zipSize([{name:"a.docx",length:1},{name:"A.docx",length:1}]));
 assert.throws(()=>context.zipSize([{name:"../outside.docx",length:1}]));
 const name=context.safeCopyName({name:"x".repeat(119)+"🧪"+".docx"},"001_");
 assert(name.includes("🧪")&&!name.includes("\ud83e\uFFFD"));
 assert.equal(new TextDecoder().decode(new TextEncoder().encode(name)),name);

 assert.equal(context.columnLabel(16384),"XFD");
 assert.equal(context.cellCoordinate("XFD1048576").row,1048576);
 assert.equal(context.cellCoordinate("XFE1"),null);
 assert.equal(context.cellCoordinate("A1048577"),null);
 for(const bad of ["<script>","A0","B2:A1","A1:B2:C3","A1\n","A9999999"])assert.equal(context.coordinateRange(bad),null,bad);
 assert.equal(context.coordinateRange("A2:A3").b.row,3);
 assert.equal(context.coordinateRange("B2").a.col,2);
 console.log("Comparison consistency, ZIP bounds and Inspector coordinate limits passed.");
})().catch(err=>{console.error(err);process.exitCode=1});
