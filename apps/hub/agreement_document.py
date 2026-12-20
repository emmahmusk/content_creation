"""Build an editable DOCX campaign agreement without an extra runtime dependency."""
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape


SECTIONS = [
    ("1. Parties and authority", [
        "Brand / commissioning party legal name: [complete]    Registration number (if applicable): [complete]",
        "Address: [complete]    Authorized representative and title: [complete]",
        "Creator / talent legal name: [complete]    Professional or public name: [complete]",
        "Address: [complete]    Authorized representative / agent (if applicable): [complete]",
        "Each signer confirms they are authorized to enter this agreement for the party named above.",
    ]),
    ("2. Campaign and term", [
        "Campaign name and brand goal: [state the concrete result the brand wants, such as awareness, qualified visits, event attendance or sales]",
        "Why this creator fits the goal and intended audience: [complete]",
        "Success measure, data source, reporting period and who supplies the report: [complete or state that no numeric target applies]",
        "Start date: [complete]    End date: [complete]    Publication window: [complete]",
        "Target audience or persona, location or market, and message people should remember: [complete]",
        "Required audience action and destination, such as a visit, sign-up, purchase or event RSVP: [complete or state none]",
        "The brand goal guides the brief; no audience, sales or performance result is guaranteed unless the parties expressly agree a separate, measurable obligation.",
        "The parties will attach the approved campaign brief and any required brand or platform guidelines. A later change to the brief must be agreed in writing.",
    ]),
    ("3. Deliverables and publication", [
        "For each creator task, specify the concept, deliverable, format, quantity, duration, platform or channel, draft deadline, publication date, caption, tags, link and required call to action. Attach a schedule if needed.",
        "Creator responsibilities beyond posting, such as an event appearance, interview, live session, community response or performance: [describe each task, location, duration and timing, or state none]",
        "Brand responsibilities and inputs, including product samples, claims, assets, access, approvals and their delivery dates: [complete]",
        "Deliverable schedule: [complete or attach and identify the schedule]",
        "The creator will publish only after the brand has approved the final version in writing. The creator controls their account and will not be required to publish material that is unlawful, unsafe, misleading or inconsistent with the agreed brief.",
    ]),
    ("4. Fee, expenses and payment", [
        "Total fee and currency: [complete]    Payment method: [complete]",
        "Invoice / milestone dates: [complete]    Payment due date after invoice: [complete]",
        "Approved expenses and approval process: [complete or state none]",
        "State whether the fee includes production, agency commission, taxes, withholding or other charges. No additional expense is payable unless approved in writing. Each party handles its own tax obligations as required by applicable law.",
    ]),
    ("5. Review, revisions and approval", [
        "Named brand approval owner and contact: [complete]    Draft submission method: [complete]",
        "Brand feedback deadline: [complete]    Included revision rounds: [complete]    Final acceptance criteria tied to the agreed deliverables: [complete]",
        "A revision is limited to bringing a submitted deliverable into line with the agreed brief. New concepts, reshoots or material changes require written agreement on extra time and fees.",
        "If the brand misses the feedback deadline, the parties will agree a revised publication date. Silence is not approval to publish.",
    ]),
    ("6. Ownership and content usage", [
        "Unless this section says otherwise, the creator retains ownership of creator-made content. The brand receives only the limited license expressly selected below after the agreed fee is paid.",
        "Permitted use: [organic reposting / paid advertising / website / other; specify]",
        "Channels and territory: [complete]    License start and end dates: [complete]",
        "Editing permitted: [complete]    Whitelisting / account access: [state none or specify]",
        "Sublicensing, exclusivity, paid media spend and use after the license term: [state none or specify scope, duration and fee]",
        "No broad, perpetual, worldwide, transferable or paid-media right is granted unless it is expressly written in this agreement.",
    ]),
    ("7. Disclosure, claims and compliance", [
        "The creator will clearly disclose the material relationship with the brand as required by applicable law and platform rules. The brand will provide substantiation and approved wording for objective product claims.",
        "Neither party will ask the other to make a false, unsubstantiated or unlawful claim. The brand is responsible for the accuracy of product information and assets it supplies; the creator is responsible for statements of personal experience and opinions they choose to make.",
    ]),
    ("8. Exclusivity and conflicts", [
        "Category / competing brands covered: [complete or state none]    Restricted period: [complete or state none]",
        "Any exclusivity must be narrow, time-limited and reflected in the fee. No restriction applies unless the category, competitors, territory and dates are specified above.",
    ]),
    ("9. Cancellation, delay and termination", [
        "Cancellation fee or kill fee at each production stage: [complete]",
        "If either party materially breaches this agreement and does not correct the breach within [number] days after written notice, the other party may terminate it. The parties will settle completed, approved work and any agreed cancellation fee.",
        "If a party cannot perform because of an event beyond its reasonable control, it will promptly notify the other and the parties will agree a fair schedule or cancellation outcome.",
    ]),
    ("10. Confidentiality, access and personal data", [
        "Each party will protect non-public campaign, commercial and personal information received from the other and use it only to perform this agreement. This does not cover information that is public without breach or independently developed.",
        "No party must share account passwords. Any platform access, personal-data handling or transfer must be separately specified, limited to what is necessary and handled under applicable privacy law.",
    ]),
    ("11. Independent parties and third-party rights", [
        "The creator is an independent contractor, not an employee, agent or partner of the brand. Neither party may bind the other.",
        "Each party will use only music, images, trademarks and other materials it has the right to supply or use for the agreed purpose. A party supplying material is responsible for obtaining permissions for that material.",
    ]),
    ("12. Disputes and governing law", [
        "Governing law: [complete]    Courts, venue or agreed dispute process: [complete]",
        "Before starting formal proceedings, the parties will try to resolve a dispute through a good-faith discussion between authorized representatives. This does not prevent urgent legal relief where needed.",
    ]),
    ("13. Entire agreement and signatures", [
        "This agreement and its identified attachments record the complete campaign terms and replace prior discussions about this campaign. Any amendment must be in writing and accepted by both parties. If one provision cannot be enforced, the remaining provisions continue to apply to the extent permitted by law.",
        "Both parties confirm that they have read and understood the completed terms, had the opportunity to seek independent advice, and agree to them. Do not sign while any material field is blank or unclear.",
        "BRAND: [legal name]    Signature: ______________________________    Name / title: ______________________________    Date: __________________",
        "CREATOR / TALENT: [legal name]    Signature: ________________________    Name / title: ______________________________    Date: __________________",
    ]),
]


def _run(text, bold=False, color=None, size=None):
    props = []
    if bold:
        props.append("<w:b/>")
    if color:
        props.append(f'<w:color w:val="{color}"/>')
    if size:
        props.append(f'<w:sz w:val="{size}"/>')
    rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _paragraph(text="", style=None, bold=False, color=None, size=None, after=100):
    ppr = "<w:pPr>"
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    ppr += f'<w:spacing w:after="{after}" w:line="290" w:lineRule="auto"/></w:pPr>'
    return f"<w:p>{ppr}{_run(text, bold, color, size)}</w:p>"


def build_agreement_docx():
    body = [
        _paragraph("KRAFTAA  /  CREATOR + BRAND PARTNERSHIPS", bold=True, color="B5522D", size=18, after=180),
        _paragraph("CREATOR–BRAND CAMPAIGN AGREEMENT", style="Title", after=80),
        _paragraph("Editable working template  |  Complete all blanks and attach the approved campaign brief", color="626778", size=19, after=260),
        _paragraph("HOW TO USE THIS TEMPLATE", style="Heading1"),
        _paragraph("Complete every field, mark non-applicable terms as “N/A,” and attach the final deliverable schedule and brief. Keep a signed copy for each party. Do not begin work or publish until the scope, fee, rights and dates are clear and both parties have signed.", after=150),
        _paragraph("This is a general template, not jurisdiction-specific legal advice. Have a qualified lawyer review it for your location and campaign before signing.", bold=True, color="B5522D", after=240),
    ]
    for heading, paragraphs in SECTIONS:
        body.append(_paragraph(heading, style="Heading1", after=80))
        for paragraph in paragraphs:
            body.append(_paragraph(paragraph, after=130))
    body.extend([
        _paragraph("PLATFORM ROLE", style="Heading1", after=80),
        _paragraph("Kraftaa provides a platform for discovery and workflow support. Unless Kraftaa signs a separate written agreement, it is not a party, guarantor, payment agent or legal representative to this creator–brand agreement and does not guarantee campaign results, creator availability or audience outcomes.", after=180),
        _paragraph("Kraftaa  |  support@kraftaa.com", bold=True, color="B5522D", after=0),
    ])
    document = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{''.join(body)}<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>'''
    styles = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Aptos" w:hAnsi="Aptos"/><w:sz w:val="21"/><w:color w:val="17151D"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="100" w:line="290" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:rPr><w:b/><w:sz w:val="34"/><w:color w:val="17151D"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="220" w:after="100"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/><w:color w:val="B5522D"/></w:rPr></w:style>
</w:styles>'''
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as docx:
        docx.writestr("[Content_Types].xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>''')
        docx.writestr("_rels/.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>''')
        docx.writestr("word/_rels/document.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>''')
        docx.writestr("word/document.xml", document)
        docx.writestr("word/styles.xml", styles)
    return output.getvalue()
