"""Manual raster-copy redaction. Source PDF objects never enter the output writer."""
from __future__ import annotations

import contextlib
import hashlib
import io
import logging
import math
import multiprocessing as mp
import os

SCALE = 2  # 144 DPI at ordinary PDF canvas units
MAX_PAGES = 20
MAX_PAGE_PIXELS = 5_000_000
MAX_TOTAL_PIXELS = 40_000_000
MAX_RECTS = 200
MAX_OUTPUT = 32 * 1024 * 1024
WORKER_MEMORY = 1024 * 1024 * 1024
PREVIEW_TIMEOUT = 20
REDACT_TIMEOUT = 55


class RedactError(Exception):
    """Fixed user-facing errors only."""


def _open(data):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(data)
    try:
        if not 1 <= len(doc) <= MAX_PAGES:
            raise RedactError("Manual PDF redaction supports 1–20 pages.")
        total=0
        sizes=[]
        for i in range(len(doc)):
            page=doc[i]
            try:
                w,h=page.get_size()
            finally:
                page.close()
            if not all(math.isfinite(x) and 0 < x <= 10000 for x in (w,h)):
                raise RedactError("Unsupported PDF page dimensions.")
            pw,ph=math.ceil(w*SCALE),math.ceil(h*SCALE)
            total+=pw*ph
            if pw*ph>MAX_PAGE_PIXELS or total>MAX_TOTAL_PIXELS:
                raise RedactError("PDF raster pixel limit exceeded.")
            sizes.append((w,h,pw,ph))
        return doc,sizes
    except Exception:
        doc.close()
        raise


def _render(doc, index, size):
    page=doc[index]
    bitmap=None
    try:
        # No form environment is initialized. Do not draw annotations or widgets.
        bitmap=page.render(scale=SCALE,may_draw_forms=False,draw_annots=False,
                           fill_color=(255,255,255,255),limit_image_cache=True)
        image=bitmap.to_pil().convert("RGB").copy()
        if image.size!=size[2:]:
            raise RedactError("Rendered dimensions differ from the inspected page.")
        return image
    finally:
        if bitmap is not None:
            bitmap.close()
        page.close()


def preview_page(data, index):
    doc,sizes=_open(data)
    try:
        if type(index) is not int or not 0<=index<len(sizes):
            raise RedactError("Invalid PDF page index.")
        image=_render(doc,index,sizes[index])
        png=io.BytesIO()
        image.save(png,format="PNG",optimize=False)
        if png.tell()>MAX_OUTPUT:
            raise RedactError("Preview exceeds output limit.")
        return png.getvalue(),{"pages":len(sizes),"width":image.width,"height":image.height}
    finally:
        doc.close()


def _validated_rects(rects,sizes):
    if not isinstance(rects,list) or not 1<=len(rects)<=MAX_RECTS:
        raise RedactError("Mark at least one and at most 200 redaction areas.")
    by_page={}
    for rect in rects:
        if not isinstance(rect,list) or len(rect)!=5 or any(type(v) is not int for v in rect):
            raise RedactError("Invalid redaction coordinates.")
        i,x0,y0,x1,y1=rect
        if not 0<=i<len(sizes):
            raise RedactError("Redaction page is outside the document.")
        pw,ph=sizes[i][2:]
        if not (0<=x0<x1<=pw and 0<=y0<y1<=ph and x1-x0>=2 and y1-y0>=2):
            raise RedactError("Redaction rectangle is outside the rendered page or too small.")
        by_page.setdefault(i,[]).append((x0,y0,x1,y1))
    return by_page


def raster_redact(data,rects):
    """Render, overwrite selected pixels, and build a brand-new image-only PDF."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import (NameObject, NumberObject, DictionaryObject,
                               DecodedStreamObject)
    from PIL import ImageDraw

    doc,sizes=_open(data)
    try:
        by_page=_validated_rects(rects,sizes)
        writer=PdfWriter()
        writer.metadata=None
        hashes=[]
        commands=[]
        for i,size in enumerate(sizes):
            image=_render(doc,i,size)
            draw=ImageDraw.Draw(image)
            for x0,y0,x1,y1 in by_page.get(i,[]):
                # Pixel replacement, not a graphics overlay. Include selected end pixel.
                draw.rectangle((x0,y0,x1-1,y1-1),fill=(0,0,0))
            # Validate redacted pixels before embedding; no source bytes are used.
            for x0,y0,x1,y1 in by_page.get(i,[]):
                if image.crop((x0,y0,x1,y1)).getextrema()!=((0,0),(0,0),(0,0)):
                    raise RedactError("Pixel redaction verification failed.")
            pixels=image.tobytes()
            hashes.append(hashlib.sha256(pixels).digest())
            width,height,pw,ph=size
            page=writer.add_blank_page(width=width,height=height)
            stream=DecodedStreamObject()
            stream.set_data(pixels)
            stream.update({
                NameObject("/Type"):NameObject("/XObject"),
                NameObject("/Subtype"):NameObject("/Image"),
                NameObject("/Width"):NumberObject(pw),NameObject("/Height"):NumberObject(ph),
                NameObject("/ColorSpace"):NameObject("/DeviceRGB"),
                NameObject("/BitsPerComponent"):NumberObject(8),
            })
            encoded=stream.flate_encode()
            ref=writer._add_object(encoded)
            page[NameObject("/Resources")]=DictionaryObject({
                NameObject("/XObject"):DictionaryObject({NameObject("/Im0"):ref})
            })
            cmd=f"q {width:.8f} 0 0 {height:.8f} 0 0 cm /Im0 Do Q\n".encode("ascii")
            commands.append(cmd)
            content=DecodedStreamObject();content.set_data(cmd)
            page[NameObject("/Contents")]=writer._add_object(content)
            del image,pixels,stream,encoded
        out=io.BytesIO();writer.write(out)
        result=out.getvalue()
        if len(result)>MAX_OUTPUT:
            raise RedactError("Raster copy is larger than 32 MiB; use a smaller PDF.")
        # Independent reparse: exactly one new image per page, no original text,
        # no annotations/actions/forms/attachments/metadata, lossless pixels.
        read=PdfReader(io.BytesIO(result),strict=True)
        if read.is_encrypted or len(read.pages)!=len(sizes):
            raise RedactError("Output PDF structure verification failed.")
        root=read.root_object
        if set(root.keys())!={"/Type","/Pages"} or "/Info" in read.trailer:
            raise RedactError("Output contains unexpected document structures.")
        for i,page in enumerate(read.pages):
            resources=page["/Resources"]
            if set(resources.keys())!={"/XObject"} or set(resources["/XObject"].keys())!={"/Im0"}:
                raise RedactError("Output page resources verification failed.")
            if page.get_contents().get_data()!=commands[i] or (page.extract_text() or "").strip():
                raise RedactError("Output contains unexpected text or page commands.")
            if set(page.keys())- {"/Type","/Parent","/Resources","/MediaBox","/Contents"}:
                raise RedactError("Output page contains unexpected structures.")
            image=resources["/XObject"]["/Im0"]
            if (image.get("/Subtype")!="/Image" or int(image["/Width"])!=sizes[i][2]
                    or int(image["/Height"])!=sizes[i][3]
                    or hashlib.sha256(image.get_data()).digest()!=hashes[i]):
                raise RedactError("Output pixel integrity verification failed.")
        return result,{"pages":len(sizes),"rectangles":len(rects),
                       "sha256":hashlib.sha256(result).hexdigest()}
    finally:
        doc.close()


def _worker(data,mode,params,pipe):
    logging.disable(logging.CRITICAL)
    try:
        try:
            import resource
            hard=resource.getrlimit(resource.RLIMIT_AS)[1]
            cap=WORKER_MEMORY if hard==resource.RLIM_INFINITY else min(WORKER_MEMORY,hard)
            resource.setrlimit(resource.RLIMIT_AS,(cap,hard))
        except (ImportError,OSError,ValueError,AttributeError):
            pass
        with open(os.devnull,"w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            try:
                if mode=="preview":
                    content,meta=preview_page(data,params)
                else:
                    content,meta=raster_redact(data,params)
                result=(content,meta,None)
            except RedactError as exc:
                result=(None,None,str(exc))
            except Exception:
                result=(None,None,"PDF rendering or verification failed; no copy produced.")
        try:
            pipe.send(result)
        except (BrokenPipeError,OSError):
            pass
    finally:
        pipe.close()


def run_redaction(data,mode,params):
    ctx=mp.get_context("spawn")
    recv,send=ctx.Pipe(duplex=False)
    worker=ctx.Process(target=_worker,args=(data,mode,params,send),daemon=True)
    started=False
    try:
        worker.start();started=True;send.close()
        if recv.poll(PREVIEW_TIMEOUT if mode=="preview" else REDACT_TIMEOUT):
            content,meta,error=recv.recv()
            if error:
                raise RedactError(error)
            return content,meta
        raise RedactError("PDF worker exceeded time limit; no copy produced.")
    except (OSError,EOFError,RuntimeError,ValueError) as exc:
        raise RedactError("PDF worker could not complete.") from exc
    finally:
        recv.close();send.close()
        if started:
            worker.join(timeout=.25)
            if worker.is_alive():
                worker.terminate();worker.join(timeout=1)
            if worker.is_alive():
                worker.kill();worker.join(timeout=1)
            if not worker.is_alive():
                worker.close()
