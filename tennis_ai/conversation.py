"""Resolve follow-ups without storing conversations or trusting past answers as evidence."""
import re


def topic_for(text):
    if re.search(r"\b(injur\w*|weather|live score|news|stream|schedule|tomorrow|betting tips)\b", text):
        return "unsupported"
    if re.search(r"\b(faced off|faced (each other|one another)|rivalry|played (each other|before)|met on)\b", text):
        return "h2h"
    if re.search(r"\b(momentum|on a roll|hot streak|in better shape|hotter|of late|lately)\b", text):
        return "form"
    if re.search(r"\b(front[- ]?runner|toss[- ]?up|come[s]? out on top|has the upper hand)\b", text):
        return "prediction"
    if re.search(r"all courts|different courts|surfaces|each court|court comparison|which (court|surface)|best (court|surface)|change.*(court|surface)", text):
        return "courts"
    if re.search(r"head[- ]to[- ]head|h2h|meetings?|met before|last (time|meet|met|play)|each other|how many times|beaten|previous encounters|last (match|encounter) between", text):
        return "h2h"
    if re.search(r"what is elo|what does elo|how does elo|explain elo|elo mean", text):
        return "method"
    if re.search(r"what (is|are|does)|how (does|is)|explain", text) and re.search(r"model|brier|calibrat|leakage|gradient|feature|method", text):
        return "method"
    if re.search(r"\b(elo|rank|ranked|ranking|rankings|ratings?)\b", text):
        return "ratings"
    if re.search(r"confidence|confident|reliable|uncertain|trust|how sure|warnings?", text):
        return "confidence"
    if re.search(r"calibrat|leakage|brier|methodology|walk-forward|baseline|accuracy|how accurate|what model|features|algorithm", text):
        return "method"
    if re.search(r"data source|data through|latest data|how (old|recent|fresh)|synthetic|fictional|where.*data", text):
        return "status"
    if re.search(r"\b(win rate|wins? in (the|their) last|recent form|last (5|five|10|ten)|streak|record)\b",text):
        return "form"
    if re.search(r"\b(why|predict\w*|favou?rit\w*|favou?red|edge|advantage|probabilit\w*|chances?|likely|win|wins|winning|pick|odds|factors?|explain|forecast|breakdown|analy[sz]\w*|matchup|who do you think)\b", text):
        return "prediction"
    if re.search(r"\b(form|recent\w*|season|record\w*|last \d+|history|doing|performed|better|stronger|stats|compare|how have|results)\b", text):
        return "form"
    return None


def interpret(question, history, surface):
    text = question.casefold()
    courts = set(re.findall(r"\b(hard|clay|grass)(?:court)?s?\b", text))
    if len(courts) > 1:
        return "courts", surface
    if courts:
        surface = next(iter(courts)).title()
    topic = topic_for(text)
    if not topic and (courts or re.search(r"^(and\b|how about|what about|tell me more|go on|more detail|elaborate)", text)):
        for previous in reversed(history):
            topic = topic_for(previous.casefold())
            if topic:
                break
        if topic in (None, "courts", "unsupported"):
            topic = "prediction"
    return topic or "unsupported", surface
