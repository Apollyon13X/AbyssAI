from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document()

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(11)

for section in doc.sections:
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

def add_para(text, size=11, bold=False, italic=False, align=None, space_after=6, space_before=0, color=None):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    return p

def add_heading(text, size=13, space_before=12, space_after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.bold = True
    run.font.color.rgb = RGBColor.from_string("1F3864")
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "1F3864")
    pbdr.append(bottom)
    pPr.append(pbdr)
    return p

def add_bullet(text, size=11, space_after=3):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    run.font.size = Pt(size)
    return p

# Title
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(6)
run = p.add_run("MUTUAL NON-DISCLOSURE AGREEMENT")
run.font.size = Pt(16)
run.font.bold = True
run.font.color.rgb = RGBColor.from_string("1F3864")

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(12)
run = p.add_run("This Mutual Non-Disclosure Agreement (the \u201cAgreement\u201d) is entered into as of the Effective Date by and between:")
run.font.size = Pt(11)

# Parties
add_para("", space_after=2)
add_para("Party A", size=11, bold=True, color="1F3864", space_after=2)
for line in [
    "Name: ________________________________________",
    "Title: ______________________________",
    "Entity: ________________________________________",
    "Address: ________________________________________",
    "City, State, ZIP: ________________________________________",
    "Email: ________________________________________",
    "Phone: ______________________________",
]:
    add_para(line, size=10, space_after=2)

add_para("", space_after=4)

add_para("Party B", size=11, bold=True, color="1F3864", space_after=2)
for line in [
    "Name: Blockchain Consulting (Nebojsa Nesic PR)",
    "ID (PIB): 113501089",
    "Address: Vuka Karadzica 6/13, Novi Sad, 21000, Serbia",
    "Email: ________________________________________",
    "Phone: ______________________________",
]:
    add_para(line, size=10, space_after=2)

add_para("(collectively, the \u201cParties,\u201d and each a \u201cParty\u201d)", size=11, space_after=12)

sections = [
    ("1. PURPOSE",
     "The Parties may disclose certain confidential information to one another in connection with discussions regarding potential collaboration, business opportunities, technology integration, software development, blockchain integration, website deployment, or other projects (the \u201cPurpose\u201d). The Parties wish to protect the confidentiality of such information."),
    ("2. DEFINITION OF CONFIDENTIAL INFORMATION",
     "\u201cConfidential Information\u201d means any non-public information disclosed by one Party (the \u201cDisclosing Party\u201d) to the other Party (the \u201cReceiving Party\u201d), whether in writing, orally, visually, electronically, or by observation, including but not limited to:"),
    ("3. OBLIGATIONS OF THE RECEIVING PARTY",
     "The Receiving Party agrees to:"),
    ("4. EXCLUSIONS",
     "The obligations under this Agreement do not apply to information that:"),
    ("5. TERM AND TERM OF CONFIDENTIALITY",
     "This Agreement is effective as of the Effective Date and remains in effect for three (3) years from that date."),
    ("6. RETURN OR DESTRUCTION",
     "Upon written request or termination of discussions, each Party shall return or destroy all Confidential Information received from the other Party and certify compliance in writing, except that each Party may retain one archival copy for legal compliance purposes."),
    ("7. NO LICENSE",
     "Nothing in this Agreement grants any license, title, or intellectual property rights in the Confidential Information. All Confidential Information remains the sole property of the Disclosing Party."),
    ("8. NO WARRANTY",
     "Confidential Information is provided \u201cas is\u201d without warranty of any kind. The Disclosing Party makes no representations or warranties as to accuracy, completeness, or fitness for a particular purpose."),
    ("9. REMEDIES",
     "The Parties acknowledge that breach of this Agreement may cause irreparable harm, and the Disclosing Party shall be entitled to seek injunctive relief in addition to any other remedies available at law or in equity."),
    ("10. GOVERNING LAW AND DISPUTE RESOLUTION",
     "This Agreement shall be governed by the laws of the Republic of Serbia, without regard to conflict-of-law principles. Any dispute arising under this Agreement shall first be resolved through good-faith negotiation between the Parties. If the dispute is not resolved within thirty (30) days, it shall be resolved in the competent courts of Belgrade, Serbia, or by arbitration as mutually agreed in writing."),
    ("11. MISCELLANEOUS",
     "This Agreement constitutes the entire understanding between the Parties regarding confidentiality and supersedes all prior discussions. Neither Party may assign this Agreement without written consent. If any provision is held unenforceable, the remainder remains in effect. This Agreement may be executed in counterparts, including by electronic signature. Either Party may terminate this Agreement upon written notice to the other Party, provided that the obligations of confidentiality survive termination as set forth in Section 5."),
]

for title, body in sections:
    add_para(title, size=11, bold=True, color="1F3864", space_before=10, space_after=3)
    if title.startswith("2."):
        for item in [
            "- Business plans, strategies, and financial data;",
            "- Technical data, source code, algorithms, models, specifications, and designs;",
            "- Customer and vendor lists;",
            "- Marketing plans, pricing, and fee structures;",
            "- Unreleased product designs, roadmaps, and prototypes;",
            "- API keys, credentials, passwords, and access tokens;",
            "- Smart contract code, blockchain integrations, and tokenomics;",
            "- Website content, graphics, and UI/UX designs;",
            "- Personal data of employees, contractors, or clients;",
            "- Any information marked \u201cConfidential\u201d or that reasonably should be understood to be confidential given the nature of the disclosure and the circumstances.",
        ]:
            add_bullet(item, size=10, space_after=2)
        add_para("Confidential Information does not include information that: (a) is or becomes publicly available through no fault of the Receiving Party; (b) was in the Receiving Party\u2019s possession prior to disclosure by the Disclosing Party; (c) is received from a third party without breach of any obligation of confidentiality; or (d) is independently developed without use of the Disclosing Party\u2019s Confidential Information.", size=10, space_after=6)
    elif title.startswith("3."):
        for item in [
            "- hold the Confidential Information in strict confidence;",
            "- use the Confidential Information solely for the Purpose;",
            "- disclose Confidential Information only to employees, contractors, or advisors who have a need to know and are bound by written obligations no less protective than this Agreement;",
            "- not disclose Confidential Information to any third party without prior written consent of the Disclosing Party;",
            "- protect Confidential Information with at least the same degree of care it uses for its own confidential information (but no less than reasonable care);",
            "- promptly notify the Disclosing Party of any unauthorized use or disclosure.",
        ]:
            add_bullet(item, size=10, space_after=2)
        add_para("The Receiving Party shall not use the Confidential Information for any purpose other than the Purpose stated in Section 1.", size=10, space_after=6)
    elif title.startswith("4."):
        for item in [
            "- is or becomes publicly available through lawful means;",
            "- was in the Receiving Party\u2019s possession prior to disclosure by the Disclosing Party;",
            "- is received from a third party without breach of any obligation of confidentiality;",
            "- is independently developed by the Receiving Party without reference to the Disclosing Party\u2019s Confidential Information; or",
            "- is required to be disclosed by law, court order, or governmental agency, provided that the Receiving Party gives prompt written notice to the Disclosing Party to seek a protective order and discloses only what is legally required.",
        ]:
            add_bullet(item, size=10, space_after=2)
    else:
        add_para(body, size=10, space_after=6)

# Signature block
add_para("12. SIGNATURES", size=12, bold=True, color="1F3864", space_before=12, space_after=6)
add_para("IN WITNESS WHEREOF, the Parties have executed this Mutual Non-Disclosure Agreement as of the Effective Date.", size=10, space_after=8)

def sig_block(label, name_val, title_val, entity_val, addr_val, email_val):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(label)
    run.font.size = Pt(10)
    run.font.bold = True
    run.font.color.rgb = RGBColor.from_string("1F3864")
    for line in [
        f"Signature: ________________________________________",
        f"Name: {name_val}",
        f"Title: {title_val}",
        (f"Entity: {entity_val}" if entity_val else ""),
        (f"Address: {addr_val}" if addr_val else ""),
        (f"Email: {email_val}" if email_val else ""),
        "Date: ______________________________",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(line)
        run.font.size = Pt(10)

sig_block("PARTY A", "", "", "", "", "")
p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(12)

sig_block("PARTY B: Blockchain Consulting (Nebojsa Nesic PR)", "Nebojsa Nesic", "Founder & CEO", "Blockchain Consulting (Nebojsa Nesic PR)", "Vuka Karadzica 6/13, Novi Sad, 21000, Serbia", "")

add_para("Effective Date: ____________________", size=10, space_before=10, space_after=4)

add_para("\u2014 AbyssAI \u2014 Whispers From The Void \u2014", size=9, italic=True, color="666666", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
add_para("Generated by Abraxas / AXSS \u2014 Nebojsa Nesic (Founder & CEO)", size=9, italic=True, color="666666", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
add_para("File location: /home/ghost/Documents/Default Project/NDA_Mutual.docx", size=9, italic=True, color="666666", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)

doc.save("/home/ghost/Documents/Default Project/NDA_Mutual.docx")
print("DOCX saved successfully.")