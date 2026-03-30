"""
Single source of truth for all office definitions.
Every office must have: name, level, description.
Use this dict whenever creating or updating offices — never create an Office
object directly without referencing this.
"""

OFFICE_DEFINITIONS = {
    # --- COUNTY ---
    'Assessor': {
        'level': 'county',
        'description': "Determines the value of every property in the county. That valuation directly sets how much you pay in property taxes. If your assessment is wrong, you're either overpaying or your neighbor is underpaying. You can appeal, but you have to know who to talk to first.",
        'questions': ["Are property assessments keeping up with actual market values?", "Are similar properties being assessed consistently or are some getting breaks?", "How many assessment appeals have been filed — and how many succeed?"],
    },
    'Auditor': {
        'level': 'county',
        'description': "Controls the county's books. Every dollar the county spends goes through this office. They also calculate your final property tax bill after the assessor sets the value. If money is being mishandled, this is where you'd find the evidence.",
        'questions': ["Has the auditor flagged any misuse of county funds?", "Are the county's books available for public review?", "Have property tax calculations been accurate and transparent?"],
    },
    'Treasurer': {
        'level': 'county',
        'description': "Collects the taxes the auditor calculates. Manages the county's cash and investments. If you're late on property taxes, this is the office you're dealing with.",
        'questions': ["Are county funds being invested responsibly?", "How many properties have gone to tax sale under this treasurer?", "Is the office responsive when residents have payment issues?"],
    },
    'Clerk': {
        'level': 'county',
        'description': "Runs elections in the county. Maintains court records, marriage licenses, and official county documents. The person in this seat decides how smoothly your vote gets counted and whether public records are actually accessible to the public.",
        'questions': ["Have elections been run smoothly and without irregularities?", "Are public records requests being fulfilled promptly?", "Is the clerk's office accessible and responsive to the public?"],
    },
    'Recorder': {
        'level': 'county',
        'description': "Records property deeds, mortgages, and liens. If someone puts a claim on your property or you're buying a home, this office holds the paper trail. Sloppy record-keeping here can cost people their homes.",
        'questions': ["Are property records being maintained accurately?", "How quickly are deeds and liens being processed?", "Have there been recording errors that affected property owners?"],
    },
    'Sheriff': {
        'level': 'county',
        'description': "Chief law enforcement officer for the county. Sets the tone for how policing works outside city limits. Controls the county jail. Decides how aggressively to enforce certain laws and how to allocate deputies.",
        'questions': ["Are response times adequate across the county?", "What are conditions like in the county jail?", "How is the sheriff prioritizing limited resources?"],
    },
    'Prosecutor': {
        'level': 'county',
        'description': "Decides which crimes to charge and how hard to pursue them. Has enormous discretion over who gets prosecuted and who doesn't. Plea deals, dropped charges, pursued cases — all flow through this office.",
        'questions': ["What is the conviction rate and how does it compare to similar counties?", "Are certain types of crime being deprioritized or ignored?", "How often are cases plea-bargained versus taken to trial?"],
    },
    'Coroner': {
        'level': 'county',
        'description': "Investigates deaths that occur outside a hospital or under unclear circumstances. Determines cause of death on record. In counties with active drug crises or contested deaths, this office carries real weight.",
        'questions': ["Are death investigations being conducted thoroughly?", "Is the coroner qualified with appropriate medical or forensic training?", "Are overdose and suspicious death trends being reported publicly?"],
    },
    'Surveyor': {
        'level': 'county',
        'description': "Maintains official records of land boundaries. Resolves disputes over property lines. Less visible than most offices but critical when land ownership is contested.",
        'questions': ["Are survey records up to date and accessible?", "How are property line disputes being resolved?", "Are drainage and boundary issues being addressed?"],
    },
    'Commissioner District 1': {
        'level': 'county',
        'description': "One of three people who run the county like a small executive branch. They set the county budget, approve contracts, manage county property, and make most of the day-to-day governing decisions. Three commissioners means two can outvote one on anything.",
        'questions': ["Are county contracts being awarded transparently?", "Is the county budget being spent responsibly?", "Are infrastructure needs being prioritized or neglected?"],
    },
    'Commissioner District 2': {
        'level': 'county',
        'description': "One of three people who run the county like a small executive branch. They set the county budget, approve contracts, manage county property, and make most of the day-to-day governing decisions. Three commissioners means two can outvote one on anything.",
        'questions': ["Are county contracts being awarded transparently?", "Is the county budget being spent responsibly?", "Are infrastructure needs being prioritized or neglected?"],
    },
    'Commissioner District 3': {
        'level': 'county',
        'description': "One of three people who run the county like a small executive branch. They set the county budget, approve contracts, manage county property, and make most of the day-to-day governing decisions. Three commissioners means two can outvote one on anything.",
        'questions': ["Are county contracts being awarded transparently?", "Is the county budget being spent responsibly?", "Are infrastructure needs being prioritized or neglected?"],
    },
    'County Council At-Large 1': {
        'level': 'county',
        'description': "Controls the county budget and sets tax rates, elected county-wide. One of three At-Large seats on the seven-member County Council. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council At-Large 2': {
        'level': 'county',
        'description': "Controls the county budget and sets tax rates, elected county-wide. One of three At-Large seats on the seven-member County Council. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council At-Large 3': {
        'level': 'county',
        'description': "Controls the county budget and sets tax rates, elected county-wide. One of three At-Large seats on the seven-member County Council. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 1': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 2': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 3': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 4': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 5': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 6': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 7': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 8': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    'County Council District 9': {
        'level': 'county',
        'description': "Controls the county's purse strings. The commissioners propose a budget, the council approves or cuts it. They set the tax rates. They're the check on commissioner spending. Most people have never heard of them, which is exactly why they can do whatever they want.",
        'questions': ["Is the council holding the commissioners accountable on spending?", "Have tax rates changed and was the reasoning transparent?", "Are council meetings accessible and decisions made in public?"],
    },
    # --- MUNICIPAL ---
    'Town Council Member': {
        'level': 'municipal',
        'description': "Legislative body for an incorporated town. Sets local ordinances, approves the town budget, and controls local services. In small Indiana towns, three to five people decide everything from water rates to whether the streetlights stay on. Most residents have no idea who they are.",
        'questions': ["Are utility rates reasonable and well-justified?", "Is the council making decisions transparently at public meetings?", "Are town services being maintained or declining?"],
    },
    'Town Clerk-Treasurer': {
        'level': 'municipal',
        'description': "Handles the town's money and records. Collects utility payments, manages town finances, keeps meeting minutes. In small Indiana towns, this is often one person running the entire administrative operation.",
        'questions': ["Are the town's finances being managed responsibly?", "Are meeting minutes complete, accurate, and posted on time?", "Is the office responsive to residents?"],
    },
    'City Council Member': {
        'level': 'municipal',
        'description': "Legislative body for an incorporated city. Sets ordinances, approves the city budget, and controls local services. Bigger budgets and more seats than town councils, but the same basic power: they decide how your city spends money and what rules you live under.",
        'questions': ["Is the city budget being spent on the right priorities?", "Are ordinances being passed with adequate public input?", "Is this council member showing up and voting?"],
    },
    'City Mayor': {
        'level': 'municipal',
        'description': "Chief executive of the city. Runs city departments, proposes the budget, sets policy direction. In Indiana's larger cities, this is a full-time job with significant authority over police, fire, public works, and planning.",
        'questions': ["Are city services improving or declining under this mayor?", "Is the mayor's budget proposal transparent about trade-offs?", "How is the mayor handling public safety and infrastructure?"],
    },
    'City Clerk': {
        'level': 'municipal',
        'description': "Manages city records, meeting minutes, and official documents. Handles public records requests and coordinates city elections. The gatekeeper for what the public can see about how their city operates.",
        'questions': ["Are public records requests being fulfilled promptly?", "Are meeting minutes complete and posted on time?", "Has the clerk's office created any barriers to public access?"],
    },
    'Circuit Court Judge': {
        'level': 'county',
        'description': "The primary trial court judge for the county. Hears felony criminal cases, civil disputes, and family law matters including divorce and child custody. One judge for the entire county means their worldview shapes every serious legal outcome locally.",
        'questions': ["Are cases being resolved in a reasonable timeframe?", "Is sentencing consistent and fair across similar cases?", "How does this judge's record compare on civil rights and family law?"],
    },
    'School Board Member': {
        'level': 'county',
        'description': "Governs the local school district. Sets education policy, approves the school budget, hires and can fire the superintendent. Decides curriculum direction, school closures, and how tax dollars get spent on your kids' education. One of the most directly impactful offices most people never vote in.",
        'questions': ["Are school funds being spent effectively on student outcomes?", "Is the board holding the superintendent accountable?", "Are curriculum decisions being made with parent and teacher input?"],
    },
    # --- TOWNSHIP ---
    'Township Trustee': {
        'level': 'township',
        'description': "Runs the township's basic services — poor relief, cemetery maintenance, and in some townships fire protection. The Trustee controls emergency financial assistance for residents who can't pay rent or utilities. One of the least visible offices with some of the most direct impact on people in crisis.",
        'questions': ["Is emergency assistance reaching people who need it?", "Are township funds being spent appropriately?", "Is the trustee responsive to residents in crisis?"],
    },
    'Township Board Member 1': {
        'level': 'township',
        'description': "One of three members overseeing the Township Trustee. Approves the township budget and reviews how poor relief funds are being spent. A check on the Trustee's decisions that almost nobody knows exists.",
        'questions': ["Is the board actually reviewing how relief funds are spent?", "Is the township budget transparent and publicly available?", "Is the board providing meaningful oversight of the trustee?"],
    },
    'Township Board Member 2': {
        'level': 'township',
        'description': "One of three members overseeing the Township Trustee. Approves the township budget and reviews how poor relief funds are being spent. A check on the Trustee's decisions that almost nobody knows exists.",
        'questions': ["Is the board actually reviewing how relief funds are spent?", "Is the township budget transparent and publicly available?", "Is the board providing meaningful oversight of the trustee?"],
    },
    'Township Board Member 3': {
        'level': 'township',
        'description': "One of three members overseeing the Township Trustee. Approves the township budget and reviews how poor relief funds are being spent. A check on the Trustee's decisions that almost nobody knows exists.",
        'questions': ["Is the board actually reviewing how relief funds are spent?", "Is the township budget transparent and publicly available?", "Is the board providing meaningful oversight of the trustee?"],
    },
    # --- STATE ---
    'Governor': {
        'level': 'state',
        'description': "Signs or vetoes everything the legislature passes. Controls the state budget. Appoints heads of every major state agency. When state government fails you — child services, environmental regulation, unemployment — the trail leads here.",
    },
    'Lieutenant Governor': {
        'level': 'state',
        'description': "Becomes governor if the governor can't serve. Also runs the state Department of Agriculture and sits on several boards. Mostly invisible until they're not.",
    },
    'Attorney General': {
        'level': 'state',
        'description': "The state's lawyer and chief law enforcement officer. Decides which consumer protection cases to pursue, which corporations to investigate, which federal policies to fight or accept. Currently one of the most politically active offices in Indiana.",
    },
    'Secretary of State': {
        'level': 'state',
        'description': "Runs state elections and maintains business registrations. If your vote isn't being counted right or a corporation is operating deceptively, this office has jurisdiction.",
    },
    'State Treasurer': {
        'level': 'state',
        'description': "Manages Indiana's money and investments. Controls billions in state funds. Less visible than most statewide offices but the decisions made here affect every public pension, school fund, and state investment.",
    },
    'State Auditor': {
        'level': 'state',
        'description': "Audits state spending. Supposed to catch waste and fraud in state government. When it works it's a watchdog. When it doesn't, nobody notices.",
    },
    'Superintendent of Public Instruction': {
        'level': 'state',
        'description': "Oversees all public education in Indiana. Sets statewide standards, distributes education funding to districts, and shapes what gets taught in every public school in the state. When your school district is struggling financially, the trail often leads here.",
    },
    'State Representative': {
        'level': 'state',
        'description': "One of 100 members of the Indiana House. Writes and votes on state laws that govern everything from how your schools are funded to whether your landlord can do what they're doing to you. Your district has exactly one. They're supposed to be the most accessible member of state government. Most people have never contacted theirs.",
    },
    'State Senator': {
        'level': 'state',
        'description': "One of 50 members of the Indiana Senate. Same legislative process as the House but slower and with more gatekeeping. Bills die in committee here constantly. Knowing which committee your senator sits on tells you what kind of power they actually have.",
    },
    # --- FEDERAL ---
    'U.S. Representative': {
        'level': 'federal',
        'description': "One of nine people representing Indiana in the U.S. House. Votes on federal law, federal spending, and whether the country goes to war. Your district has one. They run every two years which means they're always either campaigning or pretending not to.",
    },
    'U.S. Senator': {
        'level': 'federal',
        'description': "One of two people representing all of Indiana in the U.S. Senate. Six year terms. Confirms federal judges and cabinet members. Ratifies treaties. Has enormous individual power to slow or block legislation. Indiana has two regardless of population.",
    },
    # --- JUDICIAL ---
    'Indiana Supreme Court Justice': {
        'level': 'judicial',
        'description': "One of five justices who have the final word on what Indiana law means. Not elected in a traditional sense — retained by voter approval. Shapes everything from criminal sentencing to property rights to what local governments can and can't do.",
    },
    'Indiana Court of Appeals Judge': {
        'level': 'judicial',
        'description': "Reviews decisions from lower courts. Most cases that don't reach the Supreme Court end here. Five districts, fifteen judges. Largely invisible to the public, enormously consequential to anyone who ends up in the court system.",
    },
}


def get_or_create_office(name):
    """
    Get or create an Office using OFFICE_DEFINITIONS as the source of truth.
    Raises ValueError if name not in OFFICE_DEFINITIONS.
    Use this everywhere instead of Office.objects.get_or_create() directly.
    """
    from .models import Office
    if name not in OFFICE_DEFINITIONS:
        raise ValueError(f"Office '{name}' not in OFFICE_DEFINITIONS. Add it before creating.")
    defn = OFFICE_DEFINITIONS[name]
    office, created = Office.objects.get_or_create(name=name)
    # Always sync level and description from definitions
    office.level = defn['level']
    office.description = defn['description']
    office.save()
    return office, created
