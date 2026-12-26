# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf[crypto]==7.4.2", "pdfplumber==0.11.11", "reportlab==5.2.0"]
# ///
"""PDF helper for the aios-pdf skill. Run with: uv run aios_pdf.py <command> --help"""

import argparse
import io
import json
import sys
from pathlib import Path


def fail(message):
    sys.exit(f"aios-pdf: {message}")


def page_numbers(spec, total):
    """'3,1-2' -> [2, 0, 1]: zero-based, in the order written. None means every page."""
    if not spec:
        return list(range(total))
    numbers = []
    for part in spec.split(","):
        first, dash, last = part.strip().partition("-")
        if not first.isdigit() or (dash and not last.isdigit()):
            fail(f"bad page range '{part}': write 1-3,7")
        first, last = int(first), int(last or first)
        if not 1 <= first <= last <= total:
            fail(f"page range '{part}' is outside 1-{total}")
        numbers += range(first - 1, last)
    return numbers


def open_reader(path, password=None):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(password or ""):
            fail(f"{path} is encrypted: pass the right --password")
        len(reader.pages)
        return reader
    except (OSError, PyPdfError) as error:
        fail(f"cannot read {path}: {error}")


def open_plumber(args):
    import pdfplumber

    open_reader(args.input, args.password)  # one place for the unreadable and wrong-password messages
    return pdfplumber.open(args.input, password=args.password or "")


def save(writer, args, inputs):
    output = Path(args.output)
    if any(output.resolve() == Path(source).resolve() for source in inputs):
        fail("the output would overwrite the input")
    if output.exists() and not args.force:
        fail(f"{output} exists: pass --force to replace it")
    buffer = io.BytesIO()
    writer.write(buffer)
    output.write_bytes(buffer.getvalue())
    print(f"{output}: {len(open_reader(output).pages)} pages")


def load_json(path, kind):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        fail(f"cannot read {path}: {error}")
    if not isinstance(data, kind):
        fail(f"{path} must hold a JSON {'object' if kind is dict else 'list'}")
    return data


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str))


def describe_fields(reader):
    kinds = {"/Tx": "text", "/Btn": "button", "/Ch": "choice", "/Sig": "signature"}
    result = {}
    for name, field in (reader.get_fields() or {}).items():
        if field.get("/FT") not in kinds:
            continue  # a parent node that only groups other fields
        options = field.get("/_States_") or field.get("/Opt") or []
        # a choice option is either a string or an [export value, label] pair
        options = [str(o[0] if isinstance(o, list) else o) for o in options]
        value = field.get("/V")
        result[name] = {"type": kinds[field["/FT"]], "value": None if value is None else str(value), "options": options}
    return result


def cmd_info(args):
    from pypdf import PdfReader

    reader = open_reader(args.input, args.password)
    with_text = sum(bool((page.extract_text() or "").strip()) for page in reader.pages)
    total = len(reader.pages)
    show({
        "pages": total,
        "sizes_pt": sorted({f"{float(p.mediabox.width):.0f}x{float(p.mediabox.height):.0f}" for p in reader.pages}),
        "encrypted": PdfReader(args.input).is_encrypted,
        "text": "yes" if with_text == total else "partial" if with_text else "no",
        "form_fields": len(describe_fields(reader)),
        "metadata": {key.lstrip("/"): value for key, value in (reader.metadata or {}).items()},
    })


def cmd_text(args):
    with open_plumber(args) as pdf:
        for number in page_numbers(args.pages, len(pdf.pages)):
            print(f"--- page {number + 1} ---\n{pdf.pages[number].extract_text(layout=args.layout) or ''}")


def cmd_tables(args):
    with open_plumber(args) as pdf:
        wanted = page_numbers(args.pages, len(pdf.pages))
        show([{"page": n + 1, "rows": rows} for n in wanted for rows in pdf.pages[n].extract_tables()])


def cmd_render(args):
    folder = Path(args.out_dir)
    with open_plumber(args) as pdf:
        wanted = page_numbers(args.pages, len(pdf.pages))
        targets = [folder / f"page-{n + 1:03d}.png" for n in wanted]
        taken = [str(t) for t in targets if t.exists()]
        if taken and not args.force:
            fail(f"{taken[0]} exists: pass --force to replace it")
        folder.mkdir(parents=True, exist_ok=True)
        for number, target in zip(wanted, targets):
            pdf.pages[number].to_image(resolution=args.dpi).original.save(target)
            print(target)


def cmd_merge(args):
    from pypdf import PdfWriter

    writer = PdfWriter()
    for source in args.inputs:
        writer.append(open_reader(source, args.password))
    save(writer, args, args.inputs)


def cmd_pages(args):
    from pypdf import PdfWriter

    if args.rotate % 90:
        fail("--rotate takes a multiple of 90")
    reader = open_reader(args.input, args.password)
    writer = PdfWriter()
    for number in page_numbers(args.pages, len(reader.pages)):
        writer.add_page(reader.pages[number]).rotate(args.rotate)
    save(writer, args, [args.input])


def cmd_fields(args):
    show(describe_fields(open_reader(args.input, args.password)))


def cmd_fill(args):
    from pypdf import PdfWriter

    reader = open_reader(args.input, args.password)
    fields, data = describe_fields(reader), load_json(args.data, dict)
    if unknown := sorted(set(data) - set(fields)):
        fail(f"no such field: {', '.join(unknown)}")
    for name, value in data.items():
        field = fields[name]
        if not isinstance(value, str):
            fail(f"{name}: the value must be a string")
        if field["type"] == "signature":
            fail(f"{name} is a signature field: the user signs it")
        if field["options"] and value not in field["options"]:
            fail(f"{name}: '{value}' is not one of {field['options']}")
    writer = PdfWriter(clone_from=reader)
    for page in writer.pages:
        if "/Annots" in page:
            writer.update_page_form_field_values(page, data, auto_regenerate=False)
    save(writer, args, [args.input])


def cmd_stamp(args):
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont
    from reportlab.pdfgen.canvas import Canvas

    font = "Helvetica"
    if args.font:
        try:
            pdfmetrics.registerFont(TTFont("stamp", args.font))
        except (OSError, TTFError) as error:
            fail(f"cannot use font {args.font}: {error}")
        font = "stamp"
    writer = PdfWriter(clone_from=open_reader(args.input, args.password))
    by_page = {}
    for mark in load_json(args.marks, list):
        try:
            number, x, y = int(mark["page"]), float(mark["x"]), float(mark["y"])
            text, size = str(mark["text"]), float(mark.get("size", 11))
        except (KeyError, TypeError, ValueError):
            fail(f"a mark needs page, x, y and text: {mark}")
        if not 1 <= number <= len(writer.pages):
            fail(f"page {number} is outside 1-{len(writer.pages)}")
        if not args.font:
            try:
                text.encode("cp1252")
            except UnicodeEncodeError:
                fail(f"'{text}' needs a font that has its characters: pass --font file.ttf")
        by_page.setdefault(number - 1, []).append((x, y, text, size))
    for number, marks in by_page.items():
        page = writer.pages[number]
        if page.rotation:
            page.transfer_rotation_to_content()  # so x and y match what render shows
        box = page.cropbox
        width, height = float(box.width), float(box.height)
        for x, y, text, _ in marks:
            if not (0 <= x <= width and 0 <= y <= height):
                fail(f"'{text}' at {x:g},{y:g} is off page {number + 1} ({width:g}x{height:g})")
        buffer = io.BytesIO()
        canvas = Canvas(buffer, pagesize=(float(box.right), float(box.top)))
        for x, y, text, size in marks:
            canvas.setFont(font, size)
            canvas.drawString(float(box.left) + x, float(box.top) - y, text)
        canvas.save()
        page.merge_page(PdfReader(buffer).pages[0])
    save(writer, args, [args.input])


def main(argv=None):
    parser = argparse.ArgumentParser(prog="aios_pdf.py", description="Read, combine, fill and stamp PDF files.")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, run, summary, output=False):
        sub = commands.add_parser(name, help=summary, description=summary)
        sub.set_defaults(run=run)
        sub.add_argument("--password", help="password of an encrypted input")
        if output:
            sub.add_argument("-o", "--output", required=True)
            sub.add_argument("--force", action="store_true", help="replace an existing output")
        return sub

    command("info", cmd_info, "pages, sizes, encryption, text and form facts as JSON").add_argument("input")
    sub = command("text", cmd_text, "text of each page")
    sub.add_argument("input")
    sub.add_argument("--pages")
    sub.add_argument("--layout", action="store_true", help="keep the visual columns")
    sub = command("tables", cmd_tables, "ruled tables as JSON")
    sub.add_argument("input")
    sub.add_argument("--pages")
    sub = command("render", cmd_render, "one PNG per page")
    sub.add_argument("input")
    sub.add_argument("out_dir")
    sub.add_argument("--pages")
    sub.add_argument("--dpi", type=int, default=150)
    sub.add_argument("--force", action="store_true", help="replace existing images")
    command("merge", cmd_merge, "join files in the order given", True).add_argument("inputs", nargs="+")
    sub = command("pages", cmd_pages, "extract, reorder or rotate pages", True)
    sub.add_argument("input")
    sub.add_argument("pages", help="for example 3,1-2")
    sub.add_argument("--rotate", type=int, default=0, help="degrees clockwise")
    command("fields", cmd_fields, "form fields as JSON").add_argument("input")
    sub = command("fill", cmd_fill, "fill form fields from a JSON object", True)
    sub.add_argument("input")
    sub.add_argument("data")
    sub = command("stamp", cmd_stamp, "write text at positions, measured from the top left in points", True)
    sub.add_argument("input")
    sub.add_argument("marks")
    sub.add_argument("--font", help="a .ttf file, for text outside Western European")
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
