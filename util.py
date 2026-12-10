import pandas as pd
import re

from datetime import timedelta, datetime
from config import ACRONYMS, TRANSLATE, TRIM_START, TRIM_END

def parse_service_time(stop_time: str, today: datetime) -> datetime:
    '''
    Normalize a service time (which can be hours over 24 for times after midnight on each "service day") to be
    a datetime formatted in the UTC format.
    
    :param str stop_time: The time, as a string, to be translated (i.e. 25:01:36 becomes 1:01:36AM the next day)
    :param datetime today: Todays date
    
    :returns datetime: The adjusted time in the datetime UTC format
    '''
    if pd.isna(stop_time):
        return pd.NaT
    
    h, m, s = map(int, stop_time.split(":"))
    
    adjusted_date = datetime(
        today.year,
        today.month,
        today.day,
        h % 24,
        m,
        s,
        tzinfo = today.tzinfo
    )
    
    return adjusted_date + timedelta(days = h // 24)

def format_name(name: str) -> str:
    name = name.lower()
    words = re.split(r'([\s//\(\)])', name)
    words = [word for word in words if word.strip()]
    
    if words and words[0] in TRIM_START:
        words = words[1:]
        
    if words and words[-1] in TRIM_END:
        words = words[:-1]
    
    for i, word in enumerate(words):
        if word in ACRONYMS:
            words[i] = word.upper()
            
        elif word in TRANSLATE:
            words[i] = TRANSLATE[word]
            
        else:
            if not word[:1].isdigit():
                words[i] = word.title()
    
    formatted = " ".join(words)
    formatted = re.sub(r"\(\s*(.*?)\s\)", r"(\1)", formatted)
    formatted = re.sub(r"\s*\(\s*(?=[^()]*$)", " ", formatted.strip())
    
    return formatted