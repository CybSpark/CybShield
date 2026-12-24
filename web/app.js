"use strict";
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name="cybshield-token"]').content;
const en={workspace:"WORKSPACE",audit:"Document audit",local:"Local processing",localDetail:"No external upload. Originals untouched.",offline:"Local only",preflight:"PRIVACY PREFLIGHT",hero:"Know what you share.",intro:"Look beyond the visible page. Inspect Office and PDF files for hidden data before sending them.",drop:"Drop Office or PDF files here",formats:"DOCX · DOCM · XLSX · XLSM · PPTX · PPTM · PDF",choose:"Choose files",limit:"Up to 50 files per batch, 32 MiB each",waiting:"Ready for inspection",demo:"Try demo",files:"Files inspected",batch:"Current session",high:"High priority",findingTypes:"Finding locations",review:"Review",reviewNote:"Verify before sending",incomplete:"Incomplete",incompleteNote:"Unsupported or unreadable",results:"Inspection results",resultsDetail:"Counts and locations only. Sensitive values are not copied into reports.",export:"↓ JSON report",csv:"↓ CSV",clear:"Clear results",empty:"Add documents or try the synthetic demo.",notice:"Not a safety guarantee.",noticeText:"CybShield checks Office/PDF structure and optionally removes selected Office metadata from a copy. PDFs are never modified. It is not a malware scanner or a complete PII detector. Review remaining findings and the cleaned copy before sharing.",privacy:"No telemetry · Original files untouched",no_findings:"No flagged findings",info:"Info",findings:"findings",parts:"XML parts",pdfParts:"structural entries checked",pdfReadOnly:"PDF inspection is read-only. PDF cleanup and redaction are not available.",scanning:"Inspecting",complete:"Inspection finished",invalid:"Select 1–50 files.",tooBig:"Empty file or exceeds 32 MiB.",failed:"Inspection failed",demoLabel:"Synthetic demo — not real documents",show:"Show findings",hide:"Hide findings",noFlag:"No supported rule flagged anything. This does not certify the file safe.",limitResult:"Inspection incomplete",cleanCopy:"Clean metadata & download",cleanDetail:"Removes standard author, last editor, title, description, keywords, company and similar properties from a separate copy. Other findings are left for manual review; document fields may display changed property values.",cleanBlocked:"Automatic cleanup is unavailable for signed, macro-enabled or incompletely inspected files.",cleanManual:"Remaining findings need manual review. Hidden content, comments, macros and links are not removed automatically.",cleaning:"Cleaning metadata and verifying copy",cleanDone:"Verified copy ready",removed:"properties removed",remaining:"remaining findings (individual occurrences)",downloadFailed:"Cleanup failed",cleanCaution:"This does not certify the copied file safe.",demoClean:"The installed app can inspect PDFs read-only and clean supported Office metadata into a verified copy; this synthetic demo cannot inspect or edit real files."};
const ru={workspace:"РАБОЧАЯ ОБЛАСТЬ",audit:"Аудит документов",local:"Локальная обработка",localDetail:"Без отправки наружу. Оригиналы не изменяются.",offline:"Локально",preflight:"ПРОВЕРКА ПЕРЕД ОТПРАВКОЙ",hero:"Знайте, что отправляете.",intro:"Проверьте документы Office и PDF на скрытые данные, прежде чем передать их другим.",drop:"Перетащите документы сюда",formats:"DOCX · DOCM · XLSX · XLSM · PPTX · PPTM · PDF",choose:"Выбрать файлы",limit:"До 50 файлов за раз, до 32 МиБ каждый",waiting:"Готово к проверке",demo:"Пробный пример",files:"Проверено файлов",batch:"Текущая сессия",high:"Высокий приоритет",findingTypes:"Места обнаружения",review:"Проверить",reviewNote:"Перед отправкой",incomplete:"Неполная проверка",incompleteNote:"Неподдерживаемые / нечитаемые",results:"Результаты проверки",resultsDetail:"Только количество и расположение. Чувствительные значения не копируются в отчёт.",export:"↓ JSON отчёт",csv:"↓ CSV",clear:"Очистить список",empty:"Добавьте документы или загрузите демонстрационные данные.",notice:"Это не гарантия безопасности.",noticeText:"CybShield проверяет структуру Office/PDF и по запросу удаляет некоторые метаданные из копии Office. PDF не изменяется. Это не антивирус и не полноценный детектор персональных данных. Проверьте очищенную копию и оставшиеся замечания перед отправкой.",privacy:"Без телеметрии · Оригиналы не изменяются",no_findings:"Нет срабатываний",info:"Информация",findings:"замечаний",parts:"XML-блоков",pdfParts:"проверенных элементов структуры",pdfReadOnly:"PDF проверяется только на чтение. Очистка и редактирование PDF недоступны.",scanning:"Проверяем",complete:"Проверка завершена",invalid:"Выберите от 1 до 50 файлов.",tooBig:"Файл пустой или больше 32 МиБ.",failed:"Ошибка проверки",demoLabel:"Синтетический пример — не настоящие документы",show:"Показать замечания",hide:"Скрыть замечания",noFlag:"Поддерживаемые правила не выявили замечаний. Это не подтверждает безопасность.",limitResult:"Проверка неполная",cleanCopy:"Очистить метаданные и скачать",cleanDetail:"Удаляет стандартные свойства: автор, последний редактор, заголовок, описание, ключевые слова, организация и подобные поля из отдельной копии. Остальные замечания требуют ручной проверки; значения полей документа, использующих свойства, могут измениться.",cleanBlocked:"Автоочистка недоступна для подписанных, макросодержащих или неполностью проверенных файлов.",cleanManual:"Остальные замечания требуют ручной проверки. Скрытое содержимое, комментарии, макросы и ссылки автоматически не удаляются.",cleaning:"Очищаем метаданные и проверяем копию",cleanDone:"Проверенная копия готова",removed:"свойств удалено",remaining:"оставшихся срабатываний (вхождений)",downloadFailed:"Ошибка очистки",cleanCaution:"Это не подтверждает безопасность копии.",demoClean:"В установленной программе можно проверить PDF без изменений и очистить поддерживаемые метаданные Office в копии. Этот синтетический пример не проверяет и не изменяет реальные файлы."};
let lang="en";try{lang=localStorage.getItem("cybshield-lang")==="ru"?"ru":"en"}catch{}
let reports=[],busy=false,demo=false,progressKey="waiting",progressDetail="";
const reportFiles=new Map(), cleanupResults=new Map();
const t=k=>(lang==="ru"?ru:en)[k]||k;
function el(tag,text,cls){const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node}
function progress(key,detail=""){progressKey=key;progressDetail=detail;$("progress").textContent=t(key)+(detail?" · "+detail:"")}
function translate(){document.documentElement.lang=lang;document.querySelectorAll("[data-key]").forEach(n=>n.textContent=t(n.dataset.key));$("lang").textContent=lang==="en"?"RU":"EN";progress(progressKey,progressDetail);render()}
function render(){
 $("total").textContent=reports.length;
 const findings=reports.flatMap(r=>r.findings);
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
     if(r.format==="PDF") section.append(el("small",t("pdfReadOnly")));
     else if(blocked) section.append(el("small",t("cleanBlocked")));
     else if(r.findings.some(f=>f.code==="AUTHOR")){
       const btn=el("button",t("cleanCopy"),"primary");
       btn.disabled=busy;btn.addEventListener("click",()=>cleanCopy(r));
       section.append(btn,el("small",t("cleanDetail")));
     }else if(r.findings.length){section.append(el("small",t("cleanManual")))}
     const result=cleanupResults.get(r);
     if(result){
       const msg=result.error?t("downloadFailed")+" · "+result.error:t("cleanDone")+" · "+result.removed+" "+t("removed")+" · "+result.remaining+" "+t("remaining")+". "+t("cleanCaution");
       section.append(el("p",msg,result.error?"limits":"cleanup-result"));
       if(!result.error&&Number(result.remaining)>0)section.append(el("small",t("cleanManual")));
     }
     if(section.childElementCount)body.prepend(section);
   }
   report.append(body);box.append(report);
 }
}
function incomplete(name,reason){return {name,format:"Unknown",status:"incomplete",findings:[],limitations:[reason],parts_inspected:0,sha256:null}}
async function run(files){
 if(busy)return;if(files.length<1||files.length>50){progress("invalid");return}
 busy=true;reports=[];reportFiles.clear();cleanupResults.clear();demo=false;render();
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
async function cleanCopy(report){
 if(busy||demo||!reportFiles.has(report))return;
 const file=reportFiles.get(report);busy=true;cleanupResults.delete(report);progress("cleaning");render();
 try{
   const response=await fetch("/api/clean",{method:"POST",headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"X-CybShield-SHA256":report.sha256,"Content-Type":"application/octet-stream"},body:file});
   if(!response.ok){const err=await response.json();throw Error(err.error||t("downloadFailed"))}
   if(response.headers.get("Content-Type")!=="application/octet-stream")throw Error(t("downloadFailed"));
   const result={removed:response.headers.get("X-CybShield-Removed"),remaining:response.headers.get("X-CybShield-Remaining")};
   if(!/^\d+$/.test(result.removed)||!/^\d+$/.test(result.remaining)||Number(result.removed)<1)throw Error(t("downloadFailed"));
   const blob=await response.blob();
   downloadBlob(file.name.replace(/(\.[^.]+)$/,"_cleaned$1"),blob);
   cleanupResults.set(report,result);progress("cleanDone");
 }catch(error){cleanupResults.set(report,{error:error.message});progress("downloadFailed")}
 finally{busy=false;render()}
}
function synthetic(){
 const f=(code,severity,title,title_ru,location,count)=>({code,severity,title,title_ru,location,count});
 return [
  {name:"DEMO-report.xlsx",format:"Excel",status:"review",parts_inspected:8,sha256:null,limitations:[],findings:[f("HIDDEN_SHEET","high","Hidden or very hidden worksheet","Скрытый или очень скрытый лист","xl/workbook.xml",2),f("PIVOT_CACHE","high","Pivot cache data or definition","Кэш / описание сводной таблицы","xl/pivotCache/pivotCacheRecords1.xml",1),f("AUTHOR","review","Author / document properties","Автор / свойства документа","docProps/core.xml",1)]},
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
$("demo").addEventListener("click",()=>{if(!busy){reportFiles.clear();cleanupResults.clear();reports=synthetic();demo=true;progress("demoLabel");render()}});
$("clear").addEventListener("click",()=>{reports=[];reportFiles.clear();cleanupResults.clear();demo=false;progress("waiting");render()});
$("lang").addEventListener("click",()=>{lang=lang==="en"?"ru":"en";try{localStorage.setItem("cybshield-lang",lang)}catch{};translate()});
$("export").addEventListener("click",()=>download(demo?"cybshield-DEMO.json":"cybshield-report.json",JSON.stringify({demo,version:"0.4.0",reports},null,2),"application/json"));
$("csv").addEventListener("click",()=>{const rows=[["demo","file","status","code","severity","location","count","description","limitations"]];for(const r of reports){for(const f of r.findings.length?r.findings:[{}])rows.push([demo,r.name,r.status,f.code,f.severity,f.location,f.count,f.title,r.limitations.join("; ")])}download(demo?"cybshield-DEMO.csv":"cybshield-report.csv","\ufeff"+rows.map(row=>row.map(csvCell).join(",")).join("\r\n"),"text/csv")});
translate();
