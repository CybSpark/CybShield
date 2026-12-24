"""Collect exact runtime wheel license notices for the binary distribution."""
from importlib.metadata import distribution
from pathlib import Path
import shutil
import zipfile

out=Path("third-party-licenses")
out.mkdir(exist_ok=True)
for name in ("pypdf","pypdfium2","Pillow"):
    dist=distribution(name)
    count=0
    for entry in dist.files or []:
        parts=entry.parts
        if not parts or ".." in parts:
            continue
        if "licenses" in parts:
            rel=Path(*parts[parts.index("licenses")+1:])
        elif len(parts)==2 and parts[0].endswith(".dist-info") and parts[1].lower().startswith(("license","notice")):
            rel=Path(parts[1])
        else:
            continue
        source=Path(dist.locate_file(entry))
        if source.is_file():
            target=out/name/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target);count+=1
    if not count:
        raise RuntimeError(f"No wheel license files found for {name}")
    print(name,dist.version,count)
with zipfile.ZipFile("CybShield-Third-Party-Licenses.zip","w",zipfile.ZIP_DEFLATED) as z:
    for file in sorted(out.rglob("*")):
        if file.is_file():
            z.write(file,file.relative_to(out))
