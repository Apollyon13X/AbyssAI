from fpdf import FPDF

class NDAPDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font('helvetica', 'I', 8)
        self.set_text_color(100, 100, 100)
        self.cell(0, 10, 'AbyssAI - Whispers From The Void - Abraxas / AXSS', align='C')

pdf = NDAPDF(orientation='P', unit='mm', format='A4')
pdf.set_auto_page_break(auto=True, margin=20)
pdf.add_page()
pdf.set_margins(20, 20, 20)
WIDTH = 170

def add_para(text, size=11, bold=False, italic=False, align='L', space_after=6, color=None):
    pdf.set_font('helvetica', 'B' if bold else ('I' if italic else ''), size)
    if color:
        pdf.set_text_color(*color)
    else:
        pdf.set_text_color(0, 0, 0)
    if align == 'C':
        pdf.multi_cell(WIDTH, size * 0.6 + 2, text, align='C')
    elif align == 'R':
        pdf.multi_cell(WIDTH, size * 0.6 + 2, text, align='R')
    else:
        pdf.multi_cell(WIDTH, size * 0.6 + 2, text)
    pdf.ln(space_after)

def add_heading(text, size=13, space_before=10, space_after=6):
    pdf.set_font('helvetica', 'B', size)
    pdf.set_text_color(31, 56, 100)
    pdf.ln(space_before)
    pdf.multi_cell(WIDTH, size * 0.6 + 4, text)
    pdf.ln(space_after - 4)
    pdf.set_text_color(0, 0, 0)

# Title page
pdf.set_font('helvetica', 'B', 16)
pdf.set_text_color(31, 56, 100)
pdf.ln(40)
pdf.multi_cell(WIDTH, 14, 'MUTUAL NON-DISCLOSURE AGREEMENT', align='C')

pdf.set_font('helvetica', '', 11)
pdf.set_text_color(0, 0, 0)
pdf.ln(8)
pdf.multi_cell(WIDTH, 7, 'This Mutual Non-Disclosure Agreement (the "Agreement") is entered into as of the Effective Date by and between:', align='C')

pdf.ln(6)

# Party A
pdf.set_font('helvetica', 'B', 11)
pdf.set_text_color(31, 56, 100)
pdf.multi_cell(WIDTH, 7, 'PARTY A')
pdf.set_text_color(0, 0, 0)
pdf.set_font('helvetica', '', 10)
for line in [
    'Name: ________________________________________',
    'Title: ______________________________',
    'Entity: ________________________________________',
    'Address: ________________________________________',
    'City, State, ZIP: ________________________________________',
    'Email: ________________________________________',
    'Phone: ______________________________',
]:
    pdf.multi_cell(WIDTH, 6, line)

pdf.ln(6)

# Party B
pdf.set_font('helvetica', 'B', 11)
pdf.set_text_color(31, 56, 100)
pdf.multi_cell(WIDTH, 7, 'PARTY B')
pdf.set_text_color(0, 0, 0)
pdf.set_font('helvetica', '', 10)
for line in [
    'Name: Blockchain Consulting (Nebojsa Nesic PR)',
    'ID (PIB): 113501089',
    'Address: Vuka Karadzica 6/13, Novi Sad, 21000, Serbia',
    'Email: ________________________________________',
    'Phone: ______________________________',
]:
    pdf.multi_cell(WIDTH, 6, line)

pdf.multi_cell(WIDTH, 6, '(collectively, the "Parties," and each a "Party")')
pdf.ln(6)

sections = [
    ('1. PURPOSE',
     'The Parties may disclose certain confidential information to one another in connection with discussions regarding potential collaboration, business opportunities, technology integration, software development, blockchain integration, website deployment, or other projects (the "Purpose"). The Parties wish to protect the confidentiality of such information.'),
    ('2. DEFINITION OF CONFIDENTIAL INFORMATION',
     '"Confidential Information" means any non-public information disclosed by one Party (the "Disclosing Party") to the other Party (the "Receiving Party"), whether in writing, orally, visually, electronically, or by observation, including but not limited to:'),
    ('3. OBLIGATIONS OF THE RECEIVING PARTY',
     'The Receiving Party agrees to:'),
    ('4. EXCLUSIONS',
     'The obligations under this Agreement do not apply to information that:'),
    ('5. TERM AND TERM OF CONFIDENTIALITY',
     'This Agreement is effective as of the Effective Date and remains in effect for three (3) years from that date.'),
    ('6. RETURN OR DESTRUCTION',
     'Upon written request or termination of discussions, each Party shall return or destroy all Confidential Information received from the other Party and certify compliance in writing, except that each Party may retain one archival copy for legal compliance purposes.'),
    ('7. NO LICENSE',
     'Nothing in this Agreement grants any license, title, or intellectual property rights in the Confidential Information. All Confidential Information remains the sole property of the Disclosing Party.'),
    ('8. NO WARRANTY',
     'Confidential Information is provided "as is" without warranty of any kind. The Disclosing Party makes no representations or warranties as to accuracy, completeness, or fitness for a particular purpose.'),
    ('9. REMEDIES',
     'The Parties acknowledge that breach of this Agreement may cause irreparable harm, and the Disclosing Party shall be entitled to seek injunctive relief in addition to any other remedies available at law or in equity.'),
    ('10. GOVERNING LAW AND DISPUTE RESOLUTION',
     'This Agreement shall be governed by the laws of the Republic of Serbia, without regard to conflict-of-law principles. Any dispute arising under this Agreement shall first be resolved through good-faith negotiation between the Parties. If the dispute is not resolved within thirty (30) days, it shall be resolved in the competent courts of Belgrade, Serbia, or by arbitration as mutually agreed in writing.'),
    ('11. MISCELLANEOUS',
     'This Agreement constitutes the entire understanding between the Parties regarding confidentiality and supersedes all prior discussions. Neither Party may assign this Agreement without written consent. If any provision is held unenforceable, the remainder remains in effect. This Agreement may be executed in counterparts, including by electronic signature. Either Party may terminate this Agreement upon written notice to the other Party, provided that the obligations of confidentiality survive termination as set forth in Section 5.'),
]

for title, body in sections:
    add_heading(title, size=11, space_before=10, space_after=4)
    if title.startswith('2.'):
        for item in [
            '- Business plans, strategies, and financial data;',
            '- Technical data, source code, algorithms, models, specifications, and designs;',
            '- Customer and vendor lists;',
            '- Marketing plans, pricing, and fee structures;',
            '- Unreleased product designs, roadmaps, and prototypes;',
            '- API keys, credentials, passwords, and access tokens;',
            '- Smart contract code, blockchain integrations, and tokenomics;',
            '- Website content, graphics, and UI/UX designs;',
            '- Personal data of employees, contractors, or clients;',
            '- Any information marked "Confidential" or that reasonably should be understood to be confidential given the nature of the disclosure and the circumstances.',
        ]:
            pdf.multi_cell(WIDTH, 6, item)
        pdf.ln(2)
        pdf.set_font('helvetica', '', 10)
        pdf.multi_cell(WIDTH, 6, 'Confidential Information does not include information that: (a) is or becomes publicly available through no fault of the Receiving Party; (b) was in the Receiving Party\'s possession prior to disclosure by the Disclosing Party; (c) is received from a third party without breach of any obligation of confidentiality; or (d) is independently developed without use of the Disclosing Party\'s Confidential Information.')
        pdf.ln(4)
    elif title.startswith('3.'):
        for item in [
            '- hold the Confidential Information in strict confidence;',
            '- use the Confidential Information solely for the Purpose;',
            '- disclose Confidential Information only to employees, contractors, or advisors who have a need to know and are bound by written obligations no less protective than this Agreement;',
            '- not disclose Confidential Information to any third party without prior written consent of the Disclosing Party;',
            '- protect Confidential Information with at least the same degree of care it uses for its own confidential information (but no less than reasonable care);',
            '- promptly notify the Disclosing Party of any unauthorized use or disclosure.',
        ]:
            pdf.multi_cell(WIDTH, 6, item)
        pdf.ln(2)
        pdf.set_font('helvetica', '', 10)
        pdf.multi_cell(WIDTH, 6, 'The Receiving Party shall not use the Confidential Information for any purpose other than the Purpose stated in Section 1.')
        pdf.ln(4)
    elif title.startswith('4.'):
        for item in [
            '- is or becomes publicly available through lawful means;',
            '- was in the Receiving Party\'s possession prior to disclosure by the Disclosing Party;',
            '- is received from a third party without breach of any obligation of confidentiality;',
            '- is independently developed by the Receiving Party without reference to the Disclosing Party\'s Confidential Information; or',
            '- is required to be disclosed by law, court order, or governmental agency, provided that the Receiving Party gives prompt written notice to the Disclosing Party to seek a protective order and discloses only what is legally required.',
        ]:
            pdf.multi_cell(WIDTH, 6, item)
        pdf.ln(4)
    else:
        pdf.set_font('helvetica', '', 10)
        pdf.multi_cell(WIDTH, 6, body)
        pdf.ln(4)

# Signature block
add_heading('12. SIGNATURES', size=11, space_before=10, space_after=6)
pdf.set_font('helvetica', '', 10)
pdf.multi_cell(WIDTH, 6, 'IN WITNESS WHEREOF, the Parties have executed this Mutual Non-Disclosure Agreement as of the Effective Date.')
pdf.ln(8)

def sig_block(label, name_val, title_val, entity_val, addr_val, email_val):
    pdf.set_font('helvetica', 'B', 10)
    pdf.set_text_color(31, 56, 100)
    pdf.multi_cell(WIDTH, 6, label)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font('helvetica', '', 10)
    for line in [
        f'Signature: ________________________________________',
        f'Name: {name_val}',
        f'Title: {title_val}',
        (f'Entity: {entity_val}' if entity_val else ''),
        (f'Address: {addr_val}' if addr_val else ''),
        (f'Email: {email_val}' if email_val else ''),
        'Date: ______________________________',
    ]:
        pdf.multi_cell(WIDTH, 6, line)
    pdf.ln(4)

sig_block('PARTY A', '', '', '', '', '')
pdf.ln(4)
sig_block('PARTY B: Blockchain Consulting (Nebojsa Nesic PR)', 'Nebojsa Nesic', 'Founder & CEO', 'Blockchain Consulting (Nebojsa Nesic PR)', 'Vuka Karadzica 6/13, Novi Sad, 21000, Serbia', '')

pdf.ln(6)
pdf.set_font('helvetica', '', 10)
pdf.multi_cell(WIDTH, 6, 'Effective Date: ____________________')
pdf.ln(8)

pdf.set_font('helvetica', 'I', 9)
pdf.set_text_color(100, 100, 100)
pdf.multi_cell(WIDTH, 5, '-- AbyssAI -- Whispers From The Void -- Abraxas / AXSS', align='C')
pdf.multi_cell(WIDTH, 5, 'Generated by Abraxas / AXSS -- Nebojsa Nesic (Founder & CEO)', align='C')
pdf.multi_cell(WIDTH, 5, 'File location: /home/ghost/Documents/Default Project/NDA_Mutual.pdf', align='C')

pdf.output('/home/ghost/Documents/Default Project/NDA_Mutual.pdf')
print('PDF saved successfully.')