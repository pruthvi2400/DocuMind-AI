"""Build the bundled guide using the same PDF library as the API."""
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


writer = PdfWriter()
for number, (heading, lines) in enumerate([
    ("Uploading documents", [
        "The maximum upload size is 10 MiB per PDF.",
        "Upload text-based PDF files from the Library panel.",
        "Scanned pages need optical character recognition before upload.",
        "Password-protected PDFs are unsupported.",
        "Blank pages retain their original place in the page numbering.",
        "Each question searches only the selected document.",
    ]),
    ("Local search and privacy", [
        "MiniLM converts text into vectors for semantic search.",
        "ChromaDB stores the text and vectors in a local database.",
        "Local mode uses Qwen and keeps document processing on this PC.",
        "Gemini mode sends the question and retrieved text to Google.",
        "A failed cloud request falls back to local processing.",
        "Removing a document from the library leaves the original file intact.",
    ]),
], 1):
    page = writer.add_blank_page(width=612, height=792)
    def font(name):
        return DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/" + name)})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): font("Helvetica"),
            NameObject("/F2"): font("Helvetica-Bold"),
        })
    })
    commands = [
        "0.05 0.37 0.32 rg 50 710 512 3 re f",
        f"BT /F2 11 Tf 50 730 Td (DOCUMIND AI    /    QUICK GUIDE                                     0{number}   /   02) Tj ET",
        f"BT /F2 26 Tf 50 630 Td ({heading}) Tj ET",
        "0.12 0.18 0.16 rg",
    ]
    for i, line in enumerate(lines):
        commands.append(f"BT /F1 14 Tf 50 {564-i*47} Td ({line}) Tj ET")
    stream = DecodedStreamObject()
    stream.set_data("\n".join(commands).encode())
    page[NameObject("/Contents")] = writer._add_object(stream)

target = Path(__file__).resolve().parents[2] / "frontend" / "public" / "Quick guide.pdf"
target.parent.mkdir(exist_ok=True)
writer.write(str(target))
