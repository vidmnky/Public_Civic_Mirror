from django.db import models
from django.contrib.auth.models import User


class Office(models.Model):
    LEVEL_CHOICES = [
        ('federal', 'Federal'),
        ('state', 'State'),
        ('county', 'County'),
        ('municipal', 'Municipal'),
        ('township', 'Township'),
        ('school', 'School District'),
        ('special', 'Special District'),
        ('judicial', 'Judicial'),
    ]
    name = models.CharField(max_length=255)
    level = models.CharField(max_length=50, choices=LEVEL_CHOICES)
    description = models.TextField(blank=True)
    responsibilities = models.TextField(blank=True)
    term_length_years = models.IntegerField(null=True, blank=True)
    is_partisan = models.BooleanField(default=True)
    session_info = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['level', 'name']


class District(models.Model):
    name = models.CharField(max_length=255)
    office = models.ForeignKey(Office, on_delete=models.CASCADE, related_name='districts')
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=2000, blank=True)
    municipality = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    primary_date = models.DateField(null=True, blank=True)
    general_date = models.DateField(null=True, blank=True)
    runoff_date = models.DateField(null=True, blank=True)
    date_winner_takes_office = models.DateField(null=True, blank=True)
    primary_filing_deadline = models.DateField(null=True, blank=True)
    general_filing_deadline = models.DateField(null=True, blank=True)
    voter_registration_deadline = models.DateField(null=True, blank=True)
    absentee_request_deadline = models.DateField(null=True, blank=True)
    early_voting_start = models.DateField(null=True, blank=True)
    early_voting_end = models.DateField(null=True, blank=True)
    early_voting_location = models.CharField(max_length=500, blank=True)
    polling_location_name = models.CharField(max_length=255, blank=True)
    polling_address = models.TextField(blank=True)
    how_to_get_on_ballot = models.TextField(blank=True)
    eligibility_requirements = models.TextField(blank=True)
    election_explainer = models.TextField(blank=True)
    primary_vs_general_note = models.TextField(blank=True)
    vacancy_hint = models.TextField(blank=True)
    seat_count = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text='Known number of seats in this district. NULL = use generic defaults.')

    def __str__(self):
        return f"{self.name} ({self.office.name}, {self.state})"

    class Meta:
        ordering = ['state', 'name']
        indexes = [models.Index(fields=['state'])]


class Official(models.Model):
    PARTY_CHOICES = [
        ('republican', 'Republican'),
        ('democrat', 'Democrat'),
        ('libertarian', 'Libertarian'),
        ('green', 'Green'),
        ('independent', 'Independent'),
        ('nonpartisan', 'Nonpartisan'),
        ('other', 'Other'),
        ('unknown', 'Unknown'),
    ]
    STATUS_CHOICES = [
        ('current', 'Current'),
        ('former', 'Former'),
        ('deceased', 'Deceased'),
        ('candidate', 'Candidate'),
    ]
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=255)
    middle_name = models.CharField(max_length=255, blank=True)
    suffix = models.CharField(max_length=20, blank=True)
    preferred_name = models.CharField(max_length=100, blank=True)
    office = models.ForeignKey(Office, on_delete=models.SET_NULL, null=True, related_name='officials')
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True, related_name='officials')
    party = models.CharField(max_length=50, choices=PARTY_CHOICES, default='unknown')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='current')
    candidate_for = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='challengers',
        help_text='Incumbent this candidate is challenging')
    CANDIDATE_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    candidate_status = models.CharField(
        max_length=20, choices=CANDIDATE_STATUS_CHOICES, default='approved',
        help_text='King approval status for candidates')
    term_start = models.DateField(null=True, blank=True)
    term_end = models.DateField(null=True, blank=True)
    photo = models.ImageField(upload_to='officials/photos/', max_length=500, null=True, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=255, blank=True)
    website = models.URLField(blank=True)
    office_address = models.TextField(blank=True)
    biography = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    facebook = models.URLField(blank=True)
    twitter = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    youtube = models.URLField(blank=True)
    platform_text = models.TextField(blank=True, default='')
    bioguide_id = models.CharField(max_length=20, blank=True, db_index=True,
                                    help_text='Congress.gov Bioguide ID for federal legislators')
    openstates_id = models.CharField(max_length=100, blank=True, db_index=True,
                                      help_text='OpenStates person ID for state legislators')
    fec_id = models.CharField(max_length=20, blank=True, db_index=True,
                               help_text='FEC candidate ID')
    verification_source = models.CharField(
        max_length=255, blank=True,
        help_text='Where this official was verified: e.g. "State Election Board", "County Website", "Census/MEDSL"')
    verification_date = models.DateField(
        null=True, blank=True,
        help_text='Date the verification source was last checked')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.office})"

    class Meta:
        ordering = ['last_name', 'first_name']


class MediaItemOfficial(models.Model):
    ROLE_CHOICES = [
        ('primary', 'Primary'),
        ('crosspost', 'Crosspost'),
        ('sponsor', 'Sponsor'),
        ('cosponsor', 'Cosponsor'),
        ('companion_sponsor', 'Companion Sponsor'),
        ('committee_member', 'Committee Member'),
        ('committee_chair', 'Committee Chair'),
        ('executive', 'Executive'),
        ('opinion_author', 'Opinion Author'),
    ]
    media_item = models.ForeignKey('MediaItem', on_delete=models.CASCADE)
    official = models.ForeignKey(Official, on_delete=models.CASCADE)
    is_primary = models.BooleanField(default=True)
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='primary')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('media_item', 'official')]
        indexes = [
            models.Index(fields=['official', 'is_primary']),
        ]

    def __str__(self):
        label = 'Primary' if self.is_primary else 'Tagged'
        return f"{label}: {self.official} — {self.media_item_id}"


class MediaItem(models.Model):
    TYPE_CHOICES = [
        ('article', 'Article / Text'),
        ('screenshot', 'Screenshot'),
        ('social', 'Social Media Post'),
        ('audio', 'Audio'),
        ('video', 'Video'),
        ('youtube', 'YouTube Link'),
        ('document', 'Document'),
        ('bill', 'Bill'),
        ('budget', 'Budget'),
        ('court_opinion', 'Court Opinion'),
        ('other', 'Other'),
    ]
    VERDICT_CHOICES = [
        ('unrated', 'Unrated'),
        ('positive', 'Positive'),
        ('bad', 'Bad'),
        ('questionable', 'Questionable'),
        ('neutral', 'Neutral'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    officials = models.ManyToManyField(
        Official, through='MediaItemOfficial',
        related_name='tagged_media', blank=True,
    )
    media_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    title = models.CharField(max_length=1000)
    description = models.TextField(blank=True)
    content_text = models.TextField(blank=True)
    file = models.FileField(upload_to='media_items/', null=True, blank=True)
    external_url = models.URLField(max_length=1000, blank=True)
    source_name = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(max_length=1000, blank=True)
    source_date = models.DateField(null=True, blank=True)
    issues = models.ManyToManyField('Issue', blank=True, related_name='media_items')
    verdict = models.CharField(max_length=20, choices=VERDICT_CHOICES, default='unrated')
    pin_order = models.IntegerField(default=0)
    evidence_for = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='supporting_evidence')
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='submissions')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviews')
    review_notes = models.TextField(blank=True)
    bill_id = models.CharField(max_length=255, blank=True, db_index=True)
    bill_number = models.CharField(max_length=30, blank=True, db_index=True)  # HB 1349, SB 236
    bill_stage = models.CharField(max_length=30, blank=True)
    bill_committee = models.CharField(max_length=255, blank=True)
    bill_chamber = models.CharField(max_length=10, blank=True)
    bill_active = models.BooleanField(default=True)
    bill_actions = models.TextField(blank=True)
    # ── LegisSwipe bridge + bill metadata ───────────────────────────────
    legisswipe_uuid = models.UUIDField(null=True, blank=True, unique=True)
    bill_level = models.CharField(max_length=10, blank=True, db_index=True)   # federal / state
    bill_state_code = models.CharField(max_length=2, blank=True, db_index=True)  # 2-letter state
    bill_source = models.CharField(max_length=20, blank=True)                 # congress / legiscan
    bill_sponsor_name = models.CharField(max_length=255, blank=True)
    bill_sponsor_party = models.CharField(max_length=10, blank=True)
    bill_sponsor_state = models.CharField(max_length=2, blank=True)
    bill_sponsor_legiscan_id = models.IntegerField(null=True, blank=True)
    bill_sponsor_bioguide_id = models.CharField(max_length=20, blank=True)
    is_fluff = models.BooleanField(default=False, db_index=True)
    fluff_reason = models.TextField(blank=True)
    # Lens summaries (from LegisSwipe processing pipeline)
    summary = models.TextField(blank=True)
    summary_liberal = models.TextField(blank=True)
    summary_conservative = models.TextField(blank=True)
    impact_line = models.CharField(max_length=500, blank=True)
    impact_line_liberal = models.CharField(max_length=500, blank=True)
    impact_line_conservative = models.CharField(max_length=500, blank=True)
    is_summarized = models.BooleanField(default=False)
    companion_bill = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='companions',
        help_text='Links House↔Senate companion bills (same legislation, different chamber)')
    is_hot = models.BooleanField(default=False, db_index=True)
    hot_score = models.IntegerField(default=0)
    hot_date = models.DateTimeField(null=True, blank=True)
    # ── Content classification + segmentation ─────────────────────────
    tags = models.CharField(max_length=500, blank=True,
        help_text='Comma-separated content tags: interview, op-ed, hearing, rally, '
                  'press-conference, debate, campaign, town-hall, testimony, podcast')
    segment_start = models.IntegerField(null=True, blank=True,
        help_text='For transcript chunks: start time in parent video (seconds)')
    segment_end = models.IntegerField(null=True, blank=True,
        help_text='For transcript chunks: end time in parent video (seconds)')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def primary_official(self):
        link = self.mediaitemofficial_set.filter(is_primary=True).select_related('official').first()
        return link.official if link else None

    def embed_html(self):
        """Return iframe embed HTML for video-type evidence, or empty string."""
        if self.media_type in ('video', 'youtube'):
            url = self.external_url or self.source_url
            if url:
                return _video_embed_html(url)
        return ''

    def __str__(self):
        official = self.primary_official
        return f"[{self.media_type}] {self.title} — {official or 'unlinked'}"

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
        ]


class ArticleFetch(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('fetching', 'Fetching'),
        ('done', 'Done'),
        ('failed', 'Failed'),
    ]
    url = models.URLField(max_length=2000)
    final_url = models.URLField(max_length=2000, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    article_text = models.TextField(blank=True)
    article_title = models.CharField(max_length=500, blank=True)
    error_message = models.CharField(max_length=500, blank=True)
    fetch_method = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=['url'])]
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.status}] {self.url[:80]}"


class Issue(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='children')
    sort_order = models.IntegerField(default=0)
    curated = models.BooleanField(default=False)
    is_leverage_issue = models.BooleanField(default=False)
    bubble_color = models.CharField(max_length=7, default='#e74c3c')
    bubble_label = models.CharField(max_length=50, blank=True)
    tagline = models.TextField(blank=True)

    def __str__(self):
        return self.name


class ChangeLog(models.Model):
    FLAG_CHOICES = [
        ('normal', 'Normal'),
        ('suspicious', 'Suspicious'),
    ]
    official = models.ForeignKey(Official, on_delete=models.CASCADE, related_name='changelog')
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    field_name = models.CharField(max_length=100)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    flag = models.CharField(max_length=20, choices=FLAG_CHOICES, default='normal')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.official} — {self.field_name} changed"


class OfficialEdit(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    official = models.ForeignKey(Official, on_delete=models.CASCADE, related_name='proposed_edits')
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    field_name = models.CharField(max_length=100)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    reason = models.TextField(blank=True)
    source_url = models.URLField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_edits')
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Edit {self.field_name} on {self.official} ({self.status})"


class BillCache(models.Model):
    cache_key = models.CharField(max_length=255, unique=True)
    data = models.TextField()
    fetched_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.cache_key


class BillCountyImpact(models.Model):
    CONFIDENCE_CHOICES = [
        ('auto', 'Auto'),
        ('confirmed', 'Confirmed'),
        ('manual', 'Manual'),
    ]
    bill_id = models.CharField(max_length=255, db_index=True)
    county = models.CharField(max_length=100)
    confidence = models.CharField(max_length=20, choices=CONFIDENCE_CHOICES, default='auto')
    context_snippet = models.TextField(blank=True)

    def __str__(self):
        return f"{self.bill_id} → {self.county}"


class BudgetEntry(models.Model):
    SOURCE_CHOICES = [
        ('gateway_comp', 'IN Gateway Comp'),
        ('gateway_budget', 'IN Gateway Budget'),
        ('ny_osc', 'NY Open Book'),
        ('ny_payroll', 'NY SeeThroughNY'),
        ('oh_hinkle', 'OH Auditor Hinkle'),
        ('ca_sco', 'CA Controller'),
        ('ca_publicpay', 'CA PublicPay'),
        ('ut_transparent', 'UT Transparent'),
        ('il_comptroller', 'IL Comptroller'),
        ('ct_opm', 'CT Municipal Fiscal'),
        ('mi_treasury', 'MI Treasury'),
        ('tx_comptroller', 'TX Comptroller'),
        ('fl_edr', 'FL EDR'),
        ('ma_dls', 'MA Municipal Databank'),
        ('wa_sao', 'WA State Auditor'),
        ('ga_dca', 'GA Local Govt Finance'),
        ('nc_treasurer', 'NC Treasurer'),
        ('va_apa', 'VA Auditor'),
        ('ia_dom', 'IA Dept of Mgmt'),
        ('co_dlg', 'CO Local Govt'),
        ('pa_dced', 'PA Municipal Stats'),
        ('la_lla', 'LA Legislative Auditor'),
        ('nj_dca', 'NJ Community Affairs'),
        ('nh_pfc', 'NH Public Finance'),
        ('ri_dmf', 'RI Municipal Finance'),
        ('id_controller', 'ID Transparent'),
        ('ks_admin', 'KS KanView'),
        ('nd_auditor', 'ND State Auditor'),
        ('mt_admin', 'MT Local Govt'),
        ('wv_auditor', 'WV Checkbook'),
        ('nv_controller', 'NV Open Finance'),
        ('mo_auditor', 'MO State Auditor'),
        ('wi_dor', 'WI Dept of Revenue'),
        ('wy_audit', 'WY Public Funds'),
        ('ky_dlg', 'KY Local Govt'),
        ('mn_osa', 'MN State Auditor'),
        ('tn_comptroller', 'TN Comptroller'),
        ('or_sos', 'OR Secretary of State'),
        ('sc_rfa', 'SC Fiscal Affairs'),
        ('ne_auditor', 'NE Auditor'),
        ('az_openbooks', 'AZ OpenBooks'),
        ('ok_auditor', 'OK Auditor'),
        ('manual', 'Manual'),
    ]
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name='budget_entries')
    category = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    fiscal_year = models.IntegerField()
    source = models.CharField(max_length=50, choices=SOURCE_CHOICES)
    source_detail = models.CharField(max_length=500, blank=True)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"{self.district} — {self.category} ({self.fiscal_year})"


class BudgetSummary(models.Model):
    district = models.OneToOneField(District, on_delete=models.CASCADE, related_name='budget_summary')
    auto_text = models.TextField(blank=True)
    manual_text = models.TextField(blank=True)

    @property
    def display_text(self):
        return self.manual_text or self.auto_text

    def __str__(self):
        return f"Budget summary: {self.district}"


class CalendarEvent(models.Model):
    CATEGORY_CHOICES = [
        ('meeting', 'Meeting'),
        ('election', 'Election'),
        ('community', 'Community'),
        ('info', 'Info'),
        ('candidate', 'Candidate'),
    ]
    SOURCE_CHOICES = [
        ('manual', 'Manual'),
        ('ics_import', 'ICS Import'),
        ('district_auto', 'District Auto'),
        ('scraper', 'Scraper'),
        ('state_drop', 'State Link Drop'),
        ('candidate_social', 'Candidate Social'),
        ('community_group', 'Community Group'),
    ]
    title = models.CharField(max_length=500)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=500, db_index=True)
    municipality = models.CharField(max_length=255, blank=True)
    start_date = models.DateField(db_index=True)
    start_time = models.TimeField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    all_day = models.BooleanField(default=False)
    location_name = models.CharField(max_length=500, blank=True)
    location_address = models.TextField(blank=True)
    agenda_url = models.URLField(blank=True)
    minutes_url = models.URLField(blank=True)
    meeting_body = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='manual')
    source_url = models.URLField(blank=True)
    source_uid = models.CharField(max_length=500, blank=True, db_index=True)
    recurring_note = models.CharField(max_length=255, blank=True)
    candidate_watchlist = models.ForeignKey(
        'CandidateWatchlist', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='calendar_events',
        help_text='Candidate who posted this event (for candidate_social source)')
    community_source = models.ForeignKey(
        'CommunitySource', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='calendar_events',
        help_text='Community group that surfaced this event')
    cover_image_url = models.URLField(max_length=2000, blank=True,
        help_text='External URL to primary photo — preferred over local storage')
    cover_image = models.ImageField(upload_to='events/covers/%Y/%m/', blank=True, default='',
        help_text='Local fallback photo (compressed) — used only when external URL would break')
    gallery = models.JSONField(default=list, blank=True,
        help_text='List of {"url": "...", "local": "path/or/empty", "caption": "..."} entries')
    video_url = models.URLField(max_length=2000, blank=True,
        help_text='YouTube/video link for event footage')
    recap = models.TextField(blank=True,
        help_text='Post-event summary — what happened, turnout, etc.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_date', 'start_time']
        indexes = [
            models.Index(fields=['state', 'county', 'start_date']),
        ]

    def __str__(self):
        return f"{self.title} ({self.state} {self.county} — {self.start_date})"


class Committee(models.Model):
    CHAMBER_CHOICES = [
        ('senate', 'Senate'),
        ('house', 'House'),
        ('joint', 'Joint'),
    ]
    TYPE_CHOICES = [
        ('standing', 'Standing'),
        ('interim', 'Interim'),
        ('conference', 'Conference'),
        ('select', 'Select'),
    ]
    name = models.CharField(max_length=255)
    chamber = models.CharField(max_length=20, choices=CHAMBER_CHOICES)
    committee_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='standing')
    iga_link = models.URLField(blank=True)
    session = models.CharField(max_length=10, blank=True)

    def __str__(self):
        return f"{self.name} ({self.chamber})"


class CommitteeMembership(models.Model):
    ROLE_CHOICES = [
        ('chair', 'Chair'),
        ('vice_chair', 'Vice Chair'),
        ('ranking_minority', 'Ranking Minority'),
        ('member', 'Member'),
    ]
    committee = models.ForeignKey(Committee, on_delete=models.CASCADE, related_name='memberships')
    official = models.ForeignKey(Official, on_delete=models.CASCADE, related_name='committee_memberships')
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='member')

    def __str__(self):
        return f"{self.official} — {self.committee} ({self.role})"


class InviteCode(models.Model):
    code = models.CharField(max_length=50, unique=True)
    max_uses = models.IntegerField(default=1)       # 0 = unlimited
    times_used = models.IntegerField(default=0)
    editor_level = models.IntegerField(default=1)    # Level granted to user
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def is_valid(self):
        return self.is_active and (self.max_uses == 0 or self.times_used < self.max_uses)

    def __str__(self):
        remaining = 'unlimited' if self.max_uses == 0 else f'{self.max_uses - self.times_used} left'
        return f'{self.code} ({remaining})'


class UserProfile(models.Model):
    EDITOR_LEVEL_CHOICES = [
        (0, 'Public — all edits queued for review'),
        (1, 'Trusted — can add email and phone directly'),
        (2, 'Editor — can edit contact info, party, website directly'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    candidate_official = models.OneToOneField(
        'Official', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='linked_user_profile',
        help_text='Official record for this user as a candidate (one challenge per user)')
    display_name = models.CharField(max_length=200, blank=True)
    preferred_email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    county = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=2, blank=True)
    address_verified = models.BooleanField(default=False)
    auto_email_enabled = models.BooleanField(default=True, help_text='Auto-email reps when a bill reaches 10 encounters')
    one_click_outreach = models.BooleanField(default=False)
    editor_level = models.IntegerField(default=0, choices=EDITOR_LEVEL_CHOICES)
    is_verified_source = models.BooleanField(default=False)
    verdict_view = models.CharField(max_length=10, choices=[('editorial', 'Editorial'), ('personal', 'My Ratings')], default='editorial')
    requested_level = models.IntegerField(null=True, blank=True)
    request_reason = models.TextField(blank=True)
    request_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.user.username


class UserVerdict(models.Model):
    VERDICT_CHOICES = [
        ('positive', 'Positive'),
        ('bad', 'Bad'),
        ('questionable', 'Questionable'),
        ('neutral', 'Neutral'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='verdicts')
    media_item = models.ForeignKey(MediaItem, on_delete=models.CASCADE, related_name='user_verdicts')
    verdict = models.CharField(max_length=20, choices=VERDICT_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'media_item')

    def __str__(self):
        return f'{self.user.username} → {self.media_item_id}: {self.verdict}'


class ActionProfile(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='action_profiles')
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    county = models.CharField(max_length=100, blank=True)
    session_key = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class ScrapingTask(models.Model):
    """Dead-source registry + human review queue for scraping failures."""
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('degraded', 'Degraded'),
        ('dead', 'Dead'),
        ('needs_human', 'Needs Human Review'),
        ('resolved', 'Resolved'),
        ('wont_fix', "Won't Fix"),
    ]
    PRIORITY_CHOICES = [
        ('critical', 'Critical — blocking data gap'),
        ('high', 'High — significant gap'),
        ('normal', 'Normal'),
        ('low', 'Low — nice-to-have enrichment'),
    ]
    url = models.URLField(max_length=2000)
    domain = models.CharField(max_length=255, blank=True, db_index=True)
    state = models.CharField(max_length=2, blank=True, db_index=True)
    description = models.TextField(blank=True, help_text='What was attempted, what is needed')
    error_message = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='normal')
    last_success = models.DateTimeField(null=True, blank=True)
    last_failure = models.DateTimeField(null=True, blank=True)
    failure_count = models.IntegerField(default=0)
    depends_on_scripts = models.TextField(blank=True, help_text='Script names that use this source')
    assigned_to = models.CharField(max_length=100, blank=True)
    resolution_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"[{self.status}] {self.domain or self.url[:60]}"

    class Meta:
        ordering = ['-priority', '-failure_count']

    def save(self, *args, **kwargs):
        if not self.domain and self.url:
            from urllib.parse import urlparse
            self.domain = urlparse(self.url).netloc
        super().save(*args, **kwargs)


class UserAction(models.Model):
    STANCE_CHOICES = [
        ('support', 'Support'),
        ('oppose', 'Oppose'),
    ]
    profile = models.ForeignKey(ActionProfile, on_delete=models.CASCADE, null=True, blank=True, related_name='actions')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='bill_actions')
    bill = models.ForeignKey(MediaItem, on_delete=models.CASCADE, related_name='user_actions')
    emails_sent_to = models.TextField(blank=True)
    call_prompted = models.BooleanField(default=False)
    stance = models.CharField(max_length=10, choices=STANCE_CHOICES)
    encounter_count = models.IntegerField(default=1)
    auto_email_sent = models.BooleanField(default=False)
    auto_email_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'bill'],
                condition=models.Q(user__isnull=False),
                name='unique_user_bill_preference',
            ),
        ]

    def __str__(self):
        label = self.user.username if self.user else (self.profile or 'anon')
        return f"{label} — {self.stance} on {self.bill}"


class AutoEmailLog(models.Model):
    ROLE_CHOICES = [
        ('rep', 'Representative'),
        ('sponsor', 'Sponsor'),
    ]
    STATUS_CHOICES = [
        ('sent', 'Sent'),
        ('failed', 'Failed'),
        ('mailto', 'Mailto Fallback'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='auto_email_logs')
    bill = models.ForeignKey(MediaItem, on_delete=models.CASCADE, related_name='auto_email_logs')
    official = models.ForeignKey(Official, on_delete=models.SET_NULL, null=True, blank=True)
    official_email = models.EmailField()
    official_name = models.CharField(max_length=200, blank=True)
    official_role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='rep')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='sent')
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Auto-email to {self.official_name} re: {self.bill} ({self.status})"


class BillVote(models.Model):
    OPTION_CHOICES = [
        ('yes', 'Yes'),
        ('no', 'No'),
        ('excused', 'Excused'),
        ('not_voting', 'Not Voting'),
        ('absent', 'Absent'),
    ]
    bill = models.ForeignKey(MediaItem, on_delete=models.CASCADE, related_name='roll_call_votes')
    official = models.ForeignKey(Official, on_delete=models.SET_NULL, null=True, blank=True, related_name='bill_votes')
    openstates_person_id = models.CharField(max_length=100, blank=True)
    voter_name = models.CharField(max_length=200)
    party = models.CharField(max_length=50, blank=True)
    option = models.CharField(max_length=20, choices=OPTION_CHOICES)
    motion_text = models.CharField(max_length=500, blank=True)
    vote_date = models.DateField(null=True, blank=True)
    is_passage_vote = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.voter_name} — {self.option} on {self.bill}"


class AdvocacyOrg(models.Model):
    name = models.CharField(max_length=255)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    issues = models.ManyToManyField(Issue, blank=True, related_name='advocacy_orgs')

    def __str__(self):
        return self.name


class CalendarSource(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('dead', 'Dead'),
    ]
    url = models.URLField(max_length=2000, unique=True)
    name = models.CharField(max_length=255, blank=True, help_text='Organization or page name')
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=500, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    last_scraped = models.DateTimeField(null=True, blank=True)
    last_event_count = models.IntegerField(default=0)
    consecutive_failures = models.IntegerField(default=0)
    scrape_notes = models.TextField(blank=True)
    video_url = models.URLField(max_length=2000, blank=True, default='', help_text='YouTube channel or video page for this org')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name or self.url[:60]} ({self.state} {self.county})"

    class Meta:
        ordering = ['state', 'county', 'name']


class CommunitySource(models.Model):
    """Tracks local Facebook groups, community pages, and companion sites
    that surface events and media for county/state calendars."""
    PLATFORM_CHOICES = [
        ('facebook', 'Facebook Group'),
        ('website', 'Website'),
        ('instagram', 'Instagram'),
        ('nextdoor', 'Nextdoor'),
        ('reddit', 'Reddit'),
        ('other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('dead', 'Dead'),
    ]
    name = models.CharField(max_length=500,
        help_text='Group/page name, e.g. "Hamilton County Progressives"')
    url = models.URLField(max_length=2000, unique=True)
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=500, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    companion_urls = models.JSONField(default=list, blank=True,
        help_text='Other sites/orgs this group shares from — discovered during parsing')
    last_checked = models.DateTimeField(null=True, blank=True)
    check_frequency_days = models.IntegerField(default=3,
        help_text='How often to screenshot and parse (days)')
    consecutive_failures = models.IntegerField(default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['state', 'county', 'name']
        indexes = [
            models.Index(fields=['state', 'county']),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_platform_display()} — {self.state} {self.county})"


class CommunitySnapshot(models.Model):
    """Screenshot + AI parse of a community source page.
    Extracts events, photos, and shared links/orgs."""
    source = models.ForeignKey(
        CommunitySource, on_delete=models.CASCADE, related_name='snapshots')
    screenshot_hash = models.CharField(max_length=64, blank=True,
        help_text='SHA256 of screenshot — skip if unchanged since last check')
    posts_found = models.IntegerField(default=0)
    events_found = models.IntegerField(default=0)
    photos_found = models.IntegerField(default=0)
    raw_extraction = models.TextField(blank=True,
        help_text='JSON from AI vision: events, photos, shared links')
    companion_urls_discovered = models.JSONField(default=list, blank=True,
        help_text='New external URLs/orgs found in this snapshot')
    scraped_at = models.DateTimeField(auto_now_add=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ['-scraped_at']

    def __str__(self):
        return f"{self.source.name} snapshot ({self.scraped_at:%Y-%m-%d})"


class OfficialInvite(models.Model):
    official = models.ForeignKey(Official, on_delete=models.CASCADE, related_name='invites')
    token = models.CharField(max_length=64, unique=True)
    email_sent_to = models.EmailField()
    invited_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    def __str__(self):
        return f"Invite for {self.official} → {self.email_sent_to}"


class Question(models.Model):
    office = models.ForeignKey(Office, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()
    context = models.TextField(blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    show_to_candidates = models.BooleanField(default=True)
    show_to_incumbents = models.BooleanField(default=True)
    show_in_ama = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'created_at']

    def __str__(self):
        return f"{self.office.name}: {self.text[:60]}"


class OfficialResponse(models.Model):
    SOURCE_CHOICES = [
        ('email', 'Email Response'), ('letter', 'Written Letter'),
        ('public_statement', 'Public Statement'), ('interview', 'Interview'),
        ('social_media', 'Social Media'), ('town_hall', 'Town Hall'),
        ('other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'), ('verified', 'Verified'), ('disputed', 'Disputed'),
    ]
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='responses')
    official = models.ForeignKey(Official, on_delete=models.CASCADE, related_name='responses')
    response_text = models.TextField()
    response_date = models.DateField(null=True, blank=True)
    source = models.CharField(max_length=30, choices=SOURCE_CHOICES, default='other')
    source_url = models.URLField(blank=True)
    source_detail = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    submitted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-response_date', '-created_at']
        unique_together = [('question', 'official')]

    def __str__(self):
        return f"{self.official}: {self.question.text[:40]}"


class StateRanking(models.Model):
    """State-level ranking on a specific metric. Lower rank = worse.
    rank=50 means worst in the nation for 'bad' metrics, or
    rank=50 means best for 'good' metrics — polarity handles this."""
    POLARITY_CHOICES = [
        ('bad', 'Higher is worse'),   # e.g. poverty rate, infant mortality
        ('good', 'Higher is better'),  # e.g. graduation rate, life expectancy
    ]
    state = models.CharField(max_length=2, db_index=True)
    metric = models.CharField(max_length=120, db_index=True)
    category = models.CharField(max_length=60, blank=True)  # health, education, crime, economy, etc.
    value = models.FloatField()
    unit = models.CharField(max_length=40, blank=True)  # %, per 100K, $, years, etc.
    rank = models.IntegerField()  # 1=best, 50=worst (normalized)
    polarity = models.CharField(max_length=4, choices=POLARITY_CHOICES, default='bad')
    source = models.CharField(max_length=200, blank=True)
    source_year = models.CharField(max_length=10, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('state', 'metric')]
        ordering = ['state', 'rank']

    def __str__(self):
        return f"{self.state} — {self.metric}: #{self.rank} ({self.value}{self.unit})"


class Contribution(models.Model):
    """FEC campaign contribution record — top donors for federal officials."""
    official = models.ForeignKey(Official, on_delete=models.CASCADE, related_name='contributions')
    committee_id = models.CharField(max_length=20, blank=True)
    contributor_name = models.CharField(max_length=300)
    contributor_state = models.CharField(max_length=2, blank=True)
    contributor_city = models.CharField(max_length=100, blank=True)
    contributor_employer = models.CharField(max_length=300, blank=True)
    contributor_occupation = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    receipt_date = models.DateField(null=True, blank=True)
    two_year_period = models.IntegerField(default=2024)
    is_pac = models.BooleanField(default=False)
    fec_transaction_id = models.CharField(max_length=40, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-amount']
        indexes = [
            models.Index(fields=['official', '-amount']),
            models.Index(fields=['contributor_state', '-amount']),
        ]

    def __str__(self):
        return f"${self.amount:,.0f} — {self.contributor_name} → {self.official}"


def _video_embed_html(url, style='width:100%;aspect-ratio:16/9;display:block;border-radius:6px;'):
    """Generate embed HTML for YouTube/TikTok/Instagram URLs."""
    if not url:
        return ''
    # YouTube
    if 'youtube.com' in url or 'youtu.be' in url:
        vid = ''
        if 'watch?v=' in url:
            vid = url.split('watch?v=')[1].split('&')[0]
        elif '/shorts/' in url:
            vid = url.split('/shorts/')[1].split('?')[0].split('/')[0]
        elif 'youtu.be/' in url:
            vid = url.split('youtu.be/')[1].split('?')[0]
        elif '/embed/' in url:
            vid = url.split('/embed/')[1].split('?')[0]
        if vid:
            return f'<iframe style="{style}" src="https://www.youtube.com/embed/{vid}" frameborder="0" allow="accelerometer;autoplay;clipboard-write;encrypted-media;gyroscope;picture-in-picture" allowfullscreen></iframe>'
    # TikTok
    if 'tiktok.com' in url:
        import re
        m = re.search(r'/video/(\d+)', url)
        vid = m.group(1) if m else ''
        if vid:
            return f'<iframe style="width:100%;aspect-ratio:9/16;max-height:400px;display:block;border-radius:6px;" src="https://www.tiktok.com/embed/{vid}" frameborder="0" allowfullscreen></iframe>'
    # Instagram
    if 'instagram.com' in url:
        clean = url.split('?')[0].rstrip('/')
        return f'<iframe style="width:100%;aspect-ratio:4/5;max-height:500px;display:block;border-radius:6px;" src="{clean}/embed" frameborder="0" allowfullscreen></iframe>'
    # Fallback
    return f'<a href="{url}" target="_blank" style="color:#7eb8f7;">{url}</a>'


class SiteConfig(models.Model):
    """Singleton site configuration — editable from king admin."""
    featured_video_url = models.URLField(max_length=500, blank=True, help_text='YouTube URL for homepage featured video')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Site Configuration'

    def __str__(self):
        return 'Site Configuration'

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def embed_html(self):
        return _video_embed_html(self.featured_video_url)


class StateVideo(models.Model):
    """Featured YouTube videos per state — up to 3 slots in 3rd column on state page."""
    POSITION_CHOICES = [(1, 'Top'), (2, 'Middle'), (3, 'Bottom')]
    state = models.CharField(max_length=2, db_index=True)
    position = models.IntegerField(choices=POSITION_CHOICES, default=1)
    video_url = models.URLField(max_length=500)
    title = models.CharField(max_length=255, blank=True, help_text='Label shown above the video')
    channel = models.CharField(max_length=100, blank=True, help_text='Source channel handle')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['state', 'position']
        unique_together = [('state', 'position')]

    def __str__(self):
        return f'{self.state} #{self.position}: {self.title or self.video_url}'

    @property
    def youtube_id(self):
        import re
        m = re.search(r'(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})', self.video_url or '')
        return m.group(1) if m else ''

    @property
    def embed_url(self):
        vid = self.youtube_id
        return f'https://www.youtube.com/embed/{vid}' if vid else ''

    def embed_html(self):
        return _video_embed_html(self.video_url)


class NewsOutlet(models.Model):
    """Local news outlets per county — newspapers, TV, radio, blogs, podcasts.
    Feeds the evidence auto-discovery pipeline (RSS scraping + NER matching)."""
    OUTLET_TYPE_CHOICES = [
        ('newspaper', 'Newspaper'),
        ('tv', 'TV Station'),
        ('radio', 'Radio Station'),
        ('blog', 'Blog / Online'),
        ('podcast', 'Podcast'),
        ('magazine', 'Magazine'),
    ]
    SOURCE_CHOICES = [
        ('auto', 'Auto-discovered'),
        ('manual', 'Manual'),
        ('usnpl', 'USNPL Directory'),
    ]
    name = models.CharField(max_length=255)
    url = models.URLField(max_length=2000, unique=True)
    rss_url = models.URLField(max_length=2000, blank=True,
        help_text='RSS feed URL for article scraping')
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=500, db_index=True)
    outlet_type = models.CharField(max_length=20, choices=OUTLET_TYPE_CHOICES, default='newspaper')
    discovered_by = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='auto')
    last_scraped = models.DateTimeField(null=True, blank=True)
    last_article_count = models.IntegerField(default=0)
    consecutive_failures = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['state', 'county', 'name']
        indexes = [
            models.Index(fields=['state', 'county']),
        ]

    def __str__(self):
        return f'{self.name} ({self.state} {self.county}) — {self.outlet_type}'


class ContentCreator(models.Model):
    PLATFORM_CHOICES = [
        ('tiktok', 'TikTok'), ('youtube', 'YouTube'),
        ('instagram', 'Instagram'), ('substack', 'Substack'),
        ('twitter', 'X/Twitter'), ('multi', 'Multi-platform'),
    ]
    name = models.CharField(max_length=255)
    state = models.CharField(max_length=2, db_index=True, help_text='Primary state focus')
    primary_platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    tiktok_handle = models.CharField(max_length=100, blank=True)
    youtube_handle = models.CharField(max_length=100, blank=True)
    youtube_channel_id = models.CharField(max_length=50, blank=True)
    instagram_handle = models.CharField(max_length=100, blank=True)
    twitter_handle = models.CharField(max_length=100, blank=True)
    substack_url = models.URLField(max_length=500, blank=True)
    website = models.URLField(max_length=500, blank=True)
    email = models.EmailField(blank=True)
    official = models.ForeignKey('Official', null=True, blank=True, on_delete=models.SET_NULL,
                                 help_text='Link to Official if this creator holds office')
    follower_count = models.CharField(max_length=50, blank=True, help_text='Approximate, e.g. "400K"')
    description = models.TextField(blank=True, help_text='What kind of content they make')
    notes = models.TextField(blank=True, help_text='Outreach notes, status, etc.')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['state', 'name']

    def __str__(self):
        return f'{self.name} ({self.state}) — {self.primary_platform}'


class LeveragePoint(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    POINT_TYPE_CHOICES = [
        ('legal', 'Legal / Legislative'),
        ('financial', 'Financial / Economic'),
        ('media', 'Media / Public Pressure'),
        ('direct_action', 'Direct Action'),
        ('organizational', 'Organizational'),
        ('electoral', 'Electoral'),
    ]
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name='leverage_points')
    title = models.CharField(max_length=300)
    description = models.TextField()
    point_type = models.CharField(max_length=30, choices=POINT_TYPE_CHOICES)
    sort_order = models.IntegerField(default=0)
    is_protected = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    bills = models.ManyToManyField('MediaItem', blank=True, related_name='leverage_points')
    officials = models.ManyToManyField('Official', blank=True, related_name='leverage_points')
    organizations = models.ManyToManyField('AdvocacyOrg', blank=True, related_name='leverage_points')
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_leverage')
    source_url = models.URLField(max_length=1000, blank=True)
    MEDIA_TYPE_CHOICES = [
        ('none', 'None'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('map', 'Map'),
    ]
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPE_CHOICES, default='none')
    media_url = models.URLField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['sort_order', 'created_at']

    def __str__(self):
        return f'{self.title} ({self.issue.name})'


class LeverageAction(models.Model):
    ACTION_TYPE_CHOICES = [
        ('call', 'Phone Call'),
        ('email', 'Email'),
        ('attend', 'Attend Event'),
        ('donate', 'Donate'),
        ('share', 'Share / Amplify'),
        ('legal', 'Legal Filing'),
        ('other', 'Other'),
    ]
    leverage_point = models.ForeignKey(LeveragePoint, on_delete=models.CASCADE, related_name='actions')
    action_text = models.CharField(max_length=500)
    action_type = models.CharField(max_length=20, choices=ACTION_TYPE_CHOICES)
    target_url = models.URLField(max_length=1000, blank=True)
    sort_order = models.IntegerField(default=0)
    # County-specific actions (null = applies everywhere)
    state = models.CharField(max_length=2, blank=True, db_index=True)
    county = models.CharField(max_length=100, blank=True, db_index=True)

    class Meta:
        ordering = ['sort_order']

    def __str__(self):
        return f'{self.action_text[:60]} ({self.leverage_point.title[:30]})'


class LeverageEntity(models.Model):
    ENTITY_TYPE_CHOICES = [
        ('person', 'Person'),
        ('law_firm', 'Law Firm'),
        ('agency', 'Government Agency'),
        ('company', 'Corporation'),
        ('org', 'Organization'),
        ('facility', 'Detention Facility'),
    ]
    leverage_point = models.ForeignKey(LeveragePoint, on_delete=models.CASCADE, related_name='entities')
    name = models.CharField(max_length=300)
    role = models.CharField(max_length=200, blank=True)
    entity_type = models.CharField(max_length=20, choices=ENTITY_TYPE_CHOICES)
    url = models.URLField(max_length=1000, blank=True)
    official = models.ForeignKey('Official', on_delete=models.SET_NULL, null=True, blank=True)
    # County-specific entities (blank = applies everywhere / national)
    state = models.CharField(max_length=2, blank=True, db_index=True)
    county = models.CharField(max_length=100, blank=True, db_index=True)
    email = models.EmailField(blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.entity_type})'


# ── CWC / SCWC Congressional Contact System ──────────────────────────
# Guardrails for House CWC and Senate SOAPBox APIs.
# Every field enforces a specific requirement from the CWC Usage Agreement
# and Level of Service Standards.

class CongressContact(models.Model):
    """
    Admin-controlled kill switch and config for CWC (House) and SCWC (Senate) APIs.
    Singleton — use CongressContact.get() to retrieve.

    CWC Agreement §5(a): Access may be denied or withdrawn at will.
    CWC Standards §A.9: CAO can suspend operations at any time.
    """
    cwc_enabled = models.BooleanField(
        default=False,
        help_text='Master kill switch for House CWC API. Off = no messages sent to House.')
    scwc_enabled = models.BooleanField(
        default=False,
        help_text='Master kill switch for Senate SOAPBox API. Off = no messages sent to Senate.')
    cwc_vendor_id = models.CharField(
        max_length=100, blank=True,
        help_text='CWC Vendor Identification Number (Agreement §6a)')
    scwc_vendor_id = models.CharField(
        max_length=100, blank=True,
        help_text='SCWC Delivery Agent ID')
    max_messages_per_user_per_day = models.IntegerField(
        default=3,
        help_text='Rate limit per user per day. Prevents flooding.')
    max_messages_per_user_per_hour = models.IntegerField(
        default=2,
        help_text='Rate limit per user per hour.')
    require_email_verification = models.BooleanField(
        default=True,
        help_text='Agreement §7(b): No invalid/spam email addresses.')
    require_address_verification = models.BooleanField(
        default=True,
        help_text='Users must have verified address to prove constituency.')
    require_constituent_match = models.BooleanField(
        default=True,
        help_text='Only allow messaging officials who represent the user.')
    suspension_note = models.TextField(
        blank=True,
        help_text='If CAO suspends access, record reason and date here.')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Congress Contact Config'

    def __str__(self):
        return 'Congress Contact Config'

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class CongressMessage(models.Model):
    """
    Full audit trail for every message sent through CWC/SCWC.

    CWC Agreement §7(a): Every email/name must be authorized by the owner.
    CWC Agreement §6: Every message must include Vendor ID + Campaign ID.
    """
    CHANNEL_CHOICES = [
        ('cwc', 'House CWC API'),
        ('scwc', 'Senate SOAPBox API'),
    ]
    STATUS_CHOICES = [
        ('draft', 'Draft — user composing'),
        ('confirmed', 'User confirmed — ready to send'),
        ('sent', 'Sent to API'),
        ('delivered', 'Confirmed delivered'),
        ('failed', 'Send failed'),
        ('rejected', 'Rejected by API'),
        ('blocked', 'Blocked by guardrails'),
    ]
    # Who sent it
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='congress_messages',
        help_text='The authenticated user who authored and authorized this message.')
    sender_email = models.EmailField(
        help_text='Verified email of the sender. Agreement §7(a): must be authorized by owner.')
    sender_name = models.CharField(max_length=200)
    sender_address = models.TextField(
        help_text='Full address for constituency verification.')
    sender_state = models.CharField(max_length=2)
    sender_zip = models.CharField(max_length=10)

    # Who it's going to
    official = models.ForeignKey(
        'Official', on_delete=models.SET_NULL, null=True,
        related_name='congress_messages_received')
    official_name = models.CharField(max_length=200)
    chamber = models.CharField(max_length=10, choices=[('house', 'House'), ('senate', 'Senate')])

    # The message itself
    subject = models.CharField(max_length=500)
    body = models.TextField(
        help_text='Full message text as approved by the user. Agreement §7(a): authorized by sender.')
    topic = models.CharField(
        max_length=200, blank=True,
        help_text='Issue topic category for the office form.')

    # CWC compliance tracking (Agreement §6)
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES)
    vendor_id = models.CharField(
        max_length=100, blank=True,
        help_text='Vendor ID included with this message (Agreement §6a)')
    campaign_id = models.CharField(
        max_length=200, blank=True,
        help_text='Campaign ID for this legislative campaign (Agreement §6b)')

    # Authorization proof (Agreement §7a)
    user_confirmed_at = models.DateTimeField(
        null=True, blank=True,
        help_text='Timestamp when user explicitly clicked Send. Null = never confirmed.')
    user_ip = models.GenericIPAddressField(
        null=True, blank=True,
        help_text='IP at time of confirmation for audit purposes.')

    # Constituency verification
    is_constituent = models.BooleanField(
        default=False,
        help_text='Whether sender address was verified as within the official district.')

    # Delivery
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    api_response = models.TextField(
        blank=True,
        help_text='Raw API response from CWC/SCWC for delivery verification.')
    error_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f'{self.sender_name} → {self.official_name} ({self.status})'


class EmailVerification(models.Model):
    """
    CWC Agreement §7(b): Shall NOT submit invalid or spam trap email addresses.
    Users must verify their email before any CWC/SCWC message is sent.
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='email_verification')
    email = models.EmailField()
    token = models.CharField(max_length=64, unique=True)
    verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        status = 'verified' if self.verified else 'pending'
        return f'{self.email} ({status})'


# ── County Video Basin ────────────────────────────────────────────────

class CountyVideo(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=255)
    video = models.FileField(upload_to='contribute_videos/%Y/%m/')
    submitter_name = models.CharField(max_length=255, blank=True)
    submitter_email = models.EmailField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', db_index=True)
    youtube_id = models.CharField(max_length=20, blank=True, db_index=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.county}, {self.state} — {self.get_status_display()}'


# ── County Media & Usage System ──────────────────────────────────────
# Auto-discovered YouTube channels, videos, livestreams, podcasts per county.
# CountyMedia = the media record; MediaUsage = where/how it's used.

class CountyMedia(models.Model):
    MEDIA_TYPE_CHOICES = [
        ('video', 'Video'),
        ('livestream', 'Livestream Channel'),
        ('audio', 'Audio / Podcast'),
    ]
    SOURCE_CHOICES = [
        ('scraper', 'Auto-discovered'),
        ('manual', 'Manual'),
        ('content_creator', 'Content Creator'),
    ]
    url = models.URLField(max_length=2000)
    title = models.CharField(max_length=500, blank=True)
    media_type = models.CharField(max_length=20, choices=MEDIA_TYPE_CHOICES)
    tags = models.CharField(max_length=500, blank=True,
        help_text='Comma-separated sub-type tags, e.g. "protest,no-kings,rally"')
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=500, db_index=True)
    org_name = models.CharField(max_length=255, blank=True,
        help_text='Organization that owns this channel/video')
    calendar_source = models.ForeignKey(
        'CalendarSource', null=True, blank=True, on_delete=models.SET_NULL,
        help_text='CalendarSource this was discovered from')
    content_creator = models.ForeignKey(
        'ContentCreator', null=True, blank=True, on_delete=models.SET_NULL,
        help_text='Content creator who made this')
    discovered_by = models.CharField(max_length=50, blank=True,
        choices=SOURCE_CHOICES, default='scraper')
    transcript = models.TextField(blank=True,
        help_text='Full or partial transcript when available')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['state', 'county', '-created_at']
        indexes = [
            models.Index(fields=['state', 'county']),
            models.Index(fields=['media_type']),
        ]

    def __str__(self):
        return f'{self.media_type}: {self.title or self.url[:60]} ({self.state} {self.county})'


class MediaUsage(models.Model):
    CONTEXT_CHOICES = [
        ('cal_event', 'Calendar Event Detail'),
        ('county_map', 'County Map Click'),
        ('state_page', 'State Page'),
        ('leverage', 'Leverage Timeline'),
        ('evidence', 'Evidence Panel'),
    ]
    PRIORITY_CHOICES = [
        (1, 'Primary — top slot'),
        (2, 'Secondary — below primary'),
        (3, 'Fallback — show if nothing better'),
    ]
    media = models.ForeignKey(CountyMedia, on_delete=models.CASCADE, related_name='usages')
    context = models.CharField(max_length=20, choices=CONTEXT_CHOICES)
    priority = models.IntegerField(choices=PRIORITY_CHOICES, default=2)
    start_seconds = models.IntegerField(null=True, blank=True,
        help_text='Start playback at this timestamp (seconds)')
    end_seconds = models.IntegerField(null=True, blank=True,
        help_text='End segment at this timestamp (seconds)')
    reason = models.CharField(max_length=500, blank=True,
        help_text='Why this video appears here, e.g. "Past No Kings rally in this county"')
    calendar_event = models.ForeignKey(
        'CalendarEvent', null=True, blank=True, on_delete=models.SET_NULL,
        help_text='Specific event this is tied to')
    meeting_body = models.CharField(max_length=255, blank=True,
        help_text='Show for events with this meeting body')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['priority', '-created_at']
        indexes = [
            models.Index(fields=['context', 'priority']),
        ]

    def __str__(self):
        seg = ''
        if self.start_seconds is not None:
            seg = f' @{self.start_seconds}s'
        return f'{self.context}: {self.media}{seg}'


# ── Candidate Intelligence Pipeline ─────────────────────────────────

class CandidateWatchlist(models.Model):
    SOURCE_CHOICES = [
        ('manual', 'Manual'),
        ('challenger', 'Challenger Registration'),
        ('filing', 'Election Filing'),
    ]
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('removed', 'Removed'),
    ]
    candidate_name = models.CharField(max_length=255)
    official = models.ForeignKey(
        Official, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='watchlist_entries',
        help_text='Linked Official record (if challenger profile exists)')
    state = models.CharField(max_length=2, db_index=True)
    county = models.CharField(max_length=500, blank=True)
    office_sought = models.CharField(max_length=255, blank=True,
        help_text='e.g. "County Clerk", "State Rep District 42"')
    incumbent = models.ForeignKey(
        Official, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='watchlist_challengers',
        help_text='Incumbent being challenged')
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='manual')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    socials = models.JSONField(default=dict, blank=True,
        help_text='{"facebook": "url", "instagram": "url", "twitter": "url", ...}')
    notes = models.TextField(blank=True)
    added_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='watchlist_additions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.candidate_name} ({self.state}) — {self.get_status_display()}'


class SocialSnapshot(models.Model):
    PLATFORM_CHOICES = [
        ('facebook', 'Facebook'),
        ('instagram', 'Instagram'),
        ('twitter', 'Twitter/X'),
        ('tiktok', 'TikTok'),
        ('youtube', 'YouTube'),
    ]
    watchlist = models.ForeignKey(
        CandidateWatchlist, on_delete=models.CASCADE, related_name='snapshots')
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    url = models.URLField()
    screenshot_hash = models.CharField(max_length=64, blank=True,
        help_text='SHA256 of screenshot PNG — skip processing if unchanged')
    events_found = models.IntegerField(default=0)
    raw_extraction = models.TextField(blank=True,
        help_text='JSON array from AI vision extraction')
    scraped_at = models.DateTimeField(auto_now_add=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ['-scraped_at']

    def __str__(self):
        return f'{self.watchlist.candidate_name} — {self.platform} ({self.scraped_at:%Y-%m-%d})'
