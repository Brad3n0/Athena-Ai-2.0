"""Explicit document requests use a deterministic route, not model-selected file tools."""
import re
FORMATS=r"power[\s-]*point(?: presentation)?|slide deck|pptx|word(?: document| file)|docx|excel(?: spreadsheet| workbook| file)?|xlsx|pdf"
PREFIX=r"^(?:(?:hey\s+)?athena[, ]+)?(?:(?:please|can you|could you|would you|i want you to)\s+)*"
def request_format(text):
    text=text.strip()
    m=re.match(PREFIX+r"(?:create|make|generate|write|build|prepare|export|draft|design|produce|give me|put together|turn|convert)\b(?P<rest>.*)",text,re.I|re.S)
    if not m:return None
    # Avoid treating a request to explain how to create a file as a creation request.
    hit=re.search(r"\b("+FORMATS+r")\b",m.group("rest")[:180],re.I)
    if not hit:
        hit=re.search(r"\b(?:a|an|as|in)\s+(word)\b(?!\s+(?:count|limit|essay))",m.group("rest")[:180],re.I)
    if not hit:return None
    val=hit.group(1).lower()
    if val.startswith(("power","slide","pptx")):return "pptx"
    if val.startswith(("word","docx")):return "docx"
    if val.startswith(("excel","xlsx")):return "xlsx"
    return "pdf"

def open_request(text):
    return bool(re.fullmatch(PREFIX+r"(?:open|launch|show me)\s+(?:the |my |that |this )?(?:file|document|powerpoint|presentation|word document|spreadsheet|pdf|last (?:file|document)|it)[.!? ]*",text.strip(),re.I))

def title_for(text,fmt):
    # A descriptive title, not a filesystem path; renderer owns the filename.
    text=re.sub(r"\s+"," ",text.strip())
    m=re.search(r"\b(?:about|on|covering|regarding)\s+(.+)",text,re.I)
    value=m.group(1) if m else text
    return value.strip(" .!?")[:110] or {"pptx":"Presentation","docx":"Document","xlsx":"Spreadsheet","pdf":"Document"}[fmt]

def prompt_for(fmt):
    layout={"pptx":"Write actual slide content. Each block is one slide: first line a short title, then 2–4 concise bullet lines. Use specific facts and readable phrases, not long paragraphs. For a timeline, start each bullet with its year; do not invent dates or statistics. Separate slides with exactly one blank line. Do not add a title slide (renderer adds it).","docx":"Write the complete document with # headings and paragraphs separated by blank lines.","pdf":"Write the complete document with # headings and paragraphs separated by blank lines.","xlsx":"Return only valid CSV with a header row and data rows. Quote comma-containing cells."}
    from .v2_skills import PRESENTATION
    return "You are a document content writer. Output the finished content only, no markdown code fence, no file paths, no promises, no status messages. "+layout[fmt]+(" "+PRESENTATION if fmt=="pptx" else "")

def clean_content(text):
    text=text.strip()
    text=re.sub(r"<think>[\s\S]*?</think>","",text).strip()
    if text.startswith("```") and text.endswith("```"):
        text=re.sub(r"^```[^\n]*\n","",text)[:-3].strip()
    if not text or len(text)<15:raise ValueError("The model did not return enough document content")
    return text[:24000]

def wants_downloads(text):
    return bool(re.search(r"\b(?:save|put|place|copy|download|export|create|make)\b.{0,180}\b(?:downloads(?:\s+folder)?|download\s+folder)\b",text,re.I|re.S))

def confirmation(text):
    return bool(re.fullmatch(r"(?:(?:yes|yeah|yep|sure|okay|ok)[, ]*)?(?:please\s+)?(?:make|create|generate|export|do)\s+(?:it|that|this)[.! ]*",text.strip(),re.I))

def previous_document_request(history):
    for m in reversed(history[:-1][-8:]):
        if isinstance(m,dict) and m.get("role")=="user" and isinstance(m.get("content"),str):
            text=m["content"]
            fmt=request_format(text)
            if fmt:
                return text,fmt
    return None

def presentation_theme(text):
    t=text.casefold()
    if re.search(r"\b(?:black and white|black & white|dark theme|dark mode|black background)\b",t):return "dark"
    if re.search(r"\b(?:navy(?: and gold)?|gold)\s*(?:theme|style|palette|background|colors?)\b",t) or "navy and gold" in t:return "navy_gold"
    for color in ("blue","green","purple","red","heritage"):
        if re.search(r"\b"+color+r"\s+(?:theme|style|palette|background|colors?)\b",t):return color
    return "default"


def briefing_request(text):
    return bool(re.fullmatch(PREFIX+r"(?:give me (?:my |a )?(?:daily |morning |echo )?briefing|(?:my |daily |morning |echo )briefing|what(?:'s| is) on my schedule|summari[sz]e my (?:unread )?(?:emails|inbox)|check my (?:unread )?(?:emails|inbox)|read my unread emails|show (?:me )?my (?:unread )?emails|what (?:emails|unread emails) do i have|any (?:new|unread) emails(?: for me)?|do i have any (?:new|unread) emails)[.!? ]*",text.strip(),re.I))


def email_setup_request(text, history=()):
    """Route account setup and mistaken forwarding setup before the language model/contact tools."""
    t = re.sub(PREFIX, "", str(text).strip(), flags=re.I).strip()
    if re.search(r"\b(?:write|draft|compose|send|reply to|save (?:a |my )?contact)\b", t, re.I):
        return False
    email_word = r"\b(?:e-?mails?|inbox(?:es)?|mailbox(?:es)?|gmail|outlook|microsoft\s*365)\b"
    setup_word = r"\b(?:connect|link|add|set\s*up|authorize|sign\s*in|configuration|access|manage)\b"
    if re.search(email_word, t, re.I) and re.search(setup_word, t, re.I):
        # Keep instructions for unrelated mail clients out of this route.
        if re.search(r"\b(?:to|with|in)\s+(?:thunderbird|apple mail|another app)\b", t, re.I):
            return False
        if re.search(r"\b(?:delete|archive|organize|filter|unsubscribe)\b", t, re.I):
            return False
        return True
    if re.search(r"\b(?:forward|forwarding)\b.{0,80}\b(?:to you|to athena)\b", t, re.I):
        return True
    if re.search(r"\b(?:your|athena(?:'s)?)\s+(?:e-?mail|inbox)(?:\s+address)?\b", t, re.I):
        return True
    # If the user followed a prior account-setup suggestion by typing an address,
    # never confuse that address with an authenticated account or contact.
    if re.fullmatch(r"(?:do|use|try)?\s*[^\s@]+@[^\s@]+\.[^\s@]+[.!?]?", t, re.I):
        for message in reversed(list(history)[-5:]):
            if not isinstance(message, dict):
                continue
            if message.get("role") == "user":
                previous = str(message.get("content", ""))
                if previous != text and re.search(email_word, previous, re.I) and re.search(setup_word, previous, re.I):
                    return True
    return False


def research_document(text):
    """Keep compound subjects intact, sending only the requested topic to search."""
    m = re.match(PREFIX+r"(?:research|look up|find information (?:about|on))\s+(.{1,600})$", text.strip(), re.I|re.S)
    if not m:
        return None
    request = m.group(1)
    for split in re.finditer(r"\s+(?:and then|then|and)\s+", request, re.I):
        topic = request[:split.start()].rstrip(" ,")
        fmt = request_format(request[split.end():])
        if fmt and topic and len(topic)<=250:
            return topic, fmt
    return None
