"""
Official state legislature chamber names and member titles.
Sources: Ballotpedia, NCSL, individual state legislature websites.

Key deviations from the generic "Senator" / "Representative":
- CA, NV, NY, WI: lower chamber = "Assembly" → members are "Assemblymember"
- MD, VA, WV: lower chamber = "House of Delegates" → members are "Delegate"
- NJ: lower chamber = "General Assembly" → members are "Assembly Member"
- NE: unicameral "Legislature" → all members are "Senator"
- DC: Council → members are "Councilmember" (not a state legislature)
"""

# Format: state_code -> (upper_chamber_name, upper_member_title, lower_chamber_name, lower_member_title)
# For Nebraska (unicameral): only one entry, mapped under 'upper'/'legislature'

STATE_CHAMBERS = {
    'AL': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'AK': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'AZ': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'AR': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'CA': ('Senate', 'State Senator', 'State Assembly', 'Assemblymember'),
    'CO': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'CT': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'DE': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'FL': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'GA': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'HI': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'ID': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'IL': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'IN': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'IA': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'KS': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'KY': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'LA': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'ME': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'MD': ('Senate', 'State Senator', 'House of Delegates', 'Delegate'),
    'MA': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'MI': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'MN': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'MS': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'MO': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'MT': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'NE': ('Legislature', 'State Senator', None, None),  # Unicameral
    'NV': ('Senate', 'State Senator', 'Assembly', 'Assemblymember'),
    'NH': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'NJ': ('Senate', 'State Senator', 'General Assembly', 'Assembly Member'),
    'NM': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'NY': ('Senate', 'State Senator', 'Assembly', 'Assemblymember'),
    'NC': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'ND': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'OH': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'OK': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'OR': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'PA': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'RI': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'SC': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'SD': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'TN': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'TX': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'UT': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'VT': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'VA': ('Senate', 'State Senator', 'House of Delegates', 'Delegate'),
    'WA': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'WV': ('Senate', 'State Senator', 'House of Delegates', 'Delegate'),
    'WI': ('Senate', 'State Senator', 'State Assembly', 'Assembly Representative'),
    'WY': ('Senate', 'State Senator', 'House of Representatives', 'State Representative'),
    'DC': ('Council', 'Councilmember', None, None),  # DC Council is unicameral-like
}


def get_office_title(state_code, chamber):
    """Return the correct member title for a given state and chamber.
    chamber: 'upper', 'lower', or 'legislature' (Nebraska)
    """
    info = STATE_CHAMBERS.get(state_code.upper())
    if not info:
        return 'State Senator' if chamber == 'upper' else 'State Representative'

    if chamber in ('upper', 'legislature'):
        return info[1]  # upper member title
    elif chamber == 'lower':
        return info[3] if info[3] else info[1]  # lower member title, fallback to upper for unicameral
    return 'State Legislator'


def get_chamber_name(state_code, chamber):
    """Return the correct chamber name for a given state and chamber."""
    info = STATE_CHAMBERS.get(state_code.upper())
    if not info:
        return 'Senate' if chamber == 'upper' else 'House'

    if chamber in ('upper', 'legislature'):
        return info[0]
    elif chamber == 'lower':
        return info[2] if info[2] else info[0]
    return 'Legislature'
