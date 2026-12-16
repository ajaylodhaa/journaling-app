from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph


ROOT = Path(r"C:\Users\DELL\OneDrive\Desktop\ai-journaling-app")
ASSETS = ROOT / "report_assets"
SOURCE = ROOT / "Mindful_Journal_Project_Report_Ajay_Lodha.docx"
OUTPUT = ROOT / "Mindful_Journal_Project_Report_Ajay_Lodha_Enhanced.docx"


def shade_cell(cell, fill):
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def set_cell_margins(cell, top=70, start=90, bottom=70, end=90):
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for edge, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def add_field(run, field_name):
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = f" {field_name} "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, separate, text, end))


def insert_after(paragraph, text, style=None):
    element = OxmlElement("w:p")
    paragraph._p.addnext(element)
    new_paragraph = Paragraph(element, paragraph._parent)
    if style:
        new_paragraph.style = style
    new_paragraph.add_run(text)
    return new_paragraph


def format_body(paragraph, size=10, after=5):
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = 1.08
    for run in paragraph.runs:
        run.font.name = "Cambria"
        run.font.size = Pt(size)


def add_body(doc, text, size=10, after=5):
    paragraph = doc.add_paragraph(text)
    format_body(paragraph, size, after)
    return paragraph


def add_heading(doc, text, level=1):
    paragraph = doc.add_paragraph(text, style=f"Heading {level}")
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(7)
    return paragraph


def add_caption(doc, text):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(7)
    run = paragraph.add_run(text)
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(83, 96, 114)
    return paragraph


def add_image(doc, name, width=6.55):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.add_run().add_picture(str(ASSETS / name), width=Inches(width))
    return paragraph


def add_table(doc, headers, rows, widths, font_size=8.5):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = False
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.text = header
        shade_cell(cell, "1B2F4C")
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = value
            cells[index].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if len(table.rows) % 2 == 0:
                shade_cell(cells[index], "F1F5F9")
    for row in table.rows:
        for index, cell in enumerate(row.cells):
            cell.width = Inches(widths[index])
            set_cell_margins(cell)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(1)
                paragraph.paragraph_format.line_spacing = 1.0
                for run in paragraph.runs:
                    run.font.name = "Cambria"
                    run.font.size = Pt(font_size)
                    if row is table.rows[0]:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def add_visual_appendix(doc):
    doc.add_page_break()

    add_heading(doc, "SUPPLEMENTARY VISUAL APPENDIX")
    add_heading(doc, "A. System architecture at a glance", level=2)
    add_body(
        doc,
        "The diagram follows a typical journal request from the browser to the Flask application and SQLite database. "
        "Flask validates the request, applies account ownership rules, and returns a rendered page or export. "
        "Voice recognition and theme storage are browser capabilities rather than database services.",
        size=10,
    )
    add_image(doc, "architecture.png")
    add_caption(doc, "Figure 3. Browser, Flask, and SQLite request/data flow.")
    add_table(
        doc,
        ["Component", "Responsibility in this project"],
        [
            ("Browser", "Renders pages; handles responsive interactions, voice input when supported, and local theme preference."),
            ("Flask application", "Routes requests, validates forms, checks sessions/CSRF, calculates mood, and scopes entry access."),
            ("SQLite database", "Persists users, journal entries, and prompt records in relational tables."),
            ("Response path", "Returns Jinja-rendered HTML or account-scoped export data to the signed-in browser."),
        ],
        [1.55, 4.95],
        8.5,
    )
    add_body(
        doc,
        "No external sentiment-analysis API is used by the current mood-classification path.",
        size=9.5,
    )

    doc.add_page_break()
    add_heading(doc, "B. Sentiment scoring and mood labels", level=2)
    add_body(
        doc,
        "TextBlob returns a polarity value in the range from -1.0 to +1.0. The application maps that value to one of "
        "three labels using fixed cutoffs. The graph below visualizes the decision bands only; it is not a chart of real "
        "journal entries or a clinical measurement.",
        size=10,
    )
    add_image(doc, "sentiment_thresholds.png")
    add_caption(doc, "Figure 4. Conceptual polarity scale and the application's decision thresholds.")
    add_table(
        doc,
        ["Polarity condition", "Stored mood", "Interpretation"],
        [
            ("score < -0.1", "Negative", "Below the negative cutoff."),
            ("-0.1 <= score <= +0.1", "Neutral", "Includes both exact cutoff values."),
            ("score > +0.1", "Positive", "Above the positive cutoff."),
        ],
        [1.9, 1.25, 3.35],
        8.5,
    )
    add_body(
        doc,
        "The label is a lightweight reflection aid. Polarity can miss sarcasm, context, negation, mixed feelings, and "
        "domain-specific language. Users should not treat the output as diagnosis or professional mental-health advice.",
        size=9.5,
    )

    doc.add_page_break()
    add_heading(doc, "C. Relational data model", level=2)
    add_body(
        doc,
        "The main SQLite schema contains three entities. The user-to-entry relationship enforces account ownership at "
        "the application-query level and is also represented by the entries.user_id foreign key.",
        size=10,
    )
    add_table(
        doc,
        ["Entity", "Purpose", "Key fields and relationship"],
        [
            ("users", "Account identity and authentication.", "id (primary key), username (unique), password_hash, created_at."),
            (
                "entries",
                "Journal content, mood, tags, timestamps, and soft-delete state.",
                "id (primary key), user_id (foreign key to users.id), title, text, mood, tags, created_at, updated_at, is_deleted, deleted_at.",
            ),
            ("prompts", "Shared prompt-of-the-day content.", "id (primary key), text, category, is_active."),
        ],
        [1.0, 2.1, 3.4],
        8.2,
    )
    add_heading(doc, "Data handling notes", level=3)
    add_body(
        doc,
        "Entry tags are serialized as JSON text in the entries.tags column rather than stored in a separate normalized "
        "tag table. Soft deletion updates is_deleted and deleted_at; it hides an entry from normal listings but does not "
        "physically erase its row. The prompts table is seeded with English prompts and is not linked to a user record.",
        size=10,
    )
    add_table(
        doc,
        ["Design choice", "Effect"],
        [
            ("User id on each entry", "Supports user-scoped reads, edits, exports, and deletion."),
            ("Soft-delete flags", "Allows normal views to omit deleted entries while retaining the record."),
            ("JSON tag text", "Keeps the schema small; complex tag analytics would benefit from normalization."),
        ],
        [2.0, 4.5],
        8.5,
    )

    doc.add_page_break()
    add_heading(doc, "D. Code illustration: mood classification", level=2)
    add_body(
        doc,
        "The following code illustration is taken from the project's get_mood function. The application uses strict "
        "greater-than and less-than comparisons, so values exactly equal to either cutoff are classified as Neutral.",
        size=10,
    )
    add_image(doc, "code_mood.png")
    add_caption(doc, "Figure 5. Source-code illustration of the TextBlob polarity-to-label mapping.")
    add_table(
        doc,
        ["Processing step", "Implementation behavior"],
        [
            ("Score", "TextBlob(text).sentiment.polarity returns a polarity score."),
            ("Positive branch", "A score strictly greater than 0.1 returns Positive."),
            ("Negative branch", "A score strictly below -0.1 returns Negative."),
            ("Default branch", "All remaining scores return Neutral."),
        ],
        [1.65, 4.85],
        8.5,
    )
    add_body(
        doc,
        "When a journal entry is created without a submitted mood, the route calls get_mood(text) before inserting the "
        "entry. Editing an entry recalculates mood from the revised text.",
        size=9.5,
    )

    doc.add_page_break()
    add_heading(doc, "E. Code illustration: account-scoped soft deletion", level=2)
    add_body(
        doc,
        "The delete route validates the CSRF token, finds the requested entry only when it belongs to the current user, "
        "and marks it as deleted. The parameter placeholders keep user-supplied values out of the SQL statement text.",
        size=10,
    )
    add_image(doc, "code_delete.png")
    add_caption(doc, "Figure 6. Source-code illustration of ownership checking and soft deletion.")
    add_table(
        doc,
        ["Control", "Why it matters"],
        [
            ("CSRF token check", "Rejects a state-changing form submission without the expected session token."),
            ("Entry id and user id in SELECT", "Prevents the route from selecting another account's entry."),
            ("Parameterized SQL values", "Separates query structure from values supplied by the request/session."),
            ("Soft-delete UPDATE", "Hides the entry from normal views; it does not permanently erase stored text."),
        ],
        [2.05, 4.45],
        8.2,
    )

    doc.add_page_break()
    add_heading(doc, "F. Manual acceptance scenarios", level=2)
    add_body(
        doc,
        "These scenarios translate the main requirements into observable checks. They are an acceptance checklist, "
        "not a claim that automated tests were run. The repository currently does not include a dedicated automated "
        "test suite.",
        size=10,
    )
    add_table(
        doc,
        ["ID", "Scenario", "Expected outcome"],
        [
            ("A-01", "Submit an entry with blank body text.", "Entry is not saved; user receives a validation message."),
            ("A-02", "Save an entry without a supplied mood.", "The server calculates and stores one of the three mood labels."),
            ("A-03", "Search using a title/body fragment and a mood filter.", "Only matching, non-deleted entries for the signed-in user appear."),
            ("A-04", "Request another user's entry id while signed in.", "The entry is not displayed or changed; the route reports it as unavailable."),
            ("A-05", "Delete an owned entry using its valid form.", "The entry is marked deleted and disappears from normal journal results."),
            ("A-06", "Export entries as JSON and CSV.", "The download contains only the current user's non-deleted entries."),
            ("A-07", "Change theme and reload the page.", "The selected palette remains active in that browser profile."),
            ("A-08", "Use voice input in a supported browser and deny microphone access.", "Transcript is inserted when supported; permission errors are announced."),
        ],
        [0.55, 2.7, 3.25],
        8.0,
    )
    add_heading(doc, "Verification record", level=3)
    add_body(
        doc,
        "Execution status for this report revision: not run. Record the browser, environment, date, actual result, and "
        "pass/fail status when these checks are carried out as part of project evaluation.",
        size=9.5,
    )


def main():
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    for asset in ("architecture.png", "sentiment_thresholds.png", "code_mood.png", "code_delete.png"):
        if not (ASSETS / asset).is_file():
            raise FileNotFoundError(ASSETS / asset)

    doc = Document(SOURCE)
    paragraphs = doc.paragraphs

    # Replace the earlier note that the report contains descriptions instead of visual assets.
    paragraphs[52].text = (
        "Supplementary visual appendices include an architecture diagram, a conceptual sentiment threshold graph, "
        "database and acceptance tables, and code illustrations generated from the current application source."
    )

    list_items = [
        "Figure 3. Browser, Flask, and SQLite request/data flow — Page 31",
        "Figure 4. Conceptual sentiment polarity threshold graph — Page 32",
        "Figure 5. TextBlob mood-classification code illustration — Page 34",
        "Figure 6. Account-scoped soft-delete code illustration — Page 35",
        "Table 4. Architecture components — Page 31",
        "Table 5. Sentiment decision thresholds — Page 32",
        "Table 6. Core database entities — Page 33",
        "Table 7. Data-handling design choices — Page 33",
        "Table 8. Security controls in the delete flow — Page 35",
        "Table 9. Manual acceptance scenarios — Page 36",
    ]
    marker = paragraphs[57]
    for item in list_items:
        marker = insert_after(marker, item, "List Bullet")

    contents_marker = next(p for p in doc.paragraphs if p.text.startswith("22. Future Work and Conclusion"))
    new_contents = insert_after(
        contents_marker,
        "Supplementary Visual Appendix\t31–36",
        "Normal",
    )
    format_body(new_contents, 10, 2)

    footer = doc.sections[0].footer.paragraphs[0]
    footer.clear()
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = footer.add_run("Ajay Lodha  |  Roll No. 400001  |  Page ")
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(85, 96, 110)
    add_field(footer.add_run(), "PAGE")
    run = footer.add_run(" of ")
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(85, 96, 110)
    add_field(footer.add_run(), "NUMPAGES")

    add_visual_appendix(doc)
    doc.save(OUTPUT)
    print(OUTPUT)
    print(f"bytes={OUTPUT.stat().st_size}")


if __name__ == "__main__":
    main()
