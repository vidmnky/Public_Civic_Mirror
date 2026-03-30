from django.contrib import admin
from .models import (
    Office, District, Official, MediaItem, MediaItemOfficial, ArticleFetch,
    Issue, ChangeLog, OfficialEdit, BillCache, BillCountyImpact,
    BudgetEntry, BudgetSummary, CalendarEvent, Committee, CommitteeMembership,
    ActionProfile, UserAction, BillVote, AdvocacyOrg,
    UserProfile, Question, OfficialResponse, AutoEmailLog,
    InviteCode, CountyVideo, CountyMedia, MediaUsage, NewsOutlet,
    CommunitySource, CommunitySnapshot,
)


@admin.register(Office)
class OfficeAdmin(admin.ModelAdmin):
    list_display = ['name', 'level', 'is_partisan', 'term_length_years']
    list_filter = ['level', 'is_partisan']
    search_fields = ['name']


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ['name', 'office', 'state', 'county', 'municipality']
    list_filter = ['state', 'office__level']
    search_fields = ['name', 'county', 'municipality']


@admin.register(Official)
class OfficialAdmin(admin.ModelAdmin):
    list_display = ['last_name', 'first_name', 'office', 'district', 'party', 'status']
    list_filter = ['party', 'status', 'office__level', 'district__state']
    search_fields = ['first_name', 'last_name', 'bioguide_id', 'openstates_id']
    raw_id_fields = ['office', 'district']


class MediaItemOfficialInline(admin.TabularInline):
    model = MediaItemOfficial
    extra = 1
    raw_id_fields = ['official']


@admin.register(MediaItem)
class MediaItemAdmin(admin.ModelAdmin):
    list_display = ['title', 'media_type', 'verdict', 'status', 'created_at']
    list_filter = ['media_type', 'verdict', 'status']
    search_fields = ['title', 'content_text', 'bill_id']
    inlines = [MediaItemOfficialInline]
    raw_id_fields = ['evidence_for', 'submitted_by', 'reviewed_by']


@admin.register(ArticleFetch)
class ArticleFetchAdmin(admin.ModelAdmin):
    list_display = ['url', 'status', 'fetch_method', 'created_at']
    list_filter = ['status', 'fetch_method']
    search_fields = ['url', 'article_title']


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ['name', 'parent', 'sort_order', 'curated']
    list_filter = ['curated']
    search_fields = ['name']
    raw_id_fields = ['parent']


@admin.register(ChangeLog)
class ChangeLogAdmin(admin.ModelAdmin):
    list_display = ['official', 'field_name', 'flag', 'changed_by', 'created_at']
    list_filter = ['flag', 'field_name']
    search_fields = ['official__last_name', 'field_name']
    raw_id_fields = ['official', 'changed_by']


@admin.register(OfficialEdit)
class OfficialEditAdmin(admin.ModelAdmin):
    list_display = ['official', 'field_name', 'status', 'submitted_by', 'created_at']
    list_filter = ['status', 'field_name']
    search_fields = ['official__last_name']
    raw_id_fields = ['official', 'submitted_by', 'reviewed_by']


@admin.register(BillCache)
class BillCacheAdmin(admin.ModelAdmin):
    list_display = ['cache_key', 'fetched_at']
    search_fields = ['cache_key']


@admin.register(BillCountyImpact)
class BillCountyImpactAdmin(admin.ModelAdmin):
    list_display = ['bill_id', 'county', 'confidence']
    list_filter = ['confidence']
    search_fields = ['bill_id', 'county']


@admin.register(BudgetEntry)
class BudgetEntryAdmin(admin.ModelAdmin):
    list_display = ['district', 'category', 'amount', 'fiscal_year', 'source']
    list_filter = ['source', 'fiscal_year']
    search_fields = ['category', 'district__name']
    raw_id_fields = ['district']


@admin.register(BudgetSummary)
class BudgetSummaryAdmin(admin.ModelAdmin):
    list_display = ['district']
    search_fields = ['district__name']
    raw_id_fields = ['district']


@admin.register(CalendarEvent)
class CalendarEventAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'state', 'county', 'start_date', 'meeting_body', 'source']
    list_filter = ['category', 'source', 'state']
    search_fields = ['title', 'county', 'meeting_body', 'description']
    date_hierarchy = 'start_date'
    fieldsets = (
        (None, {'fields': ('title', 'description', 'category', 'state', 'county', 'municipality')}),
        ('Date & Time', {'fields': ('start_date', 'start_time', 'end_date', 'end_time', 'all_day')}),
        ('Location', {'fields': ('location_name', 'location_address'), 'classes': ('collapse',)}),
        ('Meeting Details', {'fields': ('meeting_body', 'agenda_url', 'minutes_url', 'notes', 'recurring_note'), 'classes': ('collapse',)}),
        ('Media & Recap', {'fields': ('cover_image_url', 'cover_image', 'gallery', 'video_url', 'recap'), 'classes': ('collapse',)}),
        ('Source Tracking', {'fields': ('source', 'source_url', 'source_uid', 'community_source', 'candidate_watchlist'), 'classes': ('collapse',)}),
    )


@admin.register(CommunitySource)
class CommunitySourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'platform', 'state', 'county', 'status', 'last_checked']
    list_filter = ['platform', 'status', 'state']
    search_fields = ['name', 'url', 'county']


@admin.register(CommunitySnapshot)
class CommunitySnapshotAdmin(admin.ModelAdmin):
    list_display = ['source', 'scraped_at', 'posts_found', 'events_found', 'photos_found']
    list_filter = ['source__state']
    raw_id_fields = ['source']


@admin.register(Committee)
class CommitteeAdmin(admin.ModelAdmin):
    list_display = ['name', 'chamber', 'committee_type', 'session']
    list_filter = ['chamber', 'committee_type']
    search_fields = ['name']


@admin.register(CommitteeMembership)
class CommitteeMembershipAdmin(admin.ModelAdmin):
    list_display = ['official', 'committee', 'role']
    list_filter = ['role']
    search_fields = ['official__last_name', 'committee__name']
    raw_id_fields = ['official', 'committee']


@admin.register(ActionProfile)
class ActionProfileAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'county', 'created_at']
    search_fields = ['name', 'email']


@admin.register(UserAction)
class UserActionAdmin(admin.ModelAdmin):
    list_display = ['profile', 'user', 'bill', 'stance', 'encounter_count', 'auto_email_sent', 'created_at']
    list_filter = ['stance', 'auto_email_sent']
    raw_id_fields = ['profile', 'bill', 'user']


@admin.register(BillVote)
class BillVoteAdmin(admin.ModelAdmin):
    list_display = ['voter_name', 'bill', 'option', 'vote_date', 'is_passage_vote']
    list_filter = ['option', 'is_passage_vote']
    search_fields = ['voter_name']
    raw_id_fields = ['bill', 'official']


@admin.register(AdvocacyOrg)
class AdvocacyOrgAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'active']
    list_filter = ['active']
    search_fields = ['name']


@admin.register(AutoEmailLog)
class AutoEmailLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'bill', 'official_name', 'official_role', 'status', 'created_at']
    list_filter = ['status', 'official_role']
    search_fields = ['official_name', 'official_email', 'user__username']
    raw_id_fields = ['user', 'bill', 'official']


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'display_name', 'county', 'state', 'address_verified', 'auto_email_enabled']
    search_fields = ['user__username', 'display_name', 'county']
    list_filter = ['address_verified', 'state', 'auto_email_enabled']


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['office', 'text', 'is_active', 'sort_order', 'created_at']
    list_filter = ['is_active', 'office']
    search_fields = ['text', 'office__name']


@admin.register(OfficialResponse)
class OfficialResponseAdmin(admin.ModelAdmin):
    list_display = ['official', 'question', 'source', 'status', 'response_date']
    list_filter = ['status', 'source']
    search_fields = ['official__last_name', 'response_text']
    raw_id_fields = ['official', 'question', 'submitted_by']


@admin.register(InviteCode)
class InviteCodeAdmin(admin.ModelAdmin):
    list_display = ['code', 'max_uses', 'times_used', 'editor_level', 'is_active', 'created_at']
    list_filter = ['is_active', 'editor_level']
    search_fields = ['code']


@admin.register(CountyVideo)
class CountyVideoAdmin(admin.ModelAdmin):
    list_display = ['county', 'state', 'status', 'youtube_id', 'submitter_name', 'created_at']
    list_filter = ['status', 'state']
    search_fields = ['county', 'submitter_name', 'submitter_email']
    list_editable = ['status']
    readonly_fields = ['created_at']


@admin.register(CountyMedia)
class CountyMediaAdmin(admin.ModelAdmin):
    list_display = ['title', 'state', 'county', 'media_type', 'org_name', 'discovered_by', 'is_active', 'created_at']
    list_filter = ['media_type', 'discovered_by', 'is_active', 'state']
    search_fields = ['title', 'url', 'county', 'org_name']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(MediaUsage)
class MediaUsageAdmin(admin.ModelAdmin):
    list_display = ['media', 'context', 'priority', 'start_seconds', 'reason', 'is_active', 'created_at']
    list_filter = ['context', 'priority', 'is_active']
    search_fields = ['reason', 'meeting_body']
    raw_id_fields = ['media', 'calendar_event']
    readonly_fields = ['created_at']


@admin.register(NewsOutlet)
class NewsOutletAdmin(admin.ModelAdmin):
    list_display = ['name', 'state', 'county', 'outlet_type', 'rss_url', 'last_scraped', 'is_active']
    list_filter = ['outlet_type', 'is_active', 'state', 'discovered_by']
    search_fields = ['name', 'url', 'county']
    readonly_fields = ['created_at']
