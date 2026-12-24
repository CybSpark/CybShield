"use strict";
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name="cybshield-token"]').content;
const en={workspace:"WORKSPACE",audit:"Document audit",local:"Local processing",localDetail:"No external upload. Originals untouched.",offline:"Local only",preflight:"PRIVACY PREFLIGHT",hero:"Know what you share.",intro:"Look beyond the visible page. Inspect Office and PDF files for hidden data before sending them.",drop:"Drop Office or PDF files here",formats:"DOCX · DOCM · XLSX · XLSM · PPTX · PPTM · PDF",choose:"Choose files",limit:"Up to 50 files per batch, 32 MiB each",waiting:"Ready for inspection",demo:"Try demo",files:"Files inspected",batch:"Current session",high:"High priority",findingTypes:"Finding locations",review:"Review",reviewNote:"Verify before sending",incomplete:"Incomplete",incompleteNote:"Unsupported or unreadable",results:"Inspection results",resultsDetail:"Counts and locations only. Sensitive values are not copied into reports.",export:"↓ JSON report",csv:"↓ CSV",clear:"Clear results",empty:"Add documents or try the synthetic demo.",notice:"Not a safety guarantee.",noticeText:"CybShield checks Office/PDF structure and selected text patterns. It can remove selected Office metadata from a copy. PDF redaction and OCR are unavailable. Review remaining findings and the cleaned copy before sharing.",privacy:"No telemetry · Original files untouched",no_findings:"No flagged findings",info:"Info",findings:"findings",parts:"XML parts",pdfParts:"structural entries checked",pdfReadOnly:"PDF inspection is read-only. PDF cleanup and redaction are not available.",scanning:"Inspecting",complete:"Inspection finished",invalid:"Select 1–50 files.",tooBig:"Empty file or exceeds 32 MiB.",failed:"Inspection failed",demoLabel:"Synthetic demo — not real documents",show:"Show findings",hide:"Hide findings",noFlag:"No supported rule flagged anything. This does not certify the file safe.",limitResult:"Inspection incomplete",cleanCopy:"Clean metadata & download",cleanDetail:"Removes standard author, last editor, title, description, keywords, company and similar properties from a separate copy. Other findings are left for manual review; document fields may display changed property values.",cleanBlocked:"Automatic cleanup is unavailable for signed, macro-enabled or incompletely inspected files.",cleanManual:"Remaining findings need manual review. Hidden content, comments, macros and links are not removed automatically.",cleaning:"Cleaning metadata and verifying copy",cleanDone:"Verified copy ready",removed:"properties removed",remaining:"remaining findings (individual occurrences)",downloadFailed:"Cleanup failed",cleanCaution:"This does not certify the copied file safe.",demoClean:"The installed app can inspect PDFs read-only and clean supported Office metadata into a verified copy; this synthetic demo cannot inspect or edit real files."};
const ru={workspace:"РАБОЧАЯ ОБЛАСТЬ",audit:"Аудит документов",local:"Локальная обработка",localDetail:"Без отправки наружу. Оригиналы не изменяются.",offline:"Локально",preflight:"ПРОВЕРКА ПЕРЕД ОТПРАВКОЙ",hero:"Знайте, что отправляете.",intro:"Проверьте документы Office и PDF на скрытые данные, прежде чем передать их другим.",drop:"Перетащите документы сюда",formats:"DOCX · DOCM · XLSX · XLSM · PPTX · PPTM · PDF",choose:"Выбрать файлы",limit:"До 50 файлов за раз, до 32 МиБ каждый",waiting:"Готово к проверке",demo:"Пробный пример",files:"Проверено файлов",batch:"Текущая сессия",high:"Высокий приоритет",findingTypes:"Места обнаружения",review:"Проверить",reviewNote:"Перед отправкой",incomplete:"Неполная проверка",incompleteNote:"Неподдерживаемые / нечитаемые",results:"Результаты проверки",resultsDetail:"Только количество и расположение. Чувствительные значения не копируются в отчёт.",export:"↓ JSON отчёт",csv:"↓ CSV",clear:"Очистить список",empty:"Добавьте документы или загрузите демонстрационные данные.",notice:"Это не гарантия безопасности.",noticeText:"CybShield проверяет структуру и поддерживаемые текстовые шаблоны Office/PDF и по запросу удаляет некоторые метаданные из копии Office. OCR и редактирование PDF недоступны. Проверьте очищенную копию и оставшиеся замечания; отсутствие срабатываний не гарантирует безопасность.",privacy:"Без телеметрии · Оригиналы не изменяются",no_findings:"Нет срабатываний",info:"Информация",findings:"замечаний",parts:"XML-блоков",pdfParts:"проверенных элементов структуры",pdfReadOnly:"PDF проверяется только на чтение. Очистка и редактирование PDF недоступны.",scanning:"Проверяем",complete:"Проверка завершена",invalid:"Выберите от 1 до 50 файлов.",tooBig:"Файл пустой или больше 32 МиБ.",failed:"Ошибка проверки",demoLabel:"Синтетический пример — не настоящие документы",show:"Показать замечания",hide:"Скрыть замечания",noFlag:"Поддерживаемые правила не выявили замечаний. Это не подтверждает безопасность.",limitResult:"Проверка неполная",cleanCopy:"Очистить метаданные и скачать",cleanDetail:"Удаляет стандартные свойства: автор, последний редактор, заголовок, описание, ключевые слова, организация и подобные поля из отдельной копии. Остальные замечания требуют ручной проверки; значения полей документа, использующих свойства, могут измениться.",cleanBlocked:"Автоочистка недоступна для подписанных, макросодержащих или неполностью проверенных файлов.",cleanManual:"Остальные замечания требуют ручной проверки. Скрытое содержимое, комментарии, макросы и ссылки автоматически не удаляются.",cleaning:"Очищаем метаданные и проверяем копию",cleanDone:"Проверенная копия готова",removed:"свойств удалено",remaining:"оставшихся срабатываний (вхождений)",downloadFailed:"Ошибка очистки",cleanCaution:"Это не подтверждает безопасность копии.",demoClean:"В установленной программе можно проверить PDF без изменений и очистить поддерживаемые метаданные Office в копии. Этот синтетический пример не проверяет и не изменяет реальные файлы."};
Object.assign(en,{cleanOptions:"Selective cleanup",cleanOptionsDetail:"Choose standard metadata fields for cleaned copies. Original files stay untouched.",batchClean:"Clean supported files to ZIP",groupsLegend:"Metadata groups",groupIdentity:"Author and editor",groupDescription:"Title and description",groupOrganization:"Company and template",groupPrinting:"Last print date",eligible:"eligible Office files",batchMax:"Batch ZIP limit: 128 MiB",batchTooBig:"Selected eligible files exceed the 128 MiB batch limit.",batchDone:"Cleaned copies packaged",skipped:"skipped (see manifest)",before:"Original findings",after:"Copy findings",piiLabel:"Possible personal-data pattern occurrences",removedFields:"Removed properties",copyStatus:"Copy status",originalReport:"Findings below are from the ORIGINAL file.",batchNoOutput:"No cleaned copies created.",chooseGroups:"Choose at least one metadata group.",batchManifest:"ZIP includes comparison manifest; filenames can identify documents."});
Object.assign(ru,{cleanOptions:"Выборочная очистка",cleanOptionsDetail:"Выберите группы стандартных метаданных для удаления из копий. Оригиналы не изменяются.",batchClean:"Очистить подходящие файлы в ZIP",groupsLegend:"Группы метаданных",groupIdentity:"Автор и редактор",groupDescription:"Название и описание",groupOrganization:"Организация и шаблон",groupPrinting:"Дата последней печати",eligible:"подходящих файлов Office",batchMax:"Лимит ZIP: 128 МиБ",batchTooBig:"Размер подходящих файлов превышает лимит 128 МиБ.",batchDone:"Очищенные копии собраны",skipped:"пропущено (см. манифест)",before:"Срабатывания в оригинале",after:"Срабатывания в копии",piiLabel:"Возможные персональные данные (вхождения)",removedFields:"Удалено свойств",copyStatus:"Статус копии",originalReport:"Ниже — результаты проверки ОРИГИНАЛА.",batchNoOutput:"Очищенные копии не созданы.",chooseGroups:"Выберите хотя бы одну группу метаданных.",batchManifest:"В ZIP входит манифест сравнения; имена файлов могут быть чувствительными."});
Object.assign(en,{demoClean:"The installed app supports selective Office cleanup and manual raster PDF redaction. This preview uses synthetic examples; real files and editing are disabled.",redactTitle:"Manual PDF redaction",redactWarning:"Creates a separate image-only PDF. Selected pixels are replaced; searchable text, links, forms and annotations are discarded. Review all pages; unmarked visible pixels remain.",closeEditor:"Close",prevPage:"Previous",nextPage:"Next",undoRect:"Undo last",clearPage:"Clear marks on page",redactHow:"Drag over sensitive text or images. Black regions are the pixels that will be replaced in the copy.",confirmRedaction:"I reviewed all pages, checked all marked areas, and understand the output contains only raster images.",redactDownload:"Download redacted raster copy",redactOpen:"Mark redaction areas in PDF",redactBlocked:"Manual redaction unavailable: PDF is incomplete, signed, encrypted, interactive, layered or has prior revisions.",redactLoading:"Rendering page locally…",redactBuilding:"Creating and verifying image-only copy…",redactDone:"Verified image-only copy downloaded. Review it visually before sharing.",redactPages:"pages reviewed",redactMarks:"marked areas",redactPage:"Page",redactFailed:"PDF redaction failed",pdfReadOnly:"PDF inspection is read-only. Eligible PDFs can be edited only by marking raster redaction areas in a separate copy.",noticeText:"CybShield checks limited text patterns and structure. Office metadata cleanup and manual raster PDF redaction create separate copies; no original changes. No OCR, full PII detection or malware scan. Review all remaining visible content."});
Object.assign(ru,{demoClean:"В установленной программе доступны выборочная очистка Office и ручное редактирование растровой копии PDF. Это демо на синтетических данных; реальные файлы и редактирование отключены.",redactTitle:"Редактирование PDF без текстового слоя",redactWarning:"Создаётся отдельный PDF только из изображений. Выделенные пиксели заменяются; исходный текстовый слой, ссылки, формы и аннотации не переносятся. Всё невыделенное видимое содержимое остаётся — проверьте каждую страницу.",closeEditor:"Закрыть",prevPage:"Назад",nextPage:"Вперёд",undoRect:"Отменить последнее",clearPage:"Снять выделения страницы",redactHow:"Выделите прямоугольником чувствительный текст или изображение. Чёрные области — пиксели, которые будут заменены в копии.",confirmRedaction:"Я проверил все страницы и области и понимаю, что копия будет состоять только из изображений.",redactDownload:"Скачать PDF с удалёнными областями",redactOpen:"Выделить области для удаления",redactBlocked:"Редактирование недоступно: неполная проверка, подпись, шифрование, интерактивная форма, активные действия, слои или прежние редакции.",redactLoading:"Формируем изображение страницы локально…",redactBuilding:"Создаём и проверяем растровую копию…",redactDone:"Проверенная растровая копия скачана. Просмотрите её перед передачей.",redactPages:"страниц просмотрено",redactMarks:"выделенных областей",redactPage:"Страница",redactFailed:"Ошибка редактирования PDF",pdfReadOnly:"Проверка PDF не изменяет исходный файл. Для подходящих PDF можно вручную выделить области в отдельной растровой копии.",noticeText:"CybShield проверяет ограниченные текстовые шаблоны и структуру. Очистка Office и ручное редактирование PDF создают отдельные копии, не изменяя оригинал. OCR и полный анализ ПДн/вредоносного кода недоступны. Проверьте всё оставшееся видимое содержимое."});
let lang="en";try{lang=localStorage.getItem("cybshield-lang")==="ru"?"ru":"en"}catch{}
let reports=[],busy=false,demo=false,progressKey="waiting",progressDetail="";
const reportFiles=new Map(), cleanupResults=new Map();
let batchResult=null;
let editor=null;
const maxBatch=128*1024*1024;
const t=k=>(lang==="ru"?ru:en)[k]||k;
function el(tag,text,cls){const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node}
function progress(key,detail=""){progressKey=key;progressDetail=detail;$("progress").textContent=t(key)+(detail?" · "+detail:"")}
function translate(){document.documentElement.lang=lang;document.querySelectorAll("[data-key]").forEach(n=>n.textContent=t(n.dataset.key));$("lang").textContent=lang==="en"?"RU":"EN";progress(progressKey,progressDetail);render()}
function selectedGroups(){return Array.from(document.querySelectorAll(".clean-group:checked")).map(n=>n.value)}
function redactEligible(r){return !demo&&reportFiles.has(r)&&r.format==="PDF"&&r.status!=="incomplete"&&!r.findings.some(f=>["PDF_SIGNATURE","PDF_ENCRYPTED","PDF_FORM","PDF_XFA","PDF_JAVASCRIPT","PDF_AUTO_ACTION","PDF_EXTERNAL_ACTION","PDF_ACTIVE_MEDIA","PDF_LAYERS","PDF_PREVIOUS_REVISION"].includes(f.code))}
function eligible(r){return !demo&&reportFiles.has(r)&&r.status!=="incomplete"&&/\.(docx|xlsx|pptx)$/i.test(r.name)&&!r.findings.some(f=>["SIGNATURE","VBA"].includes(f.code))&&r.findings.some(f=>f.code==="AUTHOR")}
function countFindings(r,onlyPII=false){return r.findings.filter(f=>!onlyPII||f.code.startsWith("PII_")).reduce((a,f)=>a+f.count,0)}
function render(){
 $("total").textContent=reports.length;
 const findings=reports.flatMap(r=>r.findings);
 const elig=reports.filter(eligible);
 $("clean-panel").hidden=!demo&&!elig.length;
 $("batch-clean").disabled=busy||demo||!elig.length||!selectedGroups().length;
 document.querySelectorAll(".clean-group").forEach(n=>n.disabled=busy||demo);
 $("batch-count").textContent=elig.length+" "+t("eligible")+" · "+t("batchMax")+" · "+t("batchManifest");
 $("batch-result").textContent=batchResult?(batchResult.error?t("downloadFailed")+" · "+batchResult.error:t("batchDone")+": "+batchResult.success+" · "+batchResult.skipped+" "+t("skipped")):"";
 $("pii-summary").textContent=reports.length?t("piiLabel")+": "+reports.reduce((a,r)=>a+countFindings(r,true),0):"";
 $("high").textContent=findings.filter(f=>f.severity==="high").length;
 $("review").textContent=findings.filter(f=>f.severity==="review").length;
 $("incomplete").textContent=reports.filter(r=>r.status==="incomplete").length;
 $("empty").hidden=reports.length>0;
 for(const id of ["export","csv","clear"]){$(id).disabled=busy||!reports.length}
 for(const id of ["choose","demo","files"]){$(id).disabled=busy}
 $("drop").setAttribute("aria-disabled",String(busy));
 const box=$("results");box.replaceChildren();
 if(demo){const label=el("div",t("demoLabel"),"report limits");box.append(label,el("p",t("demoClean"),"limits"))}
 for(const r of reports){
   const report=el("article",undefined,"report"), head=el("div",undefined,"report-head"), details=el("div");
   details.append(el("h3",r.name),el("small",r.format+" · "+r.findings.length+" "+t("findings")+" · "+r.parts_inspected+" "+t(r.format==="PDF"?"pdfParts":"parts")));
   head.append(details,el("span",t(r.status),"chip "+r.status));report.append(head);
   const body=el("div",undefined,"report-body");
   if(r.limitations?.length){for(const message of r.limitations)body.append(el("p",t("limitResult")+" · "+message,"limits"))}
   if(!r.findings.length&&r.status==="no_findings")body.append(el("p",t("noFlag"),"limits"));
   for(const f of r.findings){
     const item=el("div",undefined,"finding"), text=el("div");
     text.append(el("strong",lang==="ru"?f.title_ru:f.title),el("small",f.location+" · "+f.code));
     item.append(el("span",t(f.severity),"chip "+f.severity),text,el("span","×"+f.count,"finding-count"));
     body.append(item);
   }
   if(!demo&&reportFiles.has(r)){
     const section=el("div",undefined,"cleanup-actions");
     const blocked=r.status==="incomplete"||r.findings.some(f=>["SIGNATURE","VBA"].includes(f.code))||! /\.(docx|xlsx|pptx)$/i.test(r.name);
     if(r.format==="PDF"){
       section.append(el("small",t("pdfReadOnly")));
       if(redactEligible(r)){
         const rb=el("button",t("redactOpen"),"primary");rb.disabled=busy;rb.addEventListener("click",()=>openRedact(r));section.append(rb)
       }else section.append(el("small",t("redactBlocked")));
     }
     else if(blocked) section.append(el("small",t("cleanBlocked")));
     else if(r.findings.some(f=>f.code==="AUTHOR")){
       const btn=el("button",t("cleanCopy"),"primary");
       btn.disabled=busy||!selectedGroups().length;btn.addEventListener("click",()=>cleanCopy(r));
       section.append(btn,el("small",t("cleanDetail")));
     }else if(r.findings.length){section.append(el("small",t("cleanManual")))}
     const result=cleanupResults.get(r);
     if(result){
       const msg=result.error?t("downloadFailed")+" · "+result.error:t("cleanDone")+". "+t("removedFields")+": "+result.removed+". "+t("cleanCaution");
       section.append(el("p",msg,result.error?"limits":"cleanup-result"));
       if(!result.error){
         const cmp=el("div",undefined,"comparison");
         cmp.append(el("div",t("before")+": "+result.before),el("div",t("after")+": "+result.remaining),el("div",t("piiLabel")+": "+result.beforePII+" → "+result.remainingPII),el("div",t("copyStatus")+": "+t(result.status)));
         section.append(cmp,el("small",t("originalReport")));
         if(Number(result.remaining)>0)section.append(el("small",t("cleanManual")));
       }
     }
     if(section.childElementCount)body.prepend(section);
   }
   report.append(body);box.append(report);
 }
}
function incomplete(name,reason){return {name,format:"Unknown",status:"incomplete",findings:[],limitations:[reason],parts_inspected:0,sha256:null}}
async function run(files){
 if(busy)return;if(files.length<1||files.length>50){progress("invalid");return}
 busy=true;reports=[];reportFiles.clear();cleanupResults.clear();batchResult=null;demo=false;render();
 try{
  for(const [i,file] of Array.from(files).entries()){
   progress("scanning",(i+1)+"/"+files.length);
   if(file.size===0||file.size>32*1024*1024){reports.push(incomplete(file.name,t("tooBig")));render();continue}
   try{
    const response=await fetch("/api/inspect",{method:"POST",headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"Content-Type":"application/octet-stream"},body:file});
    const result=await response.json();if(!response.ok)throw Error(result.error||t("failed"));
    reports.push(result);reportFiles.set(result,file);
   }catch(error){reports.push(incomplete(file.name,error.message))}
   render();
  }
 }finally{busy=false;progress("complete",String(reports.length));render()}
}
async function getCleaned(report,groups){
 const file=reportFiles.get(report);
 const response=await fetch("/api/clean",{method:"POST",headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"X-CybShield-SHA256":report.sha256,"X-CybShield-Clean-Groups":groups.join(","),"Content-Type":"application/octet-stream"},body:file});
 if(!response.ok){const err=await response.json();throw Error(err.error||t("downloadFailed"))}
 if(response.headers.get("Content-Type")!=="application/octet-stream")throw Error(t("downloadFailed"));
 const result={removed:response.headers.get("X-CybShield-Removed"),remaining:response.headers.get("X-CybShield-Remaining"),remainingPII:response.headers.get("X-CybShield-Remaining-PII"),status:response.headers.get("X-CybShield-Status"),sha256:response.headers.get("X-CybShield-Cleaned-SHA256"),before:countFindings(report),beforePII:countFindings(report,true),originalSha256:report.sha256,groups:[...groups]};
 if(![result.removed,result.remaining,result.remainingPII].every(x=>/^\d+$/.test(x))||Number(result.removed)<1||!["review","no_findings"].includes(result.status)||!/^[a-f0-9]{64}$/.test(result.sha256))throw Error(t("downloadFailed"));
 const bytes=new Uint8Array(await response.arrayBuffer());
 if(bytes.length>32*1024*1024)throw Error(t("tooBig"));
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,"0")).join("");
 if(digest!==result.sha256)throw Error("Cleaned file digest does not match verified copy.");
 return {bytes,result}
}
function safeCopyName(report,prefix=""){
 const ext=report.name.match(/\.(docx|xlsx|pptx)$/i)[0].toLowerCase();
 const stem=report.name.slice(0,-ext.length).replace(/[\\/:*?"<>|\x00-\x1f\u202a-\u202e\u2066-\u2069]/g,"_").replace(/^[. ]+|[. ]+$/g,"").slice(0,120)||"document";
 return prefix+stem+"_cleaned"+ext
}
async function cleanCopy(report){
 if(busy||!eligible(report))return;
 const groups=selectedGroups();if(!groups.length){progress("chooseGroups");return}
 busy=true;cleanupResults.delete(report);progress("cleaning");render();
 try{
   const {bytes,result}=await getCleaned(report,groups);
   downloadBlob(safeCopyName(report),new Blob([bytes],{type:"application/octet-stream"}));
   cleanupResults.set(report,result);progress("cleanDone");
 }catch(error){cleanupResults.set(report,{error:error.message});progress("downloadFailed")}
 finally{busy=false;render()}
}
// Store-only ZIP: Office packages are already compressed. Bounded names and
// numbered entries prevent duplicate paths; archive data never leaves this tab.
const crcTable=Uint32Array.from({length:256},(_,i)=>{let c=i;for(let j=0;j<8;j++)c=c&1?0xedb88320^(c>>>1):c>>>1;return c>>>0});
function crc32(data){let c=0xffffffff;for(const b of data)c=crcTable[(c^b)&255]^(c>>>8);return (c^0xffffffff)>>>0}
function zipStore(entries){
 const encoder=new TextEncoder(), chunks=[],central=[];let offset=0,centralSize=0;
 for(const entry of entries){
   const name=encoder.encode(entry.name),bytes=entry.bytes,crc=crc32(bytes);
   const head=new Uint8Array(30+name.length),v=new DataView(head.buffer);
   v.setUint32(0,0x04034b50,true);v.setUint16(4,20,true);v.setUint16(6,0x800,true);v.setUint16(12,33,true);
   v.setUint32(14,crc,true);v.setUint32(18,bytes.length,true);v.setUint32(22,bytes.length,true);v.setUint16(26,name.length,true);head.set(name,30);
   const dir=new Uint8Array(46+name.length),d=new DataView(dir.buffer);
   d.setUint32(0,0x02014b50,true);d.setUint16(4,20,true);d.setUint16(6,20,true);d.setUint16(8,0x800,true);d.setUint16(14,33,true);
   d.setUint32(16,crc,true);d.setUint32(20,bytes.length,true);d.setUint32(24,bytes.length,true);d.setUint16(28,name.length,true);d.setUint32(42,offset,true);dir.set(name,46);
   chunks.push(head,bytes);central.push(dir);offset+=head.length+bytes.length;centralSize+=dir.length;
 }
 const end=new Uint8Array(22),v=new DataView(end.buffer);v.setUint32(0,0x06054b50,true);v.setUint16(8,entries.length,true);v.setUint16(10,entries.length,true);v.setUint32(12,centralSize,true);v.setUint32(16,offset,true);
 return new Blob([...chunks,...central,end],{type:"application/zip"})
}
async function cleanBatch(){
 if(busy||demo)return;const candidates=reports.filter(eligible), groups=selectedGroups();
 if(!candidates.length||!groups.length)return;
 if(candidates.reduce((a,r)=>a+reportFiles.get(r).size,0)>maxBatch){batchResult={error:t("batchTooBig")};render();return}
 busy=true;batchResult=null;render();
 const entries=[],manifest=[];let total=0;
 try{
  for(const [index,r] of reports.entries()){
   if(!eligible(r)){manifest.push({name:r.name,status:"skipped",reason:"Not eligible for Office metadata cleanup"});continue}
   progress("cleaning",(index+1)+"/"+reports.length);
   try{
    const {bytes,result}=await getCleaned(r,groups);
    if(total+bytes.length>maxBatch-1024*1024)throw Error("Output batch limit reached.");
    const name=safeCopyName(r,String(index+1).padStart(3,"0")+"_");
    total+=bytes.length;entries.push({name,bytes});cleanupResults.set(r,result);manifest.push({name:r.name,copy:name,...result});
   }catch(error){cleanupResults.set(r,{error:error.message});manifest.push({name:r.name,status:"skipped",reason:error.message})}
   render();
  }
  if(!entries.length){batchResult={error:t("batchNoOutput")};return}
  const success=entries.length;
  entries.push({name:"cybshield-comparison.json",bytes:new TextEncoder().encode(JSON.stringify({version:"1.0.0-rc.1",warning:"Contains filenames and hashes; not a guarantee of safe disclosure.",files:manifest},null,2))});
  downloadBlob("cybshield-cleaned.zip",zipStore(entries));
  batchResult={success,skipped:reports.length-success};progress("batchDone");
 }catch(error){batchResult={error:error.message};progress("downloadFailed")}
 finally{busy=false;render()}
}
function editorHeader(extra={}){
 return {"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(editor.report.name),"X-CybShield-SHA256":editor.report.sha256,"Content-Type":"application/octet-stream",...extra}
}
async function pdfResponse(path,extra){
 const response=await fetch(path,{method:"POST",headers:editorHeader(extra),body:reportFiles.get(editor.report)});
 if(!response.ok){let msg;try{msg=(await response.json()).error}catch{}throw Error(msg||t("redactFailed"))}
 return response
}
function editorControls(){
 if(!editor)return;
 const e=editor,n=e.rects.length;
 $("redact-page").textContent=t("redactPage")+" "+(e.index+1)+" / "+(e.pages||"…")+" · "+e.seen.size+" "+t("redactPages")+" · "+n+" "+t("redactMarks");
 $("redact-prev").disabled=e.loading||e.index<1;
 $("redact-next").disabled=e.loading||!e.pages||e.index>=e.pages-1;
 $("redact-undo").disabled=e.loading||!e.rects.some(r=>r[0]===e.index);
 $("redact-clear").disabled=$("redact-undo").disabled;
 $("redact-close").disabled=e.loading;
 $("redact-confirm").disabled=e.loading||e.seen.size!==e.pages||!n;
 $("redact-download").disabled=e.loading||!e.pages||e.seen.size!==e.pages||!n||!$("redact-confirm").checked;
}
function drawEditor(temp=null){
 const c=$("redact-canvas"),ctx=c.getContext("2d");
 ctx.clearRect(0,0,c.width,c.height);
 if(editor?.bitmap){
   ctx.drawImage(editor.bitmap,0,0);
   ctx.fillStyle="#000";
   for(const r of editor.rects.filter(r=>r[0]===editor.index).concat(temp?[temp]:[]))
     ctx.fillRect(r[1],r[2],r[3]-r[1],r[4]-r[2]);
 }
}
async function loadEditorPage(index){
 const e=editor;if(!e||e.loading)return;
 e.loading=true;e.start=null;$("redact-status").textContent=t("redactLoading");editorControls();
 try{
   const res=await pdfResponse("/api/pdf/preview",{"X-CybShield-Page":String(index)});
   if(res.headers.get("Content-Type")!=="image/png")throw Error(t("redactFailed"));
   const pages=Number(res.headers.get("X-CybShield-Pages")),w=Number(res.headers.get("X-CybShield-Width")),h=Number(res.headers.get("X-CybShield-Height"));
   if(!Number.isInteger(pages)||pages<1||pages>20||!Number.isInteger(w)||!Number.isInteger(h)||w*h>5000000||w<1||h<1||index>=pages||(e.pages&&e.pages!==pages))throw Error(t("redactFailed"));
   const bitmap=await createImageBitmap(await res.blob());
   if(bitmap.width!==w||bitmap.height!==h){bitmap.close();throw Error(t("redactFailed"))}
   if(e.bitmap)e.bitmap.close();
   e.bitmap=bitmap;e.index=index;e.pages=pages;e.seen.add(index);
   $("redact-canvas").width=w;$("redact-canvas").height=h;
   drawEditor();$("redact-status").textContent="";
 }catch(error){$("redact-status").textContent=t("redactFailed")+" · "+error.message}
 finally{e.loading=false;editorControls()}
}
function openRedact(report){
 if(busy||!redactEligible(report))return;
 busy=true;editor={report,index:0,pages:0,rects:[],seen:new Set(),bitmap:null,loading:false,start:null};
 $("redact-confirm").checked=false;
 const c=$("redact-canvas");c.width=1;c.height=1;
 $("redact-dialog").showModal();render();editorControls();loadEditorPage(0)
}
function closeRedact(){
 if(!editor||editor.loading)return;
 if(editor.bitmap)editor.bitmap.close();
 editor=null;busy=false;$("redact-dialog").close();const c=$("redact-canvas");c.width=1;c.height=1;render()
}
function editorPoint(ev){
 const c=$("redact-canvas"),b=c.getBoundingClientRect();
 return [Math.max(0,Math.min(c.width,(ev.clientX-b.left)*c.width/b.width)),Math.max(0,Math.min(c.height,(ev.clientY-b.top)*c.height/b.height))]
}
function editorRect(a,b){
 return [editor.index,Math.floor(Math.min(a[0],b[0])),Math.floor(Math.min(a[1],b[1])),Math.ceil(Math.max(a[0],b[0])),Math.ceil(Math.max(a[1],b[1]))]
}
async function downloadRedacted(){
 const e=editor;if(!e||e.loading||e.seen.size!==e.pages||!e.rects.length||!$("redact-confirm").checked)return;
 e.loading=true;$("redact-status").textContent=t("redactBuilding");editorControls();
 try{
   const res=await pdfResponse("/api/pdf/redact",{"X-CybShield-Rectangles":JSON.stringify(e.rects),"X-CybShield-Review-Confirmed":"yes"});
   if(res.headers.get("Content-Type")!=="application/pdf"||Number(res.headers.get("X-CybShield-Pages"))!==e.pages||Number(res.headers.get("X-CybShield-Rectangles"))!==e.rects.length)throw Error(t("redactFailed"));
   const bytes=new Uint8Array(await res.arrayBuffer());
   const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,"0")).join("");
   if(hash!==res.headers.get("X-CybShield-Cleaned-SHA256"))throw Error("Output digest mismatch.");
   const name=e.report.name.replace(/\.pdf$/i,"_redacted_raster.pdf").replace(/[\\/:*?"<>|\x00-\x1f]/g,"_");
   downloadBlob(name,new Blob([bytes],{type:"application/pdf"}));
   $("redact-status").textContent=t("redactDone");
 }catch(error){$("redact-status").textContent=t("redactFailed")+" · "+error.message}
 finally{e.loading=false;editorControls()}
}
function synthetic(){
 const f=(code,severity,title,title_ru,location,count)=>({code,severity,title,title_ru,location,count});
 return [
  {name:"DEMO-report.xlsx",format:"Excel",status:"review",parts_inspected:8,sha256:null,limitations:[],findings:[f("HIDDEN_SHEET","high","Hidden or very hidden worksheet","Скрытый или очень скрытый лист","xl/workbook.xml",2),f("PIVOT_CACHE","high","Pivot cache data or definition","Кэш / описание сводной таблицы","xl/pivotCache/pivotCacheRecords1.xml",1),f("AUTHOR","review","Author / document properties","Автор / свойства документа","docProps/core.xml",1),f("PII_EMAIL","review","Possible email address (value omitted)","Возможный адрес электронной почты (значение скрыто)","xl/sharedStrings.xml",2)]},
  {name:"DEMO-brief.docx",format:"Word",status:"review",parts_inspected:6,sha256:null,limitations:[],findings:[f("TRACKED_CHANGES","high","Tracked revision markers","Метки исправлений","word/document.xml",3),f("EXTERNAL_HYPERLINK","review","External hyperlink (target omitted)","Внешняя гиперссылка (адрес не выводится)","word/_rels/document.xml.rels",1)]},
  {name:"DEMO-presentation.pptx",format:"PowerPoint",status:"review",parts_inspected:9,sha256:null,limitations:[],findings:[f("SPEAKER_NOTES","review","Speaker notes part","Заметки докладчика","ppt/notesSlides/notesSlide1.xml",1)]},
  {name:"DEMO-document.pdf",format:"PDF",status:"review",parts_inspected:12,sha256:null,limitations:[],findings:[f("PDF_ATTACHMENT","high","Embedded or associated file indicator","Признак встроенного или связанного файла","PDF object 8 0",1),f("PDF_JAVASCRIPT","high","JavaScript indicator (not executed)","Признак JavaScript (не выполнялся)","PDF object 11 0",1),f("PDF_PROPERTIES","review","Document information properties (values omitted)","Свойства документа (значения скрыты)","PDF document information",3)]}
 ];
}
function download(name,content,type){downloadBlob(name,new Blob([content],{type}))}
function downloadBlob(name,blob){
 const url=URL.createObjectURL(blob),a=el("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000)
}
function csvCell(value){let raw=String(value??"");if(/^[=+\-@\t\r\n]/.test(raw.trimStart())||/^[\t\r\n]/.test(raw))raw="'"+raw;return '"'+raw.replaceAll('"','""')+'"'}
$("choose").addEventListener("click",e=>{e.stopPropagation();if(!busy)$("files").click()});
$("drop").addEventListener("click",e=>{if(!busy&&e.target!==$("files"))$("files").click()});
$("drop").addEventListener("keydown",e=>{if(e.target===$("drop")&&!busy&&["Enter"," "].includes(e.key)){e.preventDefault();$("files").click()}});
$("drop").addEventListener("dragover",e=>{e.preventDefault();if(!busy)$("drop").classList.add("drag")});
$("drop").addEventListener("dragleave",()=>$("drop").classList.remove("drag"));
$("drop").addEventListener("drop",e=>{e.preventDefault();$("drop").classList.remove("drag");run(e.dataTransfer.files)});
$("files").addEventListener("change",e=>{run(Array.from(e.target.files));e.target.value=""});
$("demo").addEventListener("click",()=>{if(!busy){reportFiles.clear();cleanupResults.clear();batchResult=null;reports=synthetic();demo=true;progress("demoLabel");render()}});
$("clear").addEventListener("click",()=>{reports=[];reportFiles.clear();cleanupResults.clear();batchResult=null;demo=false;progress("waiting");render()});
if(typeof openRedact==="function"){
 const c=$("redact-canvas");
 $("redact-dialog").addEventListener("cancel",e=>{e.preventDefault();closeRedact()});
 $("redact-close").addEventListener("click",closeRedact);
 $("redact-prev").addEventListener("click",()=>loadEditorPage(editor.index-1));
 $("redact-next").addEventListener("click",()=>loadEditorPage(editor.index+1));
 $("redact-confirm").addEventListener("change",editorControls);
 $("redact-undo").addEventListener("click",()=>{const i=editor.rects.findLastIndex(r=>r[0]===editor.index);if(i>=0)editor.rects.splice(i,1);$("redact-confirm").checked=false;drawEditor();editorControls()});
 $("redact-clear").addEventListener("click",()=>{editor.rects=editor.rects.filter(r=>r[0]!==editor.index);$("redact-confirm").checked=false;drawEditor();editorControls()});
 c.addEventListener("pointerdown",ev=>{if(!editor||editor.loading||!editor.bitmap||editor.rects.length>=200||ev.button!==0)return;ev.preventDefault();editor.start=editorPoint(ev);c.setPointerCapture(ev.pointerId)});
 c.addEventListener("pointermove",ev=>{if(editor?.start)drawEditor(editorRect(editor.start,editorPoint(ev)))});
 c.addEventListener("pointerup",ev=>{if(!editor?.start)return;const r=editorRect(editor.start,editorPoint(ev));editor.start=null;if(r[3]-r[1]>=2&&r[4]-r[2]>=2){editor.rects.push(r);$("redact-confirm").checked=false}drawEditor();editorControls()});
 c.addEventListener("pointercancel",()=>{if(editor){editor.start=null;drawEditor()}});
 $("redact-download").addEventListener("click",downloadRedacted)
}
$("batch-clean").addEventListener("click",()=>{if(!demo)cleanBatch()});
document.querySelectorAll(".clean-group").forEach(n=>n.addEventListener("change",render));
$("lang").addEventListener("click",()=>{lang=lang==="en"?"ru":"en";try{localStorage.setItem("cybshield-lang",lang)}catch{};translate()});
$("export").addEventListener("click",()=>download(demo?"cybshield-DEMO.json":"cybshield-report.json",JSON.stringify({demo,version:"1.0.0-rc.1",reports},null,2),"application/json"));
$("csv").addEventListener("click",()=>{const rows=[["demo","file","status","code","severity","location","count","description","limitations"]];for(const r of reports){for(const f of r.findings.length?r.findings:[{}])rows.push([demo,r.name,r.status,f.code,f.severity,f.location,f.count,f.title,r.limitations.join("; ")])}download(demo?"cybshield-DEMO.csv":"cybshield-report.csv","\ufeff"+rows.map(row=>row.map(csvCell).join(",")).join("\r\n"),"text/csv")});
translate();
