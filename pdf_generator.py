import os
import re
import datetime
from typing import List, Dict, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, Flowable
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

import arabic_reshaper
from bidi.algorithm import get_display

# --- Arabic Reshaping & BiDi Helper ---
def ar(text: Optional[str]) -> str:
    """
    Reshapes and applies BiDi algorithm to Arabic text for proper ReportLab rendering.
    Safe for mixed English/Arabic text and None inputs.
    """
    if not text:
        return ""
    text_str = str(text).strip()
    if not text_str:
        return ""
        
    # Check if text contains any Arabic characters
    has_arabic = any(u"\u0600" <= char <= u"\u06FF" for char in text_str)
    if not has_arabic:
        return text_str

    try:
        # Reshape Arabic letters to connect correctly
        reshaped = arabic_reshaper.reshape(text_str)
        # Apply BiDi to reverse characters for RTL rendering
        bidi_text = get_display(reshaped)
        return bidi_text
    except Exception:
        return text_str

# --- Font Registration Helper ---
def register_arabic_font() -> str:
    """
    Locates and registers a valid Arabic TrueType font on Windows,
    or falls back to registering standard TrueType fonts.
    Returns the registered font name.
    """
    font_name = "ArabicFont"
    
    # Try common Windows TrueType Arabic fonts
    paths_to_try = [
        "C:\\Windows\\Fonts\\tahoma.ttf",
        "C:\\Windows\\Fonts\\tahomabd.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
        "C:\\Windows\\Fonts\\times.ttf",
        "C:\\Windows\\Fonts\\calibri.ttf"
    ]
    
    registered = False
    for path in paths_to_try:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(font_name, path))
                print(f"Successfully registered Arabic font from: {path}")
                registered = True
                break
            except Exception as e:
                print(f"Failed to register font {path}: {e}")
                
    if not registered:
        # If no custom font found, fallback to Helvetica (standard ReportLab font, but won't render Arabic nicely)
        font_name = "Helvetica"
        print("Warning: No TrueType Arabic font could be registered. Falling back to Helvetica.")
        
    return font_name

class TreeDrawingFlowable(Flowable):
    def __init__(self, people, parents, children, font_name, width=17*cm, height=22*cm):
        super().__init__()
        self.width = width
        self.height = height
        self.people = people
        self.parents = parents
        self.children = children
        self.font_name = font_name
        self.people_by_id = {p["id"]: p for p in people}

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        
        gen_levels = {}
        roots = []
        for p in self.people:
            if not self.parents.get(p["id"]):
                roots.append(p["id"])
                
        def assign_gen(pid, gen):
            gen_levels[pid] = max(gen_levels.get(pid, 1), gen)
            for cid in self.children.get(pid, []):
                assign_gen(cid, gen + 1)
                
        for r in roots:
            assign_gen(r, 1)
            
        for p in self.people:
            if p["id"] not in gen_levels:
                gen_levels[p["id"]] = 1
                
        max_gen = max(gen_levels.values()) if gen_levels else 1
        by_gen = {}
        for pid, gen in gen_levels.items():
            by_gen.setdefault(gen, []).append(pid)
            
        node_width = 80
        node_height = 30
        y_spacing = self.height / (max_gen + 1) if max_gen > 0 else self.height
        
        positions = {}
        for gen in range(1, max_gen + 1):
            level_nodes = by_gen.get(gen, [])
            x_spacing = self.width / (len(level_nodes) + 1)
            y_pos = self.height - (gen * y_spacing)
            for i, pid in enumerate(level_nodes):
                x_pos = (i + 1) * x_spacing
                positions[pid] = (x_pos, y_pos)
                
        canvas.setStrokeColor(colors.HexColor("#BDC3C7"))
        canvas.setLineWidth(1)
        for pid, (x, y) in positions.items():
            for cid in self.children.get(pid, []):
                if cid in positions:
                    cx, cy = positions[cid]
                    canvas.line(x, y - node_height/2, cx, cy + node_height/2)
                    
        canvas.setFont(self.font_name, 8)
        for pid, (x, y) in positions.items():
            p = self.people_by_id[pid]
            is_male = p.get('gender') == 'male'
            canvas.setFillColor(colors.HexColor("#89B4FA") if is_male else colors.HexColor("#F5C2E7"))
            canvas.setStrokeColor(colors.HexColor("#1F4E79"))
            canvas.roundRect(x - node_width/2, y - node_height/2, node_width, node_height, 4, fill=1, stroke=1)
            canvas.setFillColor(colors.black)
            name = f"{p.get('first_name','')} {p.get('last_name','')}"
            canvas.drawCentredString(x, y - 3, ar(name))
            
        canvas.restoreState()

class HeritageBookGenerator:
    """
    Generates a premium, styled PDF Family Heritage Book for a family tree.
    """
    def __init__(self, tree_name: str, people: List[Dict], relationships: List[Dict]):
        self.tree_name = tree_name
        self.people = people
        self.relationships = relationships
        self.font_name = register_arabic_font()
        
        # Build relationship mappings for biography references
        self.spouses: Dict[int, List[int]] = {}
        self.parents: Dict[int, List[int]] = {}
        self.children: Dict[int, List[int]] = {}
        self._build_rel_maps()
        
    def _build_rel_maps(self):
        for rel in self.relationships:
            p1 = rel["person1_id"]
            p2 = rel["person2_id"]
            rtype = rel["type"]
            
            if rtype == "spouse":
                self.spouses.setdefault(p1, []).append(p2)
                self.spouses.setdefault(p2, []).append(p1)
            elif rtype == "parent":
                # p1 is parent, p2 is child
                self.parents.setdefault(p2, []).append(p1)
                self.children.setdefault(p1, []).append(p2)

    def _get_generation_layers(self) -> Dict[int, int]:
        """
        Calculates generation levels recursively.
        Root parents are Gen 1, their children Gen 2, etc.
        """
        gen_levels = {}
        people_by_id = {p["id"]: p for p in self.people}
        
        # A person is a root if they have no parents in the tree
        roots = []
        for p in self.people:
            parent_ids = self.parents.get(p["id"], [])
            if not parent_ids:
                roots.append(p["id"])
                
        # If no roots found (highly circular/empty), use birth year to sort
        if not roots and self.people:
            sorted_by_birth = sorted(
                self.people, 
                key=lambda x: int(re.search(r"\d{3,4}", x.get("birth_date") or "").group(0)) if re.search(r"\d{3,4}", x.get("birth_date") or "") else 9999
            )
            if sorted_by_birth:
                roots = [sorted_by_birth[0]["id"]]
                
        def assign_generation(pid: int, current_gen: int, visited=None):
            if visited is None:
                visited = set()
            if pid in visited:
                return
            visited.add(pid)
            
            # Record generation level (max if already visited to prevent lower levels)
            gen_levels[pid] = max(gen_levels.get(pid, 1), current_gen)
            
            # Go to children
            child_ids = self.children.get(pid, [])
            for cid in child_ids:
                assign_generation(cid, current_gen + 1, visited)
                
        for root_id in roots:
            assign_generation(root_id, 1)
            
        # Assign 1 to any leftover unassigned nodes
        for p in self.people:
            if p["id"] not in gen_levels:
                gen_levels[p["id"]] = 1
                
        return gen_levels

    def generate_pdf(self, output_path: str):
        # A4 Page dimensions: 210 x 297 mm
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            leftMargin=2 * cm,
            rightMargin=2 * cm,
            topMargin=2.5 * cm,
            bottomMargin=2.5 * cm
        )
        
        styles = getSampleStyleSheet()
        
        # Define premium, elegant custom Arabic text styles
        title_style = ParagraphStyle(
            "BookTitle",
            parent=styles["Normal"],
            fontName=self.font_name,
            fontSize=30,
            leading=36,
            textColor=colors.HexColor("#1F4E79"),
            alignment=1, # Centered
            spaceAfter=20
        )
        
        subtitle_style = ParagraphStyle(
            "BookSubtitle",
            parent=styles["Normal"],
            fontName=self.font_name,
            fontSize=16,
            leading=22,
            textColor=colors.HexColor("#B9770E"),
            alignment=1,
            spaceAfter=50
        )

        h1_style = ParagraphStyle(
            "BookH1",
            parent=styles["Normal"],
            fontName=self.font_name,
            fontSize=20,
            leading=26,
            textColor=colors.HexColor("#1F4E79"),
            alignment=2, # Right-aligned
            spaceBefore=15,
            spaceAfter=15,
            borderColor=colors.HexColor("#B9770E"),
            borderWidth=1,
            borderPadding=6,
            borderRadius=4
        )

        h2_style = ParagraphStyle(
            "BookH2",
            parent=styles["Normal"],
            fontName=self.font_name,
            fontSize=14,
            leading=20,
            textColor=colors.HexColor("#B9770E"),
            alignment=2,
            spaceBefore=12,
            spaceAfter=8
        )
        
        body_style = ParagraphStyle(
            "BookBody",
            parent=styles["Normal"],
            fontName=self.font_name,
            fontSize=11,
            leading=16,
            textColor=colors.HexColor("#2C3E50"),
            alignment=2, # Right-aligned for Arabic RTL text
            spaceAfter=10
        )

        table_header_style = ParagraphStyle(
            "TableHeader",
            parent=styles["Normal"],
            fontName=self.font_name,
            fontSize=10,
            leading=12,
            textColor=colors.white,
            alignment=1 # Centered
        )

        table_body_style = ParagraphStyle(
            "TableBody",
            parent=styles["Normal"],
            fontName=self.font_name,
            fontSize=9,
            leading=11,
            textColor=colors.HexColor("#2C3E50"),
            alignment=2 # Right-aligned
        )

        story = []
        
        # ==========================================
        # 1. COVER PAGE (صفحة الغلاف)
        # ==========================================
        story.append(Spacer(1, 4 * cm))
        story.append(Paragraph(ar("كتاب سُلالة العائلي"), title_style))
        story.append(Paragraph(ar("شجرة النسب والذكرى والتاريخ"), subtitle_style))
        
        story.append(Spacer(1, 2 * cm))
        
        # Center decoration box
        tree_info_table = Table(
            [[Paragraph(ar(f"شجرة عائلة: {self.tree_name}"), subtitle_style)]],
            colWidths=[15 * cm]
        )
        tree_info_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8F9FA")),
            ('BOX', (0,0), (-1,-1), 1.5, colors.HexColor("#B9770E")),
            ('PADDING', (0,0), (-1,-1), 20),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ]))
        story.append(tree_info_table)
        
        story.append(Spacer(1, 4 * cm))
        current_date = datetime.datetime.now().strftime("%d-%m-%Y")
        story.append(Paragraph(ar(f"تاريخ الإصدار: {current_date}"), body_style))
        story.append(Paragraph(ar("صُنع بكل فخر بواسطة تطبيق سُلالة محلياً"), body_style))
        story.append(PageBreak())
        
        # ==========================================
        # 2. INTRODUCTION & STATISTICS (المقدمة والإحصائيات)
        # ==========================================
        story.append(Paragraph(ar("المقدمة والتصدير"), h1_style))
        intro_text = (
            "الحمد لله رب العالمين القائل في محكم التنزيل: ﴿يَا أَيُّهَا النَّاسُ إِنَّا خَلَقْنَاكُم مِّن ذَكَرٍ وَأُنثَىٰ وَجَعَلْنَاكُمْ شُعُوبًا وَقَبَائِلَ لِتَعَارَفُوا ۚ إِنَّ أَكْرَمَكُمْ عِندَ اللَّهِ أَتْقَاكُمْ ۚ إِنَّ اللَّهَ عَلِيمٌ خَبِيرٌ﴾ [سورة الحجرات: 13]، "
            "والصلاة والسلام على المبعوث رحمة للعالمين، سيدنا محمد (صلى الله عليه وسلم) القائل: «تَعَلَّمُوا مِنْ أَنْسَابِكُمْ مَا تَصِلُونَ بِهِ أَرْحَامَكُمْ، فَإِنَّ صِلَةَ الرَّحِمِ مَحَبَّةٌ فِي الأَهْلِ، مَثْرَاةٌ فِي الْمَالِ، مَنْسَأَةٌ فِي الأَثَرِ» (رواه الترمذي: 1979). أما بعد:\n\n"
            "فهذا كتاب الإرث العائلي وسجل الأنساب الموثق لشجرة العائلة المباركة، جُمعت أوراقه وحُفظت مآثره ليكون رابطاً متيناً يجمع الأجيال، ونبراساً يضيء للأحفاد مسيرة آبائهم وأجدادهم العطرة. "
            "إن توثيق هذا التاريخ ليس مجرد سرد للأسماء، بل هو صيانة لهوية العائلة الممتدة، وترسيخ للانتماء، وإحياء للذكريات التي شكلت جذور هذه الشجرة الطيبة التي أصلها ثابت وفرعها في السماء."
        )
        story.append(Paragraph(ar(intro_text), body_style))
        story.append(Spacer(1, 15))
        
        # Stats Section
        story.append(Paragraph(ar("ملخص إحصائيات الشجرة العائلية"), h2_style))
        total_people = len(self.people)
        males = sum(1 for p in self.people if p.get("gender") == "male")
        females = sum(1 for p in self.people if p.get("gender") == "female")
        total_rels = len(self.relationships)
        
        stats_data = [
            [ar("المقياس"), ar("الإحصائية")],
            [ar("إجمالي أفراد العائلة"), ar(str(total_people))],
            [ar("عدد الذكور"), ar(str(males))],
            [ar("عدد الإناث"), ar(str(females))],
            [ar("عدد علاقات القرابة والنسب"), ar(str(total_rels))]
        ]
        
        stats_table = Table([[Paragraph(cell, table_header_style if r == 0 else table_body_style) for cell in row] for r, row in enumerate(stats_data)], colWidths=[8 * cm, 7 * cm])
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1F4E79")),
            ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#BDC3C7")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8F9FA")]),
            ('PADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(stats_table)
        story.append(PageBreak())
        
        # ==========================================
        # 3. TRIBAL & BRANCH CLASSIFICATIONS (الأفرع والقبائل)
        # ==========================================
        story.append(Paragraph(ar("الامتداد القبلي والتشعبات الأسرية"), h1_style))
        branch_intro = (
            "يسلط هذا القسم الضوء على الامتداد القبلي والتشعبات الأسرية التي تنضوي تحتها العائلة الكريمة، "
            "ليكون شاهداً على عراقة الأصول وترابط الفروع الكبرى:"
        )
        story.append(Paragraph(ar(branch_intro), body_style))
        story.append(Spacer(1, 10))
        
        # Extract Tribes / Clans
        tribes = [p.get("tribe") for p in self.people if p.get("tribe")]
        clans = [p.get("clan") for p in self.people if p.get("clan")]
        big_fams = [p.get("big_family") for p in self.people if p.get("big_family")]
        
        unique_tribes = sorted(list(set(tribes)))
        unique_clans = sorted(list(set(clans)))
        unique_big_fams = sorted(list(set(big_fams)))
        
        story.append(Paragraph(ar(f"• إجمالي القبائل الكبرى الموثقة: {len(unique_tribes)}"), body_style))
        if unique_tribes:
            story.append(Paragraph(ar(f"  ({', '.join(unique_tribes)})"), body_style))
            
        story.append(Paragraph(ar(f"• إجمالي العروش / الأفخاذ الموثقة: {len(unique_clans)}"), body_style))
        if unique_clans:
            story.append(Paragraph(ar(f"  ({', '.join(unique_clans)})"), body_style))
            
        story.append(Paragraph(ar(f"• إجمالي العائلات الكبرى الموثقة: {len(unique_big_fams)}"), body_style))
        if unique_big_fams:
            story.append(Paragraph(ar(f"  ({', '.join(unique_big_fams)})"), body_style))
            
        story.append(PageBreak())

        # ==========================================
        # 4. BIOGRAPHIES BY GENERATIONS (سير الأعضاء وتراجمهم)
        # ==========================================
        story.append(Paragraph(ar("تراجم وسير أعلام الشجرة العائلية"), h1_style))
        story.append(Paragraph(ar("يحتفي هذا الفصل بذكر سير ومناقب أفراد العائلة الكرام، حيث نُسطر إرثهم ونوثق مسيرتهم عبر الأجيال المتعاقبة، تقديراً لجهودهم وتخليداً لذكراهم:"), body_style))
        story.append(Spacer(1, 15))
        
        gen_layers = self._get_generation_layers()
        people_by_gen: Dict[int, List[Dict]] = {}
        for p in self.people:
            g = gen_layers.get(p["id"], 1)
            people_by_gen.setdefault(g, []).append(p)
            
        people_by_id = {p["id"]: p for p in self.people}
        
        for gen_num in sorted(people_by_gen.keys()):
            story.append(Paragraph(ar(f"الجيل {gen_num}"), h1_style))
            story.append(Spacer(1, 10))
            
            gen_people = people_by_gen[gen_num]
            # Sort by name
            gen_people.sort(key=lambda x: (x.get("first_name") or "", x.get("last_name") or ""))
            
            for p in gen_people:
                pid = p["id"]
                full_name = f"{p['first_name']} {p['last_name']}"
                
                # Setup basic profile card paragraph
                profile_card = []
                profile_card.append(Paragraph(ar(full_name), h2_style))
                
                # Build metadata grid table
                birth = p.get("birth_date") or "غير مسجل"
                death = p.get("death_date") or "حاضر"
                gender = "ذكر" if p.get("gender") == "male" else "أنثى"
                occupation = p.get("occupation") or "غير مسجل"
                
                bio_grid_data = [
                    [ar("الجنس:"), ar(gender), ar("المهنة:"), ar(occupation)],
                    [ar("تاريخ الميلاد:"), ar(birth), ar("مسقط الرأس:"), ar(p.get("birth_place") or "غير مسجل")],
                    [ar("الحالة:"), ar(f"متوفى ({death})" if p.get("death_date") else "حي رزق"), ar("مكان الإقامة/الوفاة:"), ar(p.get("death_place") or "غير مسجل")],
                    [ar("القبيلة:"), ar(p.get("tribe") or "غير مسجل"), ar("العرش / الفخذ:"), ar(p.get("clan") or "غير مسجل")],
                    [ar("العائلة الكبيرة:"), ar(p.get("big_family") or "غير مسجل"), ar("الأسرة النووية:"), ar(p.get("small_family") or "غير مسجل")]
                ]
                
                grid_table = Table(
                    [[Paragraph(cell, table_body_style) for cell in row] for row in bio_grid_data],
                    colWidths=[3 * cm, 4.5 * cm, 3 * cm, 4.5 * cm]
                )
                grid_table.setStyle(TableStyle([
                    ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#ECF0F1")),
                    ('BACKGROUND', (0,0), (0,-1), colors.HexColor("#F2F4F4")),
                    ('BACKGROUND', (2,0), (2,-1), colors.HexColor("#F2F4F4")),
                    ('PADDING', (0,0), (-1,-1), 4),
                ]))
                profile_card.append(grid_table)
                profile_card.append(Spacer(1, 8))
                
                # Biography text
                bio_text = p.get("biography") or "لا توجد سيرة ذاتية أو قصص مسجلة حتى الآن."
                profile_card.append(Paragraph(ar("نبذة وسيرة تاريخية:"), h2_style))
                profile_card.append(Paragraph(ar(bio_text), body_style))
                
                # Direct relationships list
                spouse_ids = self.spouses.get(pid, [])
                parent_ids = self.parents.get(pid, [])
                child_ids = self.children.get(pid, [])
                
                spouse_names = [f"{people_by_id[sid]['first_name']} {people_by_id[sid]['last_name']}" for sid in spouse_ids if sid in people_by_id]
                parent_names = [f"{people_by_id[paid]['first_name']} {people_by_id[paid]['last_name']}" for paid in parent_ids if paid in people_by_id]
                child_names = [f"{people_by_id[cid]['first_name']} {people_by_id[cid]['last_name']}" for cid in child_ids if cid in people_by_id]
                
                rel_parts = []
                if spouse_names:
                    rel_parts.append(f"الزوج/الزوجة: {', '.join(spouse_names)}")
                if parent_names:
                    rel_parts.append(f"الوالدان: {', '.join(parent_names)}")
                if child_names:
                    rel_parts.append(f"الأبناء: {', '.join(child_names)}")
                    
                rel_string = " | ".join(rel_parts) if rel_parts else "لا توجد صلات قرابة مسجلة"
                profile_card.append(Paragraph(ar(f"• صلات القرابة المباشرة: {rel_string}"), body_style))
                
                # Divider between people
                profile_card.append(Spacer(1, 15))
                profile_card.append(Table([[ar("_________________________________________________________________________")]], colWidths=[15 * cm]))
                profile_card.append(Spacer(1, 15))
                
                # Keep individual person record together to avoid breaking pages mid-card
                story.append(KeepTogether(profile_card))
                
        story.append(PageBreak())
        
        # ==========================================
        # 5. FAMILY TREE DIAGRAM (المشجر العائلي الشامل)
        # ==========================================
        story.append(Paragraph(ar("المشجر العائلي الشامل"), h1_style))
        story.append(Paragraph(ar("رسم بياني هيكلي يوضح تفرع الأجيال وتراص الأصول والفروع لشجرة العائلة الموثقة:"), body_style))
        story.append(Spacer(1, 20))
        
        # Add the native vector tree flowable
        tree_diagram = TreeDrawingFlowable(self.people, self.parents, self.children, self.font_name)
        story.append(tree_diagram)

        # Draw dynamic page layout
        def add_page_number(canvas, doc):
            canvas.saveState()
            canvas.setFont('Helvetica', 9)
            canvas.setFillColor(colors.HexColor("#7F8C8D"))
            # RTL dynamic header shaping
            canvas.drawRightString(20 * cm, 28.2 * cm, ar("كتاب سُلالة العائلي التاريخي"))
            canvas.drawString(1.5 * cm, 28.2 * cm, ar(self.tree_name))
            canvas.setStrokeColor(colors.HexColor("#BDC3C7"))
            canvas.setLineWidth(0.5)
            canvas.line(1.5 * cm, 28.0 * cm, 20 * cm, 28.0 * cm)
            
            # Footer
            page_num = canvas.getPageNumber()
            canvas.drawCentredString(10.5 * cm, 1.5 * cm, str(page_num))
            canvas.restoreState()
            
        doc.build(story, onFirstPage=lambda c, d: None, onLaterPages=add_page_number)
        print("Heritage Book PDF generated successfully!")

if __name__ == "__main__":
    # Test script locally
    test_people = [
        {"id": 1, "first_name": "سليمان", "last_name": "زايد", "gender": "male", "birth_date": "1950", "tribe": "الأشراف", "clan": "الحامد", "big_family": "آل زايد", "biography": "مؤسس العائلة الموقر"},
        {"id": 2, "first_name": "فاطمة", "last_name": "حسن", "gender": "female", "birth_date": "1955", "tribe": "الأشراف", "clan": "الحامد", "big_family": "آل زايد"},
        {"id": 3, "first_name": "عبد الله", "last_name": "سليمان", "gender": "male", "birth_date": "1980", "tribe": "الأشراف", "clan": "الحامد", "big_family": "آل زايد", "biography": "الابن البار والمهندس المكافح"}
    ]
    test_rels = [
        {"person1_id": 1, "person2_id": 2, "type": "spouse", "subtype": "biological"},
        {"person1_id": 1, "person2_id": 3, "type": "parent", "subtype": "biological"},
        {"person1_id": 2, "person2_id": 3, "type": "parent", "subtype": "biological"}
    ]
    generator = HeritageBookGenerator("شجرة آل زايد", test_people, test_rels)
    generator.generate_pdf("heritage_test.pdf")
