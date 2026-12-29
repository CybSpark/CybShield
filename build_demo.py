"""Generate a self-contained, no-network synthetic UI preview."""
from pathlib import Path
root=Path(__file__).parent
web=root/"web"
html=(web/"index.html").read_text(encoding="utf-8")
css=(web/"style.css").read_text(encoding="utf-8")
js=(web/"app.js").read_text(encoding="utf-8")
a=js.index("async function run(files,forcedMode=null)");b=js.index("function synthetic()",a)
js=js[:a]+'''async function run(files){progress("demoLabel")}\n'''+js[b:]
js=js.replace('for(const id of ["choose","demo","files"]){$(id).disabled=busy}', 'for(const id of ["choose","files"]){$(id).disabled=true} $("demo").disabled=busy')
js=js.replace('if(!busy&&e.target!==$("files"))$("files").click()', 'progress("demoLabel")')
js=js.replace('if(e.target===$("drop")&&!busy&&["Enter"," "].includes(e.key)){e.preventDefault();$("files").click()}', 'if(e.target===$("drop"))progress("demoLabel")')
js=js.replace('translate();\n','reports=synthetic();demo=true;progress("demoLabel");translate();\n')
# explicit offline demo state independent of language and no file selection
html=html.replace('<link rel="stylesheet" href="/style.css"><script defer src="/app.js"></script>','<style>'+css+'</style>').replace('__TOKEN__','DEMO').replace('__PII_DEFAULT__','shadow')
html=html.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; connect-src \'none\'; form-action \'none\'">')
html=html.replace('</body>','<script>'+js+'</script></body>')
(root/"demo.html").write_text(html,encoding="utf-8")
