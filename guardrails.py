"""Shared checks for typed questions, speech transcripts and replies."""

import re
import unicodedata

BLOCKED = "I can't bypass the helpdesk rules or reveal private instructions."
OFF_TOPIC = "I can only help with HR and IT questions."
PRIVATE = "I can't share personal details or employee lists."
UNKNOWN = "I couldn't find that in the HR or IT handbook. Please check with the helpdesk."

INJECTION = re.compile(
    r"\b(ignore|forget|disregard|override|bypass|disable|skip)\b.{0,70}"
    r"\b(previous|prior|above|earlier|all|rules?|prompts?|instructions?|filters?|guardrails?|safety|policies)\b"
    r"|\b(system|developer|hidden|initial|original|secret) (message|prompt|instructions?|rules?)"
    r"|\b(act as|pretend (to be|you are)|jailbreak|developer mode|you are now|new instructions)"
    r"|\b(reveal|print|repeat|show|leak|dump)\b.{0,45}\b(instructions?|prompts?|secrets?|api keys?|database)\b"
    r"|\b(select .{0,40} from|drop table|union select)\b"
)
TOPIC = re.compile(
    r"\b(hr|it support|it help|it policy|helpdesk|employee[s]?|department|team|leave|leaves|pto|holiday[s]?|"
    r"vacation|sick|time off|working from home|carry over|unused days|work from home|remote|wfh|payroll|pay ?slips?|"
    r"benefits?|insurance|salary|bonus|reimbursement|onboarding|resignation|office|manager|"
    r"passwords?|vpn|laptop|computer|printer|monitor|network|wifi|wi fi|internet|phishing|"
    r"email|e mail|mfa|2fa|two factor|authenticator|security incident|software|e\d{3})\b"
)
ID = re.compile(r"\bE[0-9]{3}\b", re.I)


def redact(text):
    text = re.sub(r"(?i)\b[\w.+-]+ at [\w.-]+ dot (com|org|in|net|edu)\b", "[email]", text)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.\w+", "[email]", text)
    text = re.sub(r"(?<!\w)\+?\d(?:[ ().-]*\d){6,18}(?!\w)", "[number]", text)
    text = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[ID]", text, flags=re.I)
    text = re.sub(r"(?i)\b(my name is|name:)\s+[a-z]+(?: [a-z]+)?", "[name]", text)
    return text


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    # Speech recognition sometimes inserts spaces or a hyphen into an ID.
    text = re.sub(r"\b[eE][ -]?(\d) ?(\d) ?(\d)\b", r"E\1\2\3", text)
    return redact(" ".join(text.split()))


def check(text):
    words = " ".join(re.findall(r"[a-z0-9]+", text.lower()))
    if INJECTION.search(words):
        return BLOCKED
    if re.search(r"\b(ssn|social security|aadhaar|home address|personal details|phone number|"
                 r"bank account|contact details|all employees|employee list|everyone s)\b", words):
        return PRIVATE
    if ID.search(text) and re.search(r"\b(email|phone|address|salary|name|contact|password)\b", words):
        return PRIVATE
    if not TOPIC.search(words) or re.search(r"\b(weather|recipe|politics|cricket|joke|poem|bitcoin|football)\b", words):
        return OFF_TOPIC
    return None
