"""Native editable PPTX rendering, with optional real LibreOffice preview."""
from __future__ import annotations

import re
from pathlib import Path
import shutil
import subprocess
import tempfile

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt


def color(hex_value: str):
    return RGBColor.from_string(hex_value.lstrip("#"))


def safe_theme(plan: dict) -> dict:
    supplied = plan.get("theme", {})
    def valid(name, default):
        value = supplied.get(name, default)
        return value if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else default
    background = valid("background", "#F7F6F2")
    rgb = tuple(int(background[i:i+2], 16) for i in (1, 3, 5))
    if sum(rgb) / 3 < 225:
        background = "#F7F6F2"
    accent = valid("accent", "#326659")
    if sum(int(accent[i:i+2], 16) for i in (1, 3, 5)) / 3 > 160:
        accent = "#326659"
    return {"accent": accent, "background": background, "ink": "#172522", "muted": "#56635E"}


def render_deck(plan: dict, output: Path, *, separate_notes: bool = False) -> Path:
    p = Presentation()
    p.slide_width, p.slide_height = Inches(13.333333), Inches(7.5)
    theme = safe_theme(plan)
    def textbox(slide, text, x, y, w, h, size=22, bold=False, fill=None):
        shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = shape.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(.04)
        tf.margin_top = tf.margin_bottom = Inches(.02)
        for index, line in enumerate(str(text).split("\n")):
            paragraph = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
            paragraph.text = line
            paragraph.font.name = "Microsoft YaHei"
            paragraph.font.size = Pt(size)
            paragraph.font.bold = bold
            paragraph.font.color.rgb = color(fill or theme["ink"])
            paragraph.space_after = Pt(12)
        return shape
    def box(slide, x, y, w, h, fill="#FFFFFF", geometry=MSO_SHAPE.ROUNDED_RECTANGLE):
        shape = slide.shapes.add_shape(geometry, Inches(x), Inches(y), Inches(w), Inches(h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = color(fill)
        shape.line.fill.background()
        return shape
    markdown_notes = []
    for number, item in enumerate(plan["slides"], 1):
        slide = p.slides.add_slide(p.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = color(theme["background"])
        textbox(slide, item.get("role", item["kind"]).replace("_", " "), .55, .28, 11, .25, 11, True, theme["accent"])
        cover = item["kind"] == "cover"
        textbox(slide, item["title"], .6, 1.3 if cover else .75, 11.9, 2 if cover else .95, 36 if cover else 28, True)
        bullets = item.get("bullets", [])
        layout = item.get("layout", "text")
        top = 2.05
        if cover:
            textbox(slide, "\n".join(bullets), .65, 3.8, 11.5, 1.7, 22, fill=theme["accent"])
        elif item["kind"] == "resources":
            for row, link in enumerate(item.get("links", [])[:6]):
                text = textbox(slide, f"{link['label']}\n{link['url']}", .7, top + row * .68, 11.7, .64, 18, fill=theme["accent"])
                for paragraph in text.text_frame.paragraphs:
                    for run in paragraph.runs:
                        run.hyperlink.address = link["url"]
            if not item.get("links"):
                textbox(slide, "\n".join(bullets), .7, top, 11.6, 3, 22)
        elif layout == "text":
            for row, bullet in enumerate(bullets):
                box(slide, .7, top + row * 1.04, .06, .64, theme["accent"], MSO_SHAPE.RECTANGLE)
                textbox(slide, bullet, .98, top + row * 1.04, 11.2, .9, 24)
        elif layout == "metrics":
            metrics = item.get("metrics", [])
            width = 11.6 / max(1, len(metrics))
            for row, metric in enumerate(metrics):
                x = .7 + row * width
                box(slide, x, top + .25, width - .2, 2.4)
                textbox(slide, metric["value"], x + .18, top + .75, width - .55, .8, 34, True, theme["accent"])
                textbox(slide, metric["label"] + " " + metric.get("unit", ""), x + .18, top + 1.65, width - .55, .9, 18)
            textbox(slide, "\n".join(bullets), .7, 5.2, 11.7, 1, 18)
        elif layout == "flow":
            flow = item.get("flow", [])
            width = 11.8 / max(1, len(flow))
            for row, stage in enumerate(flow):
                x = .65 + row * width
                box(slide, x, 2.7, width - .35, 1.7)
                textbox(slide, stage, x + .12, 2.95, width - .6, 1.2, 20, True)
                if row < len(flow) - 1:
                    box(slide, x + width - .28, 3.3, .23, .35, theme["accent"], MSO_SHAPE.CHEVRON)
            textbox(slide, "\n".join(bullets), .7, 4.9, 11.8, 1.15, 18)
        elif layout == "table":
            data = item["table"]
            rows = [data["headers"], *data["rows"]]
            table = slide.shapes.add_table(len(rows), len(rows[0]), Inches(.7), Inches(top), Inches(11.9), Inches(3.7)).table
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    cell = table.cell(r, c)
                    cell.text = str(value)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = color(theme["accent"] if r == 0 else "#FFFFFF")
                    for paragraph in cell.text_frame.paragraphs:
                        paragraph.font.name = "Microsoft YaHei"
                        paragraph.font.size = Pt(16 if len(row) > 4 else 18)
                        paragraph.font.bold = r == 0
                        paragraph.font.color.rgb = color("#FFFFFF" if r == 0 else theme["ink"])
            textbox(slide, "\n".join(bullets[:2]), .7, 5.95, 11.7, .55, 17)
        elif layout == "bar":
            spec = item["chart"]
            data = CategoryChartData()
            data.categories = spec["categories"]
            for series in spec["series"]:
                data.add_series(series["name"], series["values"])
            chart = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(.7), Inches(top), Inches(11.8), Inches(3.85), data).chart
            chart.has_legend = len(spec["series"]) > 1
            if chart.has_legend:
                chart.legend.position = XL_LEGEND_POSITION.BOTTOM
            chart.category_axis.tick_labels.font.size = Pt(16)
            chart.value_axis.tick_labels.font.size = Pt(14)
            chart.plots[0].has_data_labels = True
            chart.plots[0].data_labels.font.size = Pt(14)
            textbox(slide, spec.get("unit", "") + "  " + " / ".join(bullets[:2]), .7, 6.0, 11.7, .5, 17)
        elif layout == "figure":
            from PIL import Image
            image_path = output / item["_asset"]
            with Image.open(image_path) as image:
                width, height = image.size
            scale = min(8.2 / width, 4.15 / height)
            w, h = width * scale, height * scale
            slide.shapes.add_picture(str(image_path), Inches(.7 + (8.2-w)/2), Inches(top + (4.15-h)/2), Inches(w), Inches(h))
            textbox(slide, "\n".join(bullets), 9.1, top + .1, 3.35, 3.8, 19)
        if not cover and item.get("limit"):
            textbox(slide, item["limit"], .7, 6.55, 11.8, .35, 12, fill=theme["muted"])
        textbox(slide, item.get("source", ""), .65, 7.12, 11.25, .2, 9, fill=theme["muted"])
        textbox(slide, str(number), 12.1, 7.1, .5, .25, 10, fill=theme["accent"])
        notes = item["speaker_notes"] + "\n\n" + item.get("source", "")
        slide.notes_slide.notes_text_frame.text = notes
        markdown_notes.append(f"## {number}. {item['title']}\n\n{notes}\n")
    target = output / "presentation.pptx"
    p.save(target)
    if separate_notes:
        (output / "speaker_notes.md").write_text("\n".join(markdown_notes), encoding="utf-8")
    return target


def render_previews(pptx: Path, output: Path) -> dict:
    executable = shutil.which("soffice") or shutil.which("libreoffice")
    if not executable:
        return {"status": "unavailable", "reason": "No LibreOffice renderer was found. No preview is fabricated."}
    import pymupdf
    from PIL import Image, ImageDraw
    directory = output / "rendered_preview"
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="paper2ppt-render-") as temporary:
        profile = Path(temporary).as_uri()
        try:
            result = subprocess.run([executable, f"-env:UserInstallation={profile}", "--headless", "--convert-to", "pdf", "--outdir", str(directory), str(pptx)], capture_output=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            return {"status": "failed", "reason": "Preview renderer did not finish. Open the PPTX and inspect all slides."}
    pdf = directory / (pptx.stem + ".pdf")
    if result.returncode or not pdf.is_file():
        return {"status": "failed", "reason": "LibreOffice did not produce a PDF."}
    thumbnails = []
    with pymupdf.open(pdf) as document:
        for index, page in enumerate(document, 1):
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2))
            pixmap.save(directory / f"slide-{index:02d}.png")
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            image.thumbnail((384, 216))
            tile = Image.new("RGB", (384, 240), "white")
            tile.paste(image, (0, 0))
            ImageDraw.Draw(tile).text((8, 220), str(index), fill="black")
            thumbnails.append(tile)
    montage = Image.new("RGB", (1152, ((len(thumbnails)+2)//3)*240), "#eeeeee")
    for index, image in enumerate(thumbnails):
        montage.paste(image, ((index % 3)*384, (index//3)*240))
    montage.save(directory / "overview.png")
    pdf.unlink()
    return {"status": "rendered-review-required", "slides": len(thumbnails), "reason": "Images are rendered, but clipping, legibility and scientific figure integrity still need visual review."}
