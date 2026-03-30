"""
County-specific office description templates.
Use {county} and {state} as placeholders — substituted at display time.
Plain-English punchy tone. Approved by Nick 2026-03-20.
"""

# Maps office name → description template
# Falls back to partial matching if exact match not found
OFFICE_TEMPLATES = {
    # === COMMISSIONERS / EXECUTIVES ===
    'County Commissioner': (
        "Runs {county}. Sets the budget, approves contracts, manages county buildings and roads. "
        "If something big is getting built or cut in {county}, commissioners made the call."
    ),
    'Commissioner District 1': (
        "One of {county}'s commissioners. Sets the budget, approves contracts, manages county "
        "buildings and roads. Represents a specific district within the county."
    ),
    'Commissioner District 2': (
        "One of {county}'s commissioners. Sets the budget, approves contracts, manages county "
        "buildings and roads. Represents a specific district within the county."
    ),
    'Commissioner District 3': (
        "One of {county}'s commissioners. Sets the budget, approves contracts, manages county "
        "buildings and roads. Represents a specific district within the county."
    ),
    'Commissioner District 4': (
        "One of {county}'s commissioners. Sets the budget, approves contracts, manages county "
        "buildings and roads. Represents a specific district within the county."
    ),
    'Presiding Commissioner': (
        "Chairs {county}'s commission. Runs meetings, sets agendas, and breaks tie votes. "
        "The public face of county government."
    ),
    'County Executive': (
        "The top elected official in {county}. Runs day-to-day county operations, proposes "
        "the budget, and hires department heads. Think of it as the county's mayor."
    ),
    'County Mayor': (
        "The chief executive of {county}. Runs county operations, proposes the budget, "
        "and represents the county in regional matters."
    ),
    'County Judge/Executive': (
        "The chief executive of {county}. Despite the title, this is mainly an administrative "
        "role — runs the county, presides over fiscal court, manages the budget."
    ),
    'County Judge': (
        "In {county}, the county judge presides over county court and often serves as the "
        "chief administrative officer of county government."
    ),
    'Parish President': (
        "The chief executive of {county}. Manages parish operations, proposes the budget, "
        "appoints department heads. The parish equivalent of a mayor."
    ),

    # === LEGISLATIVE BODIES ===
    'County Legislator': (
        "Makes laws and sets policy for {county}. Votes on the budget, passes local ordinances, "
        "and oversees county departments. Your voice in county government."
    ),
    'Board of Supervisors Member': (
        "Governs {county}. Sets tax rates, approves the budget, passes ordinances, and oversees "
        "county operations. The main legislative body for the county."
    ),
    'County Supervisor': (
        "Governs {county}. Sets tax rates, approves the budget, and oversees county services. "
        "Part of the board that makes the big decisions for the county."
    ),
    'County Council At-Large 1': (
        "Represents all of {county} on the county council. Controls the purse strings — "
        "approves budgets, sets tax rates, and can block spending they disagree with."
    ),
    'County Council At-Large 2': (
        "Represents all of {county} on the county council. Controls the purse strings — "
        "approves budgets, sets tax rates, and can block spending they disagree with."
    ),
    'County Council At-Large 3': (
        "Represents all of {county} on the county council. Controls the purse strings — "
        "approves budgets, sets tax rates, and can block spending they disagree with."
    ),
    'County Council District 1': (
        "Represents a district of {county} on the county council. Approves budgets, "
        "sets tax rates, and oversees county spending."
    ),
    'County Council District 2': (
        "Represents a district of {county} on the county council. Approves budgets, "
        "sets tax rates, and oversees county spending."
    ),
    'County Council District 3': (
        "Represents a district of {county} on the county council. Approves budgets, "
        "sets tax rates, and oversees county spending."
    ),
    'County Council District 4': (
        "Represents a district of {county} on the county council. Approves budgets, "
        "sets tax rates, and oversees county spending."
    ),
    'Parish Council Member': (
        "Makes laws for {county}. Passes ordinances, approves the budget, sets tax rates. "
        "The legislative branch of parish government."
    ),
    'Police Juror': (
        "Governs {county} as part of the police jury — Louisiana's version of a county commission. "
        "Votes on budgets, roads, and local ordinances."
    ),
    'Levy Court Commissioner': (
        "Governs {county} as part of the Levy Court — Delaware's version of a county council. "
        "Sets tax rates, approves budgets, passes ordinances."
    ),
    'County Board Member': (
        "Serves on {county}'s governing board. Votes on budgets, ordinances, and policy "
        "decisions that affect the whole county."
    ),

    # === LAW ENFORCEMENT ===
    'Sheriff': (
        "The top cop in {county}. Runs the jail, patrols unincorporated areas, serves court "
        "papers, and provides security for the courthouse. The only elected law enforcement "
        "officer in the county."
    ),
    'County Sheriff': (
        "The top cop in {county}. Runs the jail, patrols unincorporated areas, serves court "
        "papers, and provides security for the courthouse. The only elected law enforcement "
        "officer in the county."
    ),
    'Constable': (
        "Serves warrants, subpoenas, and court papers in {county}. In some areas, constables "
        "also provide basic law enforcement for their precinct."
    ),
    'County Jailer': (
        "Runs {county}'s jail. Responsible for the care, custody, and feeding of inmates. "
        "Manages jail staff and facility operations."
    ),

    # === CLERKS ===
    'County Clerk': (
        "Runs {county}'s elections, maintains court records, and issues marriage licenses. "
        "Every ballot cast in the county goes through this office."
    ),
    'Circuit Clerk': (
        "Manages records for {county}'s circuit court. Files cases, maintains evidence records, "
        "collects court fees and fines."
    ),
    'Clerk of Court': (
        "Keeps all official court records for {county}. Files cases, maintains evidence, "
        "issues subpoenas, and collects court fines and fees."
    ),
    'Clerk of Circuit Court': (
        "Manages {county}'s circuit court records. Files cases, issues summons, maintains "
        "evidence, and handles court finances."
    ),
    'Clerk of Superior Court': (
        "Manages records for {county}'s superior court. Files cases, maintains evidence, "
        "issues court orders, and collects fees and fines."
    ),
    'Clerk of District Court': (
        "Maintains records for {county}'s district court. Processes filings, issues summons, "
        "and manages court documents."
    ),
    'Clerk Of The Court Of Common Pleas': (
        "Manages records for {county}'s Court of Common Pleas — the main trial court. "
        "Files cases, maintains records, issues court orders."
    ),
    'Court Clerk': (
        "Manages {county}'s court records. Processes filings, issues summons, maintains "
        "evidence, and handles court fees."
    ),
    'Chancery Clerk': (
        "Manages {county}'s chancery court records and also serves as the county's "
        "record keeper — handling land records, board minutes, and election duties."
    ),
    'County Court Clerk': (
        "Keeps records for {county}'s county court. Processes filings, issues court "
        "documents, and collects fees."
    ),
    'Clerk of Courts': (
        "Manages all court records for {county}. Handles filings, evidence, court orders, "
        "and fee collection across multiple court divisions."
    ),
    'Clerk & Recorder': (
        "Dual role in {county}: manages court records AND files property deeds, mortgages, "
        "and other land documents. Two critical functions in one office."
    ),
    'County Clerk/Recorder': (
        "Handles both clerk and recorder duties for {county} — court records, elections, "
        "marriage licenses, plus property deeds and mortgages."
    ),
    'County Clerk/Auditor': (
        "Handles both clerk and auditor duties for {county} — court records and elections, "
        "plus financial oversight and property tax administration."
    ),
    'Clerk of the Peace': (
        "Processes civil cases, issues marriage licenses, and handles notary commissions "
        "for {county}."
    ),

    # === FINANCIAL OFFICERS ===
    'County Treasurer': (
        "Collects property taxes and manages {county}'s bank accounts. Every dollar "
        "the county holds passes through this office."
    ),
    'Treasurer': (
        "Collects taxes and manages {county}'s money. Invests county funds and "
        "distributes tax revenue to local governments."
    ),
    'County Auditor': (
        "{county}'s financial watchdog. Tracks every dollar spent, maintains property "
        "tax records, and ensures the county's books balance."
    ),
    'County Auditor-Treasurer': (
        "Combines two financial roles for {county}: tracks spending and maintains "
        "tax records (auditor) while also collecting taxes and managing accounts (treasurer)."
    ),
    'County Controller': (
        "Oversees {county}'s finances. Audits county spending, processes payroll, and "
        "ensures departments stay within their budgets."
    ),
    'County Comptroller': (
        "The chief financial officer of {county}. Audits spending, manages accounts, "
        "and makes sure tax dollars are spent properly."
    ),
    'Controller': (
        "Oversees {county}'s financial operations. Audits spending, processes payments, "
        "and ensures proper use of public funds."
    ),
    'Collector of Revenue': (
        "Collects taxes for {county} — property, sales, and other local taxes. "
        "If you owe the county money, this is who comes calling."
    ),
    'County Collector': (
        "Collects property taxes and other revenue for {county}. Processes payments, "
        "manages delinquent accounts, and distributes funds to local governments."
    ),
    'Collector/Treasurer': (
        "Collects taxes and manages {county}'s finances. Handles property tax payments, "
        "invests county funds, and distributes revenue."
    ),
    'County Trustee': (
        "Collects property taxes for {county} and distributes the money to schools, "
        "cities, and other local governments."
    ),

    # === PROPERTY / TAX ASSESSMENT ===
    'County Assessor': (
        "Determines what every property in {county} is worth for tax purposes. "
        "If your property tax bill changed, this is the office that set the value."
    ),
    'Assessor': (
        "Determines property values in {county} for tax purposes. Your property tax "
        "bill starts with the value this office assigns."
    ),
    'Tax Assessor-Collector': (
        "Does double duty in {county}: determines what your property is worth AND "
        "collects the taxes on it. Sets values and sends the bills."
    ),
    'Tax Assessor': (
        "Determines property values in {county} for tax purposes. The number this "
        "office puts on your property directly affects your tax bill."
    ),
    'Tax Collector': (
        "Collects property taxes in {county}. Sends out bills, processes payments, "
        "and handles delinquent accounts."
    ),
    'Tax Commissioner': (
        "Handles both property assessment and tax collection for {county}. Sets property "
        "values and collects the taxes — the full cycle in one office."
    ),
    'Property Valuation Administrator': (
        "Sets the assessed value of every property in {county}. The number they assign "
        "directly determines your property tax bill."
    ),
    'Property Appraiser': (
        "Determines the market value of every property in {county} for tax purposes. "
        "If your assessment seems wrong, this is the office to challenge."
    ),
    'Property Assessor': (
        "Assesses property values in {county} for tax calculations. Your tax bill "
        "starts with the value this office assigns to your property."
    ),
    'Parish Assessor': (
        "Determines property values across {county} for tax purposes. Every property "
        "owner's tax bill starts with this office's assessment."
    ),
    'Revenue Commissioner': (
        "Assesses property values and collects taxes for {county}. Combines assessment "
        "and collection into one office."
    ),
    'Treasurer-Tax Collector': (
        "Manages {county}'s money and collects property taxes. Handles tax bills, "
        "processes payments, and invests county funds."
    ),
    'Delinquent Tax Collector': (
        "Pursues unpaid taxes in {county}. Handles back taxes, payment plans, and "
        "can initiate property seizure for chronic non-payment."
    ),

    # === RECORDERS / REGISTERS ===
    'County Recorder': (
        "Files deeds, mortgages, and liens for {county}. If you buy or sell property, "
        "this office makes it official and part of the public record."
    ),
    'Recorder': (
        "Records property documents for {county} — deeds, mortgages, liens. "
        "Makes real estate transactions official."
    ),
    'Recorder of Deeds': (
        "Records and preserves property documents for {county}. Every deed, mortgage, "
        "and lien is filed here to create the official ownership record."
    ),
    'Register of Deeds': (
        "Maintains {county}'s property records. Files deeds, mortgages, and liens. "
        "The official record of who owns what in the county."
    ),
    'Register of Wills': (
        "Handles probate for {county}. When someone dies, this office processes their will, "
        "appoints executors, and oversees estate distribution."
    ),
    'Register of Probate': (
        "Manages probate proceedings in {county}. Processes wills, appoints guardians, "
        "and handles estate administration."
    ),
    'Recorder/Auditor': (
        "Handles both property recording and financial oversight for {county}. "
        "Files deeds and mortgages while also tracking county spending."
    ),

    # === LEGAL / PROSECUTION ===
    'Prosecuting Attorney': (
        "Decides who gets charged with crimes in {county}. Files charges, negotiates "
        "plea deals, and represents the county in court. Every criminal case starts here."
    ),
    'District Attorney': (
        "The top prosecutor for {county}. Decides which cases to pursue, files charges, "
        "and tries cases in court. The most powerful law enforcement figure in the county."
    ),
    'County Attorney': (
        "The lawyer for {county}. Provides legal advice to county officials, represents "
        "the county in lawsuits, and may prosecute misdemeanors."
    ),
    "Commonwealth's Attorney": (
        "Prosecutes felonies in {county}. Handles the most serious criminal cases — "
        "murders, assaults, drug trafficking. The county's top criminal lawyer."
    ),
    'Criminal District Attorney': (
        "Prosecutes criminal cases in {county}. Handles felonies and serious misdemeanors, "
        "from charging decisions through trial."
    ),
    'District Attorney General': (
        "Prosecutes criminal cases across {county}'s judicial district. Handles felonies, "
        "represents the state in court, and works with law enforcement on investigations."
    ),
    'Solicitor': (
        "Prosecutes criminal cases in {county}. Files charges, presents cases to grand "
        "juries, and tries cases in court."
    ),
    'Public Administrator': (
        "Manages estates in {county} when there's no executor, no will, or no one willing "
        "to handle it. Steps in to settle the affairs of the deceased."
    ),
    'Public Defender': (
        "Provides legal defense for {county} residents who can't afford a lawyer. "
        "Represents defendants in criminal cases at no cost."
    ),

    # === JUDGES ===
    'Probate Judge': (
        "Handles wills, estates, guardianships, and mental health commitments in {county}. "
        "In some counties, also serves as the chief administrative officer."
    ),
    'Judge of Probate': (
        "Oversees probate court in {county}. Handles wills, estates, guardianships, "
        "and conservatorships."
    ),
    'Magistrate': (
        "Handles minor cases in {county} — small claims, traffic violations, preliminary "
        "hearings. Often the first judge a defendant sees."
    ),
    'Justice of the Peace': (
        "Handles small claims, minor disputes, and can perform marriages in {county}. "
        "The most local level of the judicial system."
    ),
    'Justice of Peace': (
        "Handles small claims, minor disputes, and can perform marriages in {county}. "
        "The most local level of the judicial system."
    ),
    'Surrogate': (
        "Oversees probate in {county}. Validates wills, appoints executors, handles "
        "estate disputes, and manages guardianship proceedings."
    ),
    'Justice Court Clerk': (
        "Manages records for {county}'s justice court. Handles small claims filings, "
        "traffic citations, and minor civil matters."
    ),

    # === CORONER / MEDICAL ===
    'Coroner': (
        "Investigates deaths in {county} when the cause isn't clear. Determines manner "
        "of death, orders autopsies, and issues death certificates."
    ),
    'County Coroner': (
        "Investigates deaths in {county} when the cause isn't obvious. Can order autopsies "
        "and determines the official cause and manner of death."
    ),

    # === SURVEYOR / LAND ===
    'County Surveyor': (
        "Settles property line disputes and manages drainage in {county}. If your neighbor's "
        "fence is on your land, the surveyor sorts it out."
    ),
    'Surveyor': (
        "Resolves property boundary disputes and oversees drainage systems in {county}."
    ),
    'Drain Commissioner': (
        "Manages {county}'s drainage infrastructure. Maintains drains, resolves flooding "
        "issues, and oversees drain assessments on property tax bills."
    ),

    # === ELECTIONS ===
    'Election Commissioner': (
        "Runs elections in {county}. Manages voter registration, sets up polling places, "
        "counts ballots, and certifies results."
    ),
    'Supervisor of Elections': (
        "Runs elections for {county}. Manages voter rolls, administers early voting, "
        "sets up polling locations, and certifies results."
    ),
    'County Election Official': (
        "Oversees elections in {county}. Manages voter registration, polling locations, "
        "ballot counting, and election certification."
    ),
    'Superintendent of Elections': (
        "Administers elections for {county}. Manages voter registration, polling places, "
        "and ballot counting."
    ),

    # === EDUCATION ===
    'Superintendent of Schools': (
        "Oversees public education in {county}. Manages school budgets, curriculum "
        "standards, and school operations at the county level."
    ),

    # === OTHER ===
    'Prothonotary': (
        "Manages civil court records for {county}. Files lawsuits, maintains court documents, "
        "and issues writs. Pennsylvania's version of a civil clerk of court."
    ),

    # === FEDERAL ===
    'U.S. Representative': (
        "Represents {county} (and surrounding areas) in the U.S. House. Votes on federal "
        "legislation, secures funding for the district, and handles constituent services."
    ),
    'U.S. Senator': (
        "Represents all of {state} in the U.S. Senate. Votes on federal legislation, "
        "confirms judges and cabinet members, and ratifies treaties."
    ),

    # === STATE ===
    'State Representative': (
        "Represents {county} residents in the state legislature. Writes and votes on state "
        "laws, passes the state budget, and advocates for local priorities in the statehouse."
    ),
    'State Senator': (
        "Represents {county} residents in the state senate. Votes on state laws, confirms "
        "appointments, and shapes the state budget."
    ),
    'Governor': (
        "The chief executive of {state}. Signs or vetoes laws, manages the state budget, "
        "commands the National Guard, and appoints judges and agency heads."
    ),

    # === SCHOOL ===
    'School Board Member': (
        "Sets policy for the local school district serving {county}. Approves budgets, "
        "hires the superintendent, and makes decisions about curriculum and school operations. "
        "Directly affects every kid in the district."
    ),

    # === TOWNSHIP ===
    'Township Trustee': (
        "Manages township-level services in {county} — emergency assistance for rent, "
        "utilities, and food, plus fire protection and cemetery maintenance. "
        "The safety net closest to home."
    ),
    'Township Board Member': (
        "Oversees the township trustee's budget in {county}. Approves spending, sets the "
        "township tax levy, and keeps the trustee accountable."
    ),
    'Township Board Member 1': (
        "Oversees the township trustee's budget in {county}. Approves spending, sets the "
        "township tax levy, and keeps the trustee accountable."
    ),
    'Township Board Member 2': (
        "Oversees the township trustee's budget in {county}. Approves spending, sets the "
        "township tax levy, and keeps the trustee accountable."
    ),
    'Township Board Member 3': (
        "Oversees the township trustee's budget in {county}. Approves spending, sets the "
        "township tax levy, and keeps the trustee accountable."
    ),

    # === MUNICIPAL ===
    'Mayor': (
        "The chief executive of the municipality. Runs day-to-day operations, proposes "
        "the budget, and represents the city/town in {county}."
    ),
    'City Council Member': (
        "Makes laws for the city. Passes ordinances, approves the budget, and oversees "
        "city departments. Your most local representative in {county}."
    ),
    'Town Council Member': (
        "Makes laws for the town. Passes ordinances, approves budgets, and oversees "
        "town services in {county}."
    ),
    'Town Clerk-Treasurer': (
        "Manages the town's finances and records in {county}. Handles payroll, maintains "
        "meeting minutes, processes payments, and manages town accounts."
    ),
    'Village Trustee': (
        "Governs the village as part of the board of trustees. Passes ordinances, "
        "approves budgets, and oversees village services in {county}."
    ),
    'Borough Mayor': (
        "The chief executive of the borough. Manages operations, presides over council "
        "meetings, and represents the borough in {county}."
    ),
    'Borough Council Member': (
        "Makes laws for the borough. Passes ordinances, approves budgets, and oversees "
        "borough operations in {county}."
    ),
    'City Clerk': (
        "Manages city records, meeting minutes, and official documents in {county}. "
        "Handles public records requests and coordinates city elections."
    ),
    'Alderman': (
        "Represents a ward on the city council. Votes on ordinances, budgets, and local "
        "policy. The go-to person for neighborhood issues in {county}."
    ),
    'Selectman': (
        "Governs the town as part of the board of selectmen. Manages town operations, "
        "sets policy, and oversees the budget in {county}."
    ),
}

# Fallback patterns — if exact match fails, try these partial matches
FALLBACK_PATTERNS = [
    ('commissioner', OFFICE_TEMPLATES['County Commissioner']),
    ('supervisor', OFFICE_TEMPLATES['Board of Supervisors Member']),
    ('council', OFFICE_TEMPLATES['County Legislator']),
    ('legislator', OFFICE_TEMPLATES['County Legislator']),
    ('sheriff', OFFICE_TEMPLATES['Sheriff']),
    ('clerk', OFFICE_TEMPLATES['County Clerk']),
    ('treasurer', OFFICE_TEMPLATES['County Treasurer']),
    ('auditor', OFFICE_TEMPLATES['County Auditor']),
    ('assessor', OFFICE_TEMPLATES['County Assessor']),
    ('recorder', OFFICE_TEMPLATES['County Recorder']),
    ('coroner', OFFICE_TEMPLATES['Coroner']),
    ('prosecutor', OFFICE_TEMPLATES['Prosecuting Attorney']),
    ('attorney', OFFICE_TEMPLATES['County Attorney']),
    ('judge', OFFICE_TEMPLATES['Probate Judge']),
    ('constable', OFFICE_TEMPLATES['Constable']),
    ('surveyor', OFFICE_TEMPLATES['County Surveyor']),
    ('collector', OFFICE_TEMPLATES['Tax Collector']),
    ('election', OFFICE_TEMPLATES['Election Commissioner']),
    ('board member', OFFICE_TEMPLATES['Township Board Member']),
    ('trustee', OFFICE_TEMPLATES['Township Trustee']),
    ('mayor', OFFICE_TEMPLATES['Mayor']),
    ('alderman', OFFICE_TEMPLATES['Alderman']),
    ('selectman', OFFICE_TEMPLATES['Selectman']),
    ('school board', OFFICE_TEMPLATES['School Board Member']),
    ('representative', OFFICE_TEMPLATES['State Representative']),
    ('senator', OFFICE_TEMPLATES['State Senator']),
]


def get_office_description(office_name, county_name, state_name=''):
    """Get a county-specific description for an office.
    Returns the description with {county} and {state} replaced, or empty string if no template."""
    # Exact match first
    template = OFFICE_TEMPLATES.get(office_name)

    # Fallback: partial match
    if not template:
        lower = office_name.lower()
        for pattern, tmpl in FALLBACK_PATTERNS:
            if pattern in lower:
                template = tmpl
                break

    if not template:
        return ''

    return template.format(county=county_name, state=state_name)
