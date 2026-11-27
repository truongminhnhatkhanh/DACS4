"""
buildDacs4Report.py
Tạo báo cáo Đồ án Cơ sở 4 (VKU) chuẩn học thuật tại:
    d:\\DACS4\\docs\\BAO_CAO_DACS4_24ITE047_24ITE034.docx
Kế thừa định dạng trang bìa, logo VKU, lề trang và style từ mẫu DACS2 gốc
mà KHÔNG làm thay đổi tệp mẫu gốc.
"""

import os
import re
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE_DIR = Path(r"d:\DACS4")
TEMPLATE_PATH = BASE_DIR / "docs" / "BAO CAO DACS2 24ITE034-24ITB166 ( Hoàn thành).docx"
OUTPUT_PATH = BASE_DIR / "docs" / "BAO_CAO_DACS4_24ITE047_24ITE034.docx"
DIAGRAMS_DIR = BASE_DIR / "docs" / "rendered_diagrams"
SCREENSHOTS_DIR = BASE_DIR / "docs" / "app_screenshots"

TOPIC_TITLE = (
    "HỆ THỐNG CHIA SẺ TÂM SỰ ẨN DANH HỖ TRỢ GIẢI TỎA TÂM LÝ "
    "ỨNG DỤNG MÔ HÌNH HYBRID P2P VÀ AI KIỂM DUYỆT NỘI DUNG"
)


def set_run_font(run, size_pt=13, bold=None, italic=None, color_rgb=None):
    run.font.name = "Times New Roman"
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    rFonts.set(qn("w:cs"), "Times New Roman")
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color_rgb is not None:
        run.font.color.rgb = RGBColor(*color_rgb)


def replace_paragraph_text(p, text, size_pt=None, bold=None, italic=None, align=None):
    pPr = p._element.find(qn("w:pPr"))
    for child in list(p._element):
        if child is not pPr:
            p._element.remove(child)
    run = p.add_run(text)
    set_run_font(run, size_pt=size_pt, bold=bold, italic=italic, color_rgb=(0, 0, 0))
    if align is not None:
        p.alignment = align
    return p


def add_page_number_to_footer(section, num_format="decimal", start_at=None):
    footer = section.footer
    footer.is_linked_to_previous = False
    for p in list(footer.paragraphs):
        p._element.getparent().remove(p._element)
    p = footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    r1 = p.add_run()
    set_run_font(r1, size_pt=12)
    r1._element.append(fld_begin)
    r2 = p.add_run()
    set_run_font(r2, size_pt=12)
    r2._element.append(instr)
    r3 = p.add_run()
    set_run_font(r3, size_pt=12)
    r3._element.append(fld_sep)
    r4 = p.add_run("1")
    set_run_font(r4, size_pt=12)
    r5 = p.add_run()
    set_run_font(r5, size_pt=12)
    r5._element.append(fld_end)

    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        sectPr.append(pgNumType)
    pgNumType.set(qn("w:fmt"), num_format)
    if start_at is not None:
        pgNumType.set(qn("w:start"), str(start_at))


def set_cell_shading(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def style_table_academic(table, col_widths=None, header_bg="D9E2F3"):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="44546A"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="44546A"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="8EAADB"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="8EAADB"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="8EAADB"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="8EAADB"/>'
        "</w:tblBorders>"
    )
    existing_borders = tblPr.find(qn("w:tblBorders"))
    if existing_borders is not None:
        tblPr.remove(existing_borders)
    tblPr.append(borders)

    for r_idx, row in enumerate(table.rows):
        for c_idx, cell in enumerate(row.cells):
            if col_widths and c_idx < len(col_widths):
                cell.width = Inches(col_widths[c_idx])
            if r_idx == 0 and header_bg:
                set_cell_shading(cell, header_bg)
            for p in cell.paragraphs:
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.line_spacing = 1.15
                for r in p.runs:
                    set_run_font(
                        r,
                        size_pt=11.5 if r_idx > 0 else 12,
                        bold=(r_idx == 0) if r.bold is None else r.bold,
                        color_rgb=(0, 0, 0),
                    )


def update_cover_and_eval(doc):
    # Outer Cover: P000..P030
    replace_paragraph_text(doc.paragraphs[7], "ĐỒ ÁN CƠ SỞ 4", size_pt=18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph_text(doc.paragraphs[9], TOPIC_TITLE, size_pt=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    # Remove extra blank spacer lines so cover fits 1 page cleanly
    for idx in [11, 12, 13, 25, 26, 27, 28, 29]:
        doc.paragraphs[idx]._element.getparent().remove(doc.paragraphs[idx]._element) if False else None

    # Update student and advisor lines (search by index before removal)
    replace_paragraph_text(doc.paragraphs[15], "\tSinh viên thực hiện: \tTrương Minh Nhật Khánh – 24ITE047 (Trưởng nhóm)", size_pt=13.5)
    replace_paragraph_text(doc.paragraphs[16], "\t\tLê Thị Hồng Hạnh – 24ITE034 (Thành viên)", size_pt=13.5)
    replace_paragraph_text(doc.paragraphs[17], "\tGiảng viên hướng dẫn: \tTS. Lý Quỳnh Trân", size_pt=13.5)
    replace_paragraph_text(doc.paragraphs[30], "Đà Nẵng, tháng 12 năm 2026", size_pt=13, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    # Inner Cover: P031..P060
    replace_paragraph_text(doc.paragraphs[38], "ĐỒ ÁN CƠ SỞ 4", size_pt=18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph_text(doc.paragraphs[40], TOPIC_TITLE, size_pt=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph_text(doc.paragraphs[47], "\tSinh viên thực hiện: \tTrương Minh Nhật Khánh – 24ITE047 (Trưởng nhóm)", size_pt=13.5)
    replace_paragraph_text(doc.paragraphs[48], "\t\tLê Thị Hồng Hạnh – 24ITE034 (Thành viên)", size_pt=13.5)
    replace_paragraph_text(doc.paragraphs[49], "\tGiảng viên hướng dẫn: \tTS. Lý Quỳnh Trân", size_pt=13.5)
    replace_paragraph_text(doc.paragraphs[60], "Đà Nẵng, tháng 12 năm 2026", size_pt=13, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    # Trim 3 blank spacer lines in outer & inner cover to ensure 3-line title never pushes date to next page
    for idx in sorted([12, 13, 27, 28, 43, 44, 57, 58], reverse=True):
        el = doc.paragraphs[idx]._element
        el.getparent().remove(el)


class ReportBuilder:
    def __init__(self, doc):
        self.doc = doc
        self.figures = []
        self.tables_meta = []
        self.toc_entries = []

    def add_h1(self, title, page_break=True):
        if page_break:
            p_brk = self.doc.add_paragraph()
            p_brk.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
        p = self.doc.add_paragraph(style="Heading 1")
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(8)
        r = p.add_run(title)
        set_run_font(r, size_pt=15, bold=True, color_rgb=(0, 0, 0))
        self.toc_entries.append((1, title))
        return p

    def add_h2(self, title):
        p = self.doc.add_paragraph(style="Heading 2")
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(title)
        set_run_font(r, size_pt=13.5, bold=True, color_rgb=(0, 0, 0))
        self.toc_entries.append((2, title))
        return p

    def add_h3(self, title):
        p = self.doc.add_paragraph(style="Heading 3")
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(title)
        set_run_font(r, size_pt=13, bold=True, italic=False, color_rgb=(0, 0, 0))
        self.toc_entries.append((3, title))
        return p

    def add_body(self, text, bold_prefix=None):
        p = self.doc.add_paragraph(style="Normal")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Inches(0.35)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.3
        if bold_prefix:
            rb = p.add_run(bold_prefix)
            set_run_font(rb, size_pt=13, bold=True, color_rgb=(0, 0, 0))
        r = p.add_run(text)
        set_run_font(r, size_pt=13, bold=False, color_rgb=(0, 0, 0))
        return p

    def add_bullet(self, bold_prefix, text):
        p = self.doc.add_paragraph(style="Normal")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.first_line_indent = Inches(-0.18)
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.25
        rb = p.add_run(f"• {bold_prefix}")
        set_run_font(rb, size_pt=13, bold=True, color_rgb=(0, 0, 0))
        r = p.add_run(text)
        set_run_font(r, size_pt=13, bold=False, color_rgb=(0, 0, 0))
        return p

    def add_code_block(self, code_text, caption=None):
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.cell(0, 0)
        cell.width = Inches(6.2)
        set_cell_shading(cell, "F4F6F9")
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="D0D7DE"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="D0D7DE"/>'
            '<w:left w:val="single" w:sz="12" w:space="0" w:color="2F5597"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="D0D7DE"/>'
            "</w:tblBorders>"
        )
        tbl._tbl.tblPr.append(borders)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(code_text.strip())
        r.font.name = "Consolas"
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(20, 30, 50)
        if caption:
            pc = self.doc.add_paragraph()
            pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pc.paragraph_format.space_before = Pt(2)
            pc.paragraph_format.space_after = Pt(6)
            rc = pc.add_run(caption)
            set_run_font(rc, size_pt=11.5, italic=True, color_rgb=(60, 60, 60))

    def add_figure(self, img_path: Path, caption_title: str, width_in=6.0):
        assert img_path.exists(), f"Missing image: {img_path}"
        idx = len(self.figures) + 1
        full_cap = f"Hình {idx}. {caption_title}"
        self.figures.append(full_cap)

        p_img = self.doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.paragraph_format.keep_with_next = True
        run = p_img.add_run()
        run.add_picture(str(img_path), width=Inches(width_in))

        p_cap = self.doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(2)
        p_cap.paragraph_format.space_after = Pt(8)
        rc = p_cap.add_run(full_cap)
        set_run_font(rc, size_pt=12, italic=True, bold=True, color_rgb=(0, 0, 0))
        return full_cap

    def add_table_with_caption(self, caption_title: str, headers: list, rows: list, col_widths=None):
        idx = len(self.tables_meta) + 1
        full_cap = f"Bảng {idx}. {caption_title}"
        self.tables_meta.append(full_cap)

        p_cap = self.doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(6)
        p_cap.paragraph_format.space_after = Pt(3)
        p_cap.paragraph_format.keep_with_next = True
        rc = p_cap.add_run(full_cap)
        set_run_font(rc, size_pt=12, bold=True, italic=False, color_rgb=(0, 0, 0))

        tbl = self.doc.add_table(rows=len(rows) + 1, cols=len(headers))
        for c_idx, h in enumerate(headers):
            tbl.cell(0, c_idx).text = h
        for r_idx, row_data in enumerate(rows):
            for c_idx, val in enumerate(row_data):
                tbl.cell(r_idx + 1, c_idx).text = val
        style_table_academic(tbl, col_widths=col_widths)

        p_sp = self.doc.add_paragraph()
        p_sp.paragraph_format.space_before = Pt(0)
        p_sp.paragraph_format.space_after = Pt(4)
        return tbl


def clear_elements_between(doc, start_p_idx, end_p_idx=None):
    """Remove body elements from start_p_idx onwards (preserving final sectPr)."""
    body = doc._body._body
    start_el = doc.paragraphs[start_p_idx]._element
    children = list(body)
    start_pos = children.index(start_el)
    for el in children[start_pos:]:
        if el.tag.endswith("}sectPr"):
            continue
        body.remove(el)


def build_front_matter(doc, toc_entries, figures, tables_meta):
    """
    Populate Section 1 (after P074 sectPr and before P219 sectPr):
    MỤC LỤC, DANH MỤC TỪ VIẾT TẮT (+ Table 0), DANH MỤC HÌNH VẼ, DANH MỤC BẢNG BIỂU.
    """
    body = doc._body._body
    # Find the second sectPr paragraph (P219 originally, now shifted by -8 due to 8 removed cover spacers)
    sect_paragraphs = [
        p for p in doc.paragraphs
        if p._element.findall(f".//{qn('w:sectPr')}")
    ]
    assert len(sect_paragraphs) >= 2, f"Expected >=2 sectPr paragraphs, got {len(sect_paragraphs)}"
    sec1_start_p = sect_paragraphs[0]
    sec1_end_p = sect_paragraphs[1]

    children = list(body)
    pos_start = children.index(sec1_start_p._element) + 1
    pos_end = children.index(sec1_end_p._element)
    for el in children[pos_start:pos_end]:
        body.remove(el)

    def insert_p_before_end(text="", style="Normal", size_pt=13, bold=False, italic=False, align=None, left_in=0.0):
        p = sec1_end_p.insert_paragraph_before(text, style=style)
        if align is not None:
            p.alignment = align
        p.paragraph_format.left_indent = Inches(left_in)
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(2)
        for r in p.runs:
            set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color_rgb=(0, 0, 0))
        return p

    # MỤC LỤC
    insert_p_before_end("MỤC LỤC", style="Heading 1", size_pt=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    # Add Word automatic TOC field so MS Word can update exact pages on F9/open, PLUS static clean entries
    p_toc_hint = insert_p_before_end(
        "DANH MỤC TỪ VIẾT TẮT", style="toc 1", size_pt=12.5, bold=True
    )
    insert_p_before_end("DANH MỤC HÌNH VẼ", style="toc 1", size_pt=12.5, bold=True)
    insert_p_before_end("DANH MỤC BẢNG BIỂU", style="toc 1", size_pt=12.5, bold=True)
    for level, title in toc_entries:
        st = f"toc {level}" if level in (1, 2, 3) else "Normal"
        insert_p_before_end(
            title,
            style=st,
            size_pt=12.5 if level == 1 else 12,
            bold=(level == 1),
            left_in=0.0 if level == 1 else (0.25 if level == 2 else 0.5),
        )

    # Page break -> DANH MỤC TỪ VIẾT TẮT
    pb1 = insert_p_before_end("")
    pb1.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
    insert_p_before_end("DANH MỤC TỪ VIẾT TẮT", style="Heading 1", size_pt=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    abbr_rows = [
        ("AI", "Artificial Intelligence", "Trí tuệ nhân tạo"),
        ("API", "Application Programming Interface", "Giao diện lập trình ứng dụng"),
        ("ASGI", "Asynchronous Server Gateway Interface", "Giao diện cổng máy chủ bất đồng bộ cho Python"),
        ("CORS", "Cross-Origin Resource Sharing", "Cơ chế chia sẻ tài nguyên khác nguồn gốc"),
        ("CRUD", "Create, Read, Update, Delete", "Bốn thao tác cơ bản trên dữ liệu"),
        ("CSDL", "Cơ sở dữ liệu", "Hệ thống lưu trữ dữ liệu có cấu trúc"),
        ("DTLS", "Datagram Transport Layer Security", "Bảo mật tầng giao vận cho gói tin datagram (RFC 6347)"),
        ("ERD", "Entity-Relationship Diagram", "Sơ đồ thực thể - liên kết"),
        ("HMAC", "Hash-based Message Authentication Code", "Mã xác thực thông điệp dựa trên hàm băm"),
        ("HTTP/HTTPS", "Hypertext Transfer Protocol (Secure)", "Giao thức truyền tải siêu văn bản (bảo mật TLS)"),
        ("ICE", "Interactive Connectivity Establishment", "Thiết lập kết nối tương tác xuyên NAT (RFC 8445)"),
        ("JWT", "JSON Web Token", "Chuỗi định danh xác thực phi trạng thái (RFC 7519)"),
        ("NAT", "Network Address Translation", "Biên dịch địa chỉ mạng"),
        ("OSI", "Open Systems Interconnection", "Mô hình tham chiếu kết nối các hệ thống mở 7 tầng"),
        ("P2P", "Peer-to-Peer", "Mạng ngang hàng phân tán"),
        ("RBAC", "Role-Based Access Control", "Kiểm soát truy cập dựa trên vai trò"),
        ("REST", "Representational State Transfer", "Kiến trúc chuyển đổi trạng thái đại diện"),
        ("RFC", "Request for Comments", "Tài liệu chuẩn kỹ thuật của IETF"),
        ("SCTP", "Stream Control Transmission Protocol", "Giao thức truyền tải điều khiển luồng (RFC 4960)"),
        ("SDP", "Session Description Protocol", "Giao thức mô tả phiên kết nối đa phương tiện"),
        ("SOA", "Service-Oriented Architecture", "Kiến trúc hướng dịch vụ"),
        ("STUN", "Session Traversal Utilities for NAT", "Tiện ích xuyên NAT cho phiên truyền thông (RFC 5389)"),
        ("TCP/IP", "Transmission Control Protocol / Internet Protocol", "Bộ giao thức điều khiển truyền vận và liên mạng"),
        ("UDP", "User Datagram Protocol", "Giao thức gói dữ liệu người dùng phi kết nối"),
        ("WebRTC", "Web Real-Time Communication", "Chuẩn truyền thông thời gian thực ngang hàng trên trình duyệt"),
        ("WS / WSS", "WebSocket / WebSocket Secure", "Giao thức truyền thông song công toàn phần (RFC 6455)"),
    ]
    tbl0 = doc.add_table(rows=len(abbr_rows) + 1, cols=3)
    tbl0.cell(0, 0).text = "Từ viết tắt"
    tbl0.cell(0, 1).text = "Tên đầy đủ (Tiếng Anh)"
    tbl0.cell(0, 2).text = "Ý nghĩa (Tiếng Việt)"
    for idx, (k, en, vi) in enumerate(abbr_rows, start=1):
        tbl0.cell(idx, 0).text = k
        tbl0.cell(idx, 1).text = en
        tbl0.cell(idx, 2).text = vi
    style_table_academic(tbl0, col_widths=[1.2, 2.5, 2.5])
    # Move tbl0 right before sec1_end_p
    sec1_end_p._element.addprevious(tbl0._tbl)

    # Page break -> DANH MỤC HÌNH VẼ
    pb2 = insert_p_before_end("")
    pb2.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
    insert_p_before_end("DANH MỤC HÌNH VẼ", style="Heading 1", size_pt=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    for fig in figures:
        insert_p_before_end(fig, style="Normal", size_pt=12)

    # Page break -> DANH MỤC BẢNG BIỂU
    pb3 = insert_p_before_end("")
    pb3.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
    insert_p_before_end("DANH MỤC BẢNG BIỂU", style="Heading 1", size_pt=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    insert_p_before_end("Bảng 0. Danh mục các từ viết tắt sử dụng trong báo cáo", style="Normal", size_pt=12)
    for tcap in tables_meta:
        insert_p_before_end(tcap, style="Normal", size_pt=12)


def write_report_body(rb: ReportBuilder):
    # =========================================================================
    # MỞ ĐẦU
    # =========================================================================
    rb.add_h1("MỞ ĐẦU", page_break=False)

    rb.add_h2("1. Giới thiệu")
    rb.add_body(
        "Trong bối cảnh xã hội hiện đại với nhịp sống nhanh, áp lực học tập, thi cử, công việc và các mối quan hệ xã hội ngày càng gia tăng, "
        "nhu cầu tìm kiếm một không gian an toàn để giãi bày cảm xúc, chia sẻ tâm sự và nhận được sự lắng nghe đồng cảm trở nên cấp thiết hơn bao giờ hết. "
        "Tuy nhiên, trên các nền tảng mạng xã hội truyền thống, người dùng thường đối mặt với hai rào cản lớn: thứ nhất là nỗi sợ bị định kiến, phán xét hoặc lộ thông tin định danh cá nhân (PII - Personally Identifiable Information) như họ tên thật, số điện thoại hay thư điện tử; "
        "thứ hai là kiến trúc lưu trữ tập trung (Client-Server truyền thống) khiến toàn bộ nội dung hội thoại riêng tư đều bị ghi lại lâu dài trên cơ sở dữ liệu máy chủ, tiềm ẩn nguy cơ rò rỉ dữ liệu nhạy cảm."
    )
    rb.add_body(
        "Bên cạnh đó, môi trường mạng ẩn danh cũng dễ bị lợi dụng để phát tán ngôn từ thù ghét, bắt nạt trực tuyến, dụ dỗ lừa đảo tài chính hoặc các hành vi xâm hại tâm lý. "
        "Do vậy, việc nghiên cứu và xây dựng một hệ thống mạng phân tán vừa đảm bảo tính riêng tư tuyệt đối cho các cuộc trò chuyện 1-1, vừa có khả năng kiểm duyệt nội dung cộng đồng thông minh và bảo vệ người dùng theo thời gian thực là một bài toán giàu ý nghĩa khoa học lẫn thực tiễn."
    )
    rb.add_body(
        "Xuất phát từ yêu cầu đó, nhóm thực hiện đề tài “Hệ thống chia sẻ tâm sự ẩn danh hỗ trợ giải tỏa tâm lý ứng dụng mô hình Hybrid P2P và AI kiểm duyệt nội dung” (tên hệ thống: Heli). "
        "Hệ thống được kiến trúc trên nền tảng Python FastAPI (ASGI), giao thức báo hiệu thời gian thực WebSocket (RFC 6455) qua Socket.IO, kênh truyền dữ liệu ngang hàng WebRTC RTCDataChannel (SCTP/DTLS/UDP) kết hợp STUN/ICE xuyên NAT, và mô hình Trí tuệ nhân tạo hai tầng (Dual-Tier AI) gồm Google Gemini API cùng bộ máy Heuristic Fallback."
    )

    rb.add_h2("2. Mục tiêu")
    rb.add_body("Đề tài hướng tới các mục tiêu kỹ thuật và ứng dụng cụ thể sau:")
    rb.add_bullet("Thiết kế kiến trúc mạng Hybrid P2P chuẩn mực: ", "Tách biệt hoàn toàn luồng báo hiệu (Signaling qua WebSocket trên máy chủ FastAPI) và luồng truyền dữ liệu chat 1-1 trực tiếp giữa hai trình duyệt qua WebRTC RTCDataChannel, đảm bảo máy chủ không lưu trữ bất kỳ byte tin nhắn riêng tư nào (Zero-Server-Storage).")
    rb.add_bullet("Giải quyết bài toán vượt rào cản NAT/Firewall: ", "Ứng dụng giao thức STUN (RFC 5389) và Trickle ICE (RFC 8445) để khám phá địa chỉ ánh xạ công cộng, đồng thời trang bị cơ chế dự phòng RAM-only Relay (p2p-relay-message) khi gặp Symmetric NAT nghiêm ngặt.")
    rb.add_bullet("Xây dựng cơ chế định danh ẩn danh và bảo mật mạng: ", "Cho phép tham gia không cần Email/SĐT, áp dụng xác thực phi trạng thái JWT (HS256) qua HttpOnly Cookie, băm mật khẩu bcrypt và thuật toán khôi phục tài khoản ẩn danh độ phức tạp hằng số O(1) dựa trên HMAC-SHA256.")
    rb.add_bullet("Tích hợp Dual-Tier AI kiểm duyệt và lá chắn an toàn: ", "Tự động kiểm duyệt bài viết cộng đồng trước khi xuất bản, phát hiện dấu hiệu lừa đảo/thao túng tâm lý trong phiên chat (AI Safety Shield) và gợi ý đường dây nóng hỗ trợ khẩn cấp.")
    rb.add_bullet("Đảm bảo kiểm soát an toàn thời gian thực: ", "Triển khai cơ chế Active Socket Lockout cho phép quản trị viên ngắt tức thời toàn bộ kết nối Socket của tài khoản vi phạm trong thời gian dưới 500 ms.")

    rb.add_h2("3. Đối tượng và phạm vi nghiên cứu")
    rb.add_body(
        "Đối tượng nghiên cứu của đồ án là các giao thức truyền thông mạng hiện đại (HTTP/1.1, WebSocket RFC 6455, WebRTC, SCTP, DTLS, UDP, STUN/ICE), mô hình xử lý bất đồng bộ ASGI trên Python, "
        "kiến trúc hướng dịch vụ (SOA) và kỹ thuật tích hợp mô hình ngôn ngữ lớn (LLM) vào bài toán kiểm duyệt an toàn nội dung tiếng Việt."
    )
    rb.add_body(
        "Phạm vi triển khai của hệ thống Heli bao gồm: (1) Phân hệ Mạng cộng đồng ẩn danh với luồng kiểm duyệt AI tự động; (2) Phân hệ Trò chuyện 1-1 ngang hàng Hybrid P2P qua WebRTC RTCDataChannel kèm công cụ chẩn đoán mạng trực tiếp; "
        "(3) Phân hệ Trợ lý AI Heli và AI Safety Shield; (4) Phân hệ Quản trị hệ thống với cơ chế Active Socket Lockout; và (5) Nhóm tiện ích hỗ trợ tự chăm sóc tinh thần (theo dõi cảm xúc 7 ngày, góc thư giãn 4-7-8) đóng vai trò bổ trợ."
    )

    rb.add_h2("4. Nội dung và kế hoạch thực hiện")
    rb.add_body("Quá trình nghiên cứu, thiết kế, lập trình và kiểm thử hệ thống được phân bổ theo lộ trình 9 tuần làm việc khoa học như trình bày trong Bảng 1.")
    rb.add_table_with_caption(
        "Kế hoạch thực hiện đề tài Đồ án Cơ sở 4 (Hệ thống Heli)",
        ["Giai đoạn", "Nội dung công việc chính", "Sản phẩm đầu ra"],
        [
            ["Tuần 1 - 2", "Khảo sát bài toán, nghiên cứu mô hình Hybrid P2P, WebRTC, STUN/ICE, Socket.IO và chuẩn bảo mật Zero-PII.", "Tài liệu đặc tả yêu cầu, sơ đồ kiến trúc mạng tổng thể."],
            ["Tuần 3 - 4", "Phân tích thiết kế UML (Use Case, Class, Activity, Sequence), thiết kế CSDL 3NF và 3 sơ đồ mạng chuyên sâu.", "Bộ 14 biểu đồ thiết kế (UML, ERD, Network Models)."],
            ["Tuần 5 - 6", "Xây dựng Backend FastAPI ASGI, hệ thống xác thực JWT + HMAC-SHA256 O(1), Dual-Mode DB (MySQL + Local JSON).", "API RESTful hoàn chỉnh và tầng dữ liệu dự phòng."],
            ["Tuần 7", "Triển khai Socket.IO Signaling Broker, WebRTC HeliPeerChat, RAM Relay fallback và Active Socket Lockout.", "Phân hệ Chat P2P 1-1 thời gian thực hoàn chỉnh."],
            ["Tuần 8", "Tích hợp Dual-Tier AI (Google Gemini + Heuristic), AI Safety Shield, Admin Dashboard và Health Monitor.", "Hệ thống Heli đầy đủ chức năng và giao diện Web."],
            ["Tuần 9", "Kiểm thử tự động (73 unit/integration tests, 33 live E2E tests, 2-browser WebRTC P2P), hoàn thiện báo cáo & slide.", "Mã nguồn sạch, bộ test đạt 100%, Báo cáo DACS4 & Slides."],
        ],
        col_widths=[1.1, 3.1, 2.0],
    )

    rb.add_h2("5. Cấu trúc đồ án")
    rb.add_body("Ngoài phần Mở đầu, Kết luận và Tài liệu tham khảo, nội dung chính của báo cáo được tổ chức thành 3 chương:")
    rb.add_bullet("Chương 1. Cơ sở lý thuyết và Mô hình mạng: ", "Trình bày nền tảng lý thuyết về chồng giao thức TCP/IP & OSI, kiến trúc Hybrid P2P, WebRTC DataChannel, WebSocket RFC 6455, kỹ thuật xuyên NAT (STUN/ICE), FastAPI ASGI, bảo mật JWT/HMAC-SHA256 và kiến trúc SOA.")
    rb.add_bullet("Chương 2. Phân tích và Thiết kế hệ thống: ", "Đặc tả yêu cầu chức năng/phi chức năng, phân tích tác nhân, thiết kế kiến trúc mạng phân tán, hệ thống biểu đồ UML (Use Case, Class, Activity, Sequence) và thiết kế cơ sở dữ liệu quan hệ.")
    rb.add_bullet("Chương 3. Triển khai hệ thống và Kiểm thử: ", "Trình bày chi tiết cài đặt mã nguồn Python FastAPI, Signaling Broker, lớp HeliPeerChat phía trình duyệt, giao diện thực tế và kết quả kiểm thử định lượng toàn hệ thống.")

    # =========================================================================
    # CHƯƠNG 1. CƠ SỞ LÝ THUYẾT VÀ MÔ HÌNH MẠNG
    # =========================================================================
    rb.add_h1("Chương 1. CƠ SỞ LÝ THUYẾT VÀ MÔ HÌNH MẠNG")

    rb.add_h2("1.1. Mô hình phân tầng TCP/IP và OSI trong hệ thống mạng phân tán")
    rb.add_body(
        "Mô hình tham chiếu OSI (Open Systems Interconnection) gồm 7 tầng (Vật lý, Liên kết dữ liệu, Mạng, Giao vận, Phiên, Trình diễn, Ứng dụng) và mô hình thực tế TCP/IP gồm 4 tầng (Giao tiếp mạng, Liên mạng, Giao vận, Ứng dụng) là nền tảng cốt lõi để phân tách trách nhiệm trong truyền thông mạng máy tính. "
        "Nguyên lý phân tầng cho phép mỗi tầng cung cấp dịch vụ trừu tượng cho tầng ngay phía trên mà không cần phụ thuộc vào chi tiết cài đặt phần cứng hay giao thức của các tầng dưới. "
        "Khác với các ứng dụng Web CRUD truyền thống chỉ vận hành đơn tuyến trên cặp giao thức HTTP/TCP, hệ thống Heli triển khai đồng thời ba luồng giao tiếp mạng chuyên biệt nhằm tối ưu cả độ tin cậy dữ liệu lẫn độ trễ thời gian thực."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_Net_2_OSI_TCPIP_Protocol_Stack.png",
        "Ánh xạ chồng giao thức TCP/IP và OSI trong hệ thống mạng Heli",
        width_in=6.0,
    )
    rb.add_body(
        "Như minh họa ở Hình 1, tầng Ứng dụng của Heli kết hợp ba giao thức: HTTP/1.1 RESTful API cho các tác vụ quản lý tài nguyên (đăng bài, bình luận, xác thực), "
        "WebSocket (RFC 6455) qua Socket.IO cho luồng báo hiệu và sự kiện điều khiển hai chiều, và WebRTC RTCDataChannel cho luồng tin nhắn tâm sự 1-1. "
        "Ở tầng Giao vận, hai luồng đầu sử dụng TCP (RFC 793) với cơ chế bắt tay ba bước (SYN, SYN-ACK, ACK), đánh số thứ tự (sequence number), xác nhận gói tin (ACK) và điều khiển tắc nghẽn để đảm bảo toàn vẹn dữ liệu trong quá trình xác thực và báo hiệu. "
        "Ngược lại, luồng P2P DataChannel sử dụng UDP kết hợp SCTP (RFC 4960) và lớp bảo mật DTLS (RFC 6347) để loại bỏ chi phí bắt tay nặng nề của TCP ở lớp ngoài cùng, đạt độ trễ thấp nhất mà vẫn đảm bảo tin cậy theo cấu hình ordered: true."
    )
    rb.add_body(
        "Tại tầng Liên mạng (Internet Layer), mọi gói tin đều được đóng gói trong IPv4/IPv6 và chịu sự chi phối của các thiết bị định tuyến biên thực hiện biên dịch địa chỉ mạng (NAT). "
        "Do máy khách thường không sở hữu địa chỉ IP công cộng cố định, tầng Ứng dụng phải phối hợp với các giao thức hỗ trợ ở tầng Giao vận như STUN (qua UDP cổng 19302) để ánh xạ ngược lại địa chỉ công cộng, tạo tiền đề cho việc thiết lập đường truyền ngang hàng."
    )

    rb.add_h2("1.2. Kiến trúc Mạng Ngang hàng Lai (Hybrid P2P)")
    rb.add_body(
        "Trong thiết kế mạng ứng dụng, kiến trúc truyền thông thường được chia thành ba nhóm chính: Client-Server tập trung, P2P thuần (Pure P2P) và P2P lai (Hybrid P2P). "
        "Ở mô hình Client-Server thuần túy, mọi gói tin chat đều phải đi qua máy chủ trung tâm, tạo thành điểm nghẽn cổ chai (bottleneck) và buộc máy chủ phải tiếp cận nội dung riêng tư của người dùng. "
        "Ngược lại, Pure P2P loại bỏ hoàn toàn máy chủ trung tâm nhưng lại bất khả thi trên Internet thực tế vì đa số thiết bị người dùng nằm sau bộ định tuyến NAT (Network Address Translation) và tường lửa (Firewall) sử dụng địa chỉ IP riêng (Private IP), khiến hai nút mạng không thể tự khám phá và định tuyến trực tiếp đến nhau."
    )
    rb.add_table_with_caption(
        "So sánh kiến trúc Client-Server, Pure P2P và Hybrid P2P (Mô hình của Heli)",
        ["Tiêu chí đánh giá", "Client-Server tập trung", "Pure P2P thuần túy", "Hybrid P2P (Hệ thống Heli)"],
        [
            ["Khám phá nút mạng (Discovery)", "Dễ dàng qua DNS/IP cố định của máy chủ.", "Rất khó, cần cơ chế flooding hoặc DHT phức tạp.", "Nhanh chóng qua Signaling Broker trên FastAPI."],
            ["Khả năng vượt NAT/Firewall", "Hoạt động tốt do Server có Public IP.", "Thường thất bại khi hai Peer đều sau NAT.", "Vượt NAT hiệu quả nhờ STUN (RFC 5389) + Trickle ICE."],
            ["Đường đi dữ liệu chat 1-1", "Đi vòng qua Server (Client -> Server -> Client).", "Truyền trực tiếp Peer <-> Peer.", "Truyền trực tiếp Peer <-> Peer qua WebRTC DataChannel."],
            ["Quyền riêng tư (Zero-Server-Storage)", "Thấp: Server đọc và lưu toàn bộ log.", "Cao: Không qua máy chủ trung gian.", "Tuyệt đối: Dữ liệu chỉ tồn tại trên RAM trình duyệt."],
            ["Kiểm soát an toàn & Khóa tài khoản", "Dễ kiểm soát tập trung.", "Không thể can thiệp ngắt kết nối kẻ xấu.", "Kiểm soát hiệu quả qua Active Socket Lockout (< 500 ms)."],
        ],
        col_widths=[1.4, 1.5, 1.5, 1.8],
    )
    rb.add_body(
        "Từ phân tích trong Bảng 2, mô hình Hybrid P2P là lựa chọn tối ưu: máy chủ FastAPI chỉ đóng vai trò môi giới báo hiệu (Signaling Broker) và quản lý danh bạ phiên sẵn sàng lắng nghe; "
        "ngay sau khi bắt tay thành công, kênh truyền dữ liệu ngang hàng được thiết lập thẳng giữa hai máy khách, tách hoàn toàn máy chủ khỏi luồng tin nhắn riêng tư."
    )

    rb.add_h2("1.3. Giao thức WebRTC, WebSocket (RFC 6455) và Kỹ thuật Xuyên NAT")
    rb.add_h3("1.3.1. Kênh truyền dữ liệu WebRTC RTCDataChannel (SCTP/DTLS/UDP)")
    rb.add_body(
        "WebRTC (Web Real-Time Communication) cung cấp API chuẩn hóa trên trình duyệt cho phép thiết lập kết nối ngang hàng thông qua đối tượng RTCPeerConnection. "
        "Bên cạnh luồng âm thanh/video truyền thống, WebRTC cung cấp RTCDataChannel để truyền dữ liệu văn bản hoặc nhị phân tùy ý với độ trễ cực thấp. "
        "Về mặt giao thức, RTCDataChannel chạy giao thức SCTP (Stream Control Transmission Protocol - RFC 4960) đóng gói bên trong lớp mã hóa đầu cuối DTLS (Datagram Transport Layer Security - RFC 6347) và truyền tải trên nền UDP. "
        "Cấu trúc phân lớp này mang lại hai lợi ích song hành: mọi gói tin đều được mã hóa bắt buộc bằng DTLS (tương đương TLS trên UDP, trao đổi chứng chỉ X.509 tự ký thông qua dấu vân tay SHA-256 trong SDP) chống nghe lén và giả mạo trên đường truyền, đồng thời SCTP cho phép cấu hình truyền tin có thứ tự (ordered: true) tương tự TCP nhưng hỗ trợ đa luồng (multi-streaming) tránh hiện tượng tắc nghẽn đầu hàng (Head-of-Line Blocking)."
    )

    rb.add_h3("1.3.2. Cơ chế Báo hiệu hai chiều qua WebSocket (RFC 6455) và Socket.IO")
    rb.add_body(
        "WebSocket (chuẩn IETF RFC 6455) là giao thức truyền thông song công toàn phần (full-duplex) trên một kết nối TCP duy nhất, khắc phục triệt để nhược điểm tốn băng thông và độ trễ cao của kỹ thuật HTTP Polling truyền thống. "
        "Quá trình thiết lập bắt đầu bằng một yêu cầu nâng cấp giao thức HTTP (HTTP Upgrade Handshake) kèm header Connection: Upgrade, Upgrade: websocket và khóa ngẫu nhiên Sec-WebSocket-Key; máy chủ phản hồi mã trạng thái 101 Switching Protocols kèm Sec-WebSocket-Accept để chuyển sang kênh truyền khung dữ liệu nhị phân hai chiều với chi phí header chỉ từ 2 đến 14 byte mỗi khung. "
        "Trong hệ thống Heli, thư viện python-socketio được tích hợp ở chế độ bất đồng bộ (async_mode='asgi') để cung cấp thêm cơ chế tự động kết nối lại, nhịp tim phát hiện mất mạng (ping/pong heartbeat), quản lý phòng động (Dynamic Rooms) và chuyển tiếp thông điệp báo hiệu SDP/ICE."
    )

    rb.add_h3("1.3.3. Giải quyết bài toán NAT Traversal qua STUN (RFC 5389) và ICE (RFC 8445)")
    rb.add_body(
        "Trong mạng Internet hiện đại, các thiết bị đầu cuối hầu hết nằm sau bộ định tuyến NAT với bốn cơ chế phổ biến: Full Cone NAT, Address-Restricted Cone NAT, Port-Restricted Cone NAT và Symmetric NAT. "
        "Để hai trình duyệt nằm sau các bộ định tuyến NAT khác nhau có thể thiết lập kết nối UDP trực tiếp, Heli sử dụng khung chuẩn ICE (Interactive Connectivity Establishment - RFC 8445) kết hợp máy chủ STUN (Session Traversal Utilities for NAT - RFC 5389). "
        "Khi khởi tạo RTCPeerConnection với cấu hình máy chủ STUN (stun:stun.l.google.com:19302), mỗi máy khách gửi gói tin STUN Binding Request ra Internet; máy chủ STUN phản hồi lại địa chỉ IP công cộng và cổng ánh xạ (Server Reflexive Candidate - srflx) mà NAT đã cấp phát, bên cạnh ứng viên mạng nội bộ (Host Candidate). "
        "Các ứng viên ICE này được trao đổi tức thời theo cơ chế Trickle ICE qua Socket.IO Signaling Broker để hai bên thực hiện kiểm tra thông tuyến (Connectivity Checks) và chọn cặp địa chỉ có độ trễ thấp nhất. Đối với trường hợp Symmetric NAT (thay đổi cổng ánh xạ theo từng đích đến), hệ thống chủ động kích hoạt kênh dự phòng RAM-only Relay qua Socket.IO sau ngưỡng chờ 6 giây."
    )

    rb.add_h3("1.3.4. Khung ứng dụng FastAPI ASGI và Xử lý Bất đồng bộ")
    rb.add_body(
        "Khác với chuẩn WSGI đồng bộ truyền thống (mỗi request chiếm giữ một luồng/tiến trình theo mô hình Thread-per-connection, dễ cạn kiệt bộ nhớ RAM khi có hàng nghìn kết nối WebSocket treo dài hạn), ASGI (Asynchronous Server Gateway Interface) cho phép vận hành các kết nối HTTP và WebSocket dài hạn trên cùng một vòng lặp sự kiện (Event Loop) đơn luồng không phong tỏa (Non-blocking I/O). "
        "Hệ thống Heli sử dụng FastAPI chạy trên máy chủ Uvicorn (dựa trên uvloop/asyncio) làm nền tảng, cho phép phục vụ đồng thời hàng nghìn kết nối Socket.IO và các lời gọi mạng bất đồng bộ (async/await) tới Google Gemini API hoặc cơ sở dữ liệu mà không làm tắc nghẽn luồng báo hiệu."
    )

    rb.add_h2("1.4. An toàn, Bảo mật Mạng và Xác thực Phi trạng thái")
    rb.add_h3("1.4.1. Xác thực phi trạng thái JWT (RFC 7519) và Phòng chống XSS/CSRF")
    rb.add_body(
        "Hệ thống áp dụng cơ chế xác thực phi trạng thái bằng JSON Web Token (JWT - RFC 7519) ký số bằng thuật toán HMAC-SHA256 (HS256). "
        "Token được cấp phát khi đăng nhập hoặc tạo phiên ẩn danh và truyền tải ưu tiên qua Cookie có cờ HttpOnly (ngăn mã độc JavaScript đọc trộm token khi xảy ra XSS), kết hợp hỗ trợ Bearer Authorization Header cho các API client và xác thực ngay tại pha bắt tay kết nối Socket.IO."
    )

    rb.add_h3("1.4.2. Khôi phục tài khoản ẩn danh O(1) với HMAC-SHA256 và Bcrypt")
    rb.add_body(
        "Để giữ cam kết Zero-PII (không bắt buộc Email hay Số điện thoại khi đăng ký), mỗi tài khoản mới được cấp một mã khôi phục ngẫu nhiên 16 ký tự sinh từ nguồn mật mã an toàn (secrets.choice). "
        "Thay vì lưu bản rõ hoặc phải duyệt tuần tự O(N) toàn bộ bảng người dùng để so khớp bcrypt (vốn rất chậm và không thể lập chỉ mục tìm kiếm), Heli áp dụng hàm băm xác định có khóa bí mật HMAC-SHA256 trên mã khôi phục đã chuẩn hóa để lưu vào cột recoveryTokenHash có đánh chỉ mục (Index). "
        "Nhờ đó, khi người dùng mất phiên và nhập mã khôi phục, máy chủ tính toán lại HMAC-SHA256 và truy vấn trực tiếp với độ phức tạp hằng số O(1) trong cơ sở dữ liệu."
    )

    rb.add_h2("1.5. Kiến trúc Hướng dịch vụ (SOA) và Dual-Tier AI Kiểm duyệt")
    rb.add_body(
        "Hệ thống được tổ chức theo tư duy Kiến trúc Hướng dịch vụ (SOA) với các thành phần ghép lỏng (loosely coupled): Dịch vụ Định danh & Xác thực, Dịch vụ Môi giới Báo hiệu P2P (Service Broker/Registry), Dịch vụ Kiểm duyệt & An toàn AI, và Dịch vụ Cộng đồng. "
        "Đặc biệt, phân hệ AI áp dụng kiến trúc hai tầng (Dual-Tier AI): Tầng 1 sử dụng Google Gemini Cloud AI thông qua SDK google-genai với giới hạn thời gian chờ bất đồng bộ (timeout 8.0 giây) để phân tích ngữ nghĩa sâu; "
        "Tầng 2 là bộ máy Heuristic Fallback chạy nội bộ bằng biểu thức chính quy và từ điển trọng số (< 5 ms), tự động kích hoạt khi không có API key hoặc mạng ngoại vi gián đoạn, đảm bảo lá chắn an toàn luôn hoạt động 100%."
    )

    # =========================================================================
    # CHƯƠNG 2. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG
    # =========================================================================
    rb.add_h1("Chương 2. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")

    rb.add_h2("2.1. Giới thiệu bài toán và Phân tích yêu cầu")
    rb.add_body(
        "Hệ thống Heli giải quyết bài toán kết nối những người đang gặp áp lực tâm lý cần được lắng nghe với cộng đồng đồng cảm hoặc bạn trò chuyện 1-1 hoàn toàn ẩn danh, đồng thời bảo vệ họ trước các rủi ro lừa đảo tài chính, buôn người và ngôn từ độc hại."
    )
    rb.add_h3("2.1.1. Yêu cầu chức năng")
    rb.add_bullet("Quản lý định danh ẩn danh & Khôi phục O(1): ", "Đăng ký tài khoản chỉ cần bí danh/mật khẩu hoặc tham gia nhanh với tư cách Khách ẩn danh; sinh mã khôi phục 16 ký tự và cho phép khôi phục tức thời.")
    rb.add_bullet("Cộng đồng chia sẻ tâm sự kiểm duyệt AI: ", "Đăng bài theo trạng thái cảm xúc, bình luận lồng nhau (nested reply), thả tim, lưu bài viết, báo cáo vi phạm và lọc bài viết tự động bằng AI trước khi hiển thị.")
    rb.add_bullet("Trò chuyện 1-1 Hybrid P2P & Công cụ chẩn đoán mạng: ", "Đăng ký danh sách người sẵn sàng lắng nghe (Seeker), gửi/nhận lời mời chat tương tác, ghép đôi ngẫu nhiên theo chủ đề, thiết lập WebRTC DataChannel kèm thanh Network Diagnostics hiển thị trực tiếp trạng thái ICE, DataChannel và bộ đếm Server DB Log: 0 bytes.")
    rb.add_bullet("Trợ lý AI Heli & Lá chắn AI Safety Shield: ", "Tâm sự 24/7 cùng AI Heli Buddy và quét phân tích rủi ro đoạn chat theo 3 mức độ (SAFE, WARNING, DANGER) kèm cảnh báo đường dây nóng 111/113.")
    rb.add_bullet("Quản trị hệ thống & Giám sát sức khỏe: ", "Thống kê tổng quan, xử lý báo cáo vi phạm, khóa tài khoản kèm Active Socket Lockout và trang giám sát /health.")
    rb.add_bullet("Tiện ích bổ trợ tự chăm sóc tinh thần: ", "Nhật ký cảm xúc 7 ngày, chuỗi thử thách tự chăm sóc 7 ngày (21 mục tiêu nhỏ) và góc thư giãn nhịp thở 4-7-8.")

    rb.add_h3("2.1.2. Yêu cầu phi chức năng")
    rb.add_bullet("Quyền riêng tư tuyệt đối (Zero-Server-Storage): ", "Tin nhắn chat P2P 1-1 không được ghi xuống MySQL hay store.json trên máy chủ.")
    rb.add_bullet("Hiệu năng và Độ trễ: ", "Thời gian phản hồi Active Socket Lockout khi Admin khóa tài khoản phải nhỏ hơn 500 ms; bộ lọc Heuristic AI phản hồi dưới 10 ms.")
    rb.add_bullet("Tính sẵn sàng cao (High Availability): ", "Hỗ trợ cơ chế Dual-Mode Database tự động chuyển đổi sang Local Persistent Store (store.json) khi máy chủ MySQL không khả dụng.")

    rb.add_h2("2.2. Phân tích Tác nhân và Biểu đồ Ca sử dụng (Use Case)")
    rb.add_h3("2.2.1. Các tác nhân của hệ thống")
    rb.add_table_with_caption(
        "Phân quyền các tác nhân trong hệ thống Heli",
        ["Tác nhân (Actor)", "Vai trò và Quyền hạn chính"],
        [
            ["Người dùng ẩn danh (User / Peer)", "Đăng ký/đăng nhập ẩn danh, tạo bài viết cộng đồng, bình luận, ghép đôi & chat P2P 1-1, sử dụng AI Safety Shield, tâm sự với AI Heli, theo dõi cảm xúc."],
            ["Quản trị viên (Admin)", "Truy cập bảng điều khiển quản trị, xem thống kê hệ thống, xử lý hàng đợi báo cáo vi phạm, khóa/mở khóa tài khoản và kích hoạt Active Socket Lockout."],
            ["Hệ thống AI (AI System)", "Tác nhân tự động thực hiện kiểm duyệt nội dung bài viết, sinh lời an ủi đồng cảm, phân tích rủi ro hội thoại Safety Shield và phản hồi trong phiên AI Buddy."],
        ],
        col_widths=[2.0, 4.2],
    )
    rb.add_h3("2.2.2. Biểu đồ Use Case tổng quát")
    rb.add_body(
        "Biểu đồ Use Case toàn hệ thống tại Hình 2 mô tả ranh giới tương tác giữa ba tác nhân với các nhóm ca sử dụng cốt lõi về định danh, mạng cộng đồng, kết nối P2P thời gian thực và kiểm duyệt an toàn."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_1_Bieu_do_Use_case.png",
        "Biểu đồ Use Case toàn hệ thống Heli",
        width_in=6.0,
    )

    rb.add_h2("2.3. Thiết kế Kiến trúc Mạng Phân tán (Network Architecture Design)")
    rb.add_h3("2.3.1. Kiến trúc Hybrid P2P và Tích hợp Dual-Tier AI")
    rb.add_body(
        "Hình 3 trình bày kiến trúc mạng tổng thể của hệ thống Heli. Phía máy khách (Peer A, Peer B và Admin Console) chạy trên trình duyệt với tầng WebRTC API và Socket.IO Client. "
        "Ở tầng trung tâm, máy chủ Python FastAPI ASGI kết hợp python-socketio trên cùng một cổng dịch vụ thực hiện bốn nhiệm vụ: phục vụ giao diện Jinja2 & RESTful API, xác thực JWT, môi giới báo hiệu Signaling Broker và điều phối dịch vụ Dual-Tier AI."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_Net_1_Hybrid_P2P_Architecture.png",
        "Kiến trúc mạng Hybrid P2P kết hợp Dual-Tier AI của hệ thống Heli",
        width_in=6.1,
    )
    rb.add_body(
        "Điểm nhấn kiến trúc nằm ở đường truyền ngang hàng màu xanh lá: toàn bộ tin nhắn tâm sự 1-1 được trao đổi trực tiếp qua kênh WebRTC RTCDataChannel (mã hóa DTLS, đóng gói SCTP trên UDP) và chỉ lưu tạm trong bộ nhớ RAM của hai trình duyệt, tự động hủy khi đóng tab."
    )

    rb.add_h3("2.3.2. Quy trình Báo hiệu WebRTC, Xuyên NAT và Dự phòng RAM Relay")
    rb.add_body(
        "Hình 4 mô tả chi tiết 5 giai đoạn thiết lập phiên truyền thông P2P giữa hai máy khách Peer A và Peer B thông qua Google STUN Server và FastAPI Signaling Server."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_Net_3_WebRTC_NAT_Signaling_Flow.png",
        "Quy trình báo hiệu WebRTC, xuyên NAT và cơ chế dự phòng RAM Relay",
        width_in=6.1,
    )
    rb.add_bullet("Giai đoạn 1 (Ghép đôi & Tạo phòng): ", "Peer A và Peer B xác thực Socket.IO bằng JWT, tham gia hàng đợi (join-queue) hoặc gửi lời mời trực tiếp (request-chat / accept-chat-request). Máy chủ tạo phòng động roomId, chỉ định vai trò offerer cho Peer A và answerer cho Peer B qua sự kiện match-found.")
    rb.add_bullet("Giai đoạn 2 (Khám phá NAT qua STUN): ", "Hai trình duyệt tải cấu hình ICE từ /api/config/ice-servers và gửi gói tin STUN Binding tới stun:stun.l.google.com:19302 để thu thập địa chỉ IP công cộng và cổng ánh xạ (srflx).")
    rb.add_bullet("Giai đoạn 3 (Đàm phán SDP Offer/Answer): ", "Peer A tạo kênh dữ liệu RTCDataChannel('heli-p2p-chat', {ordered: true}), sinh SDP Offer và gửi qua sự kiện signal-offer; Peer B nhận Offer, thiết lập RemoteDescription và phản hồi SDP Answer qua sự kiện signal-answer.")
    rb.add_bullet("Giai đoạn 4 (Trickle ICE & Bắt tay DTLS): ", "Các ứng viên mạng được trao đổi liên tục qua signal-ice-candidate (kèm bộ đệm pendingRemoteCandidates tránh mất gói khi chưa có RemoteDescription). Hai bên kiểm tra thông tuyến ICE và bắt tay mã hóa DTLS.")
    rb.add_bullet("Giai đoạn 5 (Truyền tin P2P & Dự phòng Symmetric NAT): ", "Khi DataChannel đạt trạng thái open, tin nhắn truyền thẳng Peer-to-Peer. Trong trường hợp mạng doanh nghiệp/4G dùng Symmetric NAT chặn kết nối UDP trực tiếp sau thời gian chờ 6 giây, lớp HeliPeerChat tự động chuyển sang sự kiện p2p-relay-message trên Socket.IO — vẫn đảm bảo chuyển tiếp thuần RAM trong active_rooms và tuyệt đối không ghi vào CSDL.")

    rb.add_h3("2.3.3. Cơ chế Ngắt kết nối Chủ động (Active Socket Lockout)")
    rb.add_body(
        "Trong mô hình Hybrid P2P, một thách thức bảo mật quan trọng là làm sao ngắt lập tức phiên chat của người dùng vi phạm khi tài khoản bị khóa. "
        "Heli giải quyết bằng cấu trúc ánh xạ user_sockets_map (user_id -> tập các sid đang kết nối) trên toàn bộ các trang thông qua kết nối global window.heliSocket. "
        "Khi Admin chuyển trạng thái tài khoản sang SUSPENDED, hàm disconnect_user_sockets() lập tức dọn dẹp phòng active_rooms, phát thông báo peer-disconnected cho đối phương, gửi sự kiện account-suspended buộc trình duyệt vi phạm đóng RTCPeerConnection và gọi sio.disconnect(sid) trong thời gian dưới 500 ms."
    )

    rb.add_h2("2.4. Biểu đồ Lớp (Class Diagram)")
    rb.add_body(
        "Biểu đồ lớp tại Hình 5 minh họa cấu trúc các thực thể dữ liệu, lớp mô hình nghiệp vụ và mối liên kết giữa phân hệ Người dùng, Cộng đồng, AI Safety và Theo dõi cảm xúc."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_2_Bieu_do_lop.png",
        "Biểu đồ lớp (Class Diagram) của hệ thống Heli",
        width_in=6.0,
    )

    rb.add_h2("2.5. Biểu đồ Hoạt động (Activity Diagrams)")
    rb.add_body(
        "Các biểu đồ hoạt động dưới đây mô tả chi tiết luồng xử lý rẽ nhánh của ba nghiệp vụ cốt lõi: kiểm duyệt bài viết bằng Dual-Tier AI, khôi phục tài khoản O(1) và quét an toàn hội thoại AI Safety Shield. "
        "Ở luồng đăng bài (Hình 6), ngay khi người dùng gửi nội dung qua POST /api/posts, tầng điều phối gọi bất đồng bộ inspect_and_comfort() để đánh giá tính độc hại trước khi ghi nhận trạng thái APPROVED hoặc REJECTED kèm thông báo cho tác giả. "
        "Ở luồng khôi phục tài khoản (Hình 7), chuỗi Recovery Code 16 ký tự được chuẩn hóa, băm HMAC-SHA256 và đối chiếu trực tiếp qua chỉ mục để cấp lại phiên JWT mới mà không cần Email. "
        "Ở luồng AI Safety Shield (Hình 8), hệ thống trích xuất tối đa 15 tin nhắn gần nhất trong RAM trình duyệt để phân tích rủi ro theo 3 ngưỡng và hiển thị hướng dẫn ứng phó khẩn cấp."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_3_Bieu_do_hoat_dong_Dang_bai_kiem_duyet_AI.png",
        "Biểu đồ hoạt động Đăng bài viết và Kiểm duyệt AI",
        width_in=5.8,
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_4_Bieu_do_hoat_dong_Khoi_phuc_tai_khoan.png",
        "Biểu đồ hoạt động Khôi phục tài khoản ẩn danh bằng Recovery Code",
        width_in=5.8,
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_5_Bieu_do_hoat_dong_Quet_an_toan_AI_Safety_Shield.png",
        "Biểu đồ hoạt động Quét an toàn AI Safety Shield",
        width_in=5.8,
    )

    rb.add_h2("2.6. Biểu đồ Tuần tự (Sequence Diagrams)")
    rb.add_body(
        "Các biểu đồ tuần tự từ Hình 9 đến Hình 13 làm rõ trình tự trao đổi thông điệp theo thời gian giữa Client, FastAPI Server, Dịch vụ AI và Cơ sở dữ liệu. "
        "Trong Hình 9, bài viết hợp lệ được AI gắn thêm câu an ủi (aiComfortMessage) và kích hoạt thông báo AI_COMFORT; bài viết vi phạm vẫn được lưu với trạng thái REJECTED để tác giả xem lại lý do trong mục Bài viết của tôi. "
        "Hình 10 thể hiện sự phối hợp giữa Socket.IO Signaling, kênh WebRTC P2P DataChannel và API /api/ai/safety-shield trong phiên trò chuyện 1-1. "
        "Hình 11, 12 và 13 lần lượt mô tả luồng khôi phục tài khoản, phiên đối thoại đa lượt với Trợ lý AI Heli Buddy và luồng cập nhật nhật ký cảm xúc 7 ngày."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_6_Bieu_do_tuan_tu_Dang_bai_kiem_duyet_AI.png",
        "Biểu đồ tuần tự Đăng bài viết và Kiểm duyệt AI",
        width_in=5.8,
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_7_Bieu_do_tuan_tu_Chat_1_1_Realtime_Safety_Shield.png",
        "Biểu đồ tuần tự Chat 1-1 Realtime và AI Safety Shield",
        width_in=5.8,
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_8_Bieu_do_tuan_tu_Khoi_phuc_tai_khoan.png",
        "Biểu đồ tuần tự Khôi phục tài khoản O(1)",
        width_in=5.8,
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_8_1_Bieu_do_tuan_tu_Tam_su_cung_Tro_ly_AI.png",
        "Biểu đồ tuần tự Tâm sự cùng Trợ lý AI Heli",
        width_in=5.8,
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_8_2_Bieu_do_tuan_tu_Theo_doi_cam_xuc_Tu_cham_soc.png",
        "Biểu đồ tuần tự Theo dõi cảm xúc và Tự chăm sóc",
        width_in=5.8,
    )

    rb.add_h2("2.7. Thiết kế Cơ sở Dữ liệu")
    rb.add_h3("2.7.1. Sơ đồ Cơ sở dữ liệu Quan hệ (ERD)")
    rb.add_body(
        "Cơ sở dữ liệu MySQL của hệ thống được chuẩn hóa theo dạng chuẩn 3 (3NF) trong tệp server/database.sql với bộ mã utf8mb4_unicode_ci. "
        "Lưu ý quan trọng về kiến trúc bảo mật: hoàn toàn không tồn tại bảng lưu tin nhắn chat P2P 1-1 trong lược đồ CSDL."
    )
    rb.add_figure(
        DIAGRAMS_DIR / "Figure_9_So_do_co_so_du_lieu_ERD.png",
        "Sơ đồ thực thể liên kết (ERD) cơ sở dữ liệu hệ thống Heli",
        width_in=6.1,
    )

    rb.add_h3("2.7.2. Đặc tả các bảng dữ liệu chính")
    rb.add_table_with_caption(
        "Đặc tả bảng người dùng (users)",
        ["Tên cột", "Kiểu dữ liệu", "Mô tả và Ràng buộc"],
        [
            ["id", "VARCHAR(36) PK", "Mã định danh duy nhất UUID của người dùng."],
            ["username", "VARCHAR(50) UNIQUE", "Tên đăng nhập (có thể NULL đối với tài khoản Khách ẩn danh)."],
            ["anonymousName", "VARCHAR(50) NOT NULL", "Bí danh hiển thị công khai trên bảng tin và phòng chat."],
            ["recoveryTokenHash", "VARCHAR(64) INDEX", "Mã băm xác định HMAC-SHA256 của Recovery Code để tra cứu O(1)."],
            ["recoveryCodeHash", "VARCHAR(255)", "Mã băm bcrypt của Recovery Code dùng để xác thực bổ sung."],
            ["passwordHash", "VARCHAR(255)", "Mật khẩu đã băm bằng thuật toán bcrypt (cost factor 12)."],
            ["role / status", "ENUM", "Vai trò ('user', 'admin') và Trạng thái ('ACTIVE', 'SUSPENDED', 'DELETED')."],
        ],
        col_widths=[1.5, 1.5, 3.2],
    )
    rb.add_table_with_caption(
        "Đặc tả bảng bài viết (posts)",
        ["Tên cột", "Kiểu dữ liệu", "Mô tả và Ràng buộc"],
        [
            ["id", "VARCHAR(36) PK", "Mã định danh UUID của bài viết."],
            ["userId", "VARCHAR(36) FK", "Khóa ngoại tham chiếu tới users(id) với ON DELETE CASCADE."],
            ["content", "TEXT NOT NULL", "Nội dung tâm sự đã vượt qua kiểm duyệt AI."],
            ["moodTag", "VARCHAR(50)", "Nhãn cảm xúc (Ví dụ: Áp lực, Cô đơn, Chữa lành, Vui vẻ)."],
            ["aiComfortMessage", "TEXT", "Lời an ủi đồng cảm do Heli AI tự động sinh kèm theo bài viết."],
            ["status", "ENUM", "Trạng thái duyệt ('APPROVED', 'REJECTED', 'HIDDEN')."],
            ["likesCount / commentsCount", "INT DEFAULT 0", "Bộ đếm số lượt thả tim và bình luận được đồng bộ tự động."],
        ],
        col_widths=[1.5, 1.5, 3.2],
    )
    rb.add_table_with_caption(
        "Đặc tả bảng bình luận (comments)",
        ["Tên cột", "Kiểu dữ liệu", "Mô tả và Ràng buộc"],
        [
            ["id", "VARCHAR(36) PK", "Mã định danh UUID của bình luận."],
            ["postId", "VARCHAR(36) FK", "Khóa ngoại tham chiếu tới posts(id)."],
            ["userId", "VARCHAR(36) FK", "Khóa ngoại tham chiếu tới users(id)."],
            ["parentId", "VARCHAR(36) NULL", "Hỗ trợ bình luận lồng nhau (nested reply) tham chiếu bình luận cha."],
            ["content", "TEXT NOT NULL", "Nội dung bình luận động viên của người dùng."],
        ],
        col_widths=[1.5, 1.5, 3.2],
    )
    rb.add_table_with_caption(
        "Đặc tả bảng nhật ký an toàn và lịch sử AI (safetyLogs & aiChatHistory)",
        ["Tên bảng", "Các trường trọng tâm", "Mục đích lưu trữ"],
        [
            ["safetyLogs", "id, userId, riskLevel (SAFE/WARNING/DANGER), flaggedIssues, advice, createdAt", "Lưu vết cảnh báo của AI Safety Shield phục vụ thống kê an toàn (không lưu nội dung chat P2P)."],
            ["aiChatHistory", "id, userId, sessionId, role (user/model), content, createdAt", "Lưu ngữ cảnh hội thoại giữa người dùng và Trợ lý AI Heli Buddy."],
            ["notifications", "id, userId, type, title, message, isRead, relatedPostId, createdAt", "Thông báo kết quả kiểm duyệt AI, phản hồi an ủi và tương tác bình luận."],
            ["postLikes / savedPosts / postReports", "id, postId, userId, reason, status, createdAt", "Quản lý lượt thả tim, danh sách bài đã lưu và hàng đợi báo cáo vi phạm cho Admin."],
        ],
        col_widths=[1.6, 2.3, 2.3],
    )

    # =========================================================================
    # CHƯƠNG 3. TRIỂN KHAI HỆ THỐNG VÀ KIỂM THỬ
    # =========================================================================
    rb.add_h1("Chương 3. TRIỂN KHAI HỆ THỐNG VÀ KIỂM THỬ")

    rb.add_h2("3.1. Môi trường triển khai và Công nghệ sử dụng")
    rb.add_body(
        "Hệ thống Heli được xây dựng hoàn chỉnh bằng ngôn ngữ Python 3.10+ ở phía máy chủ kết hợp giao diện Web chuẩn HTML5/Tailwind CSS/JavaScript thuần phía máy khách thông qua bộ dựng mẫu Jinja2. "
        "Bảng 8 tổng hợp các thư viện và công nghệ cốt lõi được sử dụng trong mã nguồn thực tế."
    )
    rb.add_table_with_caption(
        "Danh mục công nghệ và thư viện triển khai hệ thống Heli",
        ["Thành phần", "Công nghệ / Thư viện", "Vai trò trong hệ thống"],
        [
            ["Web & ASGI Server", "FastAPI + Uvicorn", "Xử lý RESTful API bất đồng bộ và phục vụ giao diện Jinja2."],
            ["Realtime Signaling", "python-socketio (async_mode='asgi')", "Quản lý kết nối WebSocket (RFC 6455), phòng chat và báo hiệu WebRTC."],
            ["P2P Transport", "WebRTC RTCPeerConnection & RTCDataChannel", "Truyền tin nhắn ngang hàng trực tiếp (SCTP/DTLS/UDP) trên trình duyệt."],
            ["NAT Traversal", "Google STUN (stun:stun.l.google.com:19302)", "Khám phá Public IP/Port và thiết lập ICE Candidates."],
            ["AI Engine", "google-genai SDK + Heuristic Fallback", "Kiểm duyệt bài viết, AI Safety Shield và Trợ lý tâm sự Heli Buddy."],
            ["Database & Failover", "PyMySQL (MySQL 8.0) + store.json", "Lưu trữ quan hệ 3NF kèm cơ chế tự động dự phòng cục bộ."],
            ["Security & Crypto", "PyJWT (HS256), bcrypt, hmac/hashlib", "Xác thực phi trạng thái, băm mật khẩu và khôi phục ẩn danh O(1)."],
        ],
        col_widths=[1.5, 2.2, 2.5],
    )

    rb.add_h2("3.2. Triển khai các Phân hệ Mạng và Bảo mật Cốt lõi")
    rb.add_h3("3.2.1. Máy chủ ASGI hợp nhất (server/main.py)")
    rb.add_body(
        "Trong tệp server/main.py, ứng dụng FastAPI (fastapi_app) gắn kết 9 nhóm router (/api/auth, /api/users, /api/posts, /api/ai, /api/config, /api/admin, /api/mood, /api/notifications và viewRoutes) cùng điểm cuối giám sát /health. "
        "Sau đó, máy chủ bọc fastapi_app bên trong socketio.ASGIApp để phục vụ đồng thời cả HTTP REST và WebSocket trên cùng một cổng mạng:"
    )
    rb.add_code_block(
        """# server/main.py (lines 182-186)
app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app)

if __name__ == "__main__":
    uvicorn.run("server.main:app", host="0.0.0.0", port=env.PORT, reload=True)""",
        caption="Đoạn mã 3.1. Hợp nhất FastAPI và python-socketio thành một ứng dụng ASGI duy nhất",
    )

    rb.add_h3("3.2.2. Signaling Broker và Active Socket Lockout (server/sockets/signalingHandler.py)")
    rb.add_body(
        "Tệp server/sockets/signalingHandler.py quản lý vòng đời kết nối Socket.IO với các từ điển trạng thái trong RAM: active_seekers, waiting_queue, active_rooms, sid_current_room và user_sockets_map. "
        "Tại sự kiện @sio.event async def connect(sid, environ, auth), máy chủ trích xuất JWT từ auth['token'] hoặc Cookie session_token, kiểm tra trạng thái tài khoản trong CSDL; nếu hợp lệ mới lưu phiên và ánh xạ user_sockets_map[user_id].add(sid). "
        "Khi quản trị viên khóa tài khoản, hàm disconnect_user_sockets() thực hiện dọn dẹp phòng chat của cả hai phía và ngắt kết nối tức thời:"
    )
    rb.add_code_block(
        """# server/sockets/signalingHandler.py (lines 132-151)
async def disconnect_user_sockets(user_id: str, reason: str = "...") -> int:
    sids = list(user_sockets_map.get(user_id, set()))
    count = 0
    for s_id in sids:
        waiting_queue[:] = [item for item in waiting_queue if item["sid"] != s_id]
        active_seekers.pop(s_id, None)
        await _teardown_room_for_sid(s_id, "Đối phương đã bị ngắt kết nối bởi hệ thống an toàn.")
        await sio.emit("account-suspended", {"reason": reason}, to=s_id)
        await sio.disconnect(s_id)
        count += 1
    user_sockets_map.pop(user_id, None)
    return count""",
        caption="Đoạn mã 3.2. Cơ chế Active Socket Lockout ngắt toàn bộ socket vi phạm dưới 500 ms",
    )

    rb.add_h3("3.2.3. Điều phối WebRTC DataChannel phía Client (HeliPeerChat)")
    rb.add_body(
        "Trong tệp server/templates/chat.html, lớp HeliPeerChat chịu trách nhiệm khởi tạo RTCPeerConnection với danh sách máy chủ ICE lấy từ /api/config/ice-servers, tạo kênh dữ liệu RTCDataChannel('heli-p2p-chat', { ordered: true }), xử lý Trickle ICE và kích hoạt bộ đếm dự phòng 6 giây để chuyển sang p2p-relay-message nếu mạng Symmetric NAT chặn UDP trực tiếp:"
    )
    rb.add_code_block(
        """// server/templates/chat.html - HeliPeerChat
const configIceServers = Array.isArray(iceServers) && iceServers.length > 0 ? iceServers : DEFAULT_ICE_SERVERS;
this.peerConnection = new RTCPeerConnection({ iceServers: configIceServers });
// Offerer tạo DataChannel với ordered: true
this.dataChannel = this.peerConnection.createDataChannel('heli-p2p-chat', { ordered: true });
this.setupDataChannelEvents();""",
        caption="Đoạn mã 3.3. Khởi tạo RTCPeerConnection và RTCDataChannel phía trình duyệt",
    )

    rb.add_h3("3.2.4. Dịch vụ Dual-Tier AI và Khôi phục tài khoản O(1)")
    rb.add_body(
        "Dịch vụ kiểm duyệt bài viết (server/services/aiModerationService.py) và lá chắn an toàn hội thoại (server/services/safetyShieldService.py) gọi tới generate_ai_content() trong geminiClient.py với giới hạn thời gian chờ bất đồng bộ asyncio.wait_for(..., timeout=8.0). "
        "Nếu quá thời gian chờ hoặc môi trường chưa cấu hình GEMINI_API_KEY, hệ thống tự động chuyển sang tầng Heuristic Fallback (heuristic_risk_analysis() và FALLBACK_TOXIC_KEYWORDS) để phân loại chính xác các dấu hiệu tự hại, ngôn từ thù ghét, bẫy việc làm biên giới hay lừa đảo chuyển khoản với độ trễ dưới 5 ms."
    )
    rb.add_body(
        "Song song đó, mô-đun server/models/userModel.py hiện thực hóa cơ chế định danh Zero-PII thông qua hai hàm generate_secure_recovery_code() (sinh 16 ký tự từ tập ký tự loại bỏ chữ dễ nhầm lẫn bằng secrets.choice) và hash_recovery_code(plain_code). "
        "Hàm băm sử dụng hmac.new(env.RECOVERY_SECRET.encode('utf-8'), cleaned.encode('utf-8'), hashlib.sha256).hexdigest() để tạo giá trị băm xác định có khóa bí mật, cho phép truy vấn tìm lại tài khoản ở độ phức tạp hằng số O(1) trên chỉ mục MySQL hoặc ánh xạ trực tiếp."
    )

    rb.add_h3("3.2.5. Hệ thống RESTful API và Dual-Mode Database")
    rb.add_body(
        "Tầng nghiệp vụ RESTful API được phân tách rõ ràng thành các router độc lập: authRoutes.py (đăng ký, đăng nhập, khách ẩn danh, khôi phục tài khoản O(1), đăng xuất), postRoutes.py (tạo bài viết kiểm duyệt AI, phân trang, lọc tâm trạng, bình luận lồng nhau, thả tim, báo cáo), aiRoutes.py (Safety Shield, AI Heli Buddy), configRoutes.py (cấp phát cấu hình ICE/STUN) và adminRoutes.py (quản trị RBAC, xử lý báo cáo, khóa tài khoản kích hoạt Active Socket Lockout). "
        "Ở tầng dữ liệu (server/config/db.py), hàm init_db() tự động kiểm tra kết nối MySQL 8.0 với timeout 1 giây; nếu máy chủ CSDL không phản hồi, biến trạng thái db_mode chuyển sang chế độ local sử dụng store.json giúp toàn bộ hệ thống vận hành liên tục không gián đoạn."
    )

    rb.add_h2("3.3. Giao diện Hệ thống Thực tế")
    rb.add_body(
        "Hệ thống đã được chạy thực nghiệm và chụp lại toàn bộ 9 màn hình giao diện thực tế ở độ phân giải 1440x900 (Retina PNG), phản ánh đầy đủ các phân hệ từ cộng đồng, WebRTC P2P, AI Safety Shield đến quản trị và giám sát sức khỏe máy chủ."
    )
    rb.add_figure(SCREENSHOTS_DIR / "01_feed.png", "Giao diện Bảng tin Cộng đồng Ẩn danh Heli", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "02_create_post_safety.png", "Giao diện Tạo bài viết và Kiểm duyệt AI tự động", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "03_p2p_chat_lobby.png", "Giao diện Sảnh chờ Ghép đôi và Chọn bạn Tâm sự P2P", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "04_p2p_chat_active.png", "Giao diện Phiên Chat 1-1 WebRTC P2P với thanh Chẩn đoán Mạng (ICE: connected, DataChannel: open, Server DB Log: 0 bytes)", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "05_ai_buddy.png", "Giao diện Trợ lý AI Heli và Cảnh báo AI Safety Shield mức DANGER", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "06_mood_tracker.png", "Giao diện Nhật ký Cảm xúc 7 ngày và Chuỗi thử thách Tự chăm sóc", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "07_relax.png", "Giao diện Góc thư giãn với Bài tập nhịp thở 4-7-8", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "08_admin_dashboard.png", "Giao diện Bảng điều khiển Quản trị viên và Xử lý vi phạm", width_in=5.9)
    rb.add_figure(SCREENSHOTS_DIR / "09_health_monitor.png", "Giao diện Giám sát Sức khỏe Hệ thống (/health)", width_in=5.9)

    rb.add_h2("3.4. Kết quả Kiểm thử Toàn diện (QA Verification)")
    rb.add_body(
        "Nhằm đảm bảo độ tin cậy trước khi nghiệm thu, hệ thống đã trải qua bốn tầng kiểm thử tự động và kiểm thử trình duyệt thực tế (Headless Edge) với kết quả đạt 100% tiêu chí đề ra như tổng hợp tại Bảng 9."
    )
    rb.add_table_with_caption(
        "Tổng hợp kết quả kiểm thử hệ thống Heli",
        ["Hạng mục kiểm thử", "Phạm vi & Phương pháp", "Kết quả đo thực tế"],
        [
            ["Kiểm thử tích hợp nội bộ (testAllFeatures.py)", "10 phân hệ: CSDL, Auth O(1), Avatar, Posts/Comments, Admin RBAC, AI Safety Shield, Socket.IO, Jinja2, Wellness, Notifications.", "73 / 73 PASSED (100%)."],
            ["Kiểm thử E2E máy chủ sống (testLiveHttpAndSocket.py)", "Chạy thực tế trên Uvicorn cổng 5055: HTTP REST API, /api/config/ice-servers, Socket.IO auth & signaling.", "33 / 33 PASSED (100%), 0 lỗi HTTP 500."],
            ["Kiểm thử WebRTC P2P 2 trình duyệt thực tế", "2 phiên Edge độc lập (Ánh Trăng <-> Mầm Cây Nhỏ) ghép đôi qua join-queue -> SDP/ICE -> RTCDataChannel.", "ICE: connected, DataChannel: open, gửi nhận 2 chiều thành công; Server DB Log = 0 bytes (store.json giữ nguyên 2 bản ghi)."],
            ["Kiểm thử Active Socket Lockout", "Admin khóa tài khoản đang mở kết nối Socket.IO qua PUT /api/admin/users/{id}/status.", "Ngắt kết nối socket & đẩy sự kiện account-suspended trong 448.3 ms (đạt chuẩn SLA < 500 ms)."],
            ["Kiểm thử AI Safety Shield", "Gửi chuỗi kịch bản lừa đảo việc làm/chuyển khoản qua phiên chat P2P và kích hoạt quét.", "Phân loại mức DANGER, kích hoạt emergency_alert = true và hiển thị cảnh báo đường dây nóng 111."],
        ],
        col_widths=[1.7, 2.3, 2.2],
    )

    # =========================================================================
    # KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN
    # =========================================================================
    rb.add_h1("KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN")

    rb.add_h2("1. Kết quả đạt được")
    rb.add_body(
        "Đồ án Cơ sở 4 đã hoàn thành mục tiêu xây dựng và kiểm chứng thành công hệ thống chia sẻ tâm sự ẩn danh Heli ứng dụng mô hình Hybrid P2P và AI kiểm duyệt nội dung. "
        "Về mặt kỹ thuật mạng, hệ thống chứng minh tính đúng đắn của việc kết hợp đa giao thức (HTTP/REST, WebSocket RFC 6455, WebRTC SCTP/DTLS/UDP và STUN/ICE) trên nền tảng Python FastAPI ASGI. "
        "Toàn bộ 73 bài kiểm thử chức năng, 33 bài kiểm thử E2E trên máy chủ sống, bài kiểm thử WebRTC 2 trình duyệt với 0 byte lưu trữ tin nhắn trên máy chủ, cũng như cơ chế ngắt kết nối khẩn cấp Active Socket Lockout (448.3 ms) đều đã được xác minh đạt yêu cầu."
    )

    rb.add_h2("2. Đánh giá khách quan và Hạn chế của hệ thống")
    rb.add_body("Bên cạnh các kết quả đạt được, nhóm thực hiện đánh giá thẳng thắn những giới hạn kỹ thuật hiện tại của hệ thống:")
    rb.add_bullet("Phụ thuộc STUN khi gặp Symmetric NAT: ", "Cấu hình mặc định sử dụng máy chủ STUN công cộng của Google chưa bao gồm máy chủ TURN (RFC 5766) riêng. Khi cả hai máy khách đều nằm sau Symmetric NAT nghiêm ngặt, kết nối UDP ngang hàng trực tiếp không thể thông tuyến và hệ thống phải tự động chuyển sang kênh dự phòng p2p-relay-message qua RAM máy chủ.")
    rb.add_bullet("Kiến trúc Signaling đơn thể (Single-Instance): ", "Các cấu trúc active_seekers, waiting_queue và active_rooms hiện lưu trong bộ nhớ RAM của một tiến trình Uvicorn duy nhất, chưa hỗ trợ mở rộng ngang (horizontal scaling) qua nhiều worker hoặc nhiều node máy chủ.")
    rb.add_bullet("Cân bằng phạm vi tính năng: ", "Một số tính năng chăm sóc tinh thần phụ trợ (nhật ký cảm xúc, góc thư giãn âm thanh) chiếm dung lượng giao diện đáng kể; trong bản hoàn thiện cuối cùng, hệ thống đã tái bố cục thanh điều hướng để đưa Bảng tin và Chat P2P làm trọng tâm chính.")

    rb.add_h2("3. Hướng phát triển")
    rb.add_body("Trong các giai đoạn phát triển tiếp theo, hệ thống có thể được nâng cấp theo ba hướng:")
    rb.add_bullet("Triển khai máy chủ TURN (coturn): ", "Tích hợp TURN server xác thực động theo chuẩn RFC 5766 để đảm bảo kết nối WebRTC thông suốt 100% ngay cả trong môi trường mạng doanh nghiệp có tường lửa khắt khe.")
    rb.add_bullet("Mở rộng Signaling Broker với Redis Pub/Sub: ", "Chuyển trạng thái phòng và hàng đợi ghép đôi lên Redis Adapter để hệ thống có thể chạy đa tiến trình Uvicorn hoặc cụm Kubernetes chịu tải cao.")
    rb.add_bullet("Tích hợp mã hóa đầu cuối bổ sung & Ứng dụng di động: ", "Nghiên cứu trao đổi khóa phiên ECDH trên tầng ứng dụng và phát triển phiên bản di động đa nền tảng.")

    # =========================================================================
    # TÀI LIỆU THAM KHẢO
    # =========================================================================
    rb.add_h1("TÀI LIỆU THAM KHẢO")
    refs = [
        "[1] IETF RFC 6455 (2011), The WebSocket Protocol, Internet Engineering Task Force.",
        "[2] IETF RFC 8445 (2018), Interactive Connectivity Establishment (ICE): A Protocol for Network Address Translator (NAT) Traversal, Internet Engineering Task Force.",
        "[3] IETF RFC 5389 (2008), Session Traversal Utilities for NAT (STUN), Internet Engineering Task Force.",
        "[4] IETF RFC 4960 (2007), Stream Control Transmission Protocol (SCTP), Internet Engineering Task Force.",
        "[5] IETF RFC 6347 (2012), Datagram Transport Layer Security (DTLS) Version 1.2, Internet Engineering Task Force.",
        "[6] IETF RFC 7519 (2015), JSON Web Token (JWT), Internet Engineering Task Force.",
        "[7] FastAPI Documentation, High performance, easy to learn, fast to code, ready for production Python ASGI framework, https://fastapi.tiangolo.com/.",
        "[8] python-socketio Documentation, Python implementation of the Socket.IO realtime client and server (ASGI mode), https://python-socketio.readthedocs.io/.",
        "[9] MDN Web Docs, WebRTC API & RTCDataChannel Reference, Mozilla Foundation, https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API.",
        "[10] Google AI for Developers, Google GenAI Python SDK (google-genai) & Gemini Models, https://ai.google.dev/.",
    ]
    for ref in refs:
        p = rb.doc.add_paragraph(style="Normal")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.first_line_indent = Inches(-0.35)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.25
        r = p.add_run(ref)
        set_run_font(r, size_pt=12.5, color_rgb=(0, 0, 0))


def verify_zero_remnants(doc_path: Path):
    forbidden = [
        "DACS2", "ĐỒ ÁN CƠ SỞ 2", "QUẢN LÝ QUÁN ĂN", "SmartFood",
        "XAMPP", "PHP", "phpMyAdmin", "PDO", "24ITB166",
        "Như Quỳnh", "Huyền Trân", "tháng 12 năm 2025",
    ]
    doc = docx.Document(str(doc_path))
    hits = []
    for i, p in enumerate(doc.paragraphs):
        for kw in forbidden:
            if re.search(rf"\b{re.escape(kw)}\b" if kw.isascii() else re.escape(kw), p.text, re.IGNORECASE):
                hits.append((f"P{i}", kw, p.text[:80]))
    for ti, t in enumerate(doc.tables):
        for ri, row in enumerate(t.rows):
            for ci, cell in enumerate(row.cells):
                for kw in forbidden:
                    if re.search(rf"\b{re.escape(kw)}\b" if kw.isascii() else re.escape(kw), cell.text, re.IGNORECASE):
                        hits.append((f"T{ti}R{ri}C{ci}", kw, cell.text[:80]))
    for si, s in enumerate(doc.sections):
        for part_name, part in [("header", s.header), ("footer", s.footer)]:
            for p in part.paragraphs:
                for kw in forbidden:
                    if re.search(rf"\b{re.escape(kw)}\b" if kw.isascii() else re.escape(kw), p.text, re.IGNORECASE):
                        hits.append((f"Sec{si}-{part_name}", kw, p.text[:80]))
    return hits


def main():
    assert TEMPLATE_PATH.exists(), f"Template not found: {TEMPLATE_PATH}"
    doc = docx.Document(str(TEMPLATE_PATH))

    # 1. Update covers (before clearing body so indices match)
    update_cover_and_eval(doc)

    # 2. Clear old DACS2 body after Section 1's end paragraph (second sectPr)
    sect_paragraphs = [
        i for i, p in enumerate(doc.paragraphs)
        if p._element.findall(f".//{qn('w:sectPr')}")
    ]
    sec1_end_idx = sect_paragraphs[1]
    # Remove everything after sec1_end_idx
    body = doc._body._body
    end_el = doc.paragraphs[sec1_end_idx]._element
    children = list(body)
    pos = children.index(end_el) + 1
    for el in children[pos:]:
        if el.tag.endswith("}sectPr"):
            continue
        body.remove(el)

    # 3. Write new DACS4 body
    rb = ReportBuilder(doc)
    write_report_body(rb)

    # 4. Build Front Matter (TOC, Abbreviations, Figures List, Tables List)
    build_front_matter(doc, rb.toc_entries, rb.figures, rb.tables_meta)

    # 5. Add clean Roman/Arabic page numbers to Section 1 & Section 2 footers
    add_page_number_to_footer(doc.sections[1], num_format="lowerRoman", start_at=1)
    add_page_number_to_footer(doc.sections[2], num_format="decimal", start_at=1)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUTPUT_PATH))
    print(f"Saved DACS4 report to: {OUTPUT_PATH}")

    # 6. Programmatic QA verification
    remnants = verify_zero_remnants(OUTPUT_PATH)
    assert len(remnants) == 0, f"Found stale DACS2 remnants: {remnants[:5]}"
    print("Zero-remnant check: PASSED (0 stale keywords across paragraphs, tables, headers, footers)")

    # Word count (body chapters: from MỞ ĐẦU to KẾT LUẬN)
    out_doc = docx.Document(str(OUTPUT_PATH))
    in_body = False
    body_words = 0
    total_words = 0
    for p in out_doc.paragraphs:
        txt = p.text.strip()
        w = len(txt.split())
        total_words += w
        if txt == "MỞ ĐẦU":
            in_body = True
        elif txt == "TÀI LIỆU THAM KHẢO":
            in_body = False
        if in_body:
            body_words += w
    for t in out_doc.tables[1:]:  # exclude Table 0 (Abbreviations)
        for row in t.rows:
            for cell in row.cells:
                body_words += len(cell.text.split())

    print(f"Total paragraphs: {len(out_doc.paragraphs)}, Tables: {len(out_doc.tables)}, Figures: {len(rb.figures)}")
    print(f"Body words (MỞ ĐẦU -> KẾT LUẬN, incl. body tables): {body_words}")
    print(f"Total document words (paragraphs + all tables): {total_words + sum(len(c.text.split()) for t in out_doc.tables for r in t.rows for c in r.cells)}")


if __name__ == "__main__":
    main()
