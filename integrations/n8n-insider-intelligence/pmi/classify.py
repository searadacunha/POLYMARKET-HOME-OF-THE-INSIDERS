"""Market classification by potential information asymmetry (rule-based, transparent, versioned). Ambiguous → GPT."""
import re
VERSION = 'asym-rules-v1'
EXCLUDE = [
    ('CRYPTO_UPDOWN', r'\bup or down\b|\bup/down\b|\bupdown\b'),
    ('CRYPTO_PRICE', r'\b(bitcoin|btc|ethereum|eth|solana|sol|xrp|doge|dogecoin|bnb|hype|crypto)\b.{0,60}\b(price|above|below|reach|hit|dip|between|close at|ath|\$[0-9])'),
    ('PRICE_LADDER', r'\b(what price will|price of|close above|close below|finish (the )?(week|month|year) (above|below)|market cap|fdv|one day after launch|token launch)\b'),
    ('WEATHER', r'\b(temperature|weather|hurricane category|rainfall|snowfall|rain|snow|°[cf])\b'),
    ('COUNTING', r'\b(how many (tweets|posts|times)|# of tweets|number of tweets|tweet count|say .{1,40} during)\b'),
    ('ESPORTS', r'\b(esports|counter-strike|cs2|dota|league of legends|valorant|lol:)\b'),
]
SPORTS_MATCH = r'\b(vs\.?|versus|v\.)\b|\b(win on 20[0-9]{2}-|o/u|over/under|spread|total (points|goals)|moneyline)\b'
SPORTS_TAGS = {'sports', 'nba', 'nfl', 'nhl', 'mlb', 'soccer', 'football', 'tennis', 'golf', 'ufc', 'mma', 'boxing', 'cricket', 'f1', 'epl', 'ncaa', 'games'}
HIGH = [
    ('AWARD_DECIDED_BY_JURY', r"\b(nobel|ballon d.or|oscar|academy award|grammy|emmy|golden globe|person of the year|time 100|pulitzer|booker|eurovision|year in search|mvp award|fifa the best)\b"),
    ('APPOINTMENT_RESIGNATION', r'\b(appoint|nominat|nominee|resign|step down|steps down|fired|out as|leave office|removed as|replace[ds]? as|next (ceo|chair|director|coach|manager|pope|prime minister)|confirm(ed)? as)\b'),
    ('MILITARY_DIPLOMATIC', r'\b(strike|airstrike|invade|invasion|military|troops|ceasefire|cease-fire|peace deal|war|missile|attack|bomb|hostage|truce|annex|blockade|nuclear test)\b'),
    ('SANCTIONS_TRADE', r'\b(sanction|tariff|embargo|export control|trade deal)\b'),
    ('CORPORATE_DECISION', r'\b(acqui|merger|merge|buyout|takeover|ipo|delist|layoff|bankrupt|earnings|beat .{0,20}estimates|stock split|dividend|announce[sd]?|launch|release|unveil)\b'),
    ('BTC_TREASURY', r'\b(microstrategy|strategy|saylor|metaplanet|tesla|gamestop)\b.{0,60}\b(buy|sell|purchase|acquire|hold)\b.{0,40}\b(bitcoin|btc)\b|\b(buy|sell|purchase)\b.{0,40}\bbitcoin\b.{0,40}\b(strategy|microstrategy)\b'),
    ('LEGAL_REGULATORY', r'\b(indict|indictment|convict|verdict|sentenc|ruling|court|judge|lawsuit|charged|pardon|extradit|arrest|sec |fda|approve[sd]?|approval|ban|investigation|subpoena|settlement)\b'),
    ('GOVERNMENT_DECISION', r'\b(executive order|decree|government|cabinet|parliament vote|shutdown|veto|sign(s|ed)? .{0,30}bill|declare|emergency|default|referendum date|recognize)\b'),
    ('LEADER_FATE', r'\b(maduro|khamenei|putin|netanyahu|zelensky|xi jinping|kim jong|assad|erdogan|milei|lula)\b'),
    ('RELEASE_DISCLOSURE', r'\b(epstein files|declassif|leak|disclos|reveal|publish)\b'),
]
MEDIUM = [
    ('ELECTION', r'\b(election|elected|win the .{0,40}(primary|race|seat|presidency|mayoral)|primary|runoff|polls?|referendum|senate|house seats|governor|mayor|presidential)\b'),
    ('CENTRAL_BANK', r'\b(fed|fomc|ecb|bank of england|boj|interest rates?|rate (cut|hike)|bps)\b'),
    ('LEGISLATION', r'\b(pass(es)? .{0,30}(bill|act|law)|legislat|congress|budget)\b'),
]
LOW = [('PUBLIC_STATISTIC', r'\b(cpi|inflation|gdp|unemployment|jobs report|nonfarm|box office|rotten tomatoes|spotify|billboard|views|followers|downloads|app store)\b')]
def classify(question, slug='', tags=(), description=''):
    text = f"{question} {slug.replace('-', ' ')}".lower()
    tagset = {str(t).lower() for t in (tags or [])}
    for code, rx in EXCLUDE:
        if re.search(rx, text): return {'excluded': True, 'exclude_reason': code, 'asym_class': 'EXCLUDED', 'asym_reason': code, 'version': VERSION}
    award = re.search(HIGH[0][1], text)
    if not award and (tagset & SPORTS_TAGS) and re.search(SPORTS_MATCH, text):
        return {'excluded': True, 'exclude_reason': 'SPORTS_MATCH_PUBLIC', 'asym_class': 'EXCLUDED', 'asym_reason': 'SPORTS_MATCH_PUBLIC', 'version': VERSION}
    if 'recurring' in tagset and re.search(r'\b(daily|hourly|weekly)\b', text):
        return {'excluded': True, 'exclude_reason': 'REPETITIVE_RECURRING', 'asym_class': 'EXCLUDED', 'asym_reason': 'REPETITIVE_RECURRING', 'version': VERSION}
    hits = [c for c, rx in HIGH if re.search(rx, text)]
    med = [c for c, rx in MEDIUM if re.search(rx, text)]
    low = [c for c, rx in LOW if re.search(rx, text)]
    if hits and not low:
        return {'excluded': False, 'exclude_reason': None, 'asym_class': 'HIGH', 'asym_reason': ','.join(hits + med), 'version': VERSION}
    if hits and low:
        return {'excluded': False, 'exclude_reason': None, 'asym_class': 'AMBIGUOUS', 'asym_reason': ','.join(hits + low), 'version': VERSION}
    if med: return {'excluded': False, 'exclude_reason': None, 'asym_class': 'MEDIUM', 'asym_reason': ','.join(med), 'version': VERSION}
    if low: return {'excluded': False, 'exclude_reason': None, 'asym_class': 'LOW', 'asym_reason': ','.join(low), 'version': VERSION}
    if tagset & SPORTS_TAGS:
        return {'excluded': True, 'exclude_reason': 'SPORTS_PUBLIC', 'asym_class': 'EXCLUDED', 'asym_reason': 'SPORTS_PUBLIC', 'version': VERSION}
    return {'excluded': False, 'exclude_reason': None, 'asym_class': 'AMBIGUOUS', 'asym_reason': 'NO_RULE_MATCH', 'version': VERSION}
