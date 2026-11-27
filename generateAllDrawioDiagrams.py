# -*- coding: utf-8 -*-
"""
Diagram Generator for Heli Platform (DACS4)
RE-DRAWN 100% IN ACCORDANCE WITH THE USER'S REPORT TEMPLATE (BAO CAO DACS2):
- Use Case: Classic central-hub architecture with 'Đăng nhập' & 'Đăng xuất' in the center,
  Actor on left & right, <<in>> (include) and <<ex>> (extend) dashed arrows.
- Class Diagram: Classic UML Class layout (White background, black border, 3-section, multiplicity 1..*, generalization).
- Activity Diagram: Clean 2-lane / 3-lane vertical swimlanes with 'Quá trình ...' title, black start circle,
  rounded action boxes, decision diamonds ('Có' / 'Không'), bullseye end state.
- Sequence Diagram: Framed sequence diagrams with 'Trình tự ...' title, Actor lifeline + Hệ_thống + CSDL cylinder,
  alt / loop frames with top-left tabs, dashed return messages, repeated bottom headers.
"""

import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

DOCS_DIR = os.path.join(os.path.dirname(__file__), 'docs')
os.makedirs(DOCS_DIR, exist_ok=True)

def escape_xml_attr(text):
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )

def wrap_drawio(diagrams):
    xml = ['<?xml version="1.0" encoding="UTF-8"?>']
    xml.append('<mxfile host="app.diagrams.net" modified="2026-11-23T18:00:00.000Z" agent="DACS4-VKU-Report-Style" version="24.0.0">')
    for d_id, d_name, d_content in diagrams:
        safe_name = escape_xml_attr(d_name)
        xml.append(f'  <diagram id="{d_id}" name="{safe_name}">')
        xml.append('    <mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1600" pageHeight="1100" math="0" shadow="0">')
        xml.append('      <root>')
        xml.append('        <mxCell id="0" />')
        xml.append('        <mxCell id="1" parent="0" />')
        xml.append(d_content)
        xml.append('      </root>')
        xml.append('    </mxGraphModel>')
        xml.append('  </diagram>')
    xml.append('</mxfile>')
    return '\n'.join(xml)

def save_diagram(filename, d_id, d_name, d_content):
    path = os.path.join(DOCS_DIR, filename)
    content = wrap_drawio([(d_id, d_name, d_content)])
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f" [OK] {filename}")
# ==============================================================================
# 1. USE CASE TOÀN HỆ THỐNG (THEO MẪU HÌNH 1 / image2.png)
# ==============================================================================
def get_uc_report_style():
    return """
    <!-- Outer System Boundary Frame -->
    <mxCell id="sys_box" value="HỆ THỐNG NỀN TẢNG TÂM SỰ ẨN DANH &amp; BẢO VỆ NGƯỜI DÙNG HELI" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;verticalAlign=top;fontStyle=1;fontSize=14;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="120" y="40" width="1360" height="920" as="geometry" />
    </mxCell>

    <!-- Actors -->
    <!-- Left Actors: Khách & Người dùng -->
    <mxCell id="act_guest" value="Khách vãng lai" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1.2;fontColor=#000000;fontSize=12;" vertex="1" parent="1">
      <mxGeometry x="35" y="160" width="45" height="85" as="geometry" />
    </mxCell>

    <mxCell id="act_user" value="Người dùng" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1.2;fontColor=#000000;fontSize=12;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="35" y="520" width="45" height="85" as="geometry" />
    </mxCell>

    <!-- Right Actors: Quản trị viên & AI -->
    <mxCell id="act_ai" value="Trợ lý AI Gemini" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1.2;fontColor=#000000;fontSize=12;" vertex="1" parent="1">
      <mxGeometry x="1515" y="220" width="45" height="85" as="geometry" />
    </mxCell>

    <mxCell id="act_admin" value="Quản trị viên" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1.2;fontColor=#000000;fontSize=12;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="1515" y="600" width="45" height="85" as="geometry" />
    </mxCell>

    <!-- CENTRAL HUBS: Đăng nhập & Đăng xuất (Like image2.png) -->
    <mxCell id="uc_login" value="Đăng nhập" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.5;fontStyle=1;fontSize=12;fontColor=#000000;" vertex="1" parent="sys_box">
      <mxGeometry x="600" y="240" width="160" height="50" as="geometry" />
    </mxCell>

    <mxCell id="uc_logout" value="Đăng xuất" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.5;fontStyle=1;fontSize=12;fontColor=#000000;" vertex="1" parent="sys_box">
      <mxGeometry x="600" y="620" width="160" height="50" as="geometry" />
    </mxCell>

    <!-- ================= LEFT USE CASES (Người dùng / Khách) ================= -->
    <!-- 1. Dang ky -->
    <mxCell id="uc_reg" value="Đăng ký" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="80" y="70" width="140" height="40" as="geometry" /></mxCell>

    <!-- 2. Khoi phuc tai khoan -->
    <mxCell id="uc_recover" value="Khôi phục tài khoản" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="80" y="150" width="150" height="42" as="geometry" /></mxCell>
    <mxCell id="uc_rec_code" value="Mã Recovery Code O(1)" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="270" y="150" width="130" height="38" as="geometry" /></mxCell>

    <!-- 3. Dang bai viet -->
    <mxCell id="uc_post" value="Đăng bài viết" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="80" y="250" width="140" height="42" as="geometry" /></mxCell>
    <mxCell id="uc_p_mood" value="Chọn tâm trạng &amp; chủ đề" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="270" y="230" width="140" height="38" as="geometry" /></mxCell>
    <mxCell id="uc_p_img" value="Đính kèm ảnh SVG" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="270" y="280" width="130" height="38" as="geometry" /></mxCell>

    <!-- 4. Quan ly bai viet & tuong tac -->
    <mxCell id="uc_interact" value="Quản lý bài viết" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="80" y="370" width="140" height="42" as="geometry" /></mxCell>
    <mxCell id="uc_like" value="Thả tim" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="260" y="340" width="90" height="35" as="geometry" /></mxCell>
    <mxCell id="uc_comm" value="Bình luận" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="360" y="355" width="90" height="35" as="geometry" /></mxCell>
    <mxCell id="uc_save" value="Lưu bài viết" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="260" y="405" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="uc_rep_post" value="Báo cáo vi phạm" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="370" y="415" width="110" height="35" as="geometry" /></mxCell>

    <!-- 5. Tam su cung AI -->
    <mxCell id="uc_ai_chat" value="Tâm sự cùng AI" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="80" y="520" width="140" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_ai_1" value="Heli Lắng Nghe" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="260" y="480" width="105" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_ai_2" value="An Nhiên Chữa Lành" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="380" y="500" width="120" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_ai_3" value="Minh Trí Giải Quyết" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="270" y="555" width="120" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_ai_hist" value="Lưu lịch sử chat AI" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="400" y="565" width="115" height="36" as="geometry" /></mxCell>

    <!-- 6. Theo doi cam xuc & Tu cham soc -->
    <mxCell id="uc_mood" value="Theo dõi cảm xúc" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="80" y="680" width="140" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_m_chal" value="Thử thách 7 ngày" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="270" y="660" width="115" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_m_breath" value="Luyện thở 4-7-8" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="270" y="720" width="115" height="36" as="geometry" /></mxCell>

    <!-- 7. Tro chuyen 1-1 -->
    <mxCell id="uc_chat11" value="Trò chuyện 1-1" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="80" y="820" width="140" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_listen_mode" value="Bật/Tắt sẵn sàng lắng nghe" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="260" y="800" width="150" height="38" as="geometry" /></mxCell>
    <mxCell id="uc_shield_scan" value="AI Safety Shield quét rủi ro" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="260" y="855" width="155" height="40" as="geometry" /></mxCell>

    <!-- ================= RIGHT USE CASES (Admin & AI) ================= -->
    <!-- 8. Quan ly san pham / Quan ly nguoi dung -->
    <mxCell id="uc_adm_users" value="Quản lý người dùng" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="1140" y="120" width="150" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_lock" value="Khóa tài khoản" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="960" y="90" width="110" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_unlock" value="Mở khóa tài khoản" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="960" y="145" width="120" height="36" as="geometry" /></mxCell>

    <!-- 9. Quan ly bai viet (Admin) -->
    <mxCell id="uc_adm_posts" value="Quản lý bài viết" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="1140" y="270" width="150" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_hide_post" value="Ẩn bài viết" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="960" y="245" width="105" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_del_post" value="Xóa bài vi phạm" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="960" y="300" width="115" height="36" as="geometry" /></mxCell>

    <!-- 10. Xem thong ke doanh thu / thong ke he thong -->
    <mxCell id="uc_adm_stats" value="Xem thống kê hệ thống" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="1140" y="440" width="155" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_st_users" value="Thống kê người dùng" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="950" y="415" width="130" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_st_posts" value="Thống kê bài viết" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="950" y="470" width="130" height="36" as="geometry" /></mxCell>

    <!-- 11. Xu ly bao cao -->
    <mxCell id="uc_adm_rep" value="Xử lý báo cáo vi phạm" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="1140" y="610" width="155" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_res_ok" value="Duyệt vi phạm" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="960" y="585" width="110" height="36" as="geometry" /></mxCell>
    <mxCell id="uc_res_dis" value="Bác bỏ báo cáo" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="960" y="635" width="110" height="36" as="geometry" /></mxCell>

    <!-- 12. Nhat ky an toan Safety Logs -->
    <mxCell id="uc_adm_audit" value="Xem nhật ký kiểm toán" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="1140" y="780" width="155" height="45" as="geometry" /></mxCell>
    <mxCell id="uc_audit_logs" value="Nhật ký Safety Logs" style="ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontSize=10;fontColor=#000000;" vertex="1" parent="sys_box"><mxGeometry x="960" y="785" width="130" height="36" as="geometry" /></mxCell>

    <!-- ================= CONNECTIONS ================= -->
    <!-- Solid lines from Left Actors to Use Cases -->
    <mxCell id="lnk_g_reg" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_guest" target="uc_reg"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_g_rec" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_guest" target="uc_recover"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_u_post" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_user" target="uc_post"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_u_interact" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_user" target="uc_interact"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_u_ai" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_user" target="uc_ai_chat"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_u_mood" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_user" target="uc_mood"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_u_chat" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_user" target="uc_chat11"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- Solid lines from Right Actors to Use Cases -->
    <mxCell id="lnk_adm_users" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_admin" target="uc_adm_users"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_adm_posts" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_admin" target="uc_adm_posts"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_adm_stats" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_admin" target="uc_adm_stats"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_adm_rep" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_admin" target="uc_adm_rep"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_adm_audit" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_admin" target="uc_adm_audit"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lnk_ai_scan" style="strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="act_ai" target="uc_shield_scan"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="1480" y="900" /><mxPoint x="430" y="900" /></Array></mxGeometry></mxCell>

    <!-- DASHED INCLUDES TO CENTRAL HUB: <<in>> to uc_login (Like image2.png) -->
    <mxCell id="inc_post_log" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_post" target="uc_login"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="inc_int_log" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_interact" target="uc_login"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="inc_ai_log" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_ai_chat" target="uc_login"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="inc_adm_u_log" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_adm_users" target="uc_login"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="inc_adm_p_log" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_adm_posts" target="uc_login"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- DASHED INCLUDES TO CENTRAL HUB: <<in>> to uc_logout (Like image2.png) -->
    <mxCell id="inc_mood_out" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_mood" target="uc_logout"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="inc_chat_out" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_chat11" target="uc_logout"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="inc_adm_s_out" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_adm_stats" target="uc_logout"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="inc_adm_r_out" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_adm_rep" target="uc_logout"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- DASHED EXTENDS & INCLUDES TO SUB-CASES: <<ex>> / <<in>> (Like image2.png) -->
    <mxCell id="ex_p_mood" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_p_mood" target="uc_post"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_p_img" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_p_img" target="uc_post"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_rec_code" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_rec_code" target="uc_recover"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_like" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_like" target="uc_interact"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_comm" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_comm" target="uc_interact"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_save" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_save" target="uc_interact"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_rep" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_rep_post" target="uc_interact"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_ai1" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_ai_1" target="uc_ai_chat"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_ai2" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_ai_2" target="uc_ai_chat"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_ai3" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_ai_3" target="uc_ai_chat"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_ai_hist" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_ai_chat" target="uc_ai_hist"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_chal" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_m_chal" target="uc_mood"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_breath" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_m_breath" target="uc_mood"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_listen" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_listen_mode" target="uc_chat11"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="in_shield" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_chat11" target="uc_shield_scan"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_lock" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_lock" target="uc_adm_users"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_unlock" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_unlock" target="uc_adm_users"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_hide" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_hide_post" target="uc_adm_posts"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_del" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_del_post" target="uc_adm_posts"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_st_u" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_st_users" target="uc_adm_stats"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_st_p" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_st_posts" target="uc_adm_stats"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="ex_res_ok" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_res_ok" target="uc_adm_rep"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_res_dis" value="&amp;lt;&amp;lt;ex&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_res_dis" target="uc_adm_rep"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ex_audit" value="&amp;lt;&amp;lt;in&amp;gt;&amp;gt;" style="edgeStyle=orthogonalEdgeStyle;dashed=1;endArrow=open;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=10;" edge="1" parent="sys_box" source="uc_adm_audit" target="uc_audit_logs"><mxGeometry relative="1" as="geometry" /></mxCell>
    """
# ==============================================================================
# 2. CLASS DIAGRAM (THEO MẪU HÌNH 2 / image3.png)
# ==============================================================================
def get_class_report_style():
    return """
    <!-- Class: NguoiDung (Center Top) -->
    <mxCell id="c_user" value="Người dùng&#xa;---------------------------------&#xa;- maNguoiDung: String&#xa;- tenDangNhap: String&#xa;- matKhau: String&#xa;- vaiTro: String&#xa;- butDanh: String&#xa;- avatarUrl: String&#xa;- recoveryHash: String&#xa;- trangThai: String&#xa;---------------------------------&#xa;+ dangNhap()&#xa;+ dangXuat()&#xa;+ dangKy()&#xa;+ khoiPhucTaiKhoan()&#xa;+ capNhatProfile()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="540" y="40" width="220" height="230" as="geometry" />
    </mxCell>

    <!-- Class: TroLyAI (Left Top - Generalization to NguoiDung) -->
    <mxCell id="c_ai" value="Trợ lý AI&#xa;---------------------------------&#xa;- maTroLy: String&#xa;- phongCach: String&#xa;---------------------------------&#xa;+ langNghe()&#xa;+ chuaLanh()&#xa;+ giaiQuyet()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="220" y="70" width="180" height="130" as="geometry" />
    </mxCell>

    <!-- Class: QuanTriVien (Right Top - Generalization to NguoiDung) -->
    <mxCell id="c_admin" value="Quản trị viên&#xa;---------------------------------&#xa;- quyenQuanTri: String&#xa;---------------------------------&#xa;+ khoaTaiKhoan()&#xa;+ moKhoaTaiKhoan()&#xa;+ xuLyBaoCao()&#xa;+ xemThongKe()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="900" y="70" width="180" height="130" as="geometry" />
    </mxCell>

    <!-- Generalization Arrows (Like image3.png: open triangle) -->
    <mxCell id="gen_ai_user" value="" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=0;endSize=10;strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="c_ai" target="c_user"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="gen_adm_user" value="" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=0;endSize=10;strokeColor=#000000;strokeWidth=1;" edge="1" parent="1" source="c_admin" target="c_user"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- Class: BaiViet (Center) -->
    <mxCell id="c_post" value="Bài viết&#xa;---------------------------------&#xa;- maBaiViet: String&#xa;- maNguoiDung: String&#xa;- noiDung: Text&#xa;- tamTrang: String&#xa;- chuDe: String&#xa;- hinhAnh: String&#xa;- trangThai: String&#xa;- luotThich: Integer&#xa;---------------------------------&#xa;+ taoBaiViet()&#xa;+ duyetTuDong()&#xa;+ capNhatTrangThai()&#xa;+ xoaBaiViet()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="540" y="340" width="220" height="230" as="geometry" />
    </mxCell>

    <!-- Class: BinhLuan (Left Center) -->
    <mxCell id="c_comment" value="Bình luận&#xa;---------------------------------&#xa;- maBinhLuan: String&#xa;- maBaiViet: String&#xa;- maNguoiDung: String&#xa;- noiDung: Text&#xa;- ngayTao: DateTime&#xa;---------------------------------&#xa;+ themBinhLuan()&#xa;+ xoaBinhLuan()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="200" y="370" width="200" height="160" as="geometry" />
    </mxCell>

    <!-- Class: BaoCao (Right Center) -->
    <mxCell id="c_report" value="Báo cáo&#xa;---------------------------------&#xa;- maBaoCao: String&#xa;- maBaiViet: String&#xa;- maNguoiBaoCao: String&#xa;- lyDo: String&#xa;- trangThai: String&#xa;---------------------------------&#xa;+ guiBaoCao()&#xa;+ xuLyBaoCao()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="900" y="370" width="200" height="160" as="geometry" />
    </mxCell>

    <!-- Class: CamXuc (Left Bottom) -->
    <mxCell id="c_mood" value="Cảm xúc&#xa;---------------------------------&#xa;- maCamXuc: String&#xa;- maNguoiDung: String&#xa;- diemSo: Integer&#xa;- nhanCamXuc: String&#xa;- ghiChu: Text&#xa;- loiKhuyenAI: Text&#xa;---------------------------------&#xa;+ luuCamXuc()&#xa;+ layThongKe14Ngay()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="200" y="650" width="200" height="180" as="geometry" />
    </mxCell>

    <!-- Class: ThuThach7Ngay (Center Bottom) -->
    <mxCell id="c_challenge" value="Thử thách 7 ngày&#xa;---------------------------------&#xa;- maThuThach: String&#xa;- maNguoiDung: String&#xa;- soNgay: Integer&#xa;- tenNhiemVu: String&#xa;- hoanThanh: Boolean&#xa;---------------------------------&#xa;+ danhDauHoanThanh()&#xa;+ tinhHuyHieu()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="540" y="650" width="220" height="170" as="geometry" />
    </mxCell>

    <!-- Class: NhatKyAnToan (Right Bottom) -->
    <mxCell id="c_safety" value="Nhật ký an toàn&#xa;---------------------------------&#xa;- maNhatKy: String&#xa;- maPhienChat: String&#xa;- mucDoRuiRo: String&#xa;- chiTietViPham: Text&#xa;- thoiGian: DateTime&#xa;---------------------------------&#xa;+ ghiNhanRuiRo()&#xa;+ xemLichSu()" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="1">
      <mxGeometry x="900" y="650" width="200" height="170" as="geometry" />
    </mxCell>

    <!-- Associations & Multiplicity (Like image3.png: orthogonal lines, labels '1', '*') -->
    <!-- NguoiDung - BaiViet (1 to *) -->
    <mxCell id="rel_u_post" value="1                                   *" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="c_user" target="c_post"><mxGeometry relative="1" as="geometry" /></mxCell>
    
    <!-- BaiViet - BinhLuan (* to 1) -->
    <mxCell id="rel_p_comm" value="*                       1" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="c_comment" target="c_post"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- BaiViet - BaoCao (1 to *) -->
    <mxCell id="rel_p_rep" value="1                       *" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="c_post" target="c_report"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- NguoiDung - CamXuc (1 to *) -->
    <mxCell id="rel_u_mood" value="1                                         *" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="c_user" target="c_mood"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="490" y="160" /><mxPoint x="490" y="735" /></Array></mxGeometry></mxCell>

    <!-- NguoiDung - ThuThach7Ngay (1 to 7) -->
    <mxCell id="rel_u_chal" value="1                       7" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="c_post" target="c_challenge"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- NguoiDung - NhatKyAnToan (1 to *) -->
    <mxCell id="rel_u_safety" value="1                                         *" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#000000;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="c_user" target="c_safety"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="820" y="160" /><mxPoint x="820" y="735" /></Array></mxGeometry></mxCell>
    """
# ==============================================================================
# 3. ACTIVITY DIAGRAMS (THEO MẪU HÌNH 3, 4, 5 / image4.png, image5.png)
# ==============================================================================
def get_act_post_report_style():
    return """
    <!-- Title at Top Center -->
    <mxCell id="t_post" value="Quá trình Đăng bài viết (Kiểm duyệt AI)" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="350" y="20" width="350" height="30" as="geometry" />
    </mxCell>

    <!-- Swimlanes: Người dùng & Hệ thống -->
    <mxCell id="lane_u" value="Người dùng" style="swimlane;startSize=30;fillColor=none;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=13;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="80" y="60" width="440" height="880" as="geometry" /></mxCell>
    <mxCell id="lane_s" value="Hệ thống" style="swimlane;startSize=30;fillColor=none;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=13;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="520" y="60" width="480" height="880" as="geometry" /></mxCell>

    <!-- Start Node (Solid black circle) -->
    <mxCell id="p_start" value="" style="ellipse;fillColor=#000000;strokeColor=none;" vertex="1" parent="lane_u"><mxGeometry x="205" y="45" width="26" height="26" as="geometry" /></mxCell>

    <!-- User steps -->
    <mxCell id="pu_1" value="Đăng nhập hệ thống" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_u"><mxGeometry x="135" y="95" width="165" height="40" as="geometry" /></mxCell>
    <mxCell id="pu_2" value="Chọn chức năng 'Đăng bài viết'" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_u"><mxGeometry x="135" y="165" width="165" height="40" as="geometry" /></mxCell>
    <mxCell id="pu_3" value="Nhập nội dung, chọn tâm trạng&#xa;&amp; chọn hình minh họa SVG" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_u"><mxGeometry x="120" y="235" width="195" height="45" as="geometry" /></mxCell>
    <mxCell id="pu_4" value="Xác nhận chia sẻ bài viết" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;fontStyle=1;" vertex="1" parent="lane_u"><mxGeometry x="135" y="315" width="165" height="40" as="geometry" /></mxCell>
    <mxCell id="pu_err" value="Hiển thị thông báo vi phạm&#xa;&amp; lý do bài viết bị từ chối" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_u"><mxGeometry x="30" y="550" width="180" height="45" as="geometry" /></mxCell>
    <mxCell id="pu_end_err" value="" style="ellipse;shape=endState;fillColor=#000000;strokeColor=#FFFFFF;strokeWidth=2;" vertex="1" parent="lane_u"><mxGeometry x="105" y="630" width="26" height="26" as="geometry" /></mxCell>
    <mxCell id="pu_feed" value="Hiển thị bài viết trên Bảng tin&#xa;&amp; hiển thị lời an ủi từ AI Heli" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_u"><mxGeometry x="125" y="750" width="185" height="45" as="geometry" /></mxCell>
    <mxCell id="pu_end_ok" value="" style="ellipse;shape=endState;fillColor=#000000;strokeColor=#FFFFFF;strokeWidth=2;" vertex="1" parent="lane_u"><mxGeometry x="205" y="830" width="26" height="26" as="geometry" /></mxCell>

    <!-- System steps -->
    <mxCell id="ps_auth" value="Xác thực phiên đăng nhập hợp lệ" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_s"><mxGeometry x="135" y="165" width="200" height="40" as="geometry" /></mxCell>
    <mxCell id="ps_ai_scan" value="Kích hoạt AI Gemini quét kiểm duyệt&#xa;độc hại, kích động &amp; tự hại" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_s"><mxGeometry x="130" y="315" width="210" height="45" as="geometry" /></mxCell>
    <mxCell id="ps_dec" value="Bài viết hợp lệ?" style="rhombus;fillColor=#FFFFFF;strokeColor=#000000;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_s"><mxGeometry x="175" y="410" width="120" height="50" as="geometry" /></mxCell>
    <mxCell id="ps_rej" value="Cập nhật trạng thái REJECTED&#xa;&amp; ghi nhận lý do vào CSDL" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_s"><mxGeometry x="30" y="490" width="190" height="45" as="geometry" /></mxCell>
    <mxCell id="ps_appr" value="Lưu bài viết vào CSDL (APPROVED)&#xa;&amp; tự động tạo bình luận an ủi của Heli" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_s"><mxGeometry x="250" y="490" width="210" height="45" as="geometry" /></mxCell>
    <mxCell id="ps_broad" value="Cập nhật bộ đếm &amp; phản hồi thành công" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_s"><mxGeometry x="250" y="660" width="210" height="40" as="geometry" /></mxCell>

    <!-- Connections -->
    <mxCell id="pe1" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="p_start" target="pu_1"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe2" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="pu_1" target="pu_2"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe3" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="pu_2" target="ps_auth"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe4" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ps_auth" target="pu_3"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="755" y="295" /><mxPoint x="298" y="295" /></Array></mxGeometry></mxCell>
    <mxCell id="pe5" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="pu_3" target="pu_4"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe6" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="pu_4" target="ps_ai_scan"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe7" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ps_ai_scan" target="ps_dec"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe8" value="Không" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;fontSize=10;" edge="1" parent="1" source="ps_dec" target="ps_rej"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="645" y="495" /></Array></mxGeometry></mxCell>
    <mxCell id="pe9" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ps_rej" target="pu_err"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe10" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="pu_err" target="pu_end_err"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe11" value="Có" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;fontSize=10;" edge="1" parent="1" source="ps_dec" target="ps_appr"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="875" y="495" /></Array></mxGeometry></mxCell>
    <mxCell id="pe12" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ps_appr" target="ps_broad"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="pe13" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ps_broad" target="pu_feed"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="875" y="832" /><mxPoint x="300" y="832" /></Array></mxGeometry></mxCell>
    <mxCell id="pe14" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="pu_feed" target="pu_end_ok"><mxGeometry relative="1" as="geometry" /></mxCell>
    """

def get_act_recover_report_style():
    return """
    <!-- Title at Top Center -->
    <mxCell id="t_rec" value="Quá trình Khôi phục tài khoản (Recovery Code O(1))" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="320" y="20" width="420" height="30" as="geometry" />
    </mxCell>

    <mxCell id="lane_ru" value="Người dùng" style="swimlane;startSize=30;fillColor=none;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=13;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="80" y="60" width="440" height="840" as="geometry" /></mxCell>
    <mxCell id="lane_rs" value="Hệ thống" style="swimlane;startSize=30;fillColor=none;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=13;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="520" y="60" width="480" height="840" as="geometry" /></mxCell>

    <mxCell id="r_start" value="" style="ellipse;fillColor=#000000;strokeColor=none;" vertex="1" parent="lane_ru"><mxGeometry x="205" y="45" width="26" height="26" as="geometry" /></mxCell>
    <mxCell id="ru_1" value="Chọn 'Quên mật khẩu / Khôi phục'" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ru"><mxGeometry x="120" y="95" width="195" height="40" as="geometry" /></mxCell>
    <mxCell id="ru_2" value="Nhập mã Recovery Code (16 ký tự)&#xa;&amp; Mật khẩu mới mong muốn" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ru"><mxGeometry x="115" y="165" width="205" height="45" as="geometry" /></mxCell>
    <mxCell id="ru_3" value="Xác nhận khôi phục tài khoản" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;fontStyle=1;" vertex="1" parent="lane_ru"><mxGeometry x="125" y="245" width="185" height="40" as="geometry" /></mxCell>
    <mxCell id="ru_err" value="Hiển thị thông báo: 'Mã khôi phục&#xa;không tồn tại hoặc không hợp lệ'" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ru"><mxGeometry x="30" y="450" width="195" height="45" as="geometry" /></mxCell>
    <mxCell id="ru_end_fail" value="" style="ellipse;shape=endState;fillColor=#000000;strokeColor=#FFFFFF;strokeWidth=2;" vertex="1" parent="lane_ru"><mxGeometry x="115" y="530" width="26" height="26" as="geometry" /></mxCell>
    <mxCell id="ru_ok" value="Tự động đăng nhập &amp; điều hướng&#xa;vào Bảng tin chính của hệ thống" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ru"><mxGeometry x="120" y="700" width="195" height="45" as="geometry" /></mxCell>
    <mxCell id="ru_end_ok" value="" style="ellipse;shape=endState;fillColor=#000000;strokeColor=#FFFFFF;strokeWidth=2;" vertex="1" parent="lane_ru"><mxGeometry x="205" y="780" width="26" height="26" as="geometry" /></mxCell>

    <mxCell id="rs_norm" value="Chuẩn hóa mã chuỗi (xóa khoảng trắng, UPPER)&#xa;&amp; Băm SHA-256 tìm kiếm O(1)" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_rs"><mxGeometry x="120" y="240" width="240" height="50" as="geometry" /></mxCell>
    <mxCell id="rs_dec" value="Tìm thấy tài khoản?" style="rhombus;fillColor=#FFFFFF;strokeColor=#000000;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_rs"><mxGeometry x="175" y="340" width="130" height="50" as="geometry" /></mxCell>
    <mxCell id="rs_fail" value="Phản hồi HTTP 400 Bad Request" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_rs"><mxGeometry x="30" y="430" width="190" height="40" as="geometry" /></mxCell>
    <mxCell id="rs_ok_db" value="Băm mật khẩu mới bằng Bcrypt,&#xa;UPDATE CSDL &amp; Cấp Token JWT" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_s"><mxGeometry x="250" y="430" width="200" height="45" as="geometry" /></mxCell>

    <mxCell id="re1" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="r_start" target="ru_1"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="re2" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ru_1" target="ru_2"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="re3" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ru_2" target="ru_3"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="re4" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ru_3" target="rs_norm"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="re5" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="rs_norm" target="rs_dec"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="re6" value="Không" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;fontSize=10;" edge="1" parent="1" source="rs_dec" target="rs_fail"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="645" y="420" /></Array></mxGeometry></mxCell>
    <mxCell id="re7" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="rs_fail" target="ru_err"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="re8" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ru_err" target="ru_end_fail"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="re9" value="Có" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;fontSize=10;" edge="1" parent="1" source="rs_dec" target="rs_ok_db"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="870" y="420" /></Array></mxGeometry></mxCell>
    <mxCell id="re10" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="rs_ok_db" target="ru_ok"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="870" y="780" /><mxPoint x="295" y="780" /></Array></mxGeometry></mxCell>
    <mxCell id="re11" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ru_ok" target="ru_end_ok"><mxGeometry relative="1" as="geometry" /></mxCell>
    """

def get_act_safety_report_style():
    return """
    <!-- Title at Top Center -->
    <mxCell id="t_safe" value="Quá trình Quét an toàn AI Safety Shield trong chat Realtime" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="300" y="20" width="460" height="30" as="geometry" />
    </mxCell>

    <mxCell id="lane_su" value="Người gửi" style="swimlane;startSize=30;fillColor=none;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=13;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="60" y="60" width="310" height="840" as="geometry" /></mxCell>
    <mxCell id="lane_ss" value="Hệ thống (Socket.IO &amp; AI Safety)" style="swimlane;startSize=30;fillColor=none;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=13;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="370" y="60" width="380" height="840" as="geometry" /></mxCell>
    <mxCell id="lane_sr" value="Người nhận" style="swimlane;startSize=30;fillColor=none;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=13;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="750" y="60" width="310" height="840" as="geometry" /></mxCell>

    <mxCell id="s_start" value="" style="ellipse;fillColor=#000000;strokeColor=none;" vertex="1" parent="lane_su"><mxGeometry x="140" y="45" width="26" height="26" as="geometry" /></mxCell>
    <mxCell id="su_1" value="Nhập nội dung &amp; bấm Gửi tin nhắn" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_su"><mxGeometry x="60" y="95" width="190" height="40" as="geometry" /></mxCell>
    <mxCell id="su_warn" value="Hiển thị cảnh báo nội dung nhạy cảm" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_su"><mxGeometry x="60" y="450" width="190" height="40" as="geometry" /></mxCell>

    <mxCell id="ss_sock" value="Tiếp nhận gói tin socket 'send_message'&#xa;&amp; gửi tới AI Safety Shield quét rủi ro" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ss"><mxGeometry x="70" y="95" width="240" height="45" as="geometry" /></mxCell>
    <mxCell id="ss_dec" value="Mức độ rủi ro?" style="rhombus;fillColor=#FFFFFF;strokeColor=#000000;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ss"><mxGeometry x="130" y="210" width="120" height="50" as="geometry" /></mxCell>
    <mxCell id="ss_danger" value="Ghi nhật ký vào safetyAuditLogs&#xa;&amp; phát cảnh báo nguy hiểm DANGER" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ss"><mxGeometry x="10" y="320" width="200" height="45" as="geometry" /></mxCell>
    <mxCell id="ss_safe" value="Chuyển tiếp tin nhắn an toàn&#xa;tới socket của Người nhận" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_ss"><mxGeometry x="190" y="580" width="180" height="45" as="geometry" /></mxCell>

    <mxCell id="sr_danger" value="BẬT MODAL CẢNH BÁO ĐỎ:&#xa;Phát hiện dấu hiệu lừa đảo!&#xa;(Cung cấp nút Chặn &amp; Báo cáo)" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;fontStyle=1;" vertex="1" parent="lane_sr"><mxGeometry x="50" y="320" width="205" height="55" as="geometry" /></mxCell>
    <mxCell id="sr_recv" value="Hiển thị tin nhắn trò chuyện&#xa;bình thường trên khung chat" style="rounded=1;arcSize=40;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;fontColor=#000000;" vertex="1" parent="lane_sr"><mxGeometry x="60" y="580" width="190" height="45" as="geometry" /></mxCell>
    <mxCell id="sr_end" value="" style="ellipse;shape=endState;fillColor=#000000;strokeColor=#FFFFFF;strokeWidth=2;" vertex="1" parent="lane_sr"><mxGeometry x="140" y="690" width="26" height="26" as="geometry" /></mxCell>

    <mxCell id="se1" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="s_start" target="su_1"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="se2" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="su_1" target="ss_sock"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="se3" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ss_sock" target="ss_dec"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="se4" value="DANGER / WARNING" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;fontSize=10;" edge="1" parent="1" source="ss_dec" target="ss_danger"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="480" y="300" /></Array></mxGeometry></mxCell>
    <mxCell id="se5" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ss_danger" target="sr_danger"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="se6" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ss_danger" target="su_warn"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="480" y="440" /><mxPoint x="215" y="440" /></Array></mxGeometry></mxCell>
    <mxCell id="se7" value="SAFE (An toàn)" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;fontSize=10;" edge="1" parent="1" source="ss_dec" target="ss_safe"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="650" y="300" /></Array></mxGeometry></mxCell>
    <mxCell id="se8" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="ss_safe" target="sr_recv"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="se9" style="strokeColor=#000000;strokeWidth=1;endArrow=block;endFill=1;" edge="1" parent="1" source="sr_recv" target="sr_end"><mxGeometry relative="1" as="geometry" /></mxCell>
    """
# ==============================================================================
# 4. SEQUENCE DIAGRAMS (THEO MẪU HÌNH 6, 7, 8 / image7.png, image8.png, image9.png)
# ==============================================================================
def get_seq_post_report_style():
    return """
    <!-- Outer Border Frame -->
    <mxCell id="f_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1">
      <mxGeometry x="60" y="30" width="880" height="920" as="geometry" />
    </mxCell>

    <!-- Title at Top Center -->
    <mxCell id="t_seq" value="Trình tự Đăng bài viết (Kiểm duyệt AI)" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="340" y="45" width="320" height="30" as="geometry" />
    </mxCell>

    <!-- Top Lifeline Headers -->
    <mxCell id="act_top" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="135" y="90" width="30" height="60" as="geometry" />
    </mxCell>
    <mxCell id="sys_top" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="460" y="115" width="100" height="35" as="geometry" />
    </mxCell>
    <mxCell id="db_top" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="815" y="95" width="50" height="55" as="geometry" />
    </mxCell>

    <!-- Bottom Lifeline Headers (Repeated like image7.png) -->
    <mxCell id="act_bot" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=top;verticalAlign=bottom;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="135" y="860" width="30" height="60" as="geometry" />
    </mxCell>
    <mxCell id="sys_bot" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="460" y="875" width="100" height="35" as="geometry" />
    </mxCell>
    <mxCell id="db_bot" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="815" y="865" width="50" height="55" as="geometry" />
    </mxCell>

    <!-- Dashed Vertical Lifelines -->
    <mxCell id="line_act" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="act_top" target="act_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_sys" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="sys_top" target="sys_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_db" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="db_top" target="db_bot"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- 1. Dang nhap -->
    <mxCell id="m1" value="Đăng nhập (Tài khoản, Mật khẩu)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="150" y="180" as="sourcePoint" /><mxPoint x="510" y="180" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m2" value="Xác thực thông tin tài khoản" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="210" as="sourcePoint" /><mxPoint x="840" y="210" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m3" value="Trả về kết quả xác thực" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="840" y="235" as="sourcePoint" /><mxPoint x="510" y="235" as="targetPoint" /></mxGeometry>
    </mxCell>

    <!-- alt Fragment: [Đăng nhập thành công] / [Đăng nhập thất bại] -->
    <mxCell id="alt_main" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1">
      <mxGeometry x="75" y="255" width="850" height="585" as="geometry" />
    </mxCell>
    <mxCell id="tab_alt" value="alt" style="shape=card;whiteSpace=wrap;html=1;size=15;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.5;fontStyle=1;fontSize=11;align=center;" vertex="1" parent="1">
      <mxGeometry x="75" y="255" width="60" height="22" as="geometry" />
    </mxCell>
    <mxCell id="guard_ok" value="[Đăng nhập thành công]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="145" y="257" width="180" height="20" as="geometry" />
    </mxCell>

    <mxCell id="m4" value="Yêu cầu mở chức năng 'Đăng bài viết'" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="150" y="295" as="sourcePoint" /><mxPoint x="510" y="295" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m5" value="Hiển thị Form soạn bài, danh sách thẻ tâm trạng &amp; ảnh SVG" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="325" as="sourcePoint" /><mxPoint x="150" y="325" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m6" value="Gửi bài viết (Nội dung, Tâm trạng, Ảnh minh họa)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="150" y="365" as="sourcePoint" /><mxPoint x="510" y="365" as="targetPoint" /></mxGeometry>
    </mxCell>

    <!-- Sub alt: [Kiểm duyệt nội dung qua AI Gemini] -->
    <mxCell id="alt_mod" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.2;" vertex="1" parent="1">
      <mxGeometry x="90" y="395" width="820" height="340" as="geometry" />
    </mxCell>
    <mxCell id="tab_alt_mod" value="alt" style="shape=card;whiteSpace=wrap;html=1;size=15;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;align=center;" vertex="1" parent="1">
      <mxGeometry x="90" y="395" width="55" height="20" as="geometry" />
    </mxCell>
    <mxCell id="guard_mod_ok" value="[Nội dung an toàn &amp; hợp lệ]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="155" y="396" width="180" height="20" as="geometry" />
    </mxCell>

    <mxCell id="m7" value="Kích hoạt Gemini inspectAndComfort() quét độc hại &amp; sinh câu an ủi" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="425" as="sourcePoint" /><mxPoint x="510" y="450" as="targetPoint" /><Array as="points"><mxPoint x="545" y="425" /><mxPoint x="545" y="450" /></Array></mxGeometry>
    </mxCell>
    <mxCell id="m8" value="Lưu bài viết vào CSDL (status = 'APPROVED')" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="480" as="sourcePoint" /><mxPoint x="840" y="480" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m9" value="Lưu bình luận an ủi ấm áp từ Trợ lý Heli" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="515" as="sourcePoint" /><mxPoint x="840" y="515" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m10" value="Xác nhận lưu thành công" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="840" y="545" as="sourcePoint" /><mxPoint x="510" y="545" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m11" value="Thông báo 'Đăng bài thành công' &amp; hiển thị lời an ủi từ Heli" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="575" as="sourcePoint" /><mxPoint x="150" y="575" as="targetPoint" /></mxGeometry>
    </mxCell>

    <!-- Sub alt else: [Nội dung vi phạm tiêu chuẩn] -->
    <mxCell id="line_mod_else" value="" style="line;strokeWidth=1;dashed=1;strokeColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="90" y="610" width="820" height="10" as="geometry" />
    </mxCell>
    <mxCell id="guard_mod_fail" value="[Nội dung vi phạm tiêu chuẩn cộng đồng]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="100" y="620" width="260" height="20" as="geometry" />
    </mxCell>
    <mxCell id="m12" value="Ghi nhận trạng thái REJECTED kèm lý do vi phạm" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="655" as="sourcePoint" /><mxPoint x="840" y="655" as="targetPoint" /></mxGeometry>
    </mxCell>
    <mxCell id="m13" value="Thông báo 'Bài viết bị từ chối do vi phạm quy tắc an toàn'" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="695" as="sourcePoint" /><mxPoint x="150" y="695" as="targetPoint" /></mxGeometry>
    </mxCell>

    <!-- Main alt else: [Đăng nhập thất bại] -->
    <mxCell id="line_main_else" value="" style="line;strokeWidth=1;dashed=1;strokeColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="75" y="755" width="850" height="10" as="geometry" />
    </mxCell>
    <mxCell id="guard_fail" value="[Đăng nhập thất bại]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="85" y="765" width="150" height="20" as="geometry" />
    </mxCell>
    <mxCell id="m14" value="Thông báo lỗi đăng nhập (Sai tài khoản hoặc mật khẩu)" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1">
      <mxGeometry relative="1" as="geometry"><mxPoint x="510" y="805" as="sourcePoint" /><mxPoint x="150" y="805" as="targetPoint" /></mxGeometry>
    </mxCell>
    """

def get_seq_chat_safety_report_style():
    return """
    <mxCell id="f_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1">
      <mxGeometry x="50" y="30" width="900" height="920" as="geometry" />
    </mxCell>
    <mxCell id="t_seq" value="Trình tự Trò chuyện Realtime &amp; AI Safety Shield" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="310" y="45" width="380" height="30" as="geometry" />
    </mxCell>

    <!-- Top Headers: Nguoi_dung_A, He_thong, AI_Safety_Shield, CSDL, Nguoi_dung_B -->
    <mxCell id="u1_top" value="Người_dùng_A" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="100" y="90" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_top" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="300" y="115" width="90" height="35" as="geometry" /></mxCell>
    <mxCell id="ai_top" value="AI_Safety" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFBEB;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="490" y="115" width="90" height="35" as="geometry" /></mxCell>
    <mxCell id="db_top" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="680" y="95" width="50" height="55" as="geometry" /></mxCell>
    <mxCell id="u2_top" value="Người_dùng_B" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="840" y="90" width="30" height="60" as="geometry" /></mxCell>

    <!-- Bottom Headers -->
    <mxCell id="u1_bot" value="Người_dùng_A" style="shape=umlActor;verticalLabelPosition=top;verticalAlign=bottom;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="100" y="860" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_bot" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="300" y="875" width="90" height="35" as="geometry" /></mxCell>
    <mxCell id="ai_bot" value="AI_Safety" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFBEB;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="490" y="875" width="90" height="35" as="geometry" /></mxCell>
    <mxCell id="db_bot" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="680" y="865" width="50" height="55" as="geometry" /></mxCell>
    <mxCell id="u2_bot" value="Người_dùng_B" style="shape=umlActor;verticalLabelPosition=top;verticalAlign=bottom;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="840" y="860" width="30" height="60" as="geometry" /></mxCell>

    <!-- Dashed Lifelines -->
    <mxCell id="lu1" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="u1_top" target="u1_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lsys" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="sys_top" target="sys_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lai" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="ai_top" target="ai_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="ldb" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="db_top" target="db_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="lu2" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="u2_top" target="u2_bot"><mxGeometry relative="1" as="geometry" /></mxCell>

    <!-- Messages -->
    <mxCell id="sm1" value="Gửi tin nhắn trong phòng chat 1-1 (Nội dung)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="115" y="190" as="sourcePoint" /><mxPoint x="345" y="190" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="sm2" value="Yêu cầu quét rủi ro trực tuyến (SafetyShield)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="345" y="225" as="sourcePoint" /><mxPoint x="535" y="225" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="sm3" value="Đánh giá 4 nhóm nguy cơ (Lừa đảo, đe dọa, việc làm, riêng tư)" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="535" y="255" as="sourcePoint" /><mxPoint x="535" y="280" as="targetPoint" /><Array as="points"><mxPoint x="570" y="255" /><mxPoint x="570" y="280" /></Array></mxGeometry></mxCell>
    <mxCell id="sm4" value="Trả về kết quả đánh giá { threatLevel, issues }" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="535" y="315" as="sourcePoint" /><mxPoint x="345" y="315" as="targetPoint" /></mxGeometry></mxCell>

    <!-- alt Fragment: [Phát hiện rủi ro DANGER/WARNING] / [Tin nhắn an toàn SAFE] -->
    <mxCell id="salt_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1"><mxGeometry x="65" y="345" width="870" height="495" as="geometry" /></mxCell>
    <mxCell id="stab_alt" value="alt" style="shape=card;whiteSpace=wrap;html=1;size=15;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.5;fontStyle=1;fontSize=11;align=center;" vertex="1" parent="1"><mxGeometry x="65" y="345" width="60" height="22" as="geometry" /></mxCell>
    <mxCell id="sguard_danger" value="[Phát hiện nguy cơ rủi ro: DANGER / WARNING]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="135" y="347" width="280" height="20" as="geometry" /></mxCell>

    <mxCell id="sm5" value="Ghi nhật ký kiểm toán vào safetyAuditLogs" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="345" y="390" as="sourcePoint" /><mxPoint x="705" y="390" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="sm6" value="Xác nhận ghi nhật ký" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="705" y="420" as="sourcePoint" /><mxPoint x="345" y="420" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="sm7" value="Cảnh báo Người_dùng_A: 'Tin nhắn có dấu hiệu vi phạm'" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="345" y="460" as="sourcePoint" /><mxPoint x="115" y="460" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="sm8" value="BẬT MODAL CẢNH BÁO ĐỎ tới Người_dùng_B (Nguy cơ lừa đảo/tống tiền)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1.2;fontStyle=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="345" y="505" as="sourcePoint" /><mxPoint x="855" y="505" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="sm9" value="Cung cấp nút 'Chặn &amp; Báo cáo đối phương' ngay trên Modal" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="345" y="545" as="sourcePoint" /><mxPoint x="855" y="545" as="targetPoint" /></mxGeometry></mxCell>

    <!-- alt else: [Tin nhắn an toàn SAFE] -->
    <mxCell id="sline_else" value="" style="line;strokeWidth=1;dashed=1;strokeColor=#000000;" vertex="1" parent="1"><mxGeometry x="65" y="605" width="870" height="10" as="geometry" /></mxCell>
    <mxCell id="sguard_safe" value="[Tin nhắn an toàn: SAFE]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="75" y="615" width="180" height="20" as="geometry" /></mxCell>
    <mxCell id="sm10" value="Chuyển tiếp tin nhắn an toàn tới Người_dùng_B" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="345" y="660" as="sourcePoint" /><mxPoint x="855" y="660" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="sm11" value="Hiển thị tin nhắn trò chuyện bình thường" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="855" y="700" as="sourcePoint" /><mxPoint x="855" y="725" as="targetPoint" /><Array as="points"><mxPoint x="880" y="700" /><mxPoint x="880" y="725" /></Array></mxGeometry></mxCell>
    <mxCell id="sm12" value="Xác nhận đã gửi tin nhắn thành công" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="345" y="760" as="sourcePoint" /><mxPoint x="115" y="760" as="targetPoint" /></mxGeometry></mxCell>
    """

def get_seq_recover_report_style():
    return """
    <mxCell id="f_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1">
      <mxGeometry x="60" y="30" width="880" height="920" as="geometry" />
    </mxCell>
    <mxCell id="t_seq" value="Trình tự Khôi phục tài khoản (Recovery Code O(1))" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="310" y="45" width="380" height="30" as="geometry" />
    </mxCell>

    <mxCell id="act_top" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="135" y="90" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_top" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="460" y="115" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="db_top" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="815" y="95" width="50" height="55" as="geometry" /></mxCell>

    <mxCell id="act_bot" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=top;verticalAlign=bottom;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="135" y="860" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_bot" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="460" y="875" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="db_bot" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="815" y="865" width="50" height="55" as="geometry" /></mxCell>

    <mxCell id="line_act" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="act_top" target="act_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_sys" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="sys_top" target="sys_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_db" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="db_top" target="db_bot"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="rm1" value="Yêu cầu mở chức năng 'Khôi phục tài khoản'" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="150" y="190" as="sourcePoint" /><mxPoint x="510" y="190" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="rm2" value="Hiển thị Modal nhập Recovery Code (16 ký tự) &amp; Mật khẩu mới" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="225" as="sourcePoint" /><mxPoint x="150" y="225" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="rm3" value="Gửi thông tin khôi phục (Mã 16 ký tự, Mật khẩu mới)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="150" y="270" as="sourcePoint" /><mxPoint x="510" y="270" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="rm4" value="Chuẩn hóa mã chuỗi &amp; băm SHA-256 tìm kiếm O(1)" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="295" as="sourcePoint" /><mxPoint x="510" y="320" as="targetPoint" /><Array as="points"><mxPoint x="545" y="295" /><mxPoint x="545" y="320" /></Array></mxGeometry></mxCell>
    <mxCell id="rm5" value="SELECT * FROM users WHERE recoveryHash = ?" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="350" as="sourcePoint" /><mxPoint x="840" y="350" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="rm6" value="Trả về bản ghi người dùng" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="840" y="380" as="sourcePoint" /><mxPoint x="510" y="380" as="targetPoint" /></mxGeometry></mxCell>

    <mxCell id="ralt_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1"><mxGeometry x="75" y="410" width="850" height="430" as="geometry" /></mxCell>
    <mxCell id="rtab_alt" value="alt" style="shape=card;whiteSpace=wrap;html=1;size=15;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.5;fontStyle=1;fontSize=11;align=center;" vertex="1" parent="1"><mxGeometry x="75" y="410" width="60" height="22" as="geometry" /></mxCell>
    <mxCell id="rguard_ok" value="[Mã khôi phục hợp lệ &amp; tìm thấy tài khoản]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="145" y="412" width="260" height="20" as="geometry" /></mxCell>

    <mxCell id="rm7" value="Băm mật khẩu mới bằng Bcrypt" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="445" as="sourcePoint" /><mxPoint x="510" y="470" as="targetPoint" /><Array as="points"><mxPoint x="545" y="445" /><mxPoint x="545" y="470" /></Array></mxGeometry></mxCell>
    <mxCell id="rm8" value="UPDATE users SET passwordHash = ? WHERE id = ?" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="505" as="sourcePoint" /><mxPoint x="840" y="505" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="rm9" value="Xác nhận cập nhật thành công" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="840" y="535" as="sourcePoint" /><mxPoint x="510" y="535" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="rm10" value="Khởi tạo Access Token JWT phiên đăng nhập mới" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="565" as="sourcePoint" /><mxPoint x="510" y="590" as="targetPoint" /><Array as="points"><mxPoint x="545" y="565" /><mxPoint x="545" y="590" /></Array></mxGeometry></mxCell>
    <mxCell id="rm11" value="Thông báo 'Khôi phục thành công', cấp Token &amp; điều hướng vào Bảng tin" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="630" as="sourcePoint" /><mxPoint x="150" y="630" as="targetPoint" /></mxGeometry></mxCell>

    <mxCell id="rline_else" value="" style="line;strokeWidth=1;dashed=1;strokeColor=#000000;" vertex="1" parent="1"><mxGeometry x="75" y="675" width="850" height="10" as="geometry" /></mxCell>
    <mxCell id="rguard_fail" value="[Mã khôi phục không tồn tại hoặc sai định dạng]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="85" y="685" width="280" height="20" as="geometry" /></mxCell>
    <mxCell id="rm12" value="Thông báo lỗi: 'Mã khôi phục không hợp lệ, vui lòng kiểm tra lại'" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="510" y="740" as="sourcePoint" /><mxPoint x="150" y="740" as="targetPoint" /></mxGeometry></mxCell>
    """

def get_seq_ai_chat_report_style():
    return """
    <mxCell id="f_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1">
      <mxGeometry x="60" y="30" width="880" height="920" as="geometry" />
    </mxCell>
    <mxCell id="t_seq" value="Trình tự Tâm sự cùng Trợ lý AI (Heli Listener / Healing)" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="290" y="45" width="420" height="30" as="geometry" />
    </mxCell>

    <mxCell id="act_top" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="135" y="90" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_top" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="380" y="115" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="ai_top" value="Gemini_AI" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFBEB;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="600" y="115" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="db_top" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="815" y="95" width="50" height="55" as="geometry" /></mxCell>

    <mxCell id="act_bot" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=top;verticalAlign=bottom;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="135" y="860" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_bot" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="380" y="875" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="ai_bot" value="Gemini_AI" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFBEB;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="600" y="875" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="db_bot" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="815" y="865" width="50" height="55" as="geometry" /></mxCell>

    <mxCell id="line_act" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="act_top" target="act_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_sys" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="sys_top" target="sys_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_ai" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="ai_top" target="ai_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_db" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="db_top" target="db_bot"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="am1" value="Chọn 1 trong 3 Trợ lý AI (Heli Lắng Nghe / An Nhiên / Minh Trí)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="150" y="190" as="sourcePoint" /><mxPoint x="430" y="190" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am2" value="Truy vấn lịch sử trò chuyện cũ (aiChatHistory)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="230" as="sourcePoint" /><mxPoint x="840" y="230" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am3" value="Trả về danh sách tin nhắn cũ đã lưu" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="840" y="265" as="sourcePoint" /><mxPoint x="430" y="265" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am4" value="Hiển thị lại toàn bộ lịch sử cuộc trò chuyện" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="300" as="sourcePoint" /><mxPoint x="150" y="300" as="targetPoint" /></mxGeometry></mxCell>

    <!-- Loop: [Cuộc hội thoại tiếp diễn] -->
    <mxCell id="aloop_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1"><mxGeometry x="75" y="340" width="850" height="500" as="geometry" /></mxCell>
    <mxCell id="atab_loop" value="loop" style="shape=card;whiteSpace=wrap;html=1;size=15;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.5;fontStyle=1;fontSize=11;align=center;" vertex="1" parent="1"><mxGeometry x="75" y="340" width="60" height="22" as="geometry" /></mxCell>
    <mxCell id="aguard_loop" value="[Người dùng tiếp tục tâm sự cùng AI]" style="text;html=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="145" y="342" width="250" height="20" as="geometry" /></mxCell>

    <mxCell id="am5" value="Gửi tin nhắn tâm sự (message)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="150" y="380" as="sourcePoint" /><mxPoint x="430" y="380" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am6" value="Lưu tin nhắn người dùng vào aiChatHistory (sender='user')" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="420" as="sourcePoint" /><mxPoint x="840" y="420" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am7" value="Gửi prompt persona + ngữ cảnh tới Gemini API" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="470" as="sourcePoint" /><mxPoint x="650" y="470" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am8" value="Phân tích tâm lý &amp; sinh lời an ủi thấu cảm" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="650" y="500" as="sourcePoint" /><mxPoint x="650" y="525" as="targetPoint" /><Array as="points"><mxPoint x="685" y="500" /><mxPoint x="685" y="525" /></Array></mxGeometry></mxCell>
    <mxCell id="am9" value="Trả về lời phản hồi ấm áp từ AI" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="650" y="565" as="sourcePoint" /><mxPoint x="430" y="565" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am10" value="Lưu tin nhắn phản hồi vào aiChatHistory (sender='ai')" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="615" as="sourcePoint" /><mxPoint x="840" y="615" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am11" value="Xác nhận lưu lịch sử hoàn tất" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="840" y="650" as="sourcePoint" /><mxPoint x="430" y="650" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="am12" value="Hiển thị tin nhắn hồi đáp của Trợ lý AI trên giao diện" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="700" as="sourcePoint" /><mxPoint x="150" y="700" as="targetPoint" /></mxGeometry></mxCell>
    """

def get_seq_mood_report_style():
    return """
    <mxCell id="f_box" value="" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1">
      <mxGeometry x="60" y="30" width="880" height="920" as="geometry" />
    </mxCell>
    <mxCell id="t_seq" value="Trình tự Theo dõi cảm xúc &amp; Thử thách 7 ngày tự chăm sóc" style="text;html=1;fontStyle=1;fontSize=14;align=center;verticalAlign=middle;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="270" y="45" width="460" height="30" as="geometry" />
    </mxCell>

    <mxCell id="act_top" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="135" y="90" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_top" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="380" y="115" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="ai_top" value="Gemini_AI" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFBEB;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="600" y="115" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="db_top" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="815" y="95" width="50" height="55" as="geometry" /></mxCell>

    <mxCell id="act_bot" value="Người_dùng" style="shape=umlActor;verticalLabelPosition=top;verticalAlign=bottom;html=1;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="135" y="860" width="30" height="60" as="geometry" /></mxCell>
    <mxCell id="sys_bot" value="Hệ_thống" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="380" y="875" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="ai_bot" value="Gemini_AI" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFBEB;strokeColor=#000000;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="600" y="875" width="100" height="35" as="geometry" /></mxCell>
    <mxCell id="db_bot" value="CSDL" style="shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#E1D5E7;strokeColor=#000000;strokeWidth=1;fontSize=11;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="815" y="865" width="50" height="55" as="geometry" /></mxCell>

    <mxCell id="line_act" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="act_top" target="act_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_sys" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="sys_top" target="sys_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_ai" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="ai_top" target="ai_bot"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="line_db" value="" style="edgeStyle=none;dashed=1;strokeColor=#666666;strokeWidth=1;endArrow=none;" edge="1" parent="1" source="db_top" target="db_bot"><mxGeometry relative="1" as="geometry" /></mxCell>

    <mxCell id="mm1" value="Gửi điểm số cảm xúc (1-5), nhãn tâm trạng ('Hy vọng'...) &amp; ghi chú" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="150" y="190" as="sourcePoint" /><mxPoint x="430" y="190" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm2" value="Gửi thông tin cảm xúc tới Gemini API" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="235" as="sourcePoint" /><mxPoint x="650" y="235" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm3" value="Tạo lời khuyên động viên &amp; bài tập thở cá nhân hóa" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="650" y="265" as="sourcePoint" /><mxPoint x="650" y="290" as="targetPoint" /><Array as="points"><mxPoint x="685" y="265" /><mxPoint x="685" y="290" /></Array></mxGeometry></mxCell>
    <mxCell id="mm4" value="Trả về lời khuyên tâm lý động viên" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="650" y="330" as="sourcePoint" /><mxPoint x="430" y="330" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm5" value="INSERT INTO moodTracking (userId, score, tag, note, aiAdvice)" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="380" as="sourcePoint" /><mxPoint x="840" y="380" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm6" value="Xác nhận lưu cảm xúc hôm nay" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="840" y="415" as="sourcePoint" /><mxPoint x="430" y="415" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm7" value="UPDATE selfCareProgress SET completed=1 WHERE dayNumber=?" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="470" as="sourcePoint" /><mxPoint x="840" y="470" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm8" value="Đếm số ngày hoàn thành &amp; tính toán huy hiệu mới" style="html=1;verticalAlign=bottom;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="520" as="sourcePoint" /><mxPoint x="840" y="520" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm9" value="Trả về { completedCount, badge: 'Kiên Trì' }" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="840" y="560" as="sourcePoint" /><mxPoint x="430" y="560" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm10" value="Phản hồi HTTP 200 OK kèm lời khuyên AI &amp; Huy hiệu mới" style="html=1;verticalAlign=bottom;endArrow=open;dashed=1;endSize=6;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="430" y="620" as="sourcePoint" /><mxPoint x="150" y="620" as="targetPoint" /></mxGeometry></mxCell>
    <mxCell id="mm11" value="Cập nhật biểu đồ cảm xúc 14 ngày &amp; mở khóa huy hiệu thành tựu" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;strokeColor=#000000;strokeWidth=1;fontSize=11;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="150" y="660" as="sourcePoint" /><mxPoint x="150" y="685" as="targetPoint" /><Array as="points"><mxPoint x="180" y="660" /><mxPoint x="180" y="685" /></Array></mxGeometry></mxCell>
    """

# ==============================================================================
# 5. ERD SƠ ĐỒ CƠ SỞ DỮ LIỆU
# ==============================================================================
def get_erd_report_style():
    return """
    <!-- Outer boundary frame -->
    <mxCell id="f_box" value="SƠ ĐỒ CƠ SỞ DỮ LIỆU QUAN HỆ (DACS4 - HELI PLATFORM)" style="shape=rect;rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;verticalAlign=top;fontStyle=1;fontSize=14;fontColor=#000000;" vertex="1" parent="1">
      <mxGeometry x="50" y="40" width="1450" height="880" as="geometry" />
    </mxCell>

    <!-- Table: users -->
    <mxCell id="t_users" value="users&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ username: VARCHAR(64) [UK]&#xa;+ passwordHash: VARCHAR(255)&#xa;+ role: VARCHAR(20)&#xa;+ status: VARCHAR(20)&#xa;+ anonymousName: VARCHAR(64)&#xa;+ avatarUrl: VARCHAR(255)&#xa;+ bio: TEXT&#xa;+ recoveryHash: VARCHAR(64)&#xa;+ readyToListen: TINYINT(1)&#xa;+ createdAt: DATETIME&#xa;+ updatedAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="40" y="50" width="230" height="260" as="geometry" />
    </mxCell>

    <!-- Table: posts -->
    <mxCell id="t_posts" value="posts&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ authorId: VARCHAR(64) [FK]&#xa;+ content: TEXT&#xa;+ mood: VARCHAR(32)&#xa;+ topic: VARCHAR(32)&#xa;+ imageUrl: VARCHAR(255)&#xa;+ status: VARCHAR(20)&#xa;+ likesCount: INT&#xa;+ commentsCount: INT&#xa;+ isReported: TINYINT(1)&#xa;+ createdAt: DATETIME&#xa;+ updatedAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="400" y="50" width="240" height="260" as="geometry" />
    </mxCell>

    <!-- Table: comments -->
    <mxCell id="t_comments" value="comments&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ postId: VARCHAR(64) [FK]&#xa;+ authorId: VARCHAR(64) [FK]&#xa;+ content: TEXT&#xa;+ createdAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="780" y="50" width="210" height="150" as="geometry" />
    </mxCell>

    <!-- Table: postLikes -->
    <mxCell id="t_likes" value="postLikes&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ postId: VARCHAR(64) [FK]&#xa;+ userId: VARCHAR(64) [FK]&#xa;+ createdAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="780" y="230" width="210" height="130" as="geometry" />
    </mxCell>

    <!-- Table: reports -->
    <mxCell id="t_reports" value="reports&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ targetType: VARCHAR(20)&#xa;+ targetId: VARCHAR(64) [INDEX]&#xa;+ reporterId: VARCHAR(64) [FK]&#xa;+ reason: VARCHAR(255)&#xa;+ status: VARCHAR(20)&#xa;+ notes: TEXT&#xa;+ createdAt: DATETIME&#xa;+ resolvedAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="1100" y="50" width="230" height="220" as="geometry" />
    </mxCell>

    <!-- Table: aiChatHistory -->
    <mxCell id="t_ai_hist" value="aiChatHistory&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ userId: VARCHAR(64) [FK]&#xa;+ assistantId: VARCHAR(64)&#xa;+ sender: VARCHAR(10)&#xa;+ message: TEXT&#xa;+ createdAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="40" y="440" width="230" height="170" as="geometry" />
    </mxCell>

    <!-- Table: moodTracking -->
    <mxCell id="t_mood" value="moodTracking&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ userId: VARCHAR(64) [FK]&#xa;+ moodScore: INT&#xa;+ moodTag: VARCHAR(64)&#xa;+ note: TEXT&#xa;+ aiSuggestion: TEXT&#xa;+ createdAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="400" y="440" width="240" height="180" as="geometry" />
    </mxCell>

    <!-- Table: selfCareProgress -->
    <mxCell id="t_selfcare" value="selfCareProgress&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ userId: VARCHAR(64) [FK]&#xa;+ dayNumber: INT&#xa;+ challengeTitle: VARCHAR(255)&#xa;+ completed: TINYINT(1)&#xa;+ completedAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="780" y="440" width="240" height="170" as="geometry" />
    </mxCell>

    <!-- Table: safetyAuditLogs -->
    <mxCell id="t_safety" value="safetyAuditLogs&#xa;---------------------------------&#xa;+ id: VARCHAR(64) [PK]&#xa;+ sessionId: VARCHAR(64)&#xa;+ threatLevel: VARCHAR(20)&#xa;+ reason: TEXT&#xa;+ flaggedIssues: JSON&#xa;+ loggedAt: DATETIME" style="swimlane;fontStyle=1;align=center;verticalAlign=top;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1;fontColor=#000000;fontSize=11;" vertex="1" parent="f_box">
      <mxGeometry x="1100" y="440" width="230" height="170" as="geometry" />
    </mxCell>

    <!-- Relationships -->
    <mxCell id="er_u_p" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;html=1;strokeColor=#000000;strokeWidth=1;endArrow=crow;endFill=1;" edge="1" parent="f_box" source="t_users" target="t_posts"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="er_p_c" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;html=1;strokeColor=#000000;strokeWidth=1;endArrow=crow;endFill=1;" edge="1" parent="f_box" source="t_posts" target="t_comments"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="er_p_l" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;html=1;strokeColor=#000000;strokeWidth=1;endArrow=crow;endFill=1;" edge="1" parent="f_box" source="t_posts" target="t_likes"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="er_u_ai" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;html=1;strokeColor=#000000;strokeWidth=1;endArrow=crow;endFill=1;" edge="1" parent="f_box" source="t_users" target="t_ai_hist"><mxGeometry relative="1" as="geometry" /></mxCell>
    <mxCell id="er_u_m" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;html=1;strokeColor=#000000;strokeWidth=1;endArrow=crow;endFill=1;" edge="1" parent="f_box" source="t_users" target="t_mood"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="155" y="380" /><mxPoint x="520" y="380" /></Array></mxGeometry></mxCell>
    <mxCell id="er_u_sc" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;html=1;strokeColor=#000000;strokeWidth=1;endArrow=crow;endFill=1;" edge="1" parent="f_box" source="t_users" target="t_selfcare"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="155" y="400" /><mxPoint x="900" y="400" /></Array></mxGeometry></mxCell>
    <mxCell id="er_p_rep" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;html=1;strokeColor=#000000;strokeWidth=1;endArrow=crow;endFill=1;" edge="1" parent="f_box" source="t_posts" target="t_reports"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="640" y="100" /><mxPoint x="1100" y="100" /></Array></mxGeometry></mxCell>
    """

# ==============================================================================
# MAIN EXPORT ROUTINE
# ==============================================================================
def main():
    print("==================================================================")
    print("  XUẤT SƠ ĐỒ CHUẨN XÁC 100% THEO MẪU BÁO CÁO CỦA BẠN (DACS4 - HELI)")
    print("==================================================================")

    all_diagrams = [
        # Figure 1: Use Case toàn hệ thống
        ("fig_1_use_case", "Figure 1. Biểu đồ Use case", get_uc_report_style()),
        
        # Figure 2: Biểu đồ lớp
        ("fig_2_class", "Figure 2. Biểu đồ lớp", get_class_report_style()),

        # Figure 3, 4, 5: Biểu đồ hoạt động
        ("fig_3_act_dang_bai", "Figure 3. Biểu đồ hoạt động Đăng bài viết (Kiểm duyệt AI)", get_act_post_report_style()),
        ("fig_4_act_khoi_phuc", "Figure 4. Biểu đồ hoạt động Khôi phục tài khoản (Recovery Code)", get_act_recover_report_style()),
        ("fig_5_act_safety", "Figure 5. Biểu đồ hoạt động Quét an toàn AI Safety Shield", get_act_safety_report_style()),

        # Figure 6, 7, 8: Biểu đồ tuần tự
        ("fig_6_seq_dang_bai", "Figure 6. Biểu đồ tuần tự Đăng bài viết (Kiểm duyệt AI)", get_seq_post_report_style()),
        ("fig_7_seq_safety", "Figure 7. Biểu đồ tuần tự Chat 1-1 Realtime & AI Safety Shield", get_seq_chat_safety_report_style()),
        ("fig_8_seq_khoi_phuc", "Figure 8. Biểu đồ tuần tự Khôi phục tài khoản (Recovery Code)", get_seq_recover_report_style()),
        ("fig_8_1_seq_ai_chat", "Figure 8.1. Biểu đồ tuần tự Tâm sự cùng Trợ lý AI", get_seq_ai_chat_report_style()),
        ("fig_8_2_seq_mood", "Figure 8.2. Biểu đồ tuần tự Theo dõi cảm xúc & Tự chăm sóc", get_seq_mood_report_style()),

        # ERD CSDL
        ("fig_erd", "Figure 9. Sơ đồ cơ sở dữ liệu quan hệ (ERD)", get_erd_report_style()),
    ]

    # Save individual report files
    file_mapping = [
        ("Figure_1_Bieu_do_Use_case.drawio", all_diagrams[0]),
        ("Figure_2_Bieu_do_lop.drawio", all_diagrams[1]),
        ("Figure_3_Bieu_do_hoat_dong_Dang_bai_kiem_duyet_AI.drawio", all_diagrams[2]),
        ("Figure_4_Bieu_do_hoat_dong_Khoi_phuc_tai_khoan.drawio", all_diagrams[3]),
        ("Figure_5_Bieu_do_hoat_dong_Quet_an_toan_AI_Safety_Shield.drawio", all_diagrams[4]),
        ("Figure_6_Bieu_do_tuan_tu_Dang_bai_kiem_duyet_AI.drawio", all_diagrams[5]),
        ("Figure_7_Bieu_do_tuan_tu_Chat_1_1_Realtime_Safety_Shield.drawio", all_diagrams[6]),
        ("Figure_8_Bieu_do_tuan_tu_Khoi_phuc_tai_khoan.drawio", all_diagrams[7]),
        ("Figure_8_1_Bieu_do_tuan_tu_Tam_su_cung_Tro_ly_AI.drawio", all_diagrams[8]),
        ("Figure_8_2_Bieu_do_tuan_tu_Theo_doi_cam_xuc_Tu_cham_soc.drawio", all_diagrams[9]),
        ("Figure_9_So_do_co_so_du_lieu_ERD.drawio", all_diagrams[10]),

        # Also map to existing filenames in docs/ so all links work
        ("Hinh_3_2_1_Use_Case_Tong_Quat.drawio", all_diagrams[0]),
        ("Hinh_3_5_Class_Diagram.drawio", all_diagrams[1]),
        ("Hinh_3_3_1_Activity_Dang_Bai_Kiem_Duyet_AI.drawio", all_diagrams[2]),
        ("Hinh_3_3_2_Activity_Khoi_Phuc_Recovery_Code.drawio", all_diagrams[3]),
        ("Hinh_3_3_3_Activity_Quet_Rui_Ro_Safety_Shield.drawio", all_diagrams[4]),
        ("Hinh_3_4_1_Sequence_Dang_Bai_Kiem_Duyet_AI.drawio", all_diagrams[5]),
        ("Hinh_3_4_2_Sequence_Chat_Realtime_Safety_Shield.drawio", all_diagrams[6]),
        ("Hinh_3_4_3_Sequence_Khoi_Phuc_Tai_Khoan_O1.drawio", all_diagrams[7]),
        ("Hinh_3_4_4_Sequence_Tro_Chuyen_AI_Luu_Lich_Su.drawio", all_diagrams[8]),
        ("Hinh_3_4_5_Sequence_Theo_Doi_Cam_Xuc.drawio", all_diagrams[9]),
        ("Hinh_3_6_ERD_Co_So_Du_Lieu.drawio", all_diagrams[10]),
    ]

    print("\n[BƯỚC 1] Xuất các tệp sơ đồ Draw.io chuẩn theo mẫu báo cáo vào docs/:")
    for fname, (d_id, d_name, d_content) in file_mapping:
        save_diagram(fname, d_id, d_name, d_content)

    print("\n[BƯỚC 2] Cập nhật tệp Master tổng hợp toàn bộ báo cáo (SO_DO_TONG_HOP_TOAN_BO_BAO_CAO.drawio):")
    master_xml = wrap_drawio(all_diagrams)
    master_path = os.path.join(DOCS_DIR, "SO_DO_TONG_HOP_TOAN_BO_BAO_CAO.drawio")
    with open(master_path, 'w', encoding='utf-8') as f:
        f.write(master_xml)
    print(f" [OK] SO_DO_TONG_HOP_TOAN_BO_BAO_CAO.drawio (Đã gộp đầy đủ {len(all_diagrams)} tab sơ đồ theo đúng mẫu báo cáo)")

    print("\n==================================================================")
    print(" HOÀN THÀNH 100%! TẤT CẢ SƠ ĐỒ ĐÃ ĐƯỢC VẼ LẠI CHUẨN XÁC THEO MẪU BÁO CÁO!")
    print("==================================================================")

if __name__ == "__main__":
    main()
