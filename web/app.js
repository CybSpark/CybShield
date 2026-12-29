"use strict";
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name="cybshield-token"]').content;
const en={workspace:"WORKSPACE",audit:"Document audit",local:"Local processing",localDetail:"No external upload. Originals untouched.",offline:"Local only",preflight:"PRIVACY PREFLIGHT",hero:"Document inspection",intro:"Check Office and PDF files for hidden data and selected personal-data patterns.",drop:"Drop Office or PDF files here",formats:"DOCX · DOCM · XLSX · XLSM · PPTX · PPTM · PDF",choose:"Choose files",limit:"Up to 50 files per batch, 32 MiB each",waiting:"Ready for inspection",demo:"Try demo",files:"Files inspected",batch:"Current session",high:"High priority",findingTypes:"Finding locations",review:"Review",reviewNote:"Verify before sending",incomplete:"Incomplete",incompleteNote:"Unsupported or unreadable",results:"Inspection results",resultsDetail:"Counts and locations only. Sensitive values are not copied into reports.",export:"↓ JSON report",csv:"↓ CSV",clear:"Clear results",empty:"Add documents or try the synthetic demo.",notice:"Not a safety guarantee.",noticeText:"CybShield checks Office/PDF structure and selected text patterns. It can remove selected Office metadata from a copy. PDF redaction and OCR are unavailable. Review remaining findings and the cleaned copy before sharing.",privacy:"No telemetry · Original files untouched",no_findings:"No flagged findings",info:"Info",findings:"findings",parts:"XML parts",pdfParts:"structural entries checked",pdfReadOnly:"PDF inspection is read-only. PDF cleanup and redaction are not available.",scanning:"Inspecting",complete:"Inspection finished",invalid:"Select 1–50 files.",tooBig:"Empty file or exceeds 32 MiB.",failed:"Inspection failed",demoLabel:"Synthetic demo — not real documents",show:"Show findings",hide:"Hide findings",noFlag:"No supported rule flagged anything. This does not certify the file safe.",limitResult:"Inspection incomplete",cleanCopy:"Clean metadata & download",cleanDetail:"Removes standard author, last editor, title, description, keywords, company and similar properties from a separate copy. Other findings are left for manual review; document fields may display changed property values.",cleanBlocked:"Automatic cleanup is unavailable for signed, macro-enabled or incompletely inspected files.",cleanManual:"Remaining findings need manual review. Hidden content, comments, macros and links are not removed automatically.",cleaning:"Cleaning metadata and verifying copy",cleanDone:"Verified copy ready",removed:"properties removed",remaining:"remaining findings (individual occurrences)",downloadFailed:"Cleanup failed",cleanCaution:"This does not certify the copied file safe.",demoClean:"The installed app can inspect PDFs read-only and clean supported Office metadata into a verified copy; this synthetic demo cannot inspect or edit real files."};
const ru={workspace:"РАБОЧАЯ ОБЛАСТЬ",audit:"Аудит документов",local:"Локальная обработка",localDetail:"Без отправки наружу. Оригиналы не изменяются.",offline:"Локально",preflight:"ПРОВЕРКА ПЕРЕД ОТПРАВКОЙ",hero:"Проверка документов",intro:"Проверка скрытых данных и отдельных шаблонов персональных данных в файлах Office и PDF.",drop:"Перетащите документы сюда",formats:"DOCX · DOCM · XLSX · XLSM · PPTX · PPTM · PDF",choose:"Выбрать файлы",limit:"До 50 файлов за раз, до 32 МиБ каждый",waiting:"Готово к проверке",demo:"Пробный пример",files:"Проверено файлов",batch:"Текущая сессия",high:"Высокий приоритет",findingTypes:"Места обнаружения",review:"Проверить",reviewNote:"Перед отправкой",incomplete:"Неполная проверка",incompleteNote:"Неподдерживаемые / нечитаемые",results:"Результаты проверки",resultsDetail:"Только количество и расположение. Чувствительные значения не копируются в отчёт.",export:"↓ JSON отчёт",csv:"↓ CSV",clear:"Очистить список",empty:"Добавьте документы или загрузите демонстрационные данные.",notice:"Это не гарантия безопасности.",noticeText:"CybShield проверяет структуру и поддерживаемые текстовые шаблоны Office/PDF и по запросу удаляет некоторые метаданные из копии Office. OCR и редактирование PDF недоступны. Проверьте очищенную копию и оставшиеся замечания; отсутствие срабатываний не гарантирует безопасность.",privacy:"Без телеметрии · Оригиналы не изменяются",no_findings:"Нет срабатываний",info:"Информация",findings:"замечаний",parts:"XML-блоков",pdfParts:"проверенных элементов структуры",pdfReadOnly:"PDF проверяется только на чтение. Очистка и редактирование PDF недоступны.",scanning:"Проверяем",complete:"Проверка завершена",invalid:"Выберите от 1 до 50 файлов.",tooBig:"Файл пустой или больше 32 МиБ.",failed:"Ошибка проверки",demoLabel:"Синтетический пример — не настоящие документы",show:"Показать замечания",hide:"Скрыть замечания",noFlag:"Поддерживаемые правила не выявили замечаний. Это не подтверждает безопасность.",limitResult:"Проверка неполная",cleanCopy:"Очистить метаданные и скачать",cleanDetail:"Удаляет стандартные свойства: автор, последний редактор, заголовок, описание, ключевые слова, организация и подобные поля из отдельной копии. Остальные замечания требуют ручной проверки; значения полей документа, использующих свойства, могут измениться.",cleanBlocked:"Автоочистка недоступна для подписанных, макросодержащих или неполностью проверенных файлов.",cleanManual:"Остальные замечания требуют ручной проверки. Скрытое содержимое, комментарии, макросы и ссылки автоматически не удаляются.",cleaning:"Очищаем метаданные и проверяем копию",cleanDone:"Проверенная копия готова",removed:"свойств удалено",remaining:"оставшихся срабатываний (вхождений)",downloadFailed:"Ошибка очистки",cleanCaution:"Это не подтверждает безопасность копии.",demoClean:"В установленной программе можно проверить PDF без изменений и очистить поддерживаемые метаданные Office в копии. Этот синтетический пример не проверяет и не изменяет реальные файлы."};
Object.assign(en,{cleanOptions:"Selective cleanup",cleanOptionsDetail:"Choose standard metadata fields for cleaned copies. Original files stay untouched.",batchClean:"Clean supported files to ZIP",groupsLegend:"Metadata groups",groupIdentity:"Author and editor",groupDescription:"Title and description",groupOrganization:"Company and template",groupPrinting:"Last print date",eligible:"eligible Office files",batchMax:"Batch ZIP limit: 128 MiB",batchTooBig:"Selected eligible files exceed the 128 MiB batch limit.",batchDone:"Cleaned copies packaged",skipped:"skipped (see manifest)",before:"Original findings",after:"Copy findings",piiLabel:"Possible personal-data pattern occurrences",removedFields:"Removed properties",copyStatus:"Copy status",originalReport:"Findings below are from the ORIGINAL file.",batchNoOutput:"No cleaned copies created.",chooseGroups:"Choose at least one metadata group.",batchManifest:"ZIP includes comparison manifest; filenames can identify documents."});
Object.assign(ru,{cleanOptions:"Выборочная очистка",cleanOptionsDetail:"Выберите группы стандартных метаданных для удаления из копий. Оригиналы не изменяются.",batchClean:"Очистить подходящие файлы в ZIP",groupsLegend:"Группы метаданных",groupIdentity:"Автор и редактор",groupDescription:"Название и описание",groupOrganization:"Организация и шаблон",groupPrinting:"Дата последней печати",eligible:"подходящих файлов Office",batchMax:"Лимит ZIP: 128 МиБ",batchTooBig:"Размер подходящих файлов превышает лимит 128 МиБ.",batchDone:"Очищенные копии собраны",skipped:"пропущено (см. манифест)",before:"Срабатывания в оригинале",after:"Срабатывания в копии",piiLabel:"Возможные персональные данные (вхождения)",removedFields:"Удалено свойств",copyStatus:"Статус копии",originalReport:"Ниже — результаты проверки ОРИГИНАЛА.",batchNoOutput:"Очищенные копии не созданы.",chooseGroups:"Выберите хотя бы одну группу метаданных.",batchManifest:"В ZIP входит манифест сравнения; имена файлов могут быть чувствительными."});
Object.assign(en,{demoClean:"The installed app supports selective Office cleanup and manual raster PDF redaction. This preview uses synthetic examples; real files and editing are disabled.",redactTitle:"Manual PDF redaction",redactWarning:"Creates a separate image-only PDF. Selected pixels are replaced; searchable text, links, forms and annotations are discarded. Review all pages; unmarked visible pixels remain.",closeEditor:"Close",prevPage:"Previous",nextPage:"Next",undoRect:"Undo last",clearPage:"Clear marks on page",redactHow:"Drag over sensitive text or images. Black regions are the pixels that will be replaced in the copy.",confirmRedaction:"I reviewed all pages, checked all marked areas, and understand the output contains only raster images.",redactDownload:"Download redacted raster copy",redactOpen:"Mark redaction areas in PDF",redactBlocked:"Manual redaction unavailable: PDF is incomplete, signed, encrypted, interactive, layered or has prior revisions.",redactLoading:"Rendering page locally…",redactBuilding:"Creating and verifying image-only copy…",redactDone:"Verified image-only copy downloaded. Review it visually before sharing.",redactPages:"pages reviewed",redactMarks:"marked areas",redactPage:"Page",redactFailed:"PDF redaction failed",pdfReadOnly:"PDF inspection is read-only. Eligible PDFs can be edited only by marking raster redaction areas in a separate copy.",noticeText:"CybShield checks limited text patterns and structure. Office metadata cleanup and manual raster PDF redaction create separate copies; no original changes. No OCR, full PII detection or malware scan. Review all remaining visible content."});
Object.assign(ru,{demoClean:"В установленной программе доступны выборочная очистка Office и ручное редактирование растровой копии PDF. Это демо на синтетических данных; реальные файлы и редактирование отключены.",redactTitle:"Редактирование PDF без текстового слоя",redactWarning:"Создаётся отдельный PDF только из изображений. Выделенные пиксели заменяются; исходный текстовый слой, ссылки, формы и аннотации не переносятся. Всё невыделенное видимое содержимое остаётся — проверьте каждую страницу.",closeEditor:"Закрыть",prevPage:"Назад",nextPage:"Вперёд",undoRect:"Отменить последнее",clearPage:"Снять выделения страницы",redactHow:"Выделите прямоугольником чувствительный текст или изображение. Чёрные области — пиксели, которые будут заменены в копии.",confirmRedaction:"Я проверил все страницы и области и понимаю, что копия будет состоять только из изображений.",redactDownload:"Скачать PDF с удалёнными областями",redactOpen:"Выделить области для удаления",redactBlocked:"Редактирование недоступно: неполная проверка, подпись, шифрование, интерактивная форма, активные действия, слои или прежние редакции.",redactLoading:"Формируем изображение страницы локально…",redactBuilding:"Создаём и проверяем растровую копию…",redactDone:"Проверенная растровая копия скачана. Просмотрите её перед передачей.",redactPages:"страниц просмотрено",redactMarks:"выделенных областей",redactPage:"Страница",redactFailed:"Ошибка редактирования PDF",pdfReadOnly:"Проверка PDF не изменяет исходный файл. Для подходящих PDF можно вручную выделить области в отдельной растровой копии.",noticeText:"CybShield проверяет ограниченные текстовые шаблоны и структуру. Очистка Office и ручное редактирование PDF создают отдельные копии, не изменяя оригинал. OCR и полный анализ ПДн/вредоносного кода недоступны. Проверьте всё оставшееся видимое содержимое."});
Object.assign(en,{
 resultsDetail:"Counts and locations only. File names, locations and hashes may identify documents; review exports before sharing.",
 filterLabel:"Show results",allResults:"All files",onlyIncomplete:"Incomplete checks",onlyHigh:"High-priority findings",onlyReview:"Other review findings",onlyNone:"No flagged findings",
 orderLabel:"Order",orderRisk:"Review priority first",orderInput:"Original file order",shown:"Shown",filterNote:"Filters change the display only. Exports and batch cleanup use all files.",filteredEmpty:"No files match this filter.",
 highFile:"High-priority findings",reasonIncomplete:"Cleanup refused: inspection is incomplete.",reasonSigned:"Cleanup refused: signature or macro indicators.",reasonFormat:"Cleanup is limited to unsigned DOCX, XLSX and PPTX.",reasonNoProperties:"No supported standard descriptive properties were detected.",reasonMissing:"The original is unavailable in this session.",reasonPDF:"PDF is handled by the separate manual raster-copy workflow.",
 reasonNotSelected:"None of the selected groups could be safely removed.",reasonError:"Copy not created",reasonSize:"The complete ZIP size limit would be exceeded.",reasonSession:"Report retention limit reached; inspect this file in a separate session.",
 invalidComparison:"Copy or comparison verification failed; nothing downloaded.",comparisonTitle:"Copy verification",removedList:"Standard properties actually removed",ruleComparison:"Finding occurrences by rule",ruleCol:"Rule",beforeCol:"Original",afterCol:"Copy",locationsCol:"Finding locations",unchanged:"Unedited package-part payloads checked; selected property nodes verified; copy rescanned; output SHA-256 matched.",
 manualRemaining:"Remaining findings need manual review. A verified copy is not certified safe.",notFlaggedCopy:"No supported rule flagged the copy; other content may remain.",verifiedDownload:"Verified copy download started",verifiedPackaged:"Verified copy included in ZIP",copyName:"Copy filename",skippedDetails:"Skipped files",batchScope:"Batch applies to all eligible files, including those hidden by filters.",pagePrev:"Previous findings",pageNext:"Next findings",
 groupIdentity:"Author and editor",groupDescription:"Title and description",groupOrganization:"Company and template",groupPrinting:"Last print date",reasonNoOutput:"No copies created; review skipped reasons.",
 creator:"Author",lastModifiedBy:"Last editor",title:"Title",subject:"Subject",description:"Description",keywords:"Keywords",Company:"Company",Manager:"Manager",Template:"Template",lastPrinted:"Last print date"
});
Object.assign(ru,{
 resultsDetail:"Только количества и расположение. Имена файлов, пути частей и хеши могут идентифицировать документы; проверяйте экспорт перед отправкой.",
 filterLabel:"Показать результаты",allResults:"Все файлы",onlyIncomplete:"Неполные проверки",onlyHigh:"Высокий приоритет",onlyReview:"Другие замечания",onlyNone:"Нет срабатываний",
 orderLabel:"Порядок",orderRisk:"Сначала требующие внимания",orderInput:"Порядок исходных файлов",shown:"Показано",filterNote:"Фильтры меняют только отображение. Экспорт и пакетная очистка используют все файлы.",filteredEmpty:"Нет файлов, соответствующих фильтру.",
 highFile:"Высокий приоритет",reasonIncomplete:"Очистка отклонена: проверка неполная.",reasonSigned:"Очистка отклонена: признаки подписи или макросов.",reasonFormat:"Очистка доступна только для неподписанных DOCX, XLSX и PPTX.",reasonNoProperties:"Поддерживаемые стандартные описательные свойства не обнаружены.",reasonMissing:"Исходный файл недоступен в этом сеансе.",reasonPDF:"Для PDF предусмотрена отдельная ручная обработка растровой копии.",
 reasonNotSelected:"Ни одно свойство выбранных групп нельзя безопасно удалить.",reasonError:"Копия не создана",reasonSize:"Будет превышен лимит полного ZIP-архива.",reasonSession:"Лимит хранения результатов исчерпан; проверьте этот файл в отдельном сеансе.",
 invalidComparison:"Не удалось проверить копию или сравнение; скачивания нет.",comparisonTitle:"Проверка копии",removedList:"Удалённые стандартные свойства",ruleComparison:"Срабатывания по правилам",ruleCol:"Правило",beforeCol:"Оригинал",afterCol:"Копия",locationsCol:"Места обнаружения",unchanged:"Сверены неизменённые части пакета и удалённые свойства; выполнена повторная проверка копии и сверка SHA-256.",
 manualRemaining:"Оставшиеся замечания требуют ручной проверки. Проверка копии не удостоверяет её безопасность.",notFlaggedCopy:"Поддерживаемые правила не выявили замечаний, но другие данные могут остаться.",verifiedDownload:"Начато скачивание проверенной копии",verifiedPackaged:"Проверенная копия включена в ZIP",copyName:"Имя копии",skippedDetails:"Пропущенные файлы",batchScope:"Пакетная очистка применяется ко всем подходящим файлам, включая скрытые фильтром.",pagePrev:"Предыдущие замечания",pageNext:"Следующие замечания",
 groupIdentity:"Автор и редактор",groupDescription:"Название и описание",groupOrganization:"Организация и шаблон",groupPrinting:"Дата последней печати",reasonNoOutput:"Копии не созданы; проверьте причины пропуска.",
 creator:"Автор",lastModifiedBy:"Последний редактор",title:"Заголовок",subject:"Тема",description:"Описание",keywords:"Ключевые слова",Company:"Организация",Manager:"Руководитель",Template:"Шаблон",lastPrinted:"Последняя печать"
});
Object.assign(en,{rowLocation:"Row",columnLocation:"Columns",propertyLocation:"Property",xlsxContent:"Personal data in cells",xlsxRemove:"Remove personal data from XLSX copy",xlsxDetail:"Makes a new values-only workbook. Identified cells are cleared; formatting, original sheet names, formulas, comments, images, caches and metadata are not copied. Workbooks with formulas, hidden data or unsupported structure are refused.",xlsxReady:"Candidate cells",xlsxNoCandidates:"No supported cell candidates detected.",xlsxUnavailable:"Cell cleanup unavailable for this workbook. Review findings manually.",xlsxConfirm:"Create a separate values-only XLSX with all identified cells removed? Original stays unchanged. Formatting, worksheet names and other Excel features will not be preserved. Review the copy before sharing. Not a guarantee of anonymization.",xlsxWorking:"Removing candidate cells and verifying the new workbook…",xlsxDone:"Verified XLSX copy downloaded. Candidate cells removed",xlsxFailed:"Could not create verified XLSX copy",xlsxRemaining:"Recognized candidate cells remaining",specificLocations:"Exact locations",locationOmitted:"Additional locations omitted (report limit)",worksheet:"Worksheet",paragraph:"Paragraph",commentLocation:"Comment",pdfPage:"PDF page",mainDocument:"Main document",copyLocations:"Copy locations",copiedLocations:"Copied",navigateCells:"Open this sheet by its order and enter the address in Excel’s Name Box.",navigateParagraph:"Paragraph numbers refer to the document XML part, not printed page numbers."});
Object.assign(ru,{rowLocation:"Строка",columnLocation:"Столбцы",propertyLocation:"Свойство",xlsxContent:"Персональные данные в ячейках",xlsxRemove:"Удалить ПДн в копии XLSX",xlsxDetail:"Создаёт новую книгу только со значениями. Выявленные ячейки очищаются; оформление, исходные имена листов, формулы, комментарии, изображения, кэши и метаданные не копируются. Книги с формулами, скрытыми данными или неподдерживаемой структурой отклоняются.",xlsxReady:"Выявлено ячеек",xlsxNoCandidates:"Поддерживаемые правила не выявили ячеек.",xlsxUnavailable:"Очистка содержимого этой книги недоступна. Проверьте замечания вручную.",xlsxConfirm:"Создать отдельную XLSX-копию только со значениями, удалив все выявленные ячейки? Оригинал останется неизменным. Оформление, имена листов и другие возможности Excel не сохраняются. Проверьте копию перед передачей. Это не гарантия обезличивания.",xlsxWorking:"Удаляем выявленные ячейки и проверяем новую книгу…",xlsxDone:"Проверенная XLSX-копия скачана. Удалено ячеек",xlsxFailed:"Не удалось создать проверенную XLSX-копию",xlsxRemaining:"Осталось выявляемых ячеек",specificLocations:"Точные места",locationOmitted:"Другие места не показаны (лимит отчёта)",worksheet:"Лист",paragraph:"Абзац",commentLocation:"Комментарий",pdfPage:"Страница PDF",mainDocument:"Основной документ",copyLocations:"Копировать места",copiedLocations:"Скопировано",navigateCells:"Откройте лист по его порядку и введите адрес в поле имени Excel слева от строки формул.",navigateParagraph:"Номер абзаца относится к части XML документа, а не к номеру печатной страницы."});
Object.assign(en,{docxContent:"Personal data in Word text",docxRemove:"Remove personal data in DOCX copy",docxConfirm:"Create a separate DOCX with text and simple table structure, replacing recognized matches? Formatting is removed; review all remaining text. This is not complete anonymization.",docxDetail:"Plain paragraphs and simple rectangular tables. Cell structure is retained; original formatting and metadata are not copied. Exact first-row headers identify sensitive columns; other matches are within paragraphs.",docxUnavailable:"Text cleanup is unavailable for complex Word documents (merged/nested tables, fields, comments, images, tracked changes or unsupported structures).",docxNoCandidates:"No supported text candidates detected.",docxReady:"Matches to replace",docxDone:"Word copy verified",docxWorking:"Creating Word copy",docxFailed:"Word copy was not created",docxRemaining:"Recognized remaining matches"});
Object.assign(ru,{docxContent:"Персональные данные в тексте Word",docxRemove:"Удалить ПДн в копии DOCX",docxConfirm:"Создать отдельный DOCX с текстом и структурой простых таблиц, заменив выявленные совпадения? Оформление будет удалено. Проверьте весь оставшийся текст. Это не полное обезличивание.",docxDetail:"Обычные абзацы и простые прямоугольные таблицы. Структура ячеек сохраняется; оформление и метаданные не копируются. Распознаются точные заголовки первой строки; остальные совпадения ищутся внутри абзацев.",docxUnavailable:"Для сложных документов Word (объединённые/вложенные таблицы, поля, комментарии, изображения, исправления и неподдерживаемые структуры) очистка недоступна.",docxNoCandidates:"Поддерживаемые признаки в тексте не выявлены.",docxReady:"Совпадений для замены",docxDone:"Копия Word проверена",docxWorking:"Создание копии Word",docxFailed:"Копия Word не создана",docxRemaining:"Оставшиеся распознанные совпадения"});
Object.assign(en,{showLocation:"Show location",wordPreviewTitle:"Word paragraph preview",previewWarning:"Only recognized matches are masked. Other personal data may remain in the surrounding text. This preview stays local and is not included in reports. Do not share screenshots.",previewLoading:"Reading the selected paragraph…",previewFailed:"The selected paragraph could not be previewed safely.",paragraphChoice:"Choose paragraph"});
Object.assign(ru,{showLocation:"Показать место",wordPreviewTitle:"Просмотр абзаца Word",previewWarning:"Скрыты только распознанные совпадения. В окружающем тексте могут остаться другие ПДн. Просмотр локальный, в отчёт текст не включается. Не передавайте скриншоты.",previewLoading:"Чтение выбранного абзаца…",previewFailed:"Не удалось безопасно показать выбранный абзац.",paragraphChoice:"Выберите абзац"});
Object.assign(en,{wordSelect:"Select paragraphs to clean",wordSelected:"Clean selected paragraphs",wordSelectLimit:"Selection unavailable for over 100 affected paragraphs; inspect or clean all.",wordPartialConfirm:"Create a separate PARTIALLY cleaned DOCX? Unselected findings remain. Formatting and metadata are removed. Do not treat this copy as anonymized.",wordPartialDone:"Partial Word copy verified",wordContext:"Sensitive column",wordPattern:"Pattern match"});
Object.assign(ru,{wordSelect:"Выбрать абзацы для очистки",wordSelected:"Очистить выбранные абзацы",wordSelectLimit:"При более чем 100 затронутых абзацах доступна только очистка всех находок.",wordPartialConfirm:"Создать отдельный ЧАСТИЧНО очищенный DOCX? Невыбранные находки останутся. Оформление и метаданные будут удалены. Не считайте копию обезличенной.",wordPartialDone:"Частичная копия Word проверена",wordContext:"Столбец ПДн",wordPattern:"Совпадение по шаблону"});
Object.assign(en,{xlsxRecovery:"Create simplified cleaned copy",xlsxRecoveryDetail:"Only ordinary cell values are exported. Formulas (including cached results), hidden rows, columns and sheets are omitted. Hidden sheets become empty placeholders. Formatting, sheet names and metadata are removed. Check the copy before use.",xlsxRecoveryConfirm:"Create a simplified cleaned copy? Formulas, their results, hidden data and formatting will be omitted. This is a new file, not a fully anonymized or calculated workbook.",xlsxOmittedFormula:"Formula cells omitted",xlsxOmittedHidden:"Hidden static cells omitted",xlsxVisibleCandidates:"Ordinary candidate cells removed",xlsxBlockers:"Why normal cleanup is unavailable"});
Object.assign(ru,{xlsxRecovery:"Создать упрощённую очищенную копию",xlsxRecoveryDetail:"Копируются только обычные значения. Формулы вместе с кэшированными результатами, скрытые строки, столбцы и листы исключаются. Скрытые листы заменяются пустыми. Оформление, имена листов и метаданные не переносятся. Проверьте копию перед использованием.",xlsxRecoveryConfirm:"Создать упрощённую очищенную копию? Формулы вместе с результатами, скрытые данные и оформление будут исключены. Это отдельный файл, не полностью обезличенная и не расчётная книга.",xlsxOmittedFormula:"Исключено ячеек с формулами",xlsxOmittedHidden:"Исключено скрытых обычных ячеек",xlsxVisibleCandidates:"Удаляемых обычных ячеек с ПДн",xlsxBlockers:"Почему обычная очистка недоступна"});
Object.assign(en,{documents:"Documents",sessionDocuments:"Current session",appearance:"Appearance",theme_light:"Light theme",theme_dark:"Dark theme",theme_system:"System theme",locationPanel:"Location in document",coordinatePrivacy:"Only reported coordinates are displayed here, not document contents.",piiMatches:"PII matches",noDocuments:"No inspected files",locationEmpty:"Add documents to see exact locations.",locationNoFinding:"No highlighted findings for this file.",locationOnlyPart:"Only the inspected part is known.",chooseLocation:"Reported location",coordinateDiagram:"Coordinate diagram · not worksheet contents",locate:"Locate",sessionTools:"Summary, filters and batch cleanup",xlsxNormalUnavailable:"Normal cleanup is unavailable; a simplified copy can be created."});
Object.assign(ru,{documents:"Документы",sessionDocuments:"Текущая сессия",appearance:"Оформление",theme_light:"Светлая тема",theme_dark:"Тёмная тема",theme_system:"Системная тема",locationPanel:"Место в документе",coordinatePrivacy:"Здесь показаны только найденные координаты, а не содержимое файла.",piiMatches:"совпадений ПДн",noDocuments:"Нет проверенных файлов",locationEmpty:"Добавьте документы, чтобы увидеть места обнаружения.",locationNoFinding:"В этом файле нет отмеченных замечаний.",locationOnlyPart:"Известна только проверенная часть документа.",chooseLocation:"Место обнаружения",coordinateDiagram:"Схема координат · не содержимое листа",locate:"Координаты",sessionTools:"Сводка, фильтры и пакетная очистка",xlsxNormalUnavailable:"Обычная очистка недоступна; можно создать упрощённую копию."});
Object.assign(en,{fastScan:"Fast Rust inspection (preview)",fastScanWarning:"Read-only Office inspection without Python cross-check. Recheck safely before cleanup. PDF retains reference checks.",verifySafe:"Recheck imported files safely",reasonFastUnverified:"Fast preview: recheck safely before previewing text or creating copies.",backendShadow:"Python reference checked",backendFast:"Rust fast · not reference checked",backendMixed:"Rust fast + Python fallback · not fully reference checked",backendFallback:"Python fallback",backendPython:"Python reference",backendPdf:"PDF · reference checked",backendNotRun:"Candidate scan not performed",backendCalls:"Candidate calls: Rust fast / Python / reused"});
Object.assign(ru,{fastScan:"Быстрая проверка Rust (предпросмотр)",fastScanWarning:"Только чтение Office без сверки с Python. Перед очисткой нужна безопасная перепроверка. PDF проверяется по эталону.",verifySafe:"Перепроверить файлы безопасно",reasonFastUnverified:"Быстрый режим: перед просмотром текста или созданием копии нужна безопасная перепроверка.",backendShadow:"Сверено с эталоном Python",backendFast:"Быстрый Rust · без сверки с эталоном",backendMixed:"Быстрый Rust + резервный Python · не всё сверено",backendFallback:"Резервный Python",backendPython:"Эталон Python",backendPdf:"PDF · проверка по эталону",backendNotRun:"Поиск ПДн не выполнен",backendCalls:"Вызовы поиска: быстрый Rust / Python / повторное использование"});
function fastUnverified(r){return r?.pii_backend?.requested==="rust-fast"}
function backendLabel(r){
 const b=r.pii_backend;if(!b)return "";
 const key=b.reason==="pdf-reference-only"&&b.effective!=="not-run"?"backendPdf":({"reference-checked":"backendShadow","rust-fast":"backendFast",mixed:"backendMixed","python-fallback":"backendFallback","python-reference":"backendPython","not-run":"backendNotRun"})[b.effective];
 return key?t(key):"";
}
function validBackend(b,mode){
 return b&&b.requested===mode&&["reference-checked","rust-fast","mixed","python-fallback","python-reference","not-run"].includes(b.effective)
    &&[b.native_calls,b.reference_calls,b.reused_calls].every(n=>Number.isSafeInteger(n)&&n>=0)
    &&(mode==="rust-fast"||!["rust-fast","mixed"].includes(b.effective))
    &&(!["rust-fast","mixed"].includes(b.effective)||b.native_calls>0);
}
const XLSX_BLOCKERS={formula:["Formula cells","Ячейки с формулами"],hidden_sheet:["Hidden sheets","Скрытые листы"],hidden_row:["Hidden rows","Скрытые строки"],hidden_column:["Hidden columns","Скрытые столбцы"],complex_formula:["Shared, array or complex formula","Общая, массивная или сложная формула"],ambiguous_header:["Conflicting header rows","Неоднозначные шапки таблиц"],cell_extension:["Unsupported cell extension","Неподдерживаемая структура ячеек"],protected:["Protected workbook or sheet","Защищённая книга или лист"],unknown_visibility:["Uncertain row visibility","Неопределённая видимость строк"],external:["External workbook relationship","Внешняя связь книги"],unsafe_package:["Signature, macro, external, embedded/cache or custom content","Подпись, макросы, внешние данные, вложения, кэш или нестандартное содержимое"],unsupported_package:["Unsupported workbook structure","Неподдерживаемая структура книги"],analysis_limit:["Cell or text analysis limits exceeded","Превышен лимит анализа ячеек или текста"],incomplete:["Inspection incomplete","Проверка неполная"]};
function xlsxRecoveryEligible(r){const c=r.xlsx_content?.recovery;return !demo&&!fastUnverified(r)&&reportFiles.has(r)&&r.format==="Excel"&&r.status!=="incomplete"&&/\.xlsx$/i.test(r.name)&&c?.eligible===true&&[c.cells,c.omitted_formula,c.omitted_hidden].every(Number.isSafeInteger)&&c.cells>=0&&c.omitted_formula>=0&&c.omitted_hidden>=0&&(c.cells+c.omitted_hidden)>0}
const VERSION="1.0.0-rc.5", MAX_FILE_BYTES=32*1024*1024, MAX_COMPARISON=64*1024, MAX_MANIFEST=4*1024*1024;
const MAX_SESSION_REPORT_BYTES=16*1024*1024, MAX_REPORT_BYTES=8*1024*1024, MAX_SESSION_FINDINGS=20000, FINDINGS_PAGE=50;
const groupKeys={identity:"groupIdentity",description:"groupDescription",organization:"groupOrganization",printing:"groupPrinting"};
const fieldGroups={creator:"identity",lastModifiedBy:"identity",title:"description",subject:"description",description:"description",keywords:"description",Company:"organization",Manager:"organization",Template:"organization",lastPrinted:"printing"};
const reasonEnglish={
 "No standard descriptive properties can be safely removed.":"reasonNotSelected",
 "No supported descriptive properties to remove.":"reasonNoProperties",
 "Signed or macro-enabled documents are not modified.":"reasonSigned",
 "Cleanup requires a complete DOCX, XLSX or PPTX inspection.":"reasonIncomplete",
 "Cleanup is available only for DOCX, XLSX or PPTX; PDF is read-only.":"reasonFormat"
};
const limitationRu={
 "Finding limit reached; results are incomplete.":"Достигнут лимит замечаний; результаты неполные.",
 "Unsupported file type. Use DOCX/DOCM, XLSX/XLSM, PPTX/PPTM or PDF.":"Неподдерживаемый тип файла. Используйте DOCX/DOCM, XLSX/XLSM, PPTX/PPTM или PDF.",
 "File exceeds the compressed size limit.":"Файл превышает лимит сжатого размера.",
 "Invalid PDF header.":"Некорректный заголовок PDF.",
 "Invalid archive end record.":"Некорректная завершающая запись ZIP.",
 "Cannot safely read Office ZIP package (unsupported, corrupted or encrypted).":"Не удалось безопасно прочитать ZIP-пакет Office: неподдерживаемый, повреждённый или зашифрованный.",
 "Duplicate or canonically conflicting archive names.":"Дублирующиеся или конфликтующие имена частей ZIP.",
 "Noncanonical archive path.":"Недопустимый путь части ZIP.",
 "Invalid archive directory record.":"Некорректная центральная запись ZIP.",
 "Archive entry count exceeds limit.":"Превышено допустимое число записей ZIP.",
 "Expanded package limit or nonempty directory entry.":"Превышен лимит развёрнутого пакета или обнаружена непустая запись каталога.",
 "Archive payload integrity verification failed.":"Не удалось подтвердить целостность содержимого ZIP.",
 "One or more required XML parts could not be inspected.":"Не удалось проверить одну или несколько необходимых XML-частей.",
 "An inspected XML part exceeds the size limit.":"XML-часть превышает допустимый размер.",
 "Unexpected Office main document structure.":"Неожиданная структура основной части Office.",
 "Unexpected package content-type manifest.":"Неожиданная структура манифеста пакета.",
 "Pattern inspection text limit reached; remaining text not inspected.":"Достигнут лимит проверки текста; остальной текст не проверен.",
 "Office worker memory limit unavailable; inspection refused.":"Не удалось установить лимит памяти рабочего процесса Office; проверка отклонена.",
 "Office inspection worker could not complete within limits.":"Рабочий процесс Office не завершил проверку в пределах ограничений.",
 "PDF revision structure could not be verified.":"Не удалось подтвердить структуру редакций PDF.",
 "Hybrid PDF xref revision structure cannot be completely verified.":"Невозможно полностью проверить гибридную структуру редакций PDF.",
 "Encrypted PDF: content not inspected; passwords are not accepted.":"PDF зашифрован: содержимое не проверено; пароль не запрашивается.",
 "PDF text limit reached; remaining patterns not inspected.":"Достигнут лимит текста PDF; оставшиеся шаблоны не проверены.",
 "PDF text inspection page limit reached; remaining pages not inspected.":"Достигнут лимит страниц PDF; оставшиеся страницы не проверены.",
 "PDF page tree is inconsistent; text inspection withheld.":"Несогласованное дерево страниц PDF; текст не проверялся.",
 "A PDF page exceeds the text extraction content limit.":"Страница PDF превышает допустимый объём извлечения текста.",
 "PDF parser reported a structural warning; inspection incomplete.":"Парсер PDF сообщил о проблеме структуры; проверка неполная.",
 "PDF parsing incomplete: malformed or unsupported structure, encryption or parser limit.":"Проверка PDF неполная: повреждённая или неподдерживаемая структура, шифрование или лимит парсера.",
 "PDF inspection worker could not complete within limits.":"Рабочий процесс PDF не завершил проверку в пределах ограничений.",
 "PDF worker memory limit unavailable; inspection refused.":"Не удалось установить лимит памяти рабочего процесса PDF; проверка отклонена.",
 "PDF structure limit reached; remaining objects were not inspected.":"Достигнут лимит структуры PDF; оставшиеся объекты не проверены.",
 "PDF text extraction incomplete on one or more pages.":"Не удалось полностью извлечь текст на одной или нескольких страницах."
};
const reasonText=reason=>Object.hasOwn(reasonEnglish,reason)?t(reasonEnglish[reason]):lang==="ru"&&Object.hasOwn(limitationRu,reason)?limitationRu[reason]:t(reason);
let lang="en";try{lang=localStorage.getItem("cybshield-lang")==="ru"?"ru":"en"}catch{}
let reports=[],busy=false,demo=false,progressKey="waiting",progressDetail="";
const reportFiles=new Map(), cleanupResults=new Map(), findingPages=new Map(), xlsxResults=new Map();
let batchResult=null;
let editor=null;
const maxBatch=128*1024*1024;
const t=k=>(lang==="ru"?ru:en)[k]||k;
function el(tag,text,cls){const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node}
function progress(key,detail=""){progressKey=key;progressDetail=detail;$("progress").textContent=t(key)+(detail?" · "+detail:"")}
function translate(){document.documentElement.lang=lang;document.querySelectorAll("[data-key]").forEach(n=>n.textContent=t(n.dataset.key));$("lang").textContent=lang==="en"?"RU":"EN";progress(progressKey,progressDetail);applyTheme(themeMode);render()}
function selectedGroups(){return Array.from(document.querySelectorAll(".clean-group:checked")).map(n=>n.value)}
function redactEligible(r){return !demo&&!fastUnverified(r)&&reportFiles.has(r)&&r.format==="PDF"&&r.status!=="incomplete"&&!r.findings.some(f=>["PDF_SIGNATURE","PDF_ENCRYPTED","PDF_FORM","PDF_XFA","PDF_JAVASCRIPT","PDF_AUTO_ACTION","PDF_EXTERNAL_ACTION","PDF_ACTIVE_MEDIA","PDF_LAYERS","PDF_PREVIOUS_REVISION"].includes(f.code))}
function xlsxEligible(r){return !demo&&!fastUnverified(r)&&reportFiles.has(r)&&r.format==="Excel"&&r.status!=="incomplete"&&/\.xlsx$/i.test(r.name)&&r.xlsx_content?.eligible===true&&Number.isSafeInteger(r.xlsx_content.cells)&&r.xlsx_content.cells>0}
function docxEligible(r){return !demo&&!fastUnverified(r)&&reportFiles.has(r)&&r.format==="Word"&&r.status!=="incomplete"&&/\.docx$/i.test(r.name)&&r.docx_content?.eligible===true&&Number.isSafeInteger(r.docx_content.matches)&&r.docx_content.matches>0}
function cleanupReason(r){
 if(fastUnverified(r))return "reasonFastUnverified";
 if(r.status==="incomplete")return "reasonIncomplete";
 if(r.format==="PDF")return "reasonPDF";
 if(r.findings.some(f=>["SIGNATURE","VBA"].includes(f.code)))return "reasonSigned";
 if(!/\.(docx|xlsx|pptx)$/i.test(r.name))return "reasonFormat";
 if(!reportFiles.has(r))return "reasonMissing";
 if(!r.findings.some(f=>f.code==="AUTHOR"))return "reasonNoProperties";
 return null
}
function eligible(r){return !demo&&!cleanupReason(r)}
function countFindings(r,onlyPII=false){return r.findings.filter(f=>!onlyPII||f.code.startsWith("PII_")).reduce((a,f)=>a+f.count,0)}
function bucket(r){return r.status==="incomplete"?"incomplete":r.findings.some(f=>f.severity==="high")?"high":r.status==="review"?"review":"no_findings"}
function visibleReports(){
 const ranks={incomplete:0,high:1,review:2,no_findings:3}, filter=$("risk-filter").value;
 const shown=reports.filter(r=>filter==="all"||bucket(r)===filter);
 return $("risk-order").value==="risk"?shown.sort((a,b)=>ranks[bucket(a)]-ranks[bucket(b)]):shown;
}
function friendlyLocation(location){
 const sheet=/^Worksheet ([1-9]\d*) \/ cells$/.exec(location||"");
 if(sheet)return t("worksheet")+" "+sheet[1];
 const page=/^PDF page ([1-9]\d*)$/.exec(location||"");
 if(page)return t("pdfPage")+" "+page[1];
 if(location==="word/document.xml")return t("mainDocument")+" ("+location+")";
 return location||"";
}
const WORD_LOCATION=/^paragraph:([1-9]\d{0,5})(?:\/table:([1-9]\d{0,5})\/row:([1-9]\d{0,5})\/cell:([1-9]\d{0,5}))?$/;
function friendlyDetail(detail){
 const word=WORD_LOCATION.exec(detail);
 if(word&&word[2])return (lang==="ru"?"Таблица ":"Table ")+word[2]+" · "+t("rowLocation")+" "+word[3]+" · "+(lang==="ru"?"Ячейка ":"Cell ")+word[4]+" · "+t("paragraph")+" "+word[1];
 const placed=/^sheet:([1-9]\d*)\/(row:[1-9]\d*|column:[A-Z]{1,3}:[A-Z]{1,3})$/.exec(detail);
 if(placed)return t("worksheet")+" "+placed[1]+" · "+friendlyDetail(placed[2]);
 const match=/^(paragraph|comment|sheet|row):([1-9]\d*)$/.exec(detail);
 if(match){const labels={paragraph:"paragraph",comment:"commentLocation",sheet:"worksheet",row:"rowLocation"};return t(labels[match[1]])+" "+match[2]}
 if(/^column:[A-Z]{1,3}:[A-Z]{1,3}$/.test(detail))return t("columnLocation")+" "+detail.slice(7);
 if(/^property:[A-Za-z]+$/.test(detail))return t("propertyLocation")+" "+detail.slice(9);
 return detail;
}
function renderExactLocations(node,f,r){
 const list=Array.isArray(f.detail_locations)?f.detail_locations.filter(x=>typeof x==="string"&&x.length<=60).slice(0,100):[];
 const total=Number.isSafeInteger(f.detail_locations_total)?f.detail_locations_total:list.length;
 if(!list.length&&!total)return;
 const details=el("details",undefined,"exact-locations");
 const label=list.length?list.slice(0,3).map(friendlyDetail).join(", "):"";
 details.append(el("summary",t("specificLocations")+(label?" · "+label:"")+(total>3?" …":"")));
 if(/^Worksheet [1-9]\d* \/ cells$/.test(f.location||""))details.append(el("small",t("navigateCells")));
 else if(list.some(x=>x.startsWith("paragraph:")))details.append(el("small",t("navigateParagraph")));
 const addresses=el("div",list.map(friendlyDetail).join(", "),"location-addresses");
 details.append(addresses);
 if(docxEligible(r)&&f.location?.toLowerCase()==="word/document.xml"&&f.code?.startsWith("PII_")){
   const paragraphs=list.filter(x=>WORD_LOCATION.test(x));
   if(paragraphs.length){
     const control=el("div",undefined,"word-preview-controls");
     const choice=el("label",t("paragraphChoice")),select=el("select");
     for(const p of paragraphs){const option=el("option",friendlyDetail(p));option.value=p;select.append(option)}
     choice.append(select);
     const go=el("button",t("showLocation"),"secondary");go.type="button";go.disabled=busy;
     go.addEventListener("click",()=>showWordParagraph(r,select.value,go));
     control.append(choice,go);details.append(control);
   }
 }
 if(total>list.length)details.append(el("small",t("locationOmitted")+": "+(total-list.length)));
 if(list.length&&navigator.clipboard){
   const b=el("button",t("copyLocations"),"secondary");
   b.type="button";b.addEventListener("click",async ev=>{
     ev.preventDefault();try{await navigator.clipboard.writeText(list.map(friendlyDetail).join(", "));b.textContent=t("copiedLocations")}catch{}
   });details.append(b)
 }
 node.append(details);
}
/* Presentation-only state. Neither document contents nor selection are stored. */
const themeModes=["light","dark","system"];
let themeMode="system";
try{const saved=localStorage.getItem("cybshield-theme");if(themeModes.includes(saved))themeMode=saved}catch{}
function applyTheme(mode,persist=false){
 if(!themeModes.includes(mode))return;
 themeMode=mode;document.documentElement.dataset.theme=themeMode;
 for(const button of document.querySelectorAll("[data-theme-mode]")){
   const m=button.dataset.themeMode, label=t("theme_"+m);
   button.setAttribute("aria-pressed",String(m===themeMode));button.setAttribute("aria-label",label);button.title=label;
 }
 $("theme-switch").setAttribute("aria-label",t("appearance"));
 if(persist)try{localStorage.setItem("cybshield-theme",themeMode)}catch{}
}
let currentReport=null,currentFinding=null,currentAddress="";
let reportNodes=new Map(),findingNodes=new Map(),documentNodes=new Map();
function locationDetails(f){
 return Array.isArray(f?.detail_locations)?f.detail_locations.filter(x=>typeof x==="string"&&x.length<=60).slice(0,100):[];
}
function firstFinding(r){return r?.findings.find(f=>f.code.startsWith("PII_"))||r?.findings[0]||null}
function setInspectionTarget(r,f=null){
 currentReport=r;currentFinding=f||firstFinding(r);currentAddress=locationDetails(currentFinding)[0]||"";
 updateSelectionStyles();renderLocationPanel();
}
function updateSelectionStyles(){
 for(const [r,node] of reportNodes)node.classList.toggle("is-current",r===currentReport);
 for(const [f,{row,button}] of findingNodes){row.classList.toggle("is-current",f===currentFinding);button.setAttribute("aria-pressed",String(f===currentFinding))}
 for(const [r,node] of documentNodes){if(r===currentReport)node.setAttribute("aria-current","true");else node.removeAttribute("aria-current")}
}
function documentType(r){
 const types={Excel:"XLS",Word:"DOC",PowerPoint:"PPT",PDF:"PDF"};return types[r.format]||"FILE";
}
function renderDocuments(shown){
 const list=$("document-list");list.replaceChildren();list.setAttribute("aria-label",t("documents"));documentNodes=new Map();
 $("document-count").textContent=String(reports.length);
 for(const r of shown){
   const button=el("button",undefined,"doc-entry");button.type="button";button.disabled=busy;
   const information=el("span");information.append(el("span",r.name,"doc-title"),el("span",String(countFindings(r,true))+" "+t("piiMatches")+" · "+t(r.status),"doc-meta"));
   button.append(el("span",documentType(r),"doc-format"),information);documentNodes.set(r,button);
   button.addEventListener("click",()=>{setInspectionTarget(r);const report=reportNodes.get(r);if(report){report.focus({preventScroll:true});report.scrollIntoView({block:"start"})}});
   list.append(button)
 }
 if(!shown.length)list.append(el("p",t("noDocuments"),"doc-meta"));
}
function cellCoordinate(raw){
 const m=/^([A-Z]{1,3})([1-9][0-9]{0,6})$/.exec(raw);if(!m||m[0]!==raw)return null;
 let col=0;for(const letter of m[1])col=col*26+letter.charCodeAt(0)-64;
 const row=Number(m[2]);return col<=16384&&row<=1048576?{col,row}:null;
}
function columnLabel(n){let out="";while(n>0){n--;out=String.fromCharCode(65+n%26)+out;n=Math.floor(n/26)}return out}
function coordinateRange(raw){
 const parts=raw.split(":");if(parts.length>2)return null;
 const a=cellCoordinate(parts[0]),b=cellCoordinate(parts[1]||parts[0]);
 return a&&b&&b.col>=a.col&&b.row>=a.row?{a,b}:null;
}
function coordinateMap(raw){
 const range=coordinateRange(raw);if(!range)return null;
 const {a,b}=range,firstCol=Math.min(Math.max(1,a.col-1),16382),firstRow=Math.min(Math.max(1,a.row-1),1048574);
 const table=el("table",undefined,"coordinate-map");table.setAttribute("aria-label",t("coordinateDiagram")+" "+raw);
 const head=el("thead"),header=el("tr");header.append(el("th",""));
 for(let c=firstCol;c<firstCol+3;c++){const th=el("th",columnLabel(c));th.scope="col";header.append(th)}
 head.append(header);table.append(head);const body=el("tbody");
 for(let r=firstRow;r<firstRow+3;r++){
   const line=el("tr"),th=el("th",String(r));th.scope="row";line.append(th);
   for(let c=firstCol;c<firstCol+3;c++){const hit=r>=a.row&&r<=b.row&&c>=a.col&&c<=b.col;line.append(el("td",hit?"●":"",hit?"hit":""))}
   body.append(line);
 }
 table.append(body);return table;
}
function renderLocationPanel(){
 const box=$("location-preview");box.replaceChildren();
 const r=currentReport,f=currentFinding;
 if(!r){box.append(el("p",t("locationEmpty")));return}
 box.append(el("p",r.name,"location-file"));
 if(!f){box.append(el("p",t("locationNoFinding")));return}
 box.append(el("p",lang==="ru"?f.title_ru:f.title,"location-type"),el("p",friendlyLocation(f.location),"location-part"));
 const addresses=locationDetails(f);
 if(addresses.length){
   if(!addresses.includes(currentAddress))currentAddress=addresses[0];
   if(addresses.length>1){
     const label=el("label",t("chooseLocation"),"location-select"),select=el("select");
     for(const a of addresses){const option=el("option",friendlyDetail(a));option.value=a;select.append(option)}
     select.value=currentAddress;
     select.addEventListener("change",()=>{currentAddress=select.value;paintLocation(box,f);});
     label.append(select);box.append(label)
   }
   paintLocation(box,f);
   if(Number.isSafeInteger(f.detail_locations_total)&&f.detail_locations_total>addresses.length)box.append(el("p",t("locationOmitted")+": "+(f.detail_locations_total-addresses.length),"location-part"));
 }else box.append(el("p",t("locationOnlyPart"),"location-part"));
}
function paintLocation(box,f){
 box.querySelector(".location-diagram")?.remove();
 const diagram=el("div",undefined,"location-diagram");
 diagram.append(el("div",friendlyDetail(currentAddress),"location-address"));
 if(/^Worksheet [1-9]\d* \/ cells$/.test(f.location||"")){
   const map=coordinateMap(currentAddress);
   if(map)diagram.append(map,el("p",t("coordinateDiagram"),"location-part"));
   diagram.append(el("p",t("navigateCells"),"location-part"));
 }else if(WORD_LOCATION.test(currentAddress)){
   diagram.append(el("p",t("navigateParagraph"),"location-part"));
 }
 const omitted=box.querySelector(".location-part:last-child");
 if(omitted?.textContent?.startsWith(t("locationOmitted")))box.insertBefore(diagram,omitted);else box.append(diagram)
}

function renderFindings(body,r){
 const page=Math.min(findingPages.get(r)||0,Math.max(0,Math.ceil(r.findings.length/FINDINGS_PAGE)-1));
 const start=page*FINDINGS_PAGE,end=Math.min(start+FINDINGS_PAGE,r.findings.length);
 for(const f of r.findings.slice(start,end)){
   const item=el("div",undefined,"finding"), text=el("div");
   text.append(el("strong",lang==="ru"?f.title_ru:f.title),el("small",friendlyLocation(f.location)+" · "+f.code));
   renderExactLocations(text,f,r);
   const locate=el("button",t("locate"),"secondary finding-locate");locate.type="button";locate.disabled=busy;locate.setAttribute("aria-pressed","false");
   locate.addEventListener("click",()=>{setInspectionTarget(r,f);if(window.innerWidth<=1000)$("location-preview").scrollIntoView({block:"nearest"})});
   text.append(locate);findingNodes.set(f,{row:item,button:locate});
   item.append(el("span",t(f.severity),"chip "+f.severity),text,el("span","×"+f.count,"finding-count"));
   body.append(item);
 }
 if(r.findings.length>FINDINGS_PAGE){
   const nav=el("div",undefined,"finding-pagination");
   const prev=el("button",t("pagePrev"),"secondary"),next=el("button",t("pageNext"),"secondary");
   prev.disabled=page===0;next.disabled=end>=r.findings.length;
   prev.addEventListener("click",()=>{findingPages.set(r,page-1);render()});
   next.addEventListener("click",()=>{findingPages.set(r,page+1);render()});
   nav.append(prev,el("small",t("shown")+" "+(start+1)+"–"+end+" / "+r.findings.length),next);body.append(nav);
 }
}
function renderComparison(section,result){
 const msg=result.error?t("downloadFailed")+" · "+reasonText(result.error):(result.delivery==="packaged"?t("verifiedPackaged"):t("verifiedDownload"))+". "+t("removedFields")+": "+result.removed+". "+t("cleanCaution");
 section.append(el("p",msg,result.error?"limits":"cleanup-result"));
 if(result.error)return;
 section.append(el("small",t("copyName")+": "+result.copy));
 const cmp=el("div",undefined,"comparison");
 cmp.append(el("div",t("before")+": "+result.before),el("div",t("after")+": "+result.remaining),
            el("div",t("piiLabel")+": "+result.beforePII+" → "+result.remainingPII),el("div",t("copyStatus")+": "+t(result.status)),
            el("div",t("locationsCol")+": "+result.before_locations+" → "+result.remaining_locations),el("div",t("removedFields")+": "+result.removed));
 section.append(cmp,el("small",t("unchanged")));
 const removed=el("div",undefined,"comparison-detail");
 removed.append(el("strong",t("removedList")));
 for(const field of result.removed_fields){
   const row=el("div",undefined,"removed-field"), label=el("div");
   label.append(el("span",t(field.field)+" ("+t(groupKeys[field.group])+")"),el("small",field.part+" · "+field.field));
   row.append(label,el("b","×"+field.count));removed.append(row);
 }
 const table=el("table",undefined,"comparison-rules"),caption=el("caption",t("ruleComparison")),thead=el("thead"),tr=el("tr");
 for(const key of ["ruleCol","beforeCol","afterCol"]){const th=el("th",t(key));th.scope="col";tr.append(th)}
 thead.append(tr);table.append(caption,thead);const tbody=el("tbody");
 for(const rule of result.rules){const row=el("tr"),th=el("th",undefined);th.scope="row";th.append(el("span",lang==="ru"?rule.title_ru:rule.title),el("small",rule.code+" · "+t(rule.severity)));row.append(th,el("td",String(rule.before)),el("td",String(rule.after),rule.after>0?"residual":""));tbody.append(row)}
 table.append(tbody);section.append(removed,table,el("small",result.remaining?t("manualRemaining"):t("notFlaggedCopy")),el("small",t("originalReport")));
}
function renderBatchDetails(){
 const box=$("batch-details");box.replaceChildren();
 const skipped=batchResult?.files?.filter(f=>f.status==="skipped")||[];
 if(!skipped.length)return;
 const details=el("details"),summary=el("summary",t("skippedDetails")+" ("+skipped.length+")"),list=el("ul");
 for(const file of skipped){const li=el("li");li.append(el("strong",file.name),el("small",reasonText(file.reason)));list.append(li)}
 details.append(summary,list);box.append(details)
}
function render(){
 $("total").textContent=reports.length;
 const findings=reports.flatMap(r=>r.findings);
 const elig=reports.filter(eligible);
 $("clean-panel").hidden=!demo&&!elig.length;
 $("batch-clean").disabled=busy||demo||!elig.length||!selectedGroups().length;
 document.querySelectorAll(".clean-group").forEach(n=>n.disabled=busy||demo);
 $("batch-count").textContent=elig.length+" "+t("eligible")+" · "+t("batchMax")+" · "+t("batchManifest")+" "+t("batchScope");
 $("batch-result").textContent=batchResult?(batchResult.error?t("downloadFailed")+" · "+batchResult.error:t("batchDone")+": "+batchResult.success+" · "+batchResult.skipped+" "+t("skipped")):"";
 $("pii-summary").textContent=reports.length?t("piiLabel")+": "+reports.reduce((a,r)=>a+countFindings(r,true),0):"";
 $("high").textContent=findings.filter(f=>f.severity==="high").length;
 $("review").textContent=findings.filter(f=>f.severity==="review").length;
 $("incomplete").textContent=reports.filter(r=>r.status==="incomplete").length;
 $("empty").hidden=reports.length>0;
 const shown=visibleReports();
 $("result-filters").hidden=!reports.length;$("filter-note").hidden=!reports.length;
 const activeFilter=$("risk-filter").value;
 $("shown-count").textContent=t("shown")+" "+shown.length+" / "+reports.length+(activeFilter!=="all"?" · "+$("risk-filter").selectedOptions[0].textContent:"");
 $("filtered-empty").hidden=!reports.length||shown.length>0;
 renderBatchDetails();
 for(const id of ["export","csv","clear"]){$(id).disabled=busy||!reports.length}
 for(const id of ["choose","demo","files"]){$(id).disabled=busy}
 $("fast-scan").disabled=busy||token==="DEMO";
 const verify=$("verify-safe");verify.hidden=demo||!reports.some(fastUnverified);verify.disabled=busy||!reportFiles.size;
 $("drop").setAttribute("aria-disabled",String($("choose").disabled));
 const box=$("results");box.replaceChildren();reportNodes=new Map();findingNodes=new Map();
 if(!shown.includes(currentReport)){currentReport=shown[0]||null;currentFinding=firstFinding(currentReport);currentAddress=locationDetails(currentFinding)[0]||""}
 renderDocuments(shown);
 if(demo){const label=el("div",t("demoLabel"),"report limits");box.append(label,el("p",t("demoClean"),"limits"))}
 for(const r of shown){
   const report=el("article",undefined,"report"), head=el("div",undefined,"report-head"), details=el("div");
   report.tabIndex=-1;reportNodes.set(r,report);
   details.append(el("h3",r.name),el("small",r.format+" · "+r.findings.length+" "+t("findings")+" · "+r.parts_inspected+" "+t(r.format==="PDF"?"pdfParts":"parts")));
   if(backendLabel(r))details.append(el("small",backendLabel(r)+(fastUnverified(r)?" · "+t("backendCalls")+": "+r.pii_backend.native_calls+" / "+r.pii_backend.reference_calls+" / "+r.pii_backend.reused_calls:""),"backend-label"));
   const risk=bucket(r);head.append(details,el("span",risk==="high"?t("highFile"):t(r.status),"chip "+risk));report.append(head);
   const body=el("div",undefined,"report-body");
   if(r.limitations?.length){for(const message of r.limitations)body.append(el("p",t("limitResult")+" · "+reasonText(message),"limits"))}
   if(fastUnverified(r))body.append(el("p",t("reasonFastUnverified"),"limits"));
   if(!r.findings.length&&r.status==="no_findings")body.append(el("p",t("noFlag"),"limits"));
   renderFindings(body,r);
   if(!demo&&!fastUnverified(r)){
     const section=el("div",undefined,"cleanup-actions");
     if(r.format==="PDF"){
       section.append(el("small",t("pdfReadOnly")));
       if(redactEligible(r)){
         const rb=el("button",t("redactOpen"),"primary");rb.disabled=busy;rb.addEventListener("click",()=>openRedact(r));section.append(rb)
       }else section.append(el("small",t("redactBlocked")));
     }else{
       const reason=cleanupReason(r);
       if(reason)section.append(el("small",t(reason)));
       else{
         const btn=el("button",t("cleanCopy"),"primary");
         btn.disabled=busy||!selectedGroups().length;btn.addEventListener("click",()=>cleanCopy(r));section.append(btn,el("small",t("cleanDetail")));
         if(!selectedGroups().length)section.append(el("small",t("chooseGroups")));
       }
     }
     if(r.format==="Excel"&&r.xlsx_content){
       const cs=r.xlsx_content,contentPanel=el("div",undefined,"xlsx-content-actions");
       contentPanel.append(el("strong",t("xlsxContent")));
       if(Number.isSafeInteger(cs.cells)&&cs.cells>0)contentPanel.append(el("small",t("xlsxReady")+": "+cs.cells));
       if(xlsxEligible(r)){
         const action=el("button",t("xlsxRemove"),"primary");
         action.disabled=busy;action.addEventListener("click",()=>redactXlsx(r));contentPanel.append(action,el("small",t("xlsxDetail")));
       }else {
         contentPanel.append(el("small",t(cs.reason==="no_candidates"?"xlsxNoCandidates":xlsxRecoveryEligible(r)?"xlsxNormalUnavailable":"xlsxUnavailable")));
         if(Array.isArray(cs.blockers)&&cs.blockers.length)contentPanel.append(el("p",t("xlsxBlockers")+": "+cs.blockers.map(k=>XLSX_BLOCKERS[k]?.[lang==="ru"?1:0]||t("xlsxUnavailable")).join("; "),"xlsx-blocker"));
         if(xlsxRecoveryEligible(r)){
           const c=cs.recovery,action=el("button",t("xlsxRecovery"),"primary");action.disabled=busy;action.addEventListener("click",()=>redactXlsx(r,true));
           contentPanel.append(el("small",t("xlsxVisibleCandidates")+": "+c.cells+" · "+t("xlsxOmittedFormula")+": "+c.omitted_formula+" · "+t("xlsxOmittedHidden")+": "+c.omitted_hidden),action,el("small",t("xlsxRecoveryDetail")));
         }
       }
       const result=xlsxResults.get(r);
       if(result)contentPanel.append(el("p",result.error?t("xlsxFailed")+" · "+reasonText(result.error):t("xlsxDone")+": "+result.removed+" · "+t("xlsxRemaining")+": 0. "+(result.simplified?t("xlsxOmittedFormula")+": "+result.omittedFormula+". "+t("xlsxOmittedHidden")+": "+result.omittedHidden+". ":"")+t("cleanCaution"),result.error?"limits":"cleanup-result"));
       section.append(contentPanel);
     }
     if(r.format==="Word"&&r.docx_content){
       const cs=r.docx_content,contentPanel=el("div",undefined,"xlsx-content-actions");
       contentPanel.append(el("strong",t("docxContent")));
       if(Number.isSafeInteger(cs.matches)&&cs.matches>0)contentPanel.append(el("small",t("docxReady")+": "+cs.matches));
       if(docxEligible(r)){
         const action=el("button",t("docxRemove"),"primary");
         action.disabled=busy;action.addEventListener("click",()=>redactDocx(r));contentPanel.append(action,el("small",t("docxDetail")));
         if(Array.isArray(cs.choices)&&cs.choices.length&&cs.choices.length<=100){
           const panel=el("details",undefined,"word-selection");panel.append(el("summary",t("wordSelect")));
           const selected=new Set(),button=el("button",t("wordSelected"),"secondary");button.disabled=true;
           for(const c of cs.choices){
             if(!Number.isSafeInteger(c.paragraph)||!WORD_LOCATION.test(c.location)||!Number.isSafeInteger(c.matches)||c.matches<1)continue;
             const row=el("label"),check=el("input");check.type="checkbox";check.disabled=busy;
             check.addEventListener("change",()=>{if(check.checked)selected.add(c.paragraph);else selected.delete(c.paragraph);button.disabled=busy||!selected.size});
             row.append(check,document.createTextNode(" "+friendlyDetail(c.location)+" · "+t(c.contextual?"wordContext":"wordPattern")+" ("+c.matches+")"));panel.append(row,el("br"));
           }
           button.addEventListener("click",()=>redactDocx(r,Array.from(selected)));panel.append(button);contentPanel.append(panel);
         }else if(cs.paragraphs>100)contentPanel.append(el("small",t("wordSelectLimit")));
       }else contentPanel.append(el("small",t(cs.reason==="no_candidates"?"docxNoCandidates":"docxUnavailable")));
       const result=xlsxResults.get(r);
       if(result)contentPanel.append(el("p",result.error?t("docxFailed")+" · "+reasonText(result.error):t(result.remaining?"wordPartialDone":"docxDone")+": "+result.removed+" · "+t("docxRemaining")+": "+String(result.remaining)+". "+t("cleanCaution"),result.error?"limits":"cleanup-result"));
       section.append(contentPanel);
     }
     const result=cleanupResults.get(r);
     if(result)renderComparison(section,result);
     if(section.childElementCount)body.prepend(section);
   }
   report.append(body);box.append(report);
 }
 updateSelectionStyles();renderLocationPanel();
}
function incomplete(name,reason){return {name,format:"Unknown",status:"incomplete",findings:[],limitations:[reason],parts_inspected:0,sha256:null}}
function boundedLength(response,max){
 const raw=response.headers.get("Content-Length");
 const n=Number(raw);
 if(!raw||!/^\d+$/.test(raw)||!Number.isSafeInteger(n)||n<1||n>max)throw Error("reasonSession");
 return n
}
async function run(files,forcedMode=null){
 if(busy)return;if(files.length<1||files.length>50){progress("invalid");return}
 const mode=forcedMode||($("fast-scan").checked?"rust-fast":"shadow");
 busy=true;reports=[];reportFiles.clear();cleanupResults.clear();xlsxResults.clear();findingPages.clear();$("risk-filter").value="all";batchResult=null;demo=false;render();
 let retainedBytes=0,retainedFindings=0;
 try{
  for(const [i,file] of Array.from(files).entries()){
   progress("scanning",(i+1)+"/"+files.length);
   if(file.size===0||file.size>MAX_FILE_BYTES){reports.push(incomplete(file.name,"tooBig"));render();continue}
   if(retainedBytes>=MAX_SESSION_REPORT_BYTES||retainedFindings>=MAX_SESSION_FINDINGS){reports.push(incomplete(file.name,"reasonSession"));render();continue}
   try{
    const response=await fetch("/api/inspect",{method:"POST",headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"X-CybShield-PII-Mode":mode,"Content-Type":"application/octet-stream"},body:file});
    if(!response.ok)throw Error(t("failed"));
    let length;try{length=boundedLength(response,Math.min(MAX_REPORT_BYTES,MAX_SESSION_REPORT_BYTES-retainedBytes))}
    catch(error){await response.body?.cancel();throw error}
    const buffer=await response.arrayBuffer();
    if(buffer.byteLength!==length)throw Error(t("failed"));
    const result=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(buffer));
    if(!validBackend(result.pii_backend,mode)||!Array.isArray(result.findings)||result.findings.length>5000||!Array.isArray(result.limitations)
       ||!["review","no_findings","incomplete"].includes(result.status)||typeof result.name!=="string"
       ||result.findings.some(f=>!Number.isSafeInteger(f.count)||f.count<1||typeof f.code!=="string"))throw Error(t("failed"));
    if(retainedFindings+result.findings.length>MAX_SESSION_FINDINGS)throw Error("reasonSession");
    retainedBytes+=length;retainedFindings+=result.findings.length;
    reports.push(result);reportFiles.set(result,file);
   }catch(error){reports.push(incomplete(file.name,String(error.message).slice(0,512)))}
   render();
  }
 }finally{busy=false;progress("complete",String(reports.length));render()}
}
function validComparison(meta,report,groups){
 const integer=n=>Number.isSafeInteger(n)&&n>=0,sha=s=>typeof s==="string"&&/^[a-f0-9]{64}$/.test(s);
 // Only retain/export the explicitly documented schema, not arbitrary fields
 // from a malformed comparison response. JSON records have own string keys.
 const exact=(value,keys)=>value!==null&&typeof value==="object"&&!Array.isArray(value)
     &&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key));
 const exactStrings=(actual,expected)=>Array.isArray(actual)&&actual.every(v=>typeof v==="string")
     &&actual.length===expected.length&&new Set(actual).size===actual.length
     &&actual.every(v=>expected.includes(v));
 const keys=["schema","version","original_sha256","copy_sha256","original_status","copy_status","groups","removed",
     "before","remaining","before_locations","remaining_locations","before_pii","remaining_pii","removed_fields","rules","verified"];
 const checks=["selected_property_nodes","unchanged_other_part_payloads","copy_reinspection","copy_sha256"];
 if(!exact(meta,keys)||meta.schema!=="cybshield-comparison-v1"||meta.version!==VERSION||meta.original_sha256!==report.sha256||!sha(meta.copy_sha256)
    ||meta.original_status!==report.status||!["review","no_findings"].includes(meta.copy_status)
    ||!exactStrings(meta.groups,groups)
    ||!exactStrings(meta.verified,checks)
    ||![meta.removed,meta.before,meta.remaining,meta.before_locations,meta.remaining_locations,meta.before_pii,meta.remaining_pii].every(integer)
    ||meta.removed<1||meta.before!==countFindings(report)||meta.before_locations!==report.findings.length||meta.before_pii!==countFindings(report,true)
    ||!Array.isArray(meta.removed_fields)||meta.removed_fields.length>Object.keys(fieldGroups).length
    ||!Array.isArray(meta.rules)||meta.rules.length>100)return false;
 const seenFields=new Set();
 for(const f of meta.removed_fields){
   if(!exact(f,["part","field","group","count"])||typeof f.field!=="string")return false;
   const expectedPart=["Company","Manager","Template"].includes(f.field)?"docProps/app.xml":"docProps/core.xml";
   if(!Object.hasOwn(fieldGroups,f.field)||f.group!==fieldGroups[f.field]||!groups.includes(f.group)||f.part!==expectedPart||!integer(f.count)||!f.count||seenFields.has(f.field))return false;
   seenFields.add(f.field)
 }
 if(meta.removed_fields.reduce((a,f)=>a+f.count,0)!==meta.removed)return false;
 const original=new Map();
 for(const f of report.findings){
   const item=original.get(f.code)||{before:0,locations:0,severity:f.severity,title:f.title,title_ru:f.title_ru};
   item.before+=f.count;item.locations++;original.set(f.code,item);
 }
 let before=0,after=0,bl=0,al=0,bp=0,ap=0;const seen=new Set();
 for(const row of meta.rules){
   if(!exact(row,["code","severity","title","title_ru","before","after","before_locations","after_locations"])
       ||typeof row.code!=="string")return false;
   const item=original.get(row.code);
   if(!item||seen.has(row.code)||row.severity!==item.severity||row.title!==item.title||row.title_ru!==item.title_ru
       ||![row.before,row.after,row.before_locations,row.after_locations].every(integer)
       ||row.before!==item.before||row.before_locations!==item.locations||row.after>row.before||row.after_locations>row.before_locations||row.after_locations>row.after
       ||(row.code!=="AUTHOR"&&!row.code.startsWith("PII_")&&(row.before!==row.after||row.before_locations!==row.after_locations))
       ||(row.code==="AUTHOR"&&row.before-row.after!==meta.removed))return false;
   seen.add(row.code);before+=row.before;after+=row.after;bl+=row.before_locations;al+=row.after_locations;
   if(row.code.startsWith("PII_")){bp+=row.before;ap+=row.after}
 }
 const autor=meta.rules.find(r=>r.code==="AUTHOR");
 const status=meta.rules.some(r=>r.after>0&&["high","review"].includes(r.severity))?"review":"no_findings";
 return !!autor&&seen.size===original.size&&before===meta.before&&after===meta.remaining&&bl===meta.before_locations&&al===meta.remaining_locations&&bp===meta.before_pii&&ap===meta.remaining_pii&&status===meta.copy_status;
}
async function redactXlsx(report,simplified=false){
 if(busy||!(simplified?xlsxRecoveryEligible(report):xlsxEligible(report))||!window.confirm(t(simplified?"xlsxRecoveryConfirm":"xlsxConfirm")))return;
 const file=reportFiles.get(report),cs=report.xlsx_content,counts=simplified?cs.recovery:{cells:cs.cells,omitted_formula:0,omitted_hidden:0};
 busy=true;xlsxResults.delete(report);progress("xlsxWorking");render();
 try{
   const res=await fetch("/api/xlsx/redact",{method:"POST",headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"X-CybShield-SHA256":report.sha256,"X-CybShield-Review-Confirmed":"yes","X-CybShield-XLSX-Mode":simplified?"visible-values":"strict","Content-Type":"application/octet-stream"},body:file});
   if(!res.ok){
     let err;try{boundedLength(res,16*1024);err=(await res.json()).error}catch{await res.body?.cancel().catch(()=>{})}
     throw Error(err||t("xlsxFailed"))
   }
   const digest=res.headers.get("X-CybShield-Cleaned-SHA256");
   if(res.headers.get("Content-Type")!=="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"||
      res.headers.get("X-CybShield-Original-SHA256")!==report.sha256||!/^[a-f0-9]{64}$/.test(digest||"")||
      res.headers.get("X-CybShield-Removed-Cells")!==String(counts.cells)||res.headers.get("X-CybShield-Remaining-Cells")!=="0"||
      res.headers.get("X-CybShield-Sheets")!==String(cs.sheets)||res.headers.get("X-CybShield-Omitted-Formula")!==String(counts.omitted_formula)||res.headers.get("X-CybShield-Omitted-Hidden")!==String(counts.omitted_hidden)){await res.body?.cancel();throw Error(t("invalidComparison"))}
   const length=boundedLength(res,MAX_FILE_BYTES),buffer=await res.arrayBuffer();
   if(buffer.byteLength!==length)throw Error(t("invalidComparison"));
   const actual=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buffer)),x=>x.toString(16).padStart(2,"0")).join("");
   if(actual!==digest)throw Error(t("invalidComparison"));
   downloadBlob(simplified?"cybshield-simplified.xlsx":"cybshield-redacted.xlsx",new Blob([buffer],{type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}));
   xlsxResults.set(report,{removed:counts.cells,remaining:0,sha256:actual,simplified,omittedFormula:counts.omitted_formula,omittedHidden:counts.omitted_hidden});
   progress("xlsxDone",String(counts.cells))
 }catch(error){xlsxResults.set(report,{error:String(error.message).slice(0,512)});progress("xlsxFailed")}
 finally{busy=false;render()}
}
async function showWordParagraph(report,location,trigger){
 const parsed=WORD_LOCATION.exec(location);if(!parsed)return;
 const paragraph=Number(parsed[1]);
 if(busy||!docxEligible(report)||!Number.isSafeInteger(paragraph)||paragraph<1||document.querySelector("#word-preview-dialog"))return;
 const file=reportFiles.get(report),controller=new AbortController();
 const dialog=el("dialog");dialog.id="word-preview-dialog";dialog.setAttribute("aria-labelledby","word-preview-heading");
 const title=el("h2",t("wordPreviewTitle"));title.id="word-preview-heading";
 const loc=el("p",friendlyDetail(location),"word-preview-location");
 const warning=el("p",t("previewWarning"),"limits");
 const content=el("div",t("previewLoading"),"word-preview-text");content.setAttribute("role","status");content.setAttribute("aria-live","polite");
 const close=el("button",t("closeEditor"),"secondary");close.type="button";
 dialog.append(title,loc,warning,content,close);
 close.addEventListener("click",()=>dialog.close());
 dialog.addEventListener("close",()=>{controller.abort();content.textContent="";dialog.remove();if(trigger.isConnected)trigger.focus()},{once:true});
 document.body.append(dialog);dialog.showModal();close.focus();
 try{
   const res=await fetch("/api/docx/preview",{method:"POST",cache:"no-store",signal:controller.signal,headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"X-CybShield-SHA256":report.sha256,"X-CybShield-Paragraph":String(paragraph),"Content-Type":"application/octet-stream"},body:file});
   if(!res.ok||res.headers.get("Content-Type")!=="text/plain; charset=utf-8"||res.headers.get("X-CybShield-Paragraph")!==String(paragraph)||res.headers.get("X-CybShield-Original-SHA256")!==report.sha256){await res.body?.cancel().catch(()=>{});throw Error("preview")}
   const length=boundedLength(res,32768),buffer=await res.arrayBuffer();
   if(length!==buffer.byteLength)throw Error("preview");
   if(dialog.open&&dialog.isConnected&&reportFiles.get(report)===file){
     const value=new TextDecoder("utf-8",{fatal:true}).decode(buffer);content.textContent="";
     value.split("[REDACTED]").forEach((piece,i)=>{if(i)content.append(el("mark","[REDACTED]"));content.append(document.createTextNode(piece))});
   }
 }catch{if(dialog.open&&dialog.isConnected)content.textContent=t("previewFailed")}
}
async function redactDocx(report,selected=null){
 if(busy||!docxEligible(report))return;
 const file=reportFiles.get(report),cs=report.docx_content;
 const picked=selected===null?null:cs.choices.filter(c=>selected.includes(c.paragraph));
 if(picked!==null&&(!picked.length||picked.length!==selected.length))return;
 const removed=picked===null?cs.matches:picked.reduce((n,c)=>n+c.matches,0),remaining=cs.matches-removed,paragraphs=picked===null?cs.paragraphs:picked.length;
 if(!window.confirm(t(remaining?"wordPartialConfirm":"docxConfirm")))return;
 busy=true;xlsxResults.delete(report);progress("docxWorking");render();
 try{
   const res=await fetch("/api/docx/redact",{method:"POST",headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"X-CybShield-SHA256":report.sha256,"X-CybShield-Review-Confirmed":"yes",...(selected===null?{}:{"X-CybShield-Word-Selection":selected.join(",")}),"Content-Type":"application/octet-stream"},body:file});
   if(!res.ok){
     let err;try{boundedLength(res,16*1024);err=(await res.json()).error}catch{await res.body?.cancel().catch(()=>{})}
     throw Error(err||t("docxFailed"))
   }
   const digest=res.headers.get("X-CybShield-Cleaned-SHA256");
   if(res.headers.get("Content-Type")!=="application/vnd.openxmlformats-officedocument.wordprocessingml.document"||
      res.headers.get("X-CybShield-Original-SHA256")!==report.sha256||!/^[a-f0-9]{64}$/.test(digest||"")||
      res.headers.get("X-CybShield-Removed-Matches")!==String(removed)||res.headers.get("X-CybShield-Remaining-Matches")!==String(remaining)||
      res.headers.get("X-CybShield-Paragraphs")!==String(paragraphs)){await res.body?.cancel();throw Error(t("invalidComparison"))}
   const length=boundedLength(res,MAX_FILE_BYTES),buffer=await res.arrayBuffer();
   if(buffer.byteLength!==length)throw Error(t("invalidComparison"));
   const actual=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buffer)),x=>x.toString(16).padStart(2,"0")).join("");
   if(actual!==digest)throw Error(t("invalidComparison"));
   downloadBlob(remaining?"cybshield-partial.docx":"cybshield-redacted.docx",new Blob([buffer],{type:"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}));
   xlsxResults.set(report,{format:"DOCX",removed,remaining,sha256:actual});
   progress(remaining?"wordPartialDone":"docxDone",String(removed))
 }catch(error){xlsxResults.set(report,{error:String(error.message).slice(0,512)});progress("docxFailed")}
 finally{busy=false;render()}
}
async function getCleaned(report,groups){
 const file=reportFiles.get(report);
 const response=await fetch("/api/clean",{method:"POST",headers:{"X-CybShield-Token":token,"X-File-Name":encodeURIComponent(file.name),"X-CybShield-SHA256":report.sha256,"X-CybShield-Clean-Groups":groups.join(","),"X-CybShield-Result":"comparison-v1","Content-Type":"application/octet-stream"},body:file});
 if(!response.ok){let err;try{boundedLength(response,16*1024);err=(await response.json()).error}catch{await response.body?.cancel().catch(()=>{})}throw Error(err||t("downloadFailed"))}
 if(response.headers.get("Content-Type")!=="application/x-cybshield-comparison")throw Error(t("invalidComparison"));
 let length;try{length=boundedLength(response,MAX_FILE_BYTES+MAX_COMPARISON+4)}catch(error){await response.body?.cancel();throw Error(t("invalidComparison"))}
 const buffer=await response.arrayBuffer();
 if(buffer.byteLength!==length||length<5)throw Error(t("invalidComparison"));
 const metaLength=new DataView(buffer).getUint32(0,false);
 if(metaLength<1||metaLength>MAX_COMPARISON||metaLength+4>=length||length-metaLength-4>MAX_FILE_BYTES)throw Error(t("invalidComparison"));
 const meta=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(new Uint8Array(buffer,4,metaLength)));
 if(!validComparison(meta,report,groups)||response.headers.get("X-CybShield-Cleaned-SHA256")!==meta.copy_sha256
    ||response.headers.get("X-CybShield-Removed")!==String(meta.removed)||response.headers.get("X-CybShield-Remaining")!==String(meta.remaining)
    ||response.headers.get("X-CybShield-Status")!==meta.copy_status||response.headers.get("X-CybShield-Remaining-Locations")!==String(meta.remaining_locations)||response.headers.get("X-CybShield-Remaining-PII")!==String(meta.remaining_pii))throw Error(t("invalidComparison"));
 const bytes=new Uint8Array(buffer,metaLength+4);
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,"0")).join("");
 if(digest!==meta.copy_sha256)throw Error(t("invalidComparison"));
 return {bytes,result:{...meta,sha256:meta.copy_sha256,status:meta.copy_status,beforePII:meta.before_pii,remainingPII:meta.remaining_pii,originalSha256:meta.original_sha256}}
}
function safeCopyName(report,prefix=""){
 const ext=report.name.match(/\.(docx|xlsx|pptx)$/i)[0].toLowerCase();
 const trimmed=report.name.slice(0,-ext.length).replace(/[\\/:*?"<>|\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/g,"_").replace(/^[. ]+|[. ]+$/g,"").normalize("NFC");
 const stem=new TextDecoder().decode(new TextEncoder().encode(Array.from(trimmed).slice(0,120).join(""))).replace(/[. ]+$/g,"")||"document";
 return prefix+stem+"_cleaned"+ext
}
async function cleanCopy(report){
 if(busy||!eligible(report))return;
 const groups=selectedGroups();if(!groups.length){progress("chooseGroups");return}
 busy=true;cleanupResults.delete(report);progress("cleaning");render();
 try{
   const {bytes,result}=await getCleaned(report,groups);
   const copy=safeCopyName(report);
   downloadBlob(copy,new Blob([bytes],{type:"application/octet-stream"}));
   cleanupResults.set(report,{...result,copy,delivery:"download"});progress("verifiedDownload");
 }catch(error){cleanupResults.set(report,{error:String(error.message).slice(0,512)});progress("downloadFailed")}
 finally{busy=false;render()}
}
// Store-only ZIP: Office packages are already compressed. Bounded names and
// numbered entries prevent duplicate paths; archive data never leaves this tab.
const crcTable=Uint32Array.from({length:256},(_,i)=>{let c=i;for(let j=0;j<8;j++)c=c&1?0xedb88320^(c>>>1):c>>>1;return c>>>0});
function crc32(data){let c=0xffffffff;for(const b of data)c=crcTable[(c^b)&255]^(c>>>8);return (c^0xffffffff)>>>0}
const MANIFEST_NAME="cybshield-comparison.json";
function zipSize(entries){
 const encoder=new TextEncoder(),names=new Set();let size=22;
 if(entries.length<1||entries.length>51)throw Error(t("reasonSize"));
 for(const entry of entries){
   const name=encoder.encode(entry.name),key=entry.name.normalize("NFC").toLowerCase(),length=entry.bytes?.byteLength??entry.length;
   if(!name.length||name.length>512||/[\/\\:*?"<>|\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/.test(entry.name)||/^\.|[. ]$/.test(entry.name)||names.has(key)||!Number.isSafeInteger(length)||length<0||length>MAX_FILE_BYTES)throw Error(t("invalidComparison"));
   names.add(key);size+=length+76+2*name.length;
 }
 return size
}
function zipStore(entries){
 const expectedSize=zipSize(entries);
 if(expectedSize>maxBatch)throw Error(t("reasonSize"));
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
 const blob=new Blob([...chunks,...central,end],{type:"application/zip"});
 if(blob.size!==expectedSize)throw Error(t("invalidComparison"));
 return blob
}
async function cleanBatch(){
 if(busy||demo)return;const candidates=reports.filter(eligible), groups=selectedGroups();
 if(!candidates.length||!groups.length)return;
 if(candidates.reduce((a,r)=>a+reportFiles.get(r).size,0)>maxBatch){batchResult={error:t("batchTooBig"),files:[]};render();return}
 busy=true;batchResult=null;render();
 const entries=[],manifest=[],prepared=new Map(),failures=new Map();
 try{
  for(const [index,r] of reports.entries()){
   const reason=cleanupReason(r);
   if(reason){manifest.push({index:index+1,name:r.name,status:"skipped",reason});continue}
   progress("cleaning",(index+1)+"/"+reports.length);
   try{
    const {bytes,result}=await getCleaned(r,groups);
    const name=safeCopyName(r,String(index+1).padStart(3,"0")+"_"),entry={name,bytes};
    // Reserve the entire bounded manifest plus exact ZIP headers/filename bytes.
    if(zipSize([...entries,entry,{name:MANIFEST_NAME,length:MAX_MANIFEST}])>maxBatch)throw Error("reasonSize");
    const delivered={...result,copy:name,delivery:"packaged"};
    entries.push(entry);prepared.set(r,delivered);manifest.push({index:index+1,name:r.name,...delivered,status:"packaged",copyStatus:delivered.copy_status});
   }catch(error){
    const reason=String(error.message).slice(0,512);failures.set(r,{error:reason});manifest.push({index:index+1,name:r.name,status:"skipped",reason})
   }
  }
  for(const [r,error] of failures)cleanupResults.set(r,error);
  if(!entries.length){batchResult={error:t("reasonNoOutput"),files:manifest};progress("downloadFailed");return}
  const success=entries.length;
  const manifestBytes=new TextEncoder().encode(JSON.stringify({version:VERSION,schema:"cybshield-comparison-v1",warning:"Contains filenames and hashes; not a guarantee of safe disclosure.",files:manifest}));
  if(manifestBytes.byteLength>MAX_MANIFEST)throw Error("reasonSize");
  const archive=zipStore([...entries,{name:MANIFEST_NAME,bytes:manifestBytes}]);
  downloadBlob("cybshield-cleaned.zip",archive);
  for(const [r,result] of prepared)cleanupResults.set(r,result);
  batchResult={success,skipped:reports.length-success,bytes:archive.size,files:manifest};progress("batchDone");
 }catch(error){
  const reason=String(error.message).slice(0,512);
  for(const r of prepared.keys())cleanupResults.set(r,{error:reason});
  batchResult={error:reasonText(reason),files:manifest.map(file=>file.status==="packaged"?{index:file.index,name:file.name,status:"skipped",reason}:file)};
  progress("downloadFailed")
 }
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
$("fast-scan").checked=token!=="DEMO"&&document.querySelector('meta[name="cybshield-pii-default"]')?.content==="rust-fast";
$("verify-safe").addEventListener("click",()=>{if(!busy&&reportFiles.size){const files=Array.from(reportFiles.values());$("fast-scan").checked=false;run(files,"shadow")}});

$("demo").addEventListener("click",()=>{if(!busy){reportFiles.clear();cleanupResults.clear();xlsxResults.clear();findingPages.clear();$("risk-filter").value="all";batchResult=null;reports=synthetic();demo=true;progress("demoLabel");render()}});
$("clear").addEventListener("click",()=>{reports=[];reportFiles.clear();cleanupResults.clear();xlsxResults.clear();findingPages.clear();$("risk-filter").value="all";batchResult=null;demo=false;progress("waiting");render()});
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
$("risk-filter").addEventListener("change",render);$("risk-order").addEventListener("change",render);
document.querySelectorAll("[data-theme-mode]").forEach(b=>b.addEventListener("click",()=>applyTheme(b.dataset.themeMode,true)));
$("lang").addEventListener("click",()=>{lang=lang==="en"?"ru":"en";try{localStorage.setItem("cybshield-lang",lang)}catch{};translate()});
function exportedComparisons(){
 return reports.flatMap((r,index)=>{const result=cleanupResults.get(r);return result&&!result.error?[{index:index+1,name:r.name,...result}]:[]})
}
$("export").addEventListener("click",()=>download(demo?"cybshield-DEMO.json":"cybshield-report.json",JSON.stringify({
 demo,version:VERSION,warning:"Report contains document names, part locations and hashes; it is not a guarantee of safe disclosure.",
 reports,comparisons:exportedComparisons(),content_copies:reports.flatMap((r,index)=>{const copy=xlsxResults.get(r);return copy&&!copy.error?[{index:index+1,...copy}]:[]}),batch:batchResult
},null,2),"application/json"));
$("csv").addEventListener("click",()=>{
 const rows=[["demo","file","status","code","severity","location","count","description","limitations","scope","before_occurrences","after_occurrences","copy","field_count","exact_locations","exact_location_total","pii_backend"]];
 for(const r of reports){
   for(const f of r.findings.length?r.findings:[{}])rows.push([demo,r.name,r.status,f.code,f.severity,f.location,f.count,lang==="ru"?f.title_ru:f.title,r.limitations.map(reasonText).join("; "),"original","","","","",(f.detail_locations||[]).join("; "),f.detail_locations_total||"",r.pii_backend?.effective||"unknown"]);
   const c=cleanupResults.get(r);
   if(c&&!c.error){
     for(const rule of c.rules)rows.push([demo,r.name,c.copy_status,rule.code,rule.severity,"","",lang==="ru"?rule.title_ru:rule.title,"","comparison",rule.before,rule.after,c.copy,"","","","reference-checked"]);
     for(const field of c.removed_fields)rows.push([demo,r.name,c.copy_status,field.field,"",field.part,"","Removed standard property (value omitted)","","removed_property","","",c.copy,field.count,"","","reference-checked"]);
   }
 }
 download(demo?"cybshield-DEMO.csv":"cybshield-report.csv","\ufeff"+rows.map(row=>row.map(csvCell).join(",")).join("\r\n"),"text/csv")
});
translate();
