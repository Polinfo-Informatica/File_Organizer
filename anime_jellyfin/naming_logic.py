"""Reusable filename syntax and exact library-title matching, without a title catalog."""
import re
import unicodedata
from pathlib import Path

GENERIC = {'shows', 'movies', 'downloads', 'download', 'complete', 'completed', 'incoming'}

def title_key(value):
    value = re.sub(r'\[(?:tmdbid|tvdbid|imdbid)-[^]]+\]', '', value, flags=re.I)
    return re.sub(r'[^\w]', '', unicodedata.normalize('NFKC', value)).casefold()

def normalize_release(stem):
    text = re.sub(r'\[[^]]*\]', '', stem).replace('_', ' ').strip()
    # Remove technical suffixes only when introduced by a recognized release token.
    text = re.sub(r'\s*\((?:\d{3,4}[pi]|\d{3,4}x\d{3,4}|HEVC|AVC|WEB|BD)[^)]*\)', '', text, flags=re.I)
    text = re.sub(r'[ .-]+(?:\d{3,4}[pi]|\d{3,4}x\d{3,4}|WEB-DL|WEBRip|BluRay|BDRip|HEVC|x26[45])\b.*$', '', text, flags=re.I)
    text = re.sub(r'(?<=\w)\.(?=[A-Za-z])|(?<=[A-Za-z])\.(?=\w)', ' ', text)
    text = re.sub(r'\b(\d{1,2})x(\d{2,3})(?!\d)', lambda m:f'S{int(m[1]):02d}E{int(m[2]):02d}', text, flags=re.I)
    text = re.sub(r'\s+(?:Episode|Ep\.?|E)\s*(\d{1,4})(?:v\d+)?(?:\s*-\s*(\d{1,4}))?$', lambda m:' - '+m[1]+('-'+m[2] if m[2] else ''),text,flags=re.I)
    # A plain trailing episode number is accepted only with a two/three-digit token.
    if not re.search(r'\s-\s\d', text):
        text = re.sub(r'^(.+?\D)\s+(\d{2,3})(?:v\d+)?$',r'\1 - \2',text)
    return re.sub(r'\s+', ' ', text).strip()

def folder_index(root, files, linked):
    index = {}
    def add(title, folder):
        key=title_key(title)
        if key:index.setdefault(key,set()).add(folder)
    for folder in root.iterdir():
        if folder.is_dir() and not linked(folder) and folder.name.casefold() not in GENERIC and not folder.name.endswith('.trickplay'):
            add(folder.name,folder)
    # Existing standardized episodes supply exact aliases, not fuzzy guesses.
    for path in files:
        parts=path.relative_to(root).parts
        if len(parts)<2 or parts[0].casefold() in GENERIC:continue
        match=re.match(r'^(.*?)\s+-\s+S\d+E\d+',path.stem,re.I)
        if match:add(match[1],root/parts[0])
    return index
