"""Export each slide to PNG using local Microsoft PowerPoint (COM).

Usage: .venv/Scripts/python.exe presentation/render_slides.py
Outputs to presentation/render_check/slide_NN.png and a contact sheet.
"""
from pathlib import Path

import win32com.client
from PIL import Image, ImageDraw

PRES = Path(__file__).resolve().parent
PPTX = PRES / "SevaTrack_AI_Final_Presentation.pptx"
OUT = PRES / "render_check"
OUT.mkdir(exist_ok=True)

app = win32com.client.Dispatch("PowerPoint.Application")
presentation = app.Presentations.Open(str(PPTX), WithWindow=False)
try:
    for i, slide in enumerate(presentation.Slides, start=1):
        slide.Export(str(OUT / f"slide_{i:02d}.png"), "PNG", 1600, 900)
    print(f"exported {presentation.Slides.Count} slides to {OUT}")
    thumb_w, thumb_h, gap, label_h, columns = 500, 281, 16, 28, 3
    rows = (presentation.Slides.Count + columns - 1) // columns
    sheet = Image.new("RGB", (columns * thumb_w + (columns + 1) * gap,
                              rows * (thumb_h + label_h) + (rows + 1) * gap), "#111827")
    draw = ImageDraw.Draw(sheet)
    for i in range(1, presentation.Slides.Count + 1):
        slide_image = Image.open(OUT / f"slide_{i:02d}.png").convert("RGB")
        slide_image.thumbnail((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        column, row = (i - 1) % columns, (i - 1) // columns
        x = gap + column * (thumb_w + gap)
        y = gap + row * (thumb_h + label_h + gap)
        sheet.paste(slide_image, (x, y))
        draw.text((x, y + thumb_h + 6), f"Slide {i:02d}", fill="white")
    sheet.save(OUT / "contact_sheet.png")
    print(f"saved contact sheet to {OUT / 'contact_sheet.png'}")
finally:
    presentation.Close()
    app.Quit()
