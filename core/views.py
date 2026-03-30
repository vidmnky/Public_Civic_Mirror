import json
import logging
import os
import re as _re
import urllib.parse
import urllib.request
import uuid
import requests
from django.conf import settings
from django_ratelimit.decorators import ratelimit
from django.core.files.base import ContentFile
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.db.models import Count, Q, Prefetch, Case, When, IntegerField, Sum, Value
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth.models import User
from django.views.decorators.http import require_POST
from django.views.decorators.cache import cache_page
import ipaddress
from functools import wraps
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from .models import (
    Office, District, Official, MediaItem, MediaItemOfficial,
    Issue, ChangeLog, OfficialEdit, CommitteeMembership,
    Committee, BillVote, CalendarEvent, OfficialInvite, CalendarSource,
    Question, OfficialResponse, StateRanking, UserVerdict,
    LeveragePoint, LeverageAction, LeverageEntity, CountyVideo,
    CandidateWatchlist, SocialSnapshot, CountyMedia, MediaUsage, NewsOutlet,
)


def staff_required(view_func):
    """Decorator: login_required + is_staff check."""
    decorated = login_required(user_passes_test(lambda u: u.is_staff)(view_func))
    return decorated


def editor_required(min_level):
    """Decorator: login_required + editor level check. Staff (level 99) always passes."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login
                return redirect_to_login(request.get_full_path())
            level = _get_editor_level(request.user)
            if level < min_level:
                return JsonResponse({'error': 'Insufficient editor level.'}, status=403)
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def cache_for_anonymous(timeout):
    """Cache page for anonymous users only; staff/logged-in always get fresh."""
    def decorator(view_func):
        cached_view = cache_page(timeout)(view_func)
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if request.user.is_authenticated:
                return view_func(request, *args, **kwargs)
            return cached_view(request, *args, **kwargs)
        return wrapper
    return decorator

logger = logging.getLogger(__name__)

EDITABLE_FIELDS = [
    'first_name', 'last_name', 'middle_name', 'suffix',
    'party', 'email', 'phone', 'website',
    'facebook', 'twitter', 'instagram', 'youtube',
    'office_address', 'status',
]

CLEARABLE_FIELDS = [
    'middle_name', 'suffix', 'email', 'phone', 'website',
    'facebook', 'twitter', 'instagram', 'youtube', 'office_address',
]


def name_change_is_suspicious(old_first, old_last, new_first, new_last):
    if not old_first or not old_last:
        return False
    return (old_first.lower() != new_first.lower() and
            old_last.lower() != new_last.lower())


def get_counties_for_state(state_code):
    """Return sorted list of distinct county names for a state.
    Handles comma-separated county fields and normalizes casing."""
    raw = (
        District.objects
        .filter(state=state_code, county__gt='')
        .values_list('county', flat=True)
        .distinct()
    )
    seen = {}
    for entry in raw:
        for part in entry.split(','):
            name = part.strip()
            if name and name.lower() not in seen:
                seen[name.lower()] = name
    return sorted(seen.values())

US_STATES = {
    'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas',
    'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DE': 'Delaware',
    'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho',
    'IL': 'Illinois', 'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas',
    'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland',
    'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MS': 'Mississippi',
    'MO': 'Missouri', 'MT': 'Montana', 'NE': 'Nebraska', 'NV': 'Nevada',
    'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York',
    'NC': 'North Carolina', 'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma',
    'OR': 'Oregon', 'PA': 'Pennsylvania', 'RI': 'Rhode Island', 'SC': 'South Carolina',
    'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah',
    'VT': 'Vermont', 'VA': 'Virginia', 'WA': 'Washington', 'WV': 'West Virginia',
    'WI': 'Wisconsin', 'WY': 'Wyoming', 'DC': 'District of Columbia',
    'AS': 'American Samoa', 'GU': 'Guam', 'MP': 'Northern Mariana Islands',
    'PR': 'Puerto Rico', 'VI': 'U.S. Virgin Islands',
}

# ── Constants for state/county level grouping ──────────────────────
LEVEL_ORDER = ['township', 'municipal', 'school', 'county', 'judicial', 'state', 'federal', 'special']
LEVEL_COLORS = {
    'federal': '#c0392b', 'state': '#b85c5c', 'judicial': '#d4a843',
    'county': '#4a9e8a', 'municipal': '#5b8dd9', 'township': '#9b8dd9',
    'school': '#c4873a', 'special': '#7eb8f7',
}
LOCALITY_LEVELS = {'county', 'municipal', 'township', 'special'}
OFFICE_POWER = {
    'U.S. Senator': 100, 'U.S. Representative': 90,
    'Governor': 100, 'Attorney General': 95, 'Secretary of State': 90,
    'State Senator': 80, 'State Representative': 70,
    'Delegate': 70, 'Assemblymember': 70,
    'Public Service Commissioner': 60, 'State Attorney': 55, 'OHA Trustee': 40,
    'Court of Appeals Judge': 55, 'Judge, Court of Appeal': 55, 'Chief Magistrate': 52,
    'Judge': 50, 'Circuit Judge': 50, 'Circuit Court Judge': 50,
    'District Judge': 50, 'Justice Court Judge': 48,
    'General Sessions Judge': 47, 'Chancery Court Judge': 47,
    "Judge of the Orphans' Court": 46, 'Magisterial District Judge': 45,
    'Justice of the Peace': 45, 'Justice of Peace': 45,
    'County Court Judge': 44, 'City Judge': 43,
    'County Judge/Executive': 50, 'County Executive': 50, 'County Mayor': 50,
    'County Judge': 50, 'Probate Judge': 49, 'Parish President': 50,
    'Presiding Commissioner': 48,
    'County Commissioner': 45, 'County Legislator': 44,
    'Board of Supervisors Member': 45, 'County Supervisor': 45,
    'Parish Council Member': 44, 'Police Juror': 44,
    'Magistrate': 43,
    'Sheriff': 40, "Commonwealth's Attorney": 38, 'County Attorney': 37,
    'District Attorney': 37, 'Prosecuting Attorney': 37, "State's Attorney": 37,
    'Prosecutor': 36, 'Criminal District Attorney': 37,
    'District Attorney General': 37, 'Solicitor': 36,
    'Circuit Clerk': 35, 'County Clerk': 34,
    'Clerk of Circuit Court': 35, 'Clerk of Superior Court': 34,
    'Clerk of District Court': 34, 'Clerk of Court': 34,
    'Court Clerk': 34, 'Clerk of Courts': 34, 'County Court Clerk': 34,
    'Clerk Of The Court Of Common Pleas': 34, 'Chancery Clerk': 34,
    'County Clerk/Recorder': 34, 'Clerk & Recorder': 34,
    'County Treasurer': 33, 'County Auditor': 32, 'County Assessor': 31,
    'County Auditor-Treasurer': 33, 'County Trustee': 33,
    'Property Valuation Administrator': 31, 'Property Assessor': 31,
    'Property Appraiser': 31, 'Tax Assessor': 31, 'Tax Assessor-Collector': 31,
    'Tax Commissioner': 31, 'County Collector': 31,
    'Collector of Revenue': 31, 'Revenue Commissioner': 31,
    'Treasurer-Tax Collector': 33, 'Parish Assessor': 31,
    'Commissioner of the Revenue': 31, 'Controller': 31, 'County Controller': 31,
    'County Recorder': 30, 'Register of Deeds': 30,
    'Recorder of Deeds': 30, 'Register of Wills': 30,
    'Register of Probate': 30, 'Prothonotary': 30, 'Surrogate': 30,
    'Supervisor of Elections': 29, 'Election Commissioner': 29,
    'County Election Official': 29,
    'Coroner': 29, 'County Surveyor': 28, 'County Jailer': 27,
    'Constable': 26, 'Public Administrator': 26, 'Drain Commissioner': 26,
    'Justice Court Clerk': 25,
    'Superintendent of Schools': 24, 'County Official': 20,
    'Agricultural Extension Council': 20,
    'Mayor': 50, 'Vice Mayor': 48, 'Mayor Pro Tem': 47,
    'Village President': 50, 'First Selectman': 50,
    'Selectboard Chair': 48, 'President': 48, 'Chairperson': 48,
    'Town Moderator': 46,
    'City Commissioner': 45, 'City Council Member': 44,
    'Alderman': 44, 'Town Council Member': 44, 'Town Councilor': 44,
    'Supervisor': 45, 'Town Supervisor': 45,
    'Town Supervisor Seat A': 45, 'Town Supervisor Seat B': 45,
    'Town Supervisor Seat C': 45,
    'Selectboard Member': 44, 'Selectman': 44,
    'Borough Council': 44, 'Borough Assembly Member': 44,
    'Commissioner': 45, 'Village Trustee': 44, 'Trustee': 44,
    'Advisory Neighborhood Commissioner': 42,
    'Neighborhood Board Member': 41, 'Budget Committee Member': 40,
    'Board of Finance': 40,
    'City Clerk': 35, 'Town Clerk': 35, 'Municipal Clerk': 35,
    'Village Clerk': 35, 'City Secretary': 35,
    'Town Clerk-Treasurer': 35, 'Clerk-Treasurer': 35, 'Clerk': 34,
    'City Recorder': 33, 'Town Recorder': 33, 'Recorder/Treasurer': 33,
    'City Treasurer': 32, 'Treasurer': 32, 'Town Treasurer': 32,
    'City Auditor': 31, 'Auditor': 31,
    'Tax Collector': 31, 'Registrar of Voters': 29,
    'City Marshal': 30, 'Municipal Judge': 35,
    'Township Trustee': 50, 'Township Supervisor': 50,
    'Township Board Member': 44, 'Township Committee Member': 44,
    'Township Commissioner': 44,
    'Township Clerk': 40,
    'Township Fiscal Officer': 38, 'Township Super./Treas.': 38,
    'Township Treasurer': 36, 'Township Road Commissioner': 34,
    'Township Council Member': 44,
    'Township Constable': 26,
    'School Board Member': 50, 'School Committee Member': 48,
    'School Board Member At Large': 50,
    'Community College Board Member': 45,
    'Fire District Commissioner': 45,
    'Water District Commissioner': 45,
    'Public Service District Commissioner': 44,
    'Soil & Water Conservation District Supervisor': 44,
    'Metropolitan District Director': 44,
    'Special District Director': 44, 'Special District Official': 43,
    'Sanitation District Director': 44,
    'Utility District Official': 43,
    'Park and Recreation District Commissioner': 44,
    'Park & Recreation District Director': 44,
    'Hospital District Commissioner': 44, 'Hospital District Board Member': 44,
    'Hospital District Director': 44,
    'Recreation District Director': 44,
    'Port District Commissioner': 44,
    'Water & Sanitation District Director': 44,
    'Cemetery District Commissioner': 43,
    'Conservation District Director': 43, 'Conservation District Supervisor': 43,
    'Natural Resources District Board Member': 43,
    'Library District Director': 43,
    'Health Service District Director': 43,
    'Improvement District Director': 43,
    'Ambulance District Director': 43,
    'Mosquito Control District Director': 43,
    'Public Power District Board': 43,
    'Educational Service Unit Board Member': 42,
}


def _build_level_rows(state_code, level):
    """Build row dicts for a single state + level. Used by the AJAX rows endpoint."""
    import re
    districts = (
        District.objects
        .filter(state=state_code, office__level=level)
        .select_related('office')
        .prefetch_related(
            Prefetch('officials', queryset=Official.objects.select_related('candidate_for')
                .exclude(status='candidate', candidate_status__in=['pending', 'rejected'])
                .order_by(
                Case(
                    When(status='current', then=0),
                    When(status='candidate', then=1),
                    When(status='former', then=2),
                    When(status='deceased', then=3),
                    default=4,
                    output_field=IntegerField(),
                ),
                'last_name',
            ))
        )
        .order_by('office__name', 'name')
    )

    # Verdict counts for officials in this level (excl. bills; judicial also excl. rulings)
    verdict_qs = (
        MediaItemOfficial.objects
        .filter(
            official__district__state=state_code,
            official__district__office__level=level,
            media_item__status='approved',
        )
        .exclude(media_item__verdict='unrated')
        .exclude(media_item__media_type='bill')
    )
    if level == 'judicial':
        verdict_qs = verdict_qs.exclude(media_item__media_type='court_opinion')
    verdict_qs = (
        verdict_qs
        .values('official_id')
        .annotate(
            ev_total=Count('media_item', distinct=True),
            bad_count=Count(Case(When(media_item__verdict='bad', then=1))),
            q_count=Count(Case(When(media_item__verdict='questionable', then=1))),
            good_count=Count(Case(When(media_item__verdict='positive', then=1))),
            neutral_count=Count(Case(When(media_item__verdict='neutral', then=1))),
        )
    )
    verdict_map = {}
    for row in verdict_qs:
        verdict_map[row['official_id']] = row

    has_localities = level in LOCALITY_LEVELS
    rows = []
    for district in districts:
        office_name = district.office.name if district.office else 'Unknown'
        raw = re.sub(r'\s*\([A-Z]{2}\)\s*$', '', district.name).strip()
        raw = re.sub(r'^[^—]+—\s*', '', raw).strip() if '—' in raw else raw
        if raw and raw != office_name and len(raw) > len(office_name):
            display_label = raw
        else:
            dist_match = re.search(r'(District|Class|Seat|Ward|Division|Place|Position|Pct)\s*(\d+\w*)', district.name, re.IGNORECASE)
            if dist_match and level not in LOCALITY_LEVELS:
                display_label = f"{office_name} — {dist_match.group(1)} {dist_match.group(2)}"
            else:
                display_label = office_name

        if has_localities:
            locality = district.county or district.municipality or ''
            if not locality:
                locality = re.sub(r'\s*[-—].*', '', district.name).strip()
                locality = re.sub(r'\s*\(.*?\)\s*$', '', locality).strip()
        else:
            locality = ''

        # Office description for tooltip — use new county-specific descriptions
        office_desc = ''
        if district.office:
            from .office_descriptions import get_office_description
            from .office_definitions import OFFICE_DEFINITIONS
            county_name = district.county or locality or ''
            state_name = US_STATES.get(state_code, state_code)
            office_desc = get_office_description(office_name, county_name, state_name)
            if not office_desc:
                defn = OFFICE_DEFINITIONS.get(office_name, {})
                office_desc = defn.get('description', '') or district.office.description or ''

        base = {
            'district': district,
            'official': None,
            'office_name': display_label,
            'office_description': office_desc,
            'ev_total': 0, 'bad_count': 0, 'q_count': 0,
            'good_count': 0, 'neutral_count': 0,
            'locality': locality,
            'office_power': OFFICE_POWER.get(office_name, 0),
            'vacancy_hint': district.vacancy_hint if district.vacancy_hint else '',
        }

        officials_list = list(district.officials.all())
        if officials_list:
            for official in officials_list:
                r = dict(base)
                r['official'] = official
                v = verdict_map.get(official.pk, {})
                r['ev_total'] = v.get('ev_total', 0)
                r['bad_count'] = v.get('bad_count', 0)
                r['q_count'] = v.get('q_count', 0)
                r['good_count'] = v.get('good_count', 0)
                r['neutral_count'] = v.get('neutral_count', 0)
                rows.append(r)
        else:
            rows.append(base)

    # Sort candidates directly after the incumbent they're challenging
    def _sort_key(r):
        o = r['official']
        is_candidate = o and o.status == 'candidate' and o.candidate_for_id
        # Candidates use their incumbent's name so they sort adjacent
        sort_name = o.candidate_for.last_name if (is_candidate and o.candidate_for) else (o.last_name if o else 'zzz')
        # Candidates sort after their incumbent (1 vs 0)
        candidate_order = 1 if is_candidate else 0
        if has_localities:
            return (r['locality'].lower(), -r['office_power'], r['office_name'], sort_name, candidate_order)
        else:
            return (-r['office_power'], r['office_name'], sort_name, candidate_order)

    rows.sort(key=_sort_key)
    return rows, has_localities


@cache_page(86400)  # 24 hours
def robots_txt(request):
    """Serve robots.txt for search engine crawlers."""
    from django.http import HttpResponse
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /admin/',
        'Disallow: /king/',
        'Disallow: /api/',
        'Disallow: /m/',
        'Disallow: /login/',
        'Disallow: /signup/',
        'Disallow: /profile/',
        '',
        f'Sitemap: https://civic-mirror.com/sitemap.xml',
    ]
    return HttpResponse('\n'.join(lines), content_type='text/plain')


SITEMAP_CHUNK = 50000  # Google max per sitemap file

@cache_page(86400)
def sitemap_xml(request):
    """Sitemap index pointing to sub-sitemaps."""
    from django.http import HttpResponse
    import math
    base = 'https://civic-mirror.com'
    total = Official.objects.count()
    chunks = max(1, math.ceil(total / SITEMAP_CHUNK))
    entries = [f'  <sitemap><loc>{base}/sitemap-pages.xml</loc></sitemap>']
    for i in range(1, chunks + 1):
        entries.append(f'  <sitemap><loc>{base}/sitemap-officials-{i}.xml</loc></sitemap>')
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += '\n'.join(entries)
    xml += '\n</sitemapindex>'
    return HttpResponse(xml, content_type='application/xml')


@cache_page(86400)
def sitemap_pages_xml(request):
    """Sub-sitemap for homepage, states, and counties."""
    from django.http import HttpResponse
    base = 'https://civic-mirror.com'
    urls = [f'  <url><loc>{base}/</loc><changefreq>daily</changefreq><priority>1.0</priority></url>']
    states = District.objects.values_list('state', flat=True).distinct()
    for st in sorted(set(s for s in states if s)):
        urls.append(f'  <url><loc>{base}/state/{st}/</loc><changefreq>weekly</changefreq><priority>0.8</priority></url>')
    counties = (
        District.objects.exclude(county='').exclude(county__isnull=True)
        .values_list('state', 'county').distinct()
    )
    for st, county in sorted(set(counties)):
        if st and county and ',' not in county:
            county_slug = urllib.parse.quote(county)
            urls.append(f'  <url><loc>{base}/state/{st}/county/{county_slug}/</loc><changefreq>weekly</changefreq><priority>0.6</priority></url>')
    # Officials with approved evidence
    officials_with_evidence = (
        Official.objects.filter(
            tagged_media__status='approved',
        ).exclude(
            tagged_media__media_type='bill',
        ).values_list('pk', flat=True).distinct()
    )
    for opk in officials_with_evidence:
        urls.append(f'  <url><loc>{base}/official/{opk}/</loc><changefreq>weekly</changefreq><priority>0.5</priority></url>')

    # Approved non-bill evidence items
    evidence_pks = (
        MediaItem.objects.filter(
            status='approved', verdict__in=['positive', 'bad', 'questionable', 'neutral'],
        ).exclude(
            media_type='bill',
        ).values_list('pk', flat=True)
    )
    for epk in evidence_pks:
        urls.append(f'  <url><loc>{base}/e/{epk}/</loc><changefreq>monthly</changefreq><priority>0.4</priority></url>')

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += '\n'.join(urls)
    xml += '\n</urlset>'
    return HttpResponse(xml, content_type='application/xml')


@cache_page(86400)
def sitemap_officials_xml(request, chunk):
    """Sub-sitemap for official detail pages, chunked at 50K each."""
    from django.http import HttpResponse
    base = 'https://civic-mirror.com'
    offset = (chunk - 1) * SITEMAP_CHUNK
    pks = (
        Official.objects.order_by('pk')
        .values_list('pk', flat=True)[offset:offset + SITEMAP_CHUNK]
    )
    urls = []
    for pk in pks:
        urls.append(f'  <url><loc>{base}/official/{pk}/</loc><changefreq>weekly</changefreq><priority>0.5</priority></url>')
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += '\n'.join(urls)
    xml += '\n</urlset>'
    return HttpResponse(xml, content_type='application/xml')


@cache_for_anonymous(7200)  # 2 hours
def home(request):
    """State grid — 50 tiles + DC with official counts and evidence counts."""
    state_counts = (
        Official.objects
        .filter(district__isnull=False)
        .values('district__state')
        .annotate(count=Count('id'))
        .order_by('district__state')
    )
    counts_map = {row['district__state']: row['count'] for row in state_counts}

    # Count total seats (districts) per state
    seat_counts = (
        District.objects
        .values('state')
        .annotate(count=Count('id'))
        .order_by('state')
    )
    seats_map = {row['state']: row['count'] for row in seat_counts}

    evidence_counts = (
        MediaItemOfficial.objects
        .filter(official__district__isnull=False)
        .values('official__district__state')
        .annotate(count=Count('media_item', distinct=True))
        .order_by('official__district__state')
    )
    evidence_map = {row['official__district__state']: row['count'] for row in evidence_counts}

    states = []
    for code in sorted(US_STATES.keys()):
        states.append({
            'code': code,
            'name': US_STATES[code],
            'officials': counts_map.get(code, 0),
            'seats': seats_map.get(code, 0),
            'evidence': evidence_map.get(code, 0),
        })

    total_officials = Official.objects.count()
    total_seats = District.objects.count()
    total_evidence = MediaItem.objects.count()

    featured_video_embed = ''
    try:
        from .models import SiteConfig
        config = SiteConfig.get()
        featured_video_embed = config.embed_html()
    except Exception:
        pass

    return render(request, 'core/home.html', {
        'states': states,
        'total_officials': total_officials,
        'total_seats': total_seats,
        'total_evidence': total_evidence,
        'featured_video_embed': featured_video_embed,
    })


@ensure_csrf_cookie
@cache_for_anonymous(7200)  # 2 hours
def state_view(request, state_code):
    """Single-surface state page — lightweight header only. Rows load via AJAX."""
    state_code = state_code.upper()
    state_name = US_STATES.get(state_code, state_code)

    # Group counts only — no row building (rows loaded on demand via /api/state-rows/)
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT o.level,
                   COUNT(DISTINCT off.id) AS filled,
                   COUNT(DISTINCT CASE WHEN off.id IS NULL THEN d.id END) AS vacant
            FROM core_district d
            JOIN core_office o ON o.id = d.office_id
            LEFT JOIN core_official off ON off.district_id = d.id
            WHERE d.state = %s
            GROUP BY o.level
        """, [state_code])
        level_counts = {row[0]: {'filled': row[1], 'vacant': row[2]} for row in cursor.fetchall()}

    # But filled count should be actual official count (districts can have multiple)
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT o.level, COUNT(off.id)
            FROM core_official off
            JOIN core_district d ON d.id = off.district_id
            JOIN core_office o ON o.id = d.office_id
            WHERE d.state = %s
            GROUP BY o.level
        """, [state_code])
        official_counts = {row[0]: row[1] for row in cursor.fetchall()}

    sorted_groups = []
    filled = 0
    vacant = 0
    for level in LEVEL_ORDER:
        if level in level_counts:
            lc = level_counts[level]
            f = official_counts.get(level, 0)
            v = lc['vacant']
            total = f + v
            filled += f
            vacant += v
            sorted_groups.append({
                'level': level,
                'label': level.title(),
                'color': LEVEL_COLORS.get(level, '#7eb8f7'),
                'total': total,
                'filled': f,
                'vacant': v,
            })

    total = filled + vacant

    # Pending count (staff only)
    pending_count = 0
    if request.user.is_authenticated and request.user.is_staff:
        pending_count = MediaItem.objects.filter(
            status='pending',
            mediaitemofficial__official__district__state=state_code
        ).count()

    # Total evidence for this state
    total_evidence = MediaItemOfficial.objects.filter(
        official__district__state=state_code,
        media_item__status='approved',
    ).values('media_item').distinct().count()

    reps = (
        Official.objects
        .filter(district__state=state_code, status='current',
                office__level__in=['state', 'federal'])
        .exclude(email='')
        .select_related('office')
        .order_by('office__level', 'last_name')
    )
    reps_list = [
        {'pk': o.pk, 'name': f"{o.first_name} {o.last_name}", 'email': o.email,
         'office': o.office.name if o.office else ''}
        for o in reps
    ]

    from .models import StateVideo, ContentCreator
    state_videos = list(StateVideo.objects.filter(state=state_code).order_by('position'))
    state_creators = list(ContentCreator.objects.filter(state=state_code, is_active=True, official__isnull=True))

    # User's verdict view preference
    verdict_view = 'editorial'
    if request.user.is_authenticated:
        try:
            verdict_view = request.user.profile.verdict_view
        except Exception:
            pass

    return render(request, 'core/state.html', {
        'state_code': state_code,
        'state_name': state_name,
        'counties': get_counties_for_state(state_code),
        'groups': sorted_groups,
        'total': total,
        'filled': filled,
        'vacant': vacant,
        'total_officials': Official.objects.count(),
        'total_evidence': total_evidence,
        'pending_count': pending_count,
        'reps_json': json.dumps(reps_list),
        'editor_level': _get_editor_level(request.user),
        'verdict_view': verdict_view,
        'state_videos': state_videos,
        'state_creators': state_creators,
    })


@ensure_csrf_cookie
@cache_for_anonymous(7200)  # 2 hours
def county_view(request, state_code, county_name):
    """County page — officials in one county, grouped by level."""
    state_code = state_code.upper()
    state_name = US_STATES.get(state_code, state_code)

    # Match districts where county field contains this county name
    # (handles exact match AND comma-separated multi-county fields)
    county_match = (
        Q(county__iexact=county_name) |
        Q(county__startswith=f'{county_name},') |
        Q(county__endswith=f',{county_name}') |
        Q(county__contains=f',{county_name},')
    )
    # Statewide offices (empty county) shown on every county page,
    # but not district-based offices like State Rep/Senator/US Rep
    DISTRICT_BASED = ['State Representative', 'State Senator', 'U.S. Representative',
                      'Delegate', 'Assemblymember']
    statewide_q = Q(county__in=['', 'Statewide'], office__level__in=['state', 'federal', 'judicial'])
    for name in DISTRICT_BASED:
        statewide_q = statewide_q & ~Q(office__name=name)

    districts = (
        District.objects
        .filter(state=state_code)
        .filter(county_match | statewide_q)
        .select_related('office')
        .prefetch_related(
            Prefetch('officials', queryset=Official.objects.select_related('candidate_for')
                .exclude(status='candidate', candidate_status__in=['pending', 'rejected'])
                .order_by(
                Case(
                    When(status='current', then=0),
                    When(status='candidate', then=1),
                    When(status='former', then=2),
                    When(status='deceased', then=3),
                    default=4,
                    output_field=IntegerField(),
                ),
                'last_name',
            ))
        )
        .order_by('office__level', 'office__name', 'name')
    )

    # Verdict breakdown counts per official (approved evidence excl. socials + bills)
    # Bills have their own tab; judicial also excludes rulings
    verdict_qs = (
        MediaItemOfficial.objects
        .filter(
            official__district__in=districts,
            media_item__status='approved',
        )
        .exclude(media_item__verdict='unrated')
        .exclude(media_item__media_type='social')
        .exclude(media_item__media_type='bill')
        .exclude(media_item__media_type='court_opinion', official__office__level='judicial')
        .values('official_id')
        .annotate(
            ev_total=Count('media_item', distinct=True),
            bad_count=Count(Case(When(media_item__verdict='bad', then=1))),
            q_count=Count(Case(When(media_item__verdict='questionable', then=1))),
            good_count=Count(Case(When(media_item__verdict='positive', then=1))),
            neutral_count=Count(Case(When(media_item__verdict='neutral', then=1))),
        )
    )
    verdict_map = {}
    for row in verdict_qs:
        verdict_map[row['official_id']] = {
            'ev_total': row['ev_total'],
            'bad_count': row['bad_count'],
            'q_count': row['q_count'],
            'good_count': row['good_count'],
            'neutral_count': row['neutral_count'],
        }

    # Factoids + budget loaded on demand via /api/factoids/<pk>/ (AJAX)
    factoids_map = {}
    budget_map = {}

    LEVEL_ORDER = ['township', 'municipal', 'school', 'county', 'judicial', 'state', 'federal', 'special']
    LEVEL_COLORS = {
        'federal': '#c0392b', 'state': '#b85c5c', 'judicial': '#d4a843',
        'county': '#4a9e8a', 'municipal': '#5b8dd9', 'township': '#9b8dd9',
        'school': '#c4873a', 'special': '#7eb8f7',
    }

    # Reuse OFFICE_POWER from state_view — import it as module-level would be cleaner
    # but keeping it inline to match existing pattern
    OFFICE_POWER = {
        'U.S. Senator': 100, 'U.S. Representative': 90,
        'Governor': 100, 'Attorney General': 95, 'Secretary of State': 90,
        'State Senator': 80, 'State Representative': 70,
        'Township Trustee': 50, 'Township Supervisor': 50,
        'Township Board Member': 44, 'Township Board Member 1': 44,
        'Township Board Member 2': 43, 'Township Board Member 3': 42,
        'Township Clerk': 40,
        'City Mayor': 50, 'Mayor': 50, 'Town Council Member': 44,
        'City Council Member': 44, 'City Clerk': 35, 'City Clerk-Treasurer': 35,
        'Town Clerk-Treasurer': 35,
        'School Board Member': 50,
        'Commissioner District 1': 48, 'Commissioner District 2': 47, 'Commissioner District 3': 46,
        'County Sheriff': 40, 'Prosecuting Attorney': 37,
        'County Clerk': 34, 'County Auditor': 32, 'County Assessor': 31,
        'County Treasurer': 33, 'County Recorder': 30, 'County Coroner': 29,
        'County Surveyor': 28,
        'County Council At-Large 1': 25, 'County Council At-Large 2': 24, 'County Council At-Large 3': 23,
        'County Council District 1': 22, 'County Council District 2': 21,
        'County Council District 3': 20, 'County Council District 4': 19,
        'Indiana Supreme Court Justice': 55, 'Indiana Court of Appeals Judge': 50,
        'Circuit Court Judge': 45, 'Superior Court Judge': 44, 'Probate Judge': 43,
    }

    import re

    def _extract_jurisdiction(district):
        """Extract jurisdiction/municipality name for sub-county sorting.

        Only meaningful for municipal, township, and school levels.
        For county/state/federal/judicial, returns '' so they sort by
        office power as before.

        Priority:
        1. district.municipality if populated
        2. Parse from district name patterns
        3. Empty string (countywide, statewide, etc.)
        """
        level = district.office.level if district.office else ''
        # County-wide, statewide, federal, judicial — no sub-jurisdiction needed
        if level in ('county', 'state', 'federal', 'judicial', 'special'):
            return ''

        # 1. Use municipality field if populated
        if district.municipality:
            return district.municipality.strip()

        dname = district.name or ''
        oname = district.office.name if district.office else ''

        # Strip trailing state code like " (IN)"
        clean = re.sub(r'\s*\([A-Z]{2}\)\s*$', '', dname).strip()

        # 2. If name has em-dash, extract jurisdiction from after-dash portion
        if '\u2014' in clean:
            after_dash = clean.split('\u2014', 1)[1].strip()

            # For school corps (check before township — some school names contain "Township")
            # "Monroe County Community School Corporation District 1"
            school_match = re.match(r'^(.+?(?:School\s+(?:Corp(?:oration)?|District|Board)))', after_dash, re.IGNORECASE)
            if school_match:
                return school_match.group(1).strip()

            # For townships: "Bean Blossom Township Board Member 1" -> "Bean Blossom"
            twp_match = re.match(r'^(.+?)\s+Township\b', after_dash)
            if twp_match:
                return twp_match.group(1).strip()

            # For municipal: "Beech Grove City Council Seat 1" -> "Beech Grove"
            # Strip known office-type keywords to find the place name prefix
            muni_match = re.match(
                r'^(.+?)\s+(?:City|Town|Village|Borough)\s+'
                r'(?:Council|Clerk|Mayor|Treasurer|Clerk-Treasurer|President|Board|Marshal|Judge)',
                after_dash, re.IGNORECASE
            )
            if muni_match:
                return muni_match.group(1).strip()

            # Fallback: use the before-dash text if it's not just a county name
            before_dash = clean.split('\u2014', 1)[0].strip()
            county_stripped = re.sub(r'^[A-Za-z\s]+County\s*$', '', before_dash).strip()
            if county_stripped:
                return county_stripped

            return ''

        # 3. No em-dash: try "CityName OfficeName" pattern
        # e.g. "Beech Grove Mayor" -> "Beech Grove"
        if oname and clean.endswith(oname):
            prefix = clean[:-len(oname)].strip()
            prefix = re.sub(r'^[A-Za-z\s]+County\s+', '', prefix).strip()
            if prefix:
                return prefix

        # Try stripping office name from anywhere
        if oname:
            prefix = clean.replace(oname, '').strip(' ,')
            prefix = re.sub(r'^[A-Za-z\s]+County\s*', '', prefix).strip()
            prefix = re.sub(r'\s*(District|Dist|Seat|Ward|At-Large)\s*\d*\s*$', '', prefix, flags=re.IGNORECASE).strip()
            if prefix and len(prefix) > 1:
                return prefix

        return ''

    groups = {}
    filled = 0
    vacant = 0

    for district in districts:
        level = district.office.level if district.office else 'other'
        office_name = district.office.name if district.office else 'Unknown'

        # Extract jurisdiction for sub-level grouping
        jurisdiction = _extract_jurisdiction(district)

        # Build display label from district name
        raw = re.sub(r'\s*\([A-Z]{2}\)\s*$', '', district.name).strip()
        raw = re.sub(r'^[^—]+—\s*', '', raw).strip() if '—' in raw else raw
        if raw and raw != office_name and len(raw) > len(office_name):
            display_label = raw
        else:
            dist_match = re.search(r'(District|Class|Seat|Ward|Division|Place|Position|Pct)\s*(\d+\w*)', district.name, re.IGNORECASE)
            if dist_match:
                display_label = f"{office_name} — {dist_match.group(1)} {dist_match.group(2)}"
            else:
                display_label = office_name

        if level not in groups:
            groups[level] = {
                'level': level,
                'label': level.title(),
                'color': LEVEL_COLORS.get(level, '#7eb8f7'),
                'rows': [],
                'filled': 0,
                'vacant': 0,
            }

        # Office description for tooltip — use new county-specific descriptions
        office_desc = ''
        if district.office:
            from .office_descriptions import get_office_description
            from .office_definitions import OFFICE_DEFINITIONS
            county_for_desc = county_name if county_name else (district.county or '')
            state_for_desc = US_STATES.get(state_code, state_code)
            office_desc = get_office_description(office_name, county_for_desc, state_for_desc)
            if not office_desc:
                defn = OFFICE_DEFINITIONS.get(office_name, {})
                office_desc = defn.get('description', '') or district.office.description or ''

        row = {
            'district': district,
            'official': None,
            'office_name': display_label,
            'office_description': office_desc,
            'jurisdiction': jurisdiction,
            'ev_total': 0,
            'bad_count': 0,
            'q_count': 0,
            'good_count': 0,
            'neutral_count': 0,
            'factoids': '[]',
            'budget_text': '',
            'office_power': OFFICE_POWER.get(office_name, 0),
            'vacancy_hint': district.vacancy_hint if district.vacancy_hint else '',
        }

        officials_list = list(district.officials.all())
        if officials_list:
            for official in officials_list:
                r = dict(row)
                r['official'] = official
                v = verdict_map.get(official.pk, {})
                r['ev_total'] = v.get('ev_total', 0)
                r['bad_count'] = v.get('bad_count', 0)
                r['q_count'] = v.get('q_count', 0)
                r['good_count'] = v.get('good_count', 0)
                r['neutral_count'] = v.get('neutral_count', 0)
                r['factoids'] = factoids_map.get(official.pk, '[]')
                r['budget_text'] = budget_map.get(district.pk, '')
                groups[level]['rows'].append(r)
                if official.status != 'candidate':
                    filled += 1
                    groups[level]['filled'] += 1
        else:
            row['budget_text'] = budget_map.get(district.pk, '')
            groups[level]['rows'].append(row)
            vacant += 1
            groups[level]['vacant'] += 1

    # Sort rows: jurisdiction first (so all Beech Grove together, all Center Township together),
    # then by power ranking within jurisdiction, then office name, then last name
    for level, g in groups.items():
        def _county_sort_key(r):
            o = r['official']
            is_cand = o and o.status == 'candidate' and o.candidate_for_id
            sort_name = o.candidate_for.last_name if (is_cand and o.candidate_for) else (o.last_name if o else 'zzz')
            cand_order = 1 if is_cand else 0
            return (r['jurisdiction'].lower(), -r['office_power'], r['office_name'], sort_name, cand_order)
        g['rows'].sort(key=_county_sort_key)

    sorted_groups = []
    for level in LEVEL_ORDER:
        if level in groups:
            g = groups[level]
            g['total'] = len(g['rows'])
            sorted_groups.append(g)

    total = filled + vacant

    # Substep 4: context vars for Phase 3+ features
    pending_count = 0
    if request.user.is_authenticated and request.user.is_staff:
        pending_count = MediaItem.objects.filter(status='pending').count()

    reps = (
        Official.objects
        .filter(district__state=state_code, status='current',
                district__in=districts, office__level__in=['state', 'federal'])
        .exclude(email='')
        .select_related('office')
        .order_by('office__level', 'last_name')
    )
    reps_list = [
        {'pk': o.pk, 'name': f"{o.first_name} {o.last_name}", 'email': o.email,
         'office': o.office.name if o.office else ''}
        for o in reps
    ]

    # User's verdict view preference
    verdict_view = 'editorial'
    if request.user.is_authenticated:
        try:
            verdict_view = request.user.profile.verdict_view
        except Exception:
            pass

    # County videos for VideoObject structured data
    county_vids = CountyVideo.objects.filter(
        state=state_code, county__iexact=county_name, status='approved',
    ).exclude(youtube_id='').values_list('youtube_id', flat=True)[:5]

    return render(request, 'core/county.html', {
        'state_code': state_code,
        'state_name': state_name,
        'county_name': county_name.title(),
        'selected_county': county_name.title(),
        'counties': get_counties_for_state(state_code),
        'groups': sorted_groups,
        'total': total,
        'filled': filled,
        'vacant': vacant,
        'total_evidence': sum(v['ev_total'] for v in verdict_map.values()),
        'issues': Issue.objects.filter(curated=True).order_by('sort_order', 'name'),
        'pending_count': pending_count,
        'reps_json': json.dumps(reps_list),
        'google_places_key': settings.GOOGLE_PLACES_KEY,
        'editor_level': _get_editor_level(request.user),
        'verdict_view': verdict_view,
        'county_youtube_ids': list(county_vids),
    })


@cache_for_anonymous(7200)  # 2 hours
def official_detail(request, pk):
    """Profile page + evidence feed for a single official."""
    official = get_object_or_404(
        Official.objects.select_related('office', 'district'), pk=pk
    )

    # Primary evidence (where official is main subject), excluding socials
    primary_qs = MediaItem.objects.filter(
        mediaitemofficial__official=official,
        mediaitemofficial__is_primary=True,
        status='approved',
    ).exclude(media_type='social')
    pinned = primary_qs.filter(pin_order__gt=0).order_by('pin_order')
    unpinned = primary_qs.filter(pin_order=0).order_by('-created_at')

    # Social media screenshots (separate section)
    socials = MediaItem.objects.filter(
        mediaitemofficial__official=official,
        mediaitemofficial__is_primary=True,
        status='approved',
        media_type='social',
    ).order_by('-created_at')

    # Crossposts (where official is tagged but not primary)
    crossposts = MediaItem.objects.filter(
        mediaitemofficial__official=official,
        mediaitemofficial__is_primary=False,
        status='approved',
    ).order_by('-created_at')

    # Tagged issues
    issues = Issue.objects.filter(
        media_items__mediaitemofficial__official=official,
        media_items__mediaitemofficial__is_primary=True,
        media_items__status='approved',
    ).distinct()

    # Committee memberships
    memberships = CommitteeMembership.objects.filter(
        official=official,
    ).select_related('committee')

    # Verdict counts (approved evidence excl. socials + bills; judicial also excludes rulings)
    _ev_qs = (
        MediaItemOfficial.objects
        .filter(official=official, media_item__status='approved')
        .exclude(media_item__verdict='unrated')
        .exclude(media_item__media_type='social')
        .exclude(media_item__media_type='bill')
    )
    if official.office and official.office.level == 'judicial':
        _ev_qs = _ev_qs.exclude(media_item__media_type='court_opinion')
    verdict_counts = (
        _ev_qs
        .aggregate(
            ev_total=Count('media_item', distinct=True),
            bad_count=Count(Case(When(media_item__verdict='bad', then=1))),
            q_count=Count(Case(When(media_item__verdict='questionable', then=1))),
            good_count=Count(Case(When(media_item__verdict='positive', then=1))),
            neutral_count=Count(Case(When(media_item__verdict='neutral', then=1))),
        )
    )

    sc = official.district.state if official.district else ''
    raw_county = official.district.county if official.district else ''
    county = raw_county.split(',')[0].strip() if raw_county else ''
    record_count = pinned.count() + unpinned.count()

    # Official answers (verified responses to AMA questions)
    official_answers = OfficialResponse.objects.filter(
        official=official, status='verified',
    ).select_related('question').order_by('-response_date', '-created_at')
    official_answers_count = official_answers.count()

    return render(request, 'core/official_detail.html', {
        'official': official,
        'pinned': pinned,
        'unpinned': unpinned,
        'socials': socials,
        'crossposts': crossposts,
        'issues': issues,
        'memberships': memberships,
        'verdict_counts': verdict_counts,
        'record_count': record_count,
        'state_code': sc,
        'state_name': US_STATES.get(sc, '') if sc else '',
        'county': county,
        'official_answers': official_answers,
        'official_answers_count': official_answers_count,
    })


@cache_for_anonymous(3600)  # 1 hour
def evidence_detail(request, pk):
    """Shareable detail page for a single approved evidence item."""
    import re as _re
    item = get_object_or_404(
        MediaItem.objects.prefetch_related(
            'issues',
            'mediaitemofficial_set__official__office',
            'mediaitemofficial_set__official__district',
        ),
        pk=pk, status='approved',
    )

    # Tagged officials with roles
    links = item.mediaitemofficial_set.select_related('official__office', 'official__district').all()
    primary_official = None
    tagged_officials = []
    for link in links:
        o = link.official
        entry = {
            'official': o,
            'role': link.get_role_display(),
            'is_primary': link.is_primary,
        }
        tagged_officials.append(entry)
        if link.is_primary and not primary_official:
            primary_official = o

    issues = item.issues.all()

    # Compute embed URL for crawlers
    embed_url = ''
    embed_type = ''
    ext = item.external_url or ''
    if item.media_type == 'youtube' or 'youtube.com' in ext or 'youtu.be' in ext:
        yt_match = _re.search(r'(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})', ext)
        if yt_match:
            embed_url = f'https://www.youtube.com/embed/{yt_match.group(1)}'
            embed_type = 'youtube'
    elif 'facebook.com' in ext and ('/reel' in ext or '/video' in ext):
        embed_url = f'https://www.facebook.com/plugins/video.php?href={urllib.parse.quote(ext, safe="")}&show_text=false'
        embed_type = 'facebook_reel' if '/reel' in ext else 'facebook'
    elif 'tiktok.com' in ext:
        tk_match = _re.search(r'/video/(\d+)', ext)
        if tk_match:
            embed_url = f'https://www.tiktok.com/embed/v2/{tk_match.group(1)}'
            embed_type = 'tiktok'
    elif 'instagram.com' in ext:
        clean = ext.split('?')[0].rstrip('/')
        embed_url = f'{clean}/embed'
        embed_type = 'instagram'

    # OG description
    og_parts = []
    if primary_official:
        og_parts.append(f'{primary_official.first_name} {primary_official.last_name}')
        if primary_official.office:
            og_parts.append(primary_official.office.name)
    preview = item.content_text[:200] if item.content_text else item.title[:200]
    og_desc = ' — '.join(og_parts) + '. ' + preview if og_parts else preview

    # Breadcrumb context
    state_code = ''
    state_name = ''
    county = ''
    if primary_official and primary_official.district:
        state_code = primary_official.district.state or ''
        state_name = US_STATES.get(state_code, '') if state_code else ''
        raw_county = primary_official.district.county or ''
        county = raw_county.split(',')[0].strip() if raw_county else ''

    return render(request, 'core/evidence_detail.html', {
        'item': item,
        'primary_official': primary_official,
        'tagged_officials': tagged_officials,
        'issues': issues,
        'embed_url': embed_url,
        'embed_type': embed_type,
        'og_desc': og_desc,
        'state_code': state_code,
        'state_name': state_name,
        'county': county,
    })


@ratelimit(key='ip', rate='200/h', method='GET', block=True)
def official_json(request, pk):
    """JSON profile for an official — used by the evidence panel."""
    official = get_object_or_404(
        Official.objects.select_related('office', 'district'), pk=pk
    )
    return JsonResponse({
        'id': official.pk,
        'first_name': official.first_name,
        'last_name': official.last_name,
        'middle_name': official.middle_name,
        'suffix': official.suffix,
        'party': official.party,
        'party_display': official.get_party_display(),
        'office': official.office.name if official.office else '',
        'district': official.district.name if official.district else '',
        'state': official.district.state if official.district else '',
        'phone': official.phone,
        'email': official.email,
        'website': official.website,
        'photo': official.photo.url if official.photo else '',
        'office_address': official.office_address,
        'committees': [
            {
                'name': m.committee.name,
                'chamber': m.committee.get_chamber_display(),
                'role': m.get_role_display(),
            }
            for m in CommitteeMembership.objects.filter(official=official).select_related('committee')
        ],
    })


@cache_page(120)  # 2 min — search results
def search_officials(request):
    """JSON typeahead — search officials, counties, bills, and issues."""
    import re as _re
    q = request.GET.get('q', '').strip()
    state = request.GET.get('state', '').strip().upper()

    if len(q) < 2:
        return JsonResponse({'results': [], 'counties': [], 'bills': [], 'issues': []})

    # County matches — strip "county" from query so "owen county" matches "Owen"
    from core.models import District
    counties = []
    q_for_county = _re.sub(r'\bcounty\b', '', q, flags=_re.IGNORECASE).strip()
    if q_for_county and len(q_for_county) >= 2:
        if state:
            all_counties = get_counties_for_state(state)
            counties = [
                {'name': c, 'state': state}
                for c in all_counties
                if q_for_county.lower() in c.lower()
            ][:10]
        else:
            county_rows = (
                District.objects.filter(county__icontains=q_for_county)
                .exclude(county='')
                .values('county', 'state').distinct()[:10]
            )
            counties = [{'name': r['county'], 'state': r['state']} for r in county_rows]

        # City/place → county lookup (searches district names and municipalities)
        if len(counties) < 10:
            seen = {(c['name'].lower(), c['state']) for c in counties}
            city_matches = (
                District.objects.filter(
                    Q(name__icontains=q_for_county) | Q(municipality__icontains=q_for_county)
                )
                .exclude(county='')
                .values('county', 'state', 'name', 'municipality').distinct()[:20]
            )
            for r in city_matches:
                key = (r['county'].lower(), r['state'])
                if key not in seen:
                    seen.add(key)
                    # Show city name for context
                    city = r['municipality'] or r['name'].split('—')[0].split('(')[0].strip()
                    counties.append({
                        'name': r['county'],
                        'state': r['state'],
                        'city': city,
                    })
                    if len(counties) >= 10:
                        break

    # Official matches — multi-term AND search across first/last/office
    qs = Official.objects.select_related('office', 'district')
    if state:
        qs = qs.filter(district__state=state)

    terms = [t.strip() for t in _re.split(r'[,\s]+', q) if t.strip()]
    for term in terms:
        qs = qs.filter(
            Q(first_name__icontains=term) |
            Q(last_name__icontains=term) |
            Q(office__name__icontains=term)
        )

    results = []
    for o in qs[:20]:
        results.append({
            'pk': o.pk,
            'name': f"{o.first_name} {o.last_name}",
            'office': o.office.name if o.office else '',
            'state': o.district.state if o.district else '',
            'district': o.district.county if o.district else '',
            'level': o.office.level if o.office else '',
            'party': o.get_party_display(),
        })

    # Bill search — match bill number or title
    bills_results = []
    if len(q) >= 2:
        q_compact = _re.sub(r'\s+', '', q)
        # Bill search: full phrase in title or content, word-based in title only
        bill_word_q = Q(title__icontains=q) | Q(content_text__icontains=q) | Q(bill_id__icontains=q) | Q(bill_id__icontains=q_compact)
        words = q.split()
        if len(words) > 1:
            # Each word must appear in title (with plural tolerance)
            word_filter = Q()
            for word in words:
                if len(word) < 2:
                    continue
                wq = Q(title__icontains=word)
                if word.endswith('s') and len(word) > 3:
                    wq |= Q(title__icontains=word[:-1])
                word_filter &= wq
            bill_word_q |= word_filter
        bill_qs = MediaItem.objects.filter(
            media_type='bill', status='approved',
        ).filter(bill_word_q).distinct()
        if state:
            bill_qs = bill_qs.filter(
                mediaitemofficial__official__district__state=state
            ).distinct()
        bill_qs = bill_qs.prefetch_related(
            'mediaitemofficial_set__official__office',
            'mediaitemofficial_set__official__district',
        )[:8]
        for bill in bill_qs:
            sponsor_link = bill.mediaitemofficial_set.filter(role='sponsor').select_related(
                'official__office', 'official__district').first()
            if not sponsor_link:
                sponsor_link = bill.mediaitemofficial_set.filter(is_primary=True).select_related(
                    'official__office', 'official__district').first()
            sponsor = sponsor_link.official if sponsor_link else None
            bills_results.append({
                'pk': bill.pk,
                'title': bill.title[:120],
                'bill_id': bill.bill_id,
                'number': _extract_bill_number(bill),
                'verdict': bill.verdict,
                'sponsor_name': f'{sponsor.first_name} {sponsor.last_name}'.strip() if sponsor else '',
                'sponsor_pk': sponsor.pk if sponsor else None,
                'sponsor_office': sponsor.office.name if sponsor and sponsor.office else '',
                'sponsor_county': sponsor.district.county if sponsor and sponsor.district else '',
                'sponsor_state': sponsor.district.state if sponsor and sponsor.district else '',
            })

    # Issue search — match each word in name or description, with plural tolerance
    issues_results = []
    if len(q) >= 2:
        words = q.split()
        issue_qs = Issue.objects.all()
        for word in words:
            if len(word) < 2:
                continue
            word_q = Q(name__icontains=word) | Q(description__icontains=word)
            if word.endswith('s') and len(word) > 3:
                word_q |= Q(name__icontains=word[:-1]) | Q(description__icontains=word[:-1])
            if word.endswith('es') and len(word) > 4:
                word_q |= Q(name__icontains=word[:-2]) | Q(description__icontains=word[:-2])
            issue_qs = issue_qs.filter(word_q)
        issues_results = [{'id': i.pk, 'name': i.name} for i in issue_qs[:5]]

    return JsonResponse({
        'results': results,
        'counties': counties,
        'bills': bills_results,
        'issues': issues_results,
    })


@editor_required(1)
@require_POST
def tag_official(request, pk):
    """Tag another official on an existing MediaItem (crosspost)."""
    item = get_object_or_404(MediaItem, pk=pk)
    official_id = request.POST.get('official_id', '').strip()
    if not official_id:
        return JsonResponse({'error': 'No official specified.'}, status=400)
    official = get_object_or_404(Official, pk=official_id)
    _, created = MediaItemOfficial.objects.get_or_create(
        media_item=item, official=official,
        defaults={'is_primary': False, 'role': 'crosspost'},
    )
    if not created:
        return JsonResponse({'error': 'Already tagged.'}, status=400)
    return JsonResponse({
        'success': True,
        'name': f'{official.first_name} {official.last_name}',
    })


@ratelimit(key='ip', rate='200/h', method='GET', block=True)
def evidence_list(request, pk):
    """JSON evidence list for an official. Pinned first, then newest."""
    official = get_object_or_404(Official, pk=pk)
    links = (
        MediaItemOfficial.objects
        .filter(official=official, media_item__status='approved')
        .exclude(media_item__verdict='unrated')
        .exclude(media_item__media_type='bill')
        .select_related('media_item')
    )
    # Judicial officials: also exclude rulings from evidence feed
    if official.office and official.office.level == 'judicial':
        links = links.exclude(media_item__media_type='court_opinion')
    links = links.order_by('media_item__pin_order', '-media_item__created_at')[:50]
    # Build is_primary map
    item_primary = {}
    item_ids = []
    for link in links:
        item_primary[link.media_item_id] = link.is_primary
        item_ids.append(link.media_item_id)

    # Get primary official names for crossposts
    crosspost_names = {}
    crosspost_ids = [mid for mid, is_p in item_primary.items() if not is_p]
    if crosspost_ids:
        primary_links = (
            MediaItemOfficial.objects
            .filter(media_item_id__in=crosspost_ids, is_primary=True)
            .select_related('official')
        )
        for pl in primary_links:
            crosspost_names[pl.media_item_id] = f'{pl.official.first_name} {pl.official.last_name}'

    # Prefetch issue IDs for all items
    from .models import MediaItem as _MI
    issue_map = {}
    for mi in _MI.objects.filter(pk__in=item_ids).prefetch_related('issues'):
        issue_map[mi.pk] = [i.pk for i in mi.issues.all()]

    # User's personal verdicts (single query, max 50 rows)
    my_verdict_map = {}
    if request.user.is_authenticated and item_ids:
        for uv in UserVerdict.objects.filter(user=request.user, media_item_id__in=item_ids):
            my_verdict_map[uv.media_item_id] = uv.verdict

    data = []
    for link in links:
        item = link.media_item
        is_crosspost = not item_primary.get(item.pk, True)
        ct = item.content_text or ''
        data.append({
            'id': item.pk,
            'type': item.media_type,
            'type_display': item.get_media_type_display(),
            'title': item.title,
            'content_text': ct,
            'external_url': item.external_url,
            'source_url': item.source_url,
            'file': item.file.url if item.file else '',
            'status': item.status,
            'verdict': item.verdict,
            'my_verdict': my_verdict_map.get(item.pk),
            'source_name': item.source_name,
            'pin_order': item.pin_order,
            'is_crosspost': is_crosspost,
            'primary_official_name': crosspost_names.get(item.pk, ''),
            'created_at': item.created_at.isoformat(),
            'issue_ids': issue_map.get(item.pk, []),
        })
    return JsonResponse({'evidence': data})


@editor_required(2)
@require_POST
def delete_evidence(request, pk):
    """Delete a MediaItem evidence record."""
    item = MediaItem.objects.filter(pk=pk).first()
    if not item:
        return JsonResponse({'error': 'Not found.'}, status=404)
    item.delete()
    return JsonResponse({'success': True})


@ratelimit(key='ip', rate='200/h', method='GET', block=True)
def bills_list(request, pk):
    """JSON list of bill-type MediaItems for an official (including unrated)."""
    official = get_object_or_404(Official, pk=pk)
    # Judges don't sponsor bills — hide unless specifically tagged
    if official.office and official.office.level == 'judicial':
        return JsonResponse({'bills': []})
    links = (
        MediaItemOfficial.objects
        .filter(official=official, media_item__media_type='bill')
        .select_related('media_item')
        .order_by('-media_item__created_at')[:100]
    )
    data = []
    for link in links:
        item = link.media_item
        data.append({
            'id': item.pk,
            'title': item.title,
            'description': item.content_text or '',
            'summary': item.summary or '',
            'summary_liberal': item.summary_liberal or '',
            'summary_conservative': item.summary_conservative or '',
            'impact_line': item.impact_line or '',
            'is_summarized': item.is_summarized,
            'external_url': item.external_url or item.source_url or '',
            'verdict': item.verdict,
            'bill_id': item.bill_id or '',
            'bill_number': _extract_bill_number(item),
            'bill_stage': item.bill_stage or '',
            'bill_committee': item.bill_committee or '',
            'bill_chamber': item.bill_chamber or '',
            'bill_active': item.bill_active,
            'role': link.role or '',
            'created_at': item.created_at.isoformat(),
        })
    return JsonResponse({'bills': data})


def rulings_list(request, pk):
    """Return court opinion items for a judicial official as JSON."""
    official = get_object_or_404(Official, pk=pk)
    links = (
        MediaItemOfficial.objects
        .filter(official=official, media_item__media_type='court_opinion', media_item__status='approved')
        .select_related('media_item')
        .order_by('-media_item__created_at')
    )
    items = []
    for link in links:
        mi = link.media_item
        items.append({
            'pk': mi.pk,
            'title': mi.title,
            'content_text': mi.content_text or '',
            'source_url': mi.source_url or '',
            'verdict': mi.verdict,
            'created_at': mi.created_at.strftime('%b %d %Y'),
        })
    return JsonResponse({'items': items})


def opinion_text(request, pk):
    """Return full opinion text for a court opinion MediaItem."""
    import os
    item = get_object_or_404(MediaItem, pk=pk, media_type='court_opinion')
    txt_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            'court_opinion_texts', f'{pk}.txt')
    if os.path.exists(txt_path):
        with open(txt_path, 'r') as f:
            text = f.read()
    else:
        text = item.content_text or 'Full text not yet extracted.'
    return JsonResponse({'text': text})


def ballot_bills_page(request, pk):
    """GET /official/<pk>/ballot-bills/?page=N — paginated bills for ballot morph."""
    page = int(request.GET.get('page', 0))
    offset = page * 3
    links = MediaItemOfficial.objects.filter(
        official_id=pk, media_item__media_type='bill', media_item__status='approved',
    ).select_related('media_item').order_by('-media_item__created_at')
    total = links.count()
    page_links = links[offset:offset + 3]
    verdict_labels = {'positive': 'Good', 'bad': 'Bad', 'questionable': 'Questionable', 'neutral': 'Neutral'}
    bills = []
    for bl in page_links:
        b = bl.media_item
        raw = (b.content_text or '').strip()
        if len(raw) > 300:
            cut = raw[:300]
            for end in ['. ', '! ', '? ']:
                idx = cut.rfind(end)
                if idx > 80:
                    cut = cut[:idx + 1]
                    break
            else:
                sp = cut.rfind(' ')
                cut = (cut[:sp] + '\u2026') if sp > 80 else (cut + '\u2026')
            raw = cut
        bills.append({
            'pk': b.pk, 'title': (b.title or '')[:120], 'summary': raw,
            'verdict': b.verdict, 'verdict_label': verdict_labels.get(b.verdict, ''),
        })
    return JsonResponse({'bills': bills, 'has_more': (offset + 3) < total, 'total': total, 'page': page})


def ballot_bill_text(request, pk):
    """GET /api/bill-text/<pk>/ — full bill text for ballot col 2."""
    item = get_object_or_404(MediaItem, pk=pk, media_type='bill')
    verdict_labels = {'positive': 'Good', 'bad': 'Bad', 'questionable': 'Questionable', 'neutral': 'Neutral'}
    return JsonResponse({
        'pk': item.pk, 'title': item.title or '', 'full_text': item.content_text or '',
        'verdict': item.verdict, 'verdict_label': verdict_labels.get(item.verdict, ''),
        'external_url': item.external_url or '',
    })


def _get_editor_level(user):
    """Return editor level: staff=99, authenticated=profile level, anon=0."""
    if not user.is_authenticated:
        return 0
    if user.is_staff:
        return 99
    try:
        return user.profile.editor_level
    except Exception:
        return 0

# Fields each editor level can apply directly (cumulative)
LEVEL_1_FIELDS = {'email', 'phone'}
LEVEL_2_FIELDS = LEVEL_1_FIELDS | {'party', 'website', 'facebook', 'twitter', 'instagram', 'youtube', 'office_address'}

def _can_direct_edit(editor_level, field_name):
    """Check if an editor level allows direct editing of a field."""
    if editor_level >= 99:  # staff
        return True
    if editor_level >= 2 and field_name in LEVEL_2_FIELDS:
        return True
    if editor_level >= 1 and field_name in LEVEL_1_FIELDS:
        return True
    return False

@ratelimit(key='user', rate='60/h', method='POST', block=True)
@login_required
@require_POST
def inline_edit(request, pk):
    """Inline cell edits. Staff: always apply. Editor levels: apply permitted fields. Logged-in users: pending queue."""
    official = get_object_or_404(Official, pk=pk)
    field_name = request.POST.get('field_name', '').strip()
    new_value = request.POST.get('new_value', '').strip()
    reason = request.POST.get('reason', '').strip()

    if field_name not in EDITABLE_FIELDS:
        return JsonResponse({'error': 'That field cannot be edited.'}, status=400)

    if not new_value and field_name not in CLEARABLE_FIELDS:
        return JsonResponse({'error': 'Value cannot be empty.'}, status=400)

    old_value = str(getattr(official, field_name, ''))
    editor_level = _get_editor_level(request.user)

    if _can_direct_edit(editor_level, field_name):
        flag = 'normal'
        if field_name in ['first_name', 'last_name']:
            new_first = new_value if field_name == 'first_name' else official.first_name
            new_last = new_value if field_name == 'last_name' else official.last_name
            if name_change_is_suspicious(official.first_name, official.last_name, new_first, new_last):
                flag = 'suspicious'

        setattr(official, field_name, new_value)
        official.save()

        ChangeLog.objects.create(
            official=official,
            changed_by=request.user,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            flag=flag,
        )
        return JsonResponse({'success': True, 'status': 'applied', 'value': new_value, 'flag': flag})
    else:
        OfficialEdit.objects.create(
            official=official,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            reason=reason,
            submitted_by=request.user if request.user.is_authenticated else None,
            status='pending',
        )
        return JsonResponse({'success': True, 'status': 'pending', 'value': new_value})


@staff_required
@ratelimit(key='ip', rate='20/h', block=True)
@require_POST
def fill_vacant(request, district_pk):
    """Create a new Official for a vacant seat. Staff only."""

    district = get_object_or_404(District, pk=district_pk)
    name_str = request.POST.get('name', '').strip()
    if not name_str:
        return JsonResponse({'error': 'Name is required.'}, status=400)

    # Parse name
    parts = name_str.split()
    known_suffixes = {'jr', 'jr.', 'sr', 'sr.', 'ii', 'iii', 'iv', 'v'}
    suffix = ''
    if len(parts) > 2 and parts[-1].lower() in known_suffixes:
        suffix = parts.pop()
    first = parts[0] if parts else ''
    last = parts[-1] if len(parts) > 1 else ''
    middle = ' '.join(parts[1:-1]) if len(parts) > 2 else ''

    if not first or not last:
        return JsonResponse({'error': 'Need first and last name.'}, status=400)

    official = Official.objects.create(
        district=district,
        office=district.office,
        first_name=first,
        last_name=last,
        middle_name=middle,
        suffix=suffix,
        status='current',
    )

    ChangeLog.objects.create(
        official=official,
        changed_by=request.user,
        field_name='_created',
        old_value='vacant',
        new_value=name_str,
    )

    return JsonResponse({
        'success': True,
        'pk': official.pk,
        'first_name': official.first_name,
        'last_name': official.last_name,
        'middle_name': official.middle_name,
        'suffix': official.suffix,
    })


ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
MAX_PHOTO_SIZE = 10 * 1024 * 1024  # 10MB

def _validate_image(file_data):
    """Verify file is actually an image using Pillow. Returns (ext, error)."""
    from PIL import Image
    import io
    try:
        img = Image.open(io.BytesIO(file_data) if isinstance(file_data, bytes) else file_data)
        img.verify()
        fmt = img.format.lower()
        ext_map = {'jpeg': 'jpg', 'png': 'png', 'gif': 'gif', 'webp': 'webp'}
        ext = ext_map.get(fmt)
        if not ext:
            return None, f'Unsupported image format: {fmt}'
        return ext, None
    except Exception:
        return None, 'File is not a valid image.'


@ratelimit(key='user', rate='30/h')
@editor_required(1)
@require_POST
def upload_photo(request, pk):
    """Photo upload — accepts file or remote URL."""
    official = get_object_or_404(Official, pk=pk)

    if request.FILES.get('photo'):
        file = request.FILES['photo']
        if file.size > MAX_PHOTO_SIZE:
            return JsonResponse({'error': 'Image too large (10MB max).'}, status=400)
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            return JsonResponse({'error': 'Only JPEG, PNG, GIF, or WebP images.'}, status=400)
        data = file.read()
        ext, err = _validate_image(data)
        if err:
            return JsonResponse({'error': err}, status=400)
        official.photo.save(f'{uuid.uuid4().hex}.{ext}', ContentFile(data), save=True)
        return JsonResponse({'success': True, 'url': official.photo.url})

    if request.POST.get('image_url'):
        url = request.POST['image_url'].strip()
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ('http', 'https'):
            return JsonResponse({'error': 'Only HTTP(S) URLs allowed.'}, status=400)
        hostname = parsed.hostname or ''
        # SSRF protection: block private/reserved IPs and cloud metadata
        if hostname.lower() in ('metadata.google.internal',):
            return JsonResponse({'error': 'Internal URLs not allowed.'}, status=400)
        try:
            ip = ipaddress.ip_address(hostname)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return JsonResponse({'error': 'Internal URLs not allowed.'}, status=400)
        except ValueError:
            # hostname is a domain name — resolve and check
            import socket
            try:
                resolved = socket.getaddrinfo(hostname, None)
                for family, _type, _proto, _canon, sockaddr in resolved:
                    ip = ipaddress.ip_address(sockaddr[0])
                    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                        return JsonResponse({'error': 'Internal URLs not allowed.'}, status=400)
            except socket.gaierror:
                return JsonResponse({'error': 'Could not resolve hostname.'}, status=400)
        try:
            resp = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10, stream=True)
            if len(resp.content) > MAX_PHOTO_SIZE:
                return JsonResponse({'error': 'Image too large (10MB max).'}, status=400)
            ext, err = _validate_image(resp.content)
            if err:
                return JsonResponse({'error': err}, status=400)
            official.photo.save(f'{uuid.uuid4().hex}.{ext}', ContentFile(resp.content), save=True)
            return JsonResponse({'success': True, 'url': official.photo.url})
        except requests.exceptions.Timeout:
            return JsonResponse({'error': 'Image fetch timed out.'}, status=400)
        except Exception as e:
            return JsonResponse({'error': 'Could not fetch image.'}, status=400)

    return JsonResponse({'error': 'No image provided.'}, status=400)


@editor_required(2)
@require_POST
def remove_photo(request, pk):
    """Remove an official's photo."""
    official = get_object_or_404(Official, pk=pk)
    if official.photo:
        official.photo.delete(save=True)
    return JsonResponse({'success': True})


@editor_required(1)
@require_POST
def evidence_verdict(request, pk):
    """Set verdict on any MediaItem (evidence)."""
    item = get_object_or_404(MediaItem, pk=pk)
    verdict = request.POST.get('verdict', '')
    if verdict not in ('positive', 'bad', 'questionable', 'neutral', 'unrated'):
        return JsonResponse({'error': 'Invalid verdict.'}, status=400)
    old_verdict = item.verdict
    item.verdict = verdict
    item.save(update_fields=['verdict'])
    primary = item.primary_official
    if primary:
        ChangeLog.objects.create(
            official=primary,
            changed_by=request.user if request.user.is_authenticated else None,
            field_name='evidence_verdict',
            old_value=old_verdict,
            new_value=verdict,
        )
    return JsonResponse({'success': True, 'verdict': verdict})


@ratelimit(key='user', rate='300/h', method='POST', block=True)
@login_required
@require_POST
def user_verdict(request, pk):
    """Set/update a logged-in user's personal verdict on an evidence item."""
    item = get_object_or_404(MediaItem, pk=pk)
    verdict = request.POST.get('verdict', '')
    if verdict not in ('positive', 'bad', 'questionable', 'neutral'):
        return JsonResponse({'error': 'Invalid verdict.'}, status=400)
    UserVerdict.objects.update_or_create(
        user=request.user, media_item=item,
        defaults={'verdict': verdict},
    )
    return JsonResponse({'success': True, 'verdict': verdict})


@ratelimit(key='user', rate='300/h', method='POST', block=True)
@login_required
@require_POST
def user_verdict_delete(request, pk):
    """Remove a user's personal verdict (un-rate)."""
    UserVerdict.objects.filter(user=request.user, media_item_id=pk).delete()
    return JsonResponse({'success': True})


def bill_verdict(request, pk):
    """Set verdict on a bill MediaItem."""
    item = get_object_or_404(MediaItem, pk=pk, media_type='bill')
    verdict = request.POST.get('verdict', '')
    if verdict not in ('positive', 'bad', 'questionable', 'neutral', 'unrated'):
        return JsonResponse({'error': 'Invalid verdict.'}, status=400)
    old_verdict = item.verdict
    item.verdict = verdict
    item.save()
    primary = item.primary_official
    if primary:
        ChangeLog.objects.create(
            official=primary,
            changed_by=request.user if request.user.is_authenticated else None,
            field_name='bill_verdict',
            old_value=old_verdict,
            new_value=verdict,
        )
    return JsonResponse({'success': True, 'verdict': verdict})


def _official_to_dict(off, role='', role_display='', is_primary=False):
    """Convert Official to dict for bill_focus response."""
    county = ''
    if off.district and off.district.county:
        county = off.district.county.split(',')[0].strip()
    return {
        'pk': off.pk,
        'name': f'{off.first_name} {off.last_name}'.strip(),
        'office': off.office.name if off.office else '',
        'level': off.office.level if off.office else '',
        'party': off.party,
        'county': county,
        'is_primary': is_primary,
        'role': role,
        'role_display': role_display,
        'email': off.email or '',
        'phone': off.phone or '',
        'photo_url': off.photo.url if off.photo else '',
    }


def bill_focus(request):
    """Return bill detail + sponsors + committee + votes for action panel."""
    pk = request.GET.get('pk')
    if not pk:
        return JsonResponse({'error': 'pk required'}, status=400)

    item = get_object_or_404(
        MediaItem.objects.prefetch_related('mediaitemofficial_set__official__office', 'mediaitemofficial_set__official__district'),
        pk=pk
    )

    # Parse actions JSON
    actions = []
    if item.bill_actions:
        try:
            actions = json.loads(item.bill_actions)
        except (json.JSONDecodeError, TypeError):
            pass

    latest_action = ''
    latest_action_date = ''
    if actions:
        last = actions[-1] if isinstance(actions, list) else {}
        latest_action = last.get('description', '')
        latest_action_date = last.get('date', '')

    # Stage display
    stage_map = {
        'introduced': 'Introduced',
        'in_committee': f'In Committee — {item.bill_committee}' if item.bill_committee else 'In Committee',
        'passed_first': 'Passed One Chamber',
        'passed_second': 'Passed Both Chambers',
        'enrolled': f'Reported from {item.bill_committee}' if item.bill_committee else 'Reported from Committee',
        'signed': 'Signed into Law',
        'vetoed': 'Vetoed',
        'dead': 'Dead',
    }

    # Build bill number from title (e.g. "HB 1234: Some Title" → "HB 1234")
    bill_number = ''
    if item.title and ':' in item.title:
        bill_number = item.title.split(':')[0].strip()
    elif item.title:
        bill_number = item.title[:20]

    # Summary: first sentence or first 150 chars
    summary = ''
    if item.content_text:
        dot = item.content_text.find('.')
        if 0 < dot < 150:
            summary = item.content_text[:dot + 1]
        else:
            summary = item.content_text[:150]

    bill_data = {
        'pk': item.pk,
        'title': item.title,
        'number': bill_number,
        'summary': summary,
        'full_summary': item.content_text or '',
        'verdict': item.verdict,
        'url': item.source_url or item.external_url or '',
        'bill_id': item.bill_id or '',
        'latest_action': latest_action,
        'latest_action_date': latest_action_date,
        'stage': item.bill_stage or '',
        'stage_display': stage_map.get(item.bill_stage, item.bill_stage or ''),
        'committee_name': item.bill_committee or '',
        'chamber': item.bill_chamber or '',
        'active': item.bill_active,
        'actions': actions[-20:] if actions else [],
    }

    # Categorize linked officials by role
    sponsors_list = []
    cosponsor_list = []
    companion_list = []
    committee_chair_list = []
    committee_member_list = []
    executive_list = []
    sponsor_pks = []

    for link in item.mediaitemofficial_set.all():
        off = link.official
        if not off:
            continue
        role = link.role or 'primary'
        if role == 'sponsor' or (role == 'primary' and link.is_primary):
            d = _official_to_dict(off, 'sponsor', 'Sponsor', True)
            sponsors_list.append(d)
        elif role == 'cosponsor':
            d = _official_to_dict(off, 'cosponsor', 'Cosponsor')
            cosponsor_list.append(d)
        elif role == 'companion_sponsor':
            d = _official_to_dict(off, 'companion_sponsor', 'Companion Sponsor')
            companion_list.append(d)
        elif role == 'committee_chair':
            d = _official_to_dict(off, 'committee_chair', 'Committee Chair')
            committee_chair_list.append(d)
        elif role == 'committee_member':
            d = _official_to_dict(off, 'committee_member', 'Committee')
            committee_member_list.append(d)
        elif role == 'executive':
            d = _official_to_dict(off, 'executive', 'Governor')
            executive_list.append(d)
        else:
            d = _official_to_dict(off, role, role.replace('_', ' ').title())
            sponsors_list.append(d)
        sponsor_pks.append(off.pk)

    # Dynamic committee lookup if none linked
    committee_data = None
    if not committee_chair_list and not committee_member_list and item.bill_committee:
        search = item.bill_committee.replace('Committee on ', '').replace(' Committee', '')
        qs = Committee.objects.filter(name__icontains=search)
        if item.bill_chamber:
            qs = qs.filter(chamber=item.bill_chamber)
        for committee_obj in qs[:1]:
            for membership in committee_obj.memberships.select_related('official__office', 'official__district'):
                off = membership.official
                if off.pk in sponsor_pks:
                    continue
                role = 'committee_chair' if membership.role == 'chair' else 'committee_member'
                role_display = 'Committee Chair' if membership.role == 'chair' else 'Committee'
                d = _official_to_dict(off, role, role_display)
                if membership.role == 'chair':
                    committee_chair_list.append(d)
                else:
                    committee_member_list.append(d)
                sponsor_pks.append(off.pk)

    if committee_chair_list or committee_member_list:
        committee_data = {
            'name': item.bill_committee or 'Committee',
            'chair': committee_chair_list[0] if committee_chair_list else None,
            'members': committee_member_list,
        }

    # Add governor for state bills
    if item.bill_chamber in ('house', 'senate') and not executive_list:
        governor = Official.objects.filter(
            office__name='Governor',
            district__state='IN',
            status='current',
        ).select_related('office', 'district').first()
        if governor and governor.pk not in sponsor_pks:
            executive_list.append(_official_to_dict(governor, 'executive', 'Governor'))
            sponsor_pks.append(governor.pk)

    # Build legislative chain
    chain = []
    if sponsors_list:
        chain.append({'role': 'sponsor', 'label': 'Sponsor', 'officials': sponsors_list})
    if cosponsor_list:
        chain.append({'role': 'cosponsor', 'label': f'Cosponsors ({len(cosponsor_list)})', 'officials': cosponsor_list})
    if companion_list:
        chain.append({'role': 'companion', 'label': f'Companion Sponsors ({len(companion_list)})', 'officials': companion_list})
    if committee_chair_list or committee_member_list:
        comm_name = committee_data['name'] if committee_data else (item.bill_committee or 'Committee')
        comm_count = len(committee_chair_list) + len(committee_member_list)
        label = f'{comm_name} — {comm_count} member{"s" if comm_count != 1 else ""}'
        chain.append({'role': 'committee', 'label': label, 'officials': committee_chair_list + committee_member_list})
    if executive_list:
        chain.append({'role': 'executive', 'label': 'Governor', 'officials': executive_list})

    # Aggregate contacts
    all_emails = []
    all_phones = []
    for group in [sponsors_list, cosponsor_list, companion_list,
                  committee_chair_list, committee_member_list, executive_list]:
        for off in group:
            if off.get('email') and off['email'] not in all_emails:
                all_emails.append(off['email'])
            if off.get('phone') and off['phone'] not in all_phones:
                all_phones.append(off['phone'])

    # Build supporting/opposing from votes
    supporting = []
    opposing = []
    not_voting = []
    vote_summary = None

    passage_votes = BillVote.objects.filter(bill=item, is_passage_vote=True).select_related('official__office', 'official__district')
    if passage_votes.exists():
        yes_count = 0
        no_count = 0
        result = ''
        motion = ''
        vote_date = ''
        for v in passage_votes:
            if not vote_date and v.vote_date:
                vote_date = v.vote_date.isoformat()
            if not motion and v.motion_text:
                motion = v.motion_text
            entry = {
                'pk': v.official.pk if v.official else None,
                'name': v.voter_name,
                'party': v.party or (v.official.party if v.official else ''),
                'vote': v.option,
                'role': v.option.replace('_', ' ').title(),
                'email': v.official.email if v.official else '',
                'phone': v.official.phone if v.official else '',
                'office': v.official.office.name if v.official and v.official.office else '',
                'level': v.official.office.level if v.official and v.official.office else '',
                'county': '',
                'photo_url': v.official.photo.url if v.official and v.official.photo else '',
            }
            if v.option == 'yes':
                yes_count += 1
                supporting.append(entry)
            elif v.option == 'no':
                no_count += 1
                opposing.append(entry)
            else:
                not_voting.append(entry)

        result = 'passed' if yes_count > no_count else 'failed'
        vote_summary = {
            'yes': yes_count,
            'no': no_count,
            'result': result,
            'motion': motion,
            'date': vote_date,
        }
    elif item.bill_stage in ('in_committee', 'introduced'):
        # Bill stuck — committee members who aren't sponsors are blocking
        sponsor_pk_set = set(d['pk'] for d in sponsors_list + cosponsor_list + companion_list)
        for cl in committee_chair_list + committee_member_list:
            if cl['pk'] not in sponsor_pk_set:
                opposing.append({
                    'pk': cl['pk'], 'name': cl['name'], 'party': cl['party'],
                    'vote': '', 'role': cl['role_display'],
                    'email': cl['email'], 'phone': cl['phone'],
                    'office': cl['office'], 'level': cl['level'],
                    'county': cl.get('county', ''), 'photo_url': cl.get('photo_url', ''),
                })
        for s in sponsors_list + cosponsor_list:
            supporting.append({
                'pk': s['pk'], 'name': s['name'], 'party': s['party'],
                'vote': '', 'role': s['role_display'],
                'email': s['email'], 'phone': s['phone'],
                'office': s['office'], 'level': s['level'],
                'county': s.get('county', ''), 'photo_url': s.get('photo_url', ''),
            })
        vote_summary = {
            'yes': 0, 'no': 0,
            'result': 'stuck_in_committee',
            'motion': f'Stuck in {item.bill_committee or "committee"} — no floor vote',
            'date': '',
        }
    elif item.bill_stage in ('', None):
        # No stage data yet — don't falsely claim stuck
        for s in sponsors_list + cosponsor_list:
            supporting.append({
                'pk': s['pk'], 'name': s['name'], 'party': s['party'],
                'vote': '', 'role': s['role_display'],
                'email': s['email'], 'phone': s['phone'],
                'office': s['office'], 'level': s['level'],
                'county': s.get('county', ''), 'photo_url': s.get('photo_url', ''),
            })
        vote_summary = {
            'yes': 0, 'no': 0,
            'result': 'status_unknown',
            'motion': 'Status data not yet available',
            'date': '',
        }

    # Sort all sponsors by role priority then level
    level_rank = {'federal': 0, 'state': 1, 'county': 2, 'municipal': 3, 'township': 4, 'school': 5}
    role_rank = {'sponsor': 0, 'cosponsor': 1, 'companion_sponsor': 2, 'committee_chair': 3, 'committee_member': 4, 'executive': 5}
    all_sponsors = sponsors_list + cosponsor_list + companion_list + committee_chair_list + committee_member_list + executive_list
    all_sponsors.sort(key=lambda x: (role_rank.get(x['role'], 9), level_rank.get(x['level'], 9), x['name']))

    return JsonResponse({
        'bill': bill_data,
        'sponsors': all_sponsors,
        'highlight_pks': sponsor_pks,
        'committee': committee_data,
        'chain': chain,
        'contacts': {'emails': all_emails, 'phones': all_phones},
        'supporting': supporting,
        'opposing': opposing,
        'not_voting': not_voting,
        'vote_summary': vote_summary,
    })


def issues_api(request):
    """JSON list of curated issues for the dropdown filter."""
    issues = Issue.objects.filter(curated=True).order_by('sort_order', 'name')
    # Build child_ids map for hierarchical filtering
    child_map = {}
    for i in Issue.objects.all():
        if i.parent_id:
            child_map.setdefault(i.parent_id, []).append(i.pk)
    return JsonResponse({
        'issues': [
            {'id': i.pk, 'name': i.name, 'child_ids': child_map.get(i.pk, [])}
            for i in issues
        ]
    })


def _extract_bill_number(media_item):
    """Get bill number from stored field, or parse from bill_id/source_url."""
    import re
    # Prefer stored bill_number
    if media_item.bill_number:
        bn = media_item.bill_number.strip()
        m = re.match(r'^([A-Z]+)(\d+)$', bn)
        if m:
            return f'{m.group(1)} {m.group(2)}'
        return bn
    # Fall back to parsing
    for text in [media_item.source_url or '', media_item.bill_id or '']:
        m = re.search(r'((?:H|S|HR|SR|HB|SB|HJ|SJ|HRES|SRES)[A-Z]*)(\d+)', text, re.IGNORECASE)
        if m:
            return f'{m.group(1).upper()} {m.group(2)}'
    return ''


@ratelimit(key='ip', rate='60/h', method='GET', block=True)
def research_feed(request, pk):
    """Google News RSS feed + local bills for an official."""
    import urllib.request, urllib.parse, xml.etree.ElementTree as ET, re as re2
    official = get_object_or_404(Official, pk=pk)
    name = f'"{official.first_name} {official.last_name}"'
    level = official.office.level if official.office else ''
    state_code = official.district.state if official.district else ''
    state_name = US_STATES.get(state_code, state_code)
    county = official.district.county.split(',')[0].strip() if official.district and official.district.county else ''
    office_name = official.office.name if official.office else ''

    if level in ('federal', 'state', 'judicial'):
        # High-profile: search by name
        default_query = f'{name} {state_name}' if state_name else f'{name}'
    else:
        # Local offices: search by office + location for relevant area news
        search_office = office_name
        for prefix in ('County ', 'City ', 'Town ', 'Village ', 'Township '):
            if search_office.startswith(prefix):
                search_office = search_office[len(prefix):]
                break
        if county:
            default_query = f'{county} County {state_name} {search_office}'
        else:
            # Use district name for locality (e.g. "Garner Township")
            locality = str(official.district) if official.district else ''
            if ' — ' in locality:
                locality = locality.split(' — ')[0].strip()
            # Strip parenthetical suffixes like "(Alderman, TN)"
            if '(' in locality:
                locality = locality[:locality.index('(')].strip()
            # Strip institutional suffixes for cleaner searches
            for suffix in (' Municipal Government', ' City Government', ' Town Government',
                           ' County Government', ' Borough Government'):
                if locality.endswith(suffix):
                    locality = locality[:-len(suffix)].strip()
                    break
            # Avoid redundancy: if locality already contains the office word, just use locality + state
            office_words = search_office.lower().split()
            if locality and any(w in locality.lower() for w in office_words):
                default_query = f'{locality} {state_name}'
            elif locality:
                default_query = f'{locality} {state_name} {search_office}'
            else:
                default_query = f'{name} {state_name}'
    query = request.GET.get('q', '').strip() or default_query
    encoded = urllib.parse.quote(query)
    url = f'https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en'
    articles = []
    error = ''
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall('.//item')[:20]:
            desc = re2.sub(r'<[^>]+>', '', item.findtext('description', '')).strip()
            gnews_link = item.findtext('link', '').strip()
            source_el = item.find('source')
            source_name = source_el.text.strip() if source_el is not None and source_el.text else ''
            source_url = source_el.get('url', '') if source_el is not None else ''
            raw_title = item.findtext('title', '').strip()
            articles.append({
                'title': raw_title,
                'link': gnews_link,
                'gnews_link': gnews_link,
                'pub_date': item.findtext('pubDate', '').strip(),
                'source': source_name,
                'source_url': source_url,
                'description': desc,
            })
    except Exception as e:
        error = str(e)

    # Zeteo + Substack feeds
    substack_pubs = [
        'https://zeteo.com',
        'https://www.popularinformation.com',
        'https://heathercoxrichardson.substack.com',
        'https://www.thebignewsletter.com',
        'https://www.slowboring.com',
        'https://open.substack.com',
    ]
    # Use a shorter query for Substack searches (just key terms)
    sub_query = query.replace('"', '').strip()
    # Take the most distinctive 3 words for substack search
    sub_words = [w for w in sub_query.split() if len(w) > 2 and w.lower() not in ('county', 'the', 'and', 'for')]
    sub_search = ' '.join(sub_words[:3]) if sub_words else sub_query
    for pub_url in substack_pubs:
        try:
            search_url = f'{pub_url}/api/v1/archive?sort=new&search={urllib.parse.quote(sub_search)}&offset=0&limit=5'
            req = urllib.request.Request(search_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=6) as resp:
                import json as _json
                posts = _json.loads(resp.read())
            _pub_names = {
                'zeteo.com': 'Zeteo',
                'popularinformation.com': 'Popular Information',
                'heathercoxrichardson.substack.com': 'Letters from an American',
                'thebignewsletter.com': 'BIG by Matt Stoller',
                'slowboring.com': 'Slow Boring',
                'open.substack.com': 'Substack',
            }
            pub_host = pub_url.split('//')[1].replace('www.', '')
            pub_name = _pub_names.get(pub_host, pub_host)
            for post in posts[:3]:
                title = post.get('title', '')
                slug = post.get('slug', '')
                pub_date = post.get('post_date', '')
                subtitle = post.get('subtitle', '') or post.get('description', '')
                link = f'{pub_url}/p/{slug}' if slug else ''
                if title and link:
                    articles.append({
                        'title': title,
                        'link': link,
                        'pub_date': pub_date,
                        'source': pub_name,
                        'description': subtitle[:200] if subtitle else '',
                    })
        except Exception:
            pass

    from email.utils import parsedate_to_datetime
    from datetime import datetime as _dt, timezone as _tz
    for a in articles:
        try:
            a['_dt'] = parsedate_to_datetime(a['pub_date'])
        except Exception:
            # Try ISO format (Substack uses this)
            try:
                a['_dt'] = _dt.fromisoformat(a['pub_date'].replace('Z', '+00:00'))
            except Exception:
                a['_dt'] = None
    articles.sort(key=lambda a: a.get('_dt') or '', reverse=True)
    for a in articles:
        a.pop('_dt', None)

    # Stored research items (auto-discovered articles, verdict='unrated')
    stored_links = MediaItemOfficial.objects.filter(
        official=official, media_item__verdict='unrated', media_item__status__in=('approved', 'pending'),
    ).exclude(
        media_item__media_type='bill',
    ).select_related('media_item').order_by('-media_item__created_at')[:20]
    for sl in stored_links:
        mi = sl.media_item
        pub_date = ''
        if mi.source_date:
            pub_date = mi.source_date.strftime('%a, %d %b %Y 00:00:00 GMT')
        articles.append({
            'title': mi.title,
            'link': mi.external_url or mi.source_url or '',
            'pub_date': pub_date,
            'source': mi.source_name or '',
            'description': (mi.content_text or '')[:200],
            'stored': True,  # flag so frontend can distinguish
            'tags': mi.tags or '',
        })

    # Local bills
    bills = []
    bill_links = MediaItemOfficial.objects.filter(
        official=official, media_item__media_type='bill', media_item__status='approved',
    ).exclude(
        media_item__bill_stage__in=['signed', 'enrolled']
    ).select_related('media_item').order_by('-media_item__created_at')
    for link in bill_links:
        mi = link.media_item
        bill_number = ''
        if mi.bill_id:
            parts = mi.bill_id.split('-')
            if 'ocd-bill' in mi.bill_id:
                import re as _re
                tail = mi.bill_id.rsplit('-', 1)[-1] if '-' in mi.bill_id else ''
                m = _re.match(r'([A-Z]+)(\d+)', tail)
                bill_number = f'{m.group(1)} {m.group(2)}' if m else tail
            else:
                bill_number = _extract_bill_number(mi)
        bills.append({
            'pk': mi.pk,
            'bill_id': mi.bill_id or '',
            'number': bill_number or _extract_bill_number(mi),
            'title': mi.title,
            'abstract': mi.content_text or '',
            'role': link.get_role_display(),
            'subjects': list(mi.issues.values_list('name', flat=True)),
        })

    result = {
        'articles': articles, 'bills': bills, 'query': query,
        'default_query': default_query, 'office': office_name,
        'county': county, 'state': state_name, 'level': level,
    }
    if error:
        result['error'] = error
    return JsonResponse(result)


@ratelimit(key='user', rate='30/h', method='POST', block=True)
@login_required
@require_POST
def research_submit(request, pk):
    """Submit a quote/article as evidence for an official."""
    official = get_object_or_404(Official, pk=pk)
    title = request.POST.get('title', '').strip()
    source_url = request.POST.get('source_url', '').strip()
    content_text = request.POST.get('content_text', '').strip()
    verdict = request.POST.get('verdict', 'unrated').strip()
    media_type = request.POST.get('media_type', 'article').strip()
    editor_level = _get_editor_level(request.user)
    direct = request.POST.get('direct', '0') == '1' and editor_level >= 1
    bill_subjects = request.POST.get('bill_subjects', '').strip()

    if verdict not in ('positive', 'bad', 'questionable', 'neutral'):
        verdict = 'unrated'
    if media_type not in ('article', 'bill', 'video', 'court_opinion'):
        media_type = 'article'
    if not title:
        return JsonResponse({'error': 'Title required.'}, status=400)

    status = 'approved' if direct else 'pending'
    item = MediaItem.objects.create(
        title=title,
        source_url=source_url,
        external_url=source_url,
        content_text=content_text,
        media_type=media_type,
        verdict=verdict,
        status=status,
        submitted_by=request.user if request.user.is_authenticated else None,
    )
    MediaItemOfficial.objects.create(
        media_item=item, official=official, is_primary=True,
        role='sponsor' if media_type == 'bill' else ('author' if media_type == 'court_opinion' else 'primary'),
    )

    # Auto-tag issues from bill subjects
    if media_type == 'bill' and bill_subjects:
        try:
            subjects = json.loads(bill_subjects)
            for subj_name in subjects:
                if not subj_name or not subj_name.strip():
                    continue
                subj_name = subj_name.strip()
                issue = Issue.objects.filter(name__iexact=subj_name).first()
                if not issue:
                    issue = Issue.objects.create(name=subj_name)
                item.issues.add(issue)
        except (json.JSONDecodeError, TypeError):
            pass

    # Auto-download video clip if source is YouTube with timestamp
    from .article_fetcher import is_youtube_url, start_clip_download
    if source_url and is_youtube_url(source_url):
        import re
        t_match = re.search(r'[?&]t=(\d+)', source_url)
        if t_match:
            start_sec = int(t_match.group(1))
            start_clip_download(item.pk, source_url, start_sec, duration=30)

    return JsonResponse({'success': True, 'status': status, 'pk': item.pk})


@ratelimit(key='ip', rate='30/h', method=['POST', 'GET'], block=True)
def fetch_article_start(request):
    """Start a Playwright article fetch or Whisper transcription. Returns fetch_id for polling."""
    import urllib.parse as _urlparse
    from .article_fetcher import get_or_start_fetch, is_youtube_url, get_or_start_transcription
    url = request.POST.get('url', '').strip() or request.GET.get('url', '').strip()
    if not url:
        return JsonResponse({'success': False, 'error': 'No URL provided.'}, status=400)

    # SSRF prevention — block internal/private URLs
    try:
        parsed = _urlparse.urlparse(url)
        if parsed.scheme not in ('http', 'https'):
            return JsonResponse({'success': False, 'error': 'Only HTTP(S) URLs allowed.'}, status=400)
        hostname = parsed.hostname or ''
        if hostname in ('localhost', '127.0.0.1', '0.0.0.0', '::1') or hostname.startswith(('10.', '192.168.', '172.')):
            return JsonResponse({'success': False, 'error': 'Internal URLs not allowed.'}, status=400)
    except Exception:
        return JsonResponse({'success': False, 'error': 'Invalid URL.'}, status=400)

    if is_youtube_url(url):
        fetch, started = get_or_start_transcription(url)
    else:
        fetch, started = get_or_start_fetch(url)

    if fetch.status == 'done':
        return JsonResponse({
            'success': True, 'status': 'done', 'fetch_id': fetch.pk,
            'text': fetch.article_text, 'title': fetch.article_title,
            'final_url': fetch.final_url,
        })
    if fetch.status == 'failed':
        resp = {'success': False, 'status': 'failed', 'fetch_id': fetch.pk, 'error': fetch.error_message}
        if fetch.final_url:
            resp['final_url'] = fetch.final_url
        return JsonResponse(resp)
    return JsonResponse({'success': True, 'status': fetch.status, 'fetch_id': fetch.pk})


@ratelimit(key='ip', rate='120/h', method='GET', block=True)
def fetch_article_status(request):
    """Poll status of an article fetch job."""
    from .models import ArticleFetch
    fetch_id = request.GET.get('id', '').strip()
    if not fetch_id:
        return JsonResponse({'success': False, 'error': 'No fetch ID.'}, status=400)
    try:
        fetch = ArticleFetch.objects.get(pk=fetch_id)
    except ArticleFetch.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Fetch not found.'}, status=404)

    if fetch.status == 'done':
        return JsonResponse({
            'success': True, 'status': 'done',
            'text': fetch.article_text, 'title': fetch.article_title,
            'final_url': fetch.final_url,
        })
    elif fetch.status == 'failed':
        resp = {'success': False, 'status': 'failed', 'error': fetch.error_message}
        if fetch.final_url:
            resp['final_url'] = fetch.final_url
        return JsonResponse(resp)
    return JsonResponse({'success': True, 'status': fetch.status})


@ratelimit(key='ip', rate='60/h', method='GET', block=True)
def fetch_title(request):
    """Fetch title from URL — used by quick submit for auto-titling."""
    import urllib.request
    import re

    url = request.GET.get('url', '').strip()
    if not url:
        return JsonResponse({'error': 'No URL'}, status=400)

    # Block internal/private URLs (SSRF prevention)
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ('http', 'https'):
            return JsonResponse({'error': 'Only HTTP(S) URLs allowed.'}, status=400)
        hostname = parsed.hostname or ''
        if hostname in ('localhost', '127.0.0.1', '0.0.0.0', '::1') or hostname.startswith(('10.', '192.168.', '172.')):
            return JsonResponse({'error': 'Internal URLs not allowed.'}, status=400)
    except Exception:
        return JsonResponse({'error': 'Invalid URL.'}, status=400)

    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read(50000).decode('utf-8', errors='ignore')
        match = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
        title = match.group(1).strip() if match else ''
        return JsonResponse({'title': title})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@ratelimit(key='user', rate='20/h', method='POST', block=True)
@login_required
@require_POST
def send_constituent_email(request):
    """Send an email to a constituent official. Falls back to mailto if no SMTP configured."""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    to_email = data.get('to_email', '').strip()
    subject = data.get('subject', '').strip()
    body = data.get('body', '').strip()

    if not to_email or not subject or not body:
        return JsonResponse({'error': 'to_email, subject, and body are required'}, status=400)

    try:
        validate_email(to_email)
    except ValidationError:
        return JsonResponse({'error': 'Invalid recipient email address'}, status=400)

    reply_to = data.get('reply_to', '').strip()
    if reply_to:
        try:
            validate_email(reply_to)
        except ValidationError:
            return JsonResponse({'error': 'Invalid reply-to email address'}, status=400)
    official_pk = data.get('official_pk')

    # If user is authenticated with a profile, enhance the email
    if request.user.is_authenticated:
        from .models import UserProfile
        try:
            profile = request.user.profile
        except UserProfile.DoesNotExist:
            profile = None

        if profile and profile.display_name:
            if not reply_to and profile.preferred_email:
                reply_to = profile.preferred_email

            # Check constituency
            is_constituent = False
            if official_pk and profile.county and profile.state:
                try:
                    official = Official.objects.select_related('district').get(pk=official_pk)
                    if official.district:
                        off_county = (official.district.county or '').lower()
                        off_state = (official.district.state or '').upper()
                        is_constituent = (
                            profile.county.lower() == off_county and
                            profile.state.upper() == off_state
                        )
                except Official.DoesNotExist:
                    pass

            sig_parts = []
            if is_constituent:
                sig_parts.append('\n\nAs your constituent:')
            else:
                sig_parts.append('\n\nSincerely,')
            sig_parts.append(profile.display_name)
            if profile.address:
                sig_parts.append(profile.address)
            if profile.preferred_email:
                sig_parts.append(profile.preferred_email)
            if profile.phone:
                sig_parts.append(profile.phone)
            body += '\n'.join(sig_parts)

    # Check if Django email credentials are configured
    email_user = getattr(settings, 'EMAIL_HOST_USER', '')
    if email_user:
        from django.core.mail import EmailMessage
        try:
            msg = EmailMessage(
                subject=subject,
                body=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[to_email],
                reply_to=[reply_to] if reply_to else [],
            )
            msg.send(fail_silently=False)
            return JsonResponse({'success': True, 'method': 'server'})
        except Exception as e:
            logger.warning('Email send failed: %s', e)
            return JsonResponse({'success': False, 'method': 'none', 'error': str(e)})

    # No SMTP configured — tell frontend to use mailto
    return JsonResponse({'success': False, 'method': 'none'})


@editor_required(2)
@require_POST
def edit_budget_summary(request, pk):
    """Save manual budget summary text for a district."""
    from .models import BudgetSummary
    district = get_object_or_404(District, pk=pk)
    text = request.POST.get('text', '').strip()
    summary, _ = BudgetSummary.objects.get_or_create(district=district)
    summary.manual_text = text
    summary.save()
    display = summary.manual_text or summary.auto_text or ''
    if summary.manual_text and summary.auto_text:
        display = summary.auto_text + '\n' + summary.manual_text
    return JsonResponse({'success': True, 'display_text': display})


# ── Find My Ballot ──────────────────────────────────────────────

CENSUS_GEOCODER_BASE = 'https://geocoding.geo.census.gov/geocoder/geographies/address'
CENSUS_LAYERS = 'all'

# State FIPS → abbreviation
_FIPS_TO_STATE = {
    '01':'AL','02':'AK','04':'AZ','05':'AR','06':'CA','08':'CO','09':'CT','10':'DE',
    '11':'DC','12':'FL','13':'GA','15':'HI','16':'ID','17':'IL','18':'IN','19':'IA',
    '20':'KS','21':'KY','22':'LA','23':'ME','24':'MD','25':'MA','26':'MI','27':'MN',
    '28':'MS','29':'MO','30':'MT','31':'NE','32':'NV','33':'NH','34':'NJ','35':'NM',
    '36':'NY','37':'NC','38':'ND','39':'OH','40':'OK','41':'OR','42':'PA','44':'RI',
    '45':'SC','46':'SD','47':'TN','48':'TX','49':'UT','50':'VT','51':'VA','53':'WA',
    '54':'WV','55':'WI','56':'WY','60':'AS','66':'GU','69':'MP','72':'PR','78':'VI',
}


def _call_census_geocoder(address_str):
    """Call Census Geocoder API. Try structured first, fall back to onelineaddress + Nominatim."""
    import re
    common_params = {
        'benchmark': 'Public_AR_Current',
        'vintage': 'Current_Current',
        'layers': CENSUS_LAYERS,
        'format': 'json',
    }

    # Parse state from address if present (e.g. "200 N Main St, Spencer, IN 47460")
    state_match = re.search(r',\s*([A-Z]{2})\s*\d{5}', address_str)
    if not state_match:
        state_match = re.search(r',\s*([A-Z]{2})\s*$', address_str.strip())
    parsed_state = state_match.group(1) if state_match else ''

    # Try structured address
    parts = [p.strip() for p in address_str.split(',')]
    if len(parts) >= 2:
        street = parts[0]
        # City: strip state abbreviation and zip from second part
        city = parts[1].strip()
        city = re.sub(r'\s+[A-Z]{2}\s*\d*\s*$', '', city).strip()
        # Zip — match 5-digit number after state abbreviation or at end of string
        zip_match = re.search(r'[A-Z]{2}\s+(\d{5})\b', address_str)
        if not zip_match:
            zip_match = re.search(r'(\d{5})\s*$', address_str)
        params = dict(common_params, street=street, city=city, state=parsed_state)
        if zip_match:
            params['zip'] = zip_match.group(1)
        qs = urllib.parse.urlencode(params)
        url = f'{CENSUS_GEOCODER_BASE}?{qs}'
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'CivicMirror/1.0'})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read())
            matches = data.get('result', {}).get('addressMatches', [])
            if matches:
                return matches[0]
        except Exception as e:
            logger.warning('Census structured lookup failed: %s', e)

    # Fallback: onelineaddress (uses different endpoint path)
    oneline_base = 'https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress'
    params = dict(common_params, onelineaddress=address_str)
    qs = urllib.parse.urlencode(params)
    url = f'{oneline_base}?{qs}'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'CivicMirror/1.0'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        matches = data.get('result', {}).get('addressMatches', [])
        if matches:
            return matches[0]
    except Exception as e:
        logger.warning('Census oneline lookup failed: %s', e)

    # Fallback 2: Nominatim -> Census coordinates
    # Strategy: try multiple queries, collect results, prefer zip code over city
    # name when they disagree on county (zip = geographic boundary, city = centroid
    # of a hamlet that may be across the county line).
    # Extract actual zip code (not street number) — look after state abbreviation or at end
    zip_match = re.search(r'[A-Z]{2}\s+(\d{5})\b', address_str)
    if not zip_match:
        zip_match = re.search(r'(\d{5})\s*$', address_str)
    parts = [p.strip() for p in address_str.split(',')]

    # Build tagged query list: (query, source_type)
    # Include state in zip query to avoid cross-state ambiguity
    zip_query = zip_match.group(1) if zip_match else ''
    if zip_query and parsed_state:
        zip_query = f'{zip_query}, {parsed_state}'

    nom_queries = [('full', address_str)]
    if zip_query:
        nom_queries.append(('zip', zip_query))
    if len(parts) >= 2:
        nom_queries.append(('city', ', '.join(parts[1:])))

    # Collect all successful results with their source type and county
    candidates = []  # list of (source_type, county_name, geographies)

    def _nominatim_to_census(query):
        """Nominatim lookup → Census coordinate lookup. Returns geographies or None."""
        import time
        nom_url = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode({
            'format': 'json', 'countrycodes': 'us', 'limit': '1',
            'addressdetails': '1', 'q': query,
        })
        req = urllib.request.Request(nom_url, headers={'User-Agent': 'CivicMirror/1.0'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            nom_results = json.loads(resp.read())
        if not nom_results:
            return None
        lat = nom_results[0]['lat']
        lon = nom_results[0]['lon']
        coord_url = 'https://geocoding.geo.census.gov/geocoder/geographies/coordinates?' + urllib.parse.urlencode({
            'x': lon, 'y': lat,
            'benchmark': 'Public_AR_Current', 'vintage': 'Current_Current',
            'layers': CENSUS_LAYERS, 'format': 'json',
        })
        req2 = urllib.request.Request(coord_url, headers={'User-Agent': 'CivicMirror/1.0'})
        with urllib.request.urlopen(req2, timeout=8) as resp2:
            coord_data = json.loads(resp2.read())
        geos = coord_data.get('result', {}).get('geographies', {})
        if geos and geos.get('Counties'):
            return geos
        return None

    for source_type, query in nom_queries:
        try:
            geos = _nominatim_to_census(query)
            if geos:
                county = geos['Counties'][0].get('NAME', '').replace(' County', '').strip()
                candidates.append((source_type, county, geos))
                # If full address matched, that's precise enough — use it
                if source_type == 'full':
                    return {'matchedAddress': address_str, 'geographies': geos}
        except Exception as e:
            logger.warning('Nominatim fallback failed for %r (%s): %s', query, source_type, e)
        # Nominatim rate limit: 1 request/second
        import time
        time.sleep(1.1)

    if not candidates:
        return None

    # If only one candidate, use it
    if len(candidates) == 1:
        _, _, geos = candidates[0]
        return {'matchedAddress': address_str, 'geographies': geos, '_geocode_approx': True}

    # Multiple candidates — check for county disagreement
    counties_by_source = {src: county for src, county, _ in candidates}
    all_same_county = len(set(counties_by_source.values())) == 1

    if all_same_county:
        # All agree — use whichever has the most complete geographies
        _, _, geos = candidates[0]
        return {'matchedAddress': address_str, 'geographies': geos, '_geocode_approx': True}

    # Counties disagree — prefer zip code (geographic boundary > hamlet centroid)
    zip_candidate = next((c for c in candidates if c[0] == 'zip'), None)
    if zip_candidate:
        logger.info('Geocode county conflict: zip=%s vs city=%s — using zip',
                     counties_by_source.get('zip'), counties_by_source.get('city'))
        _, _, geos = zip_candidate
        return {'matchedAddress': address_str, 'geographies': geos, '_geocode_approx': True}

    # No zip candidate — use first available
    _, _, geos = candidates[0]
    return {'matchedAddress': address_str, 'geographies': geos, '_geocode_approx': True}


def _match_census_to_districts(geographies, county_name, state_code):
    """Match Census geographies to CM District objects for a given state."""
    import re
    matched = []

    county_districts = District.objects.filter(
        state=state_code, county__iexact=county_name
    ).select_related('office')

    # State legislative upper (Senate) — exact name match like Indiana
    for key in geographies:
        if 'State Legislative Districts' in key and 'Upper' in key:
            upper = geographies[key]
            if upper:
                num = upper[0].get('BASENAME', '').strip()
                if num:
                    for pat in [f'State Senate District {num} ({state_code})',
                                f'State Senate District {num}',
                                f'Senate District {num}']:
                        d = District.objects.filter(state=state_code, name=pat).first()
                        if d:
                            matched.append(d)
                            break
            break

    # State legislative lower (House) — exact name match
    for key in geographies:
        if 'State Legislative Districts' in key and 'Lower' in key:
            lower = geographies[key]
            if lower:
                num = lower[0].get('BASENAME', '').strip()
                if num:
                    for pat in [f'State House District {num} ({state_code})',
                                f'State House District {num}',
                                f'State Representative District {num}',
                                f'Assembly District {num}']:
                        d = District.objects.filter(state=state_code, name=pat).first()
                        if d:
                            matched.append(d)
                            break
            break

    # Congressional — exact name match
    for key in geographies:
        if 'Congressional Districts' in key:
            congress = geographies[key]
            if congress:
                num = congress[0].get('BASENAME', '').strip()
                if num:
                    for pat in [f'U.S. House District {num} ({state_code})',
                                f'U.S. House District {num}',
                                f'Congressional District {num}']:
                        d = District.objects.filter(state=state_code, name=pat).first()
                        if d:
                            matched.append(d)
                            break
            break

    # Federal senators (always)
    matched.extend(District.objects.filter(state=state_code, office__name='U.S. Senator'))

    # Statewide state officials
    statewide_offices = [
        'Governor', 'Lieutenant Governor', 'Attorney General',
        'Secretary of State', 'State Auditor', 'State Treasurer',
        'Superintendent of Public Instruction', 'Comptroller',
    ]
    matched.extend(District.objects.filter(state=state_code, office__name__in=statewide_offices))

    # Statewide judicial
    matched.extend(District.objects.filter(
        state=state_code, office__level='judicial', county=''
    ))

    # County-specific judicial
    matched.extend(county_districts.filter(office__level='judicial'))

    # County-level officials (exclude school board — matched separately)
    matched.extend(county_districts.filter(office__level='county').exclude(office__name='School Board Member'))

    # Township: match by subdivision name
    subdivisions = geographies.get('County Subdivisions', [])
    township_name = None
    if subdivisions:
        raw_name = subdivisions[0].get('NAME', '')
        township_name = raw_name.replace(' township', '').replace(' Township', '').strip()
        if township_name:
            matched.extend(county_districts.filter(
                office__level='township', name__istartswith=f'{township_name} Township'
            ))

    # Municipal: match by incorporated place name
    places = geographies.get('Incorporated Places', [])
    place_name = None
    if places:
        raw_name = places[0].get('NAME', '')
        place_name = re.sub(r'\s+(town|city|village|CDP)$', '', raw_name, flags=re.IGNORECASE).strip()
        if place_name:
            matched.extend(county_districts.filter(
                office__level='municipal', name__istartswith=f'{place_name} '
            ))

    # School districts
    school_dists = geographies.get('Unified School Districts', [])
    school_corp_name = None
    if school_dists:
        raw_name = school_dists[0].get('NAME', '')
        school_corp_name = raw_name.strip()
        if school_corp_name:
            clean = re.sub(
                r'\s+(Community|Metropolitan|County|Township|Consolidated|Regional|Central|'
                r'City|Area|Local|Joint|Unified|School|Schools|Corp\.?|Corporation|District|Board)\b.*$',
                '', school_corp_name, flags=re.IGNORECASE
            ).strip()
            matched.extend(county_districts.filter(
                office__name='School Board Member', name__istartswith=clean
            ))

    # Deduplicate by pk
    seen = set()
    deduped = []
    for d in matched:
        if d.pk not in seen:
            seen.add(d.pk)
            deduped.append(d)

    return deduped, township_name, place_name, school_corp_name


def _ballot_official_dict(off):
    """Enriched dict for ballot display: evidence, verdicts, bills, challengers."""
    import os
    from .office_definitions import OFFICE_DEFINITIONS

    # Extract township name from district name for township-level officials
    # e.g. "Owen County — Jackson Township Board Member 1 (IN)" → "Jackson"
    import re as _re2
    office_name = off.office.name if off.office else ''
    township_label = ''
    if off.office and off.office.level == 'township' and off.district:
        tw_match = _re2.search(r'— (\w[\w\s]*?) Township', off.district.name)
        if tw_match:
            township_label = tw_match.group(1).strip() + ' Twp'

    d = {
        'pk': off.pk,
        'name': f'{off.first_name} {off.last_name}'.strip(),
        'party': off.party or 'unknown',
        'office': office_name,
        'district_name': off.district.name if off.district else '',
        'township_label': township_label,
        'photo_url': off.photo.url if off.photo else '',
        'email': off.email or '',
        'phone': off.phone or '',
        'next_election': off.district.general_date.strftime('%b %d, %Y') if off.district and off.district.general_date else '',
        'primary_date': off.district.primary_date.strftime('%b %d, %Y') if off.district and off.district.primary_date else '',
    }

    # Office description + questions
    oname = off.office.name if off.office else ''
    defn = OFFICE_DEFINITIONS.get(oname, {})
    d['office_description'] = defn.get('description', '')
    d['office_questions'] = defn.get('questions', [])

    # Evidence + verdict badge counts (exclude socials + bills; judicial also excludes rulings)
    ev_qs = MediaItemOfficial.objects.filter(
        official=off,
        media_item__status='approved',
    ).exclude(
        media_item__verdict='unrated',
    ).exclude(
        media_item__media_type='social',
    ).exclude(
        media_item__media_type='bill',
    )
    if off.office and off.office.level == 'judicial':
        ev_qs = ev_qs.exclude(media_item__media_type='court_opinion')
    verdicts = list(ev_qs.values_list('media_item__verdict', flat=True))
    badge_counts = {'good': 0, 'bad': 0, 'neutral': 0, 'questionable': 0}
    for v in verdicts:
        if v == 'positive':
            badge_counts['good'] += 1
        elif v == 'bad':
            badge_counts['bad'] += 1
        elif v == 'neutral':
            badge_counts['neutral'] += 1
        elif v == 'questionable':
            badge_counts['questionable'] += 1
    d['evidence_count'] = len(verdicts)
    d['badge_counts'] = badge_counts

    # Top 3 bills (skip for judicial — judges don't sponsor bills)
    is_judicial = off.office and off.office.level == 'judicial'
    if is_judicial:
        d['top_bills'] = []
        d['total_bill_count'] = 0
    else:
        top_bill_links = MediaItemOfficial.objects.filter(
            official=off, media_item__media_type='bill', media_item__status='approved',
        ).select_related('media_item').order_by('-media_item__created_at')[:3]
        verdict_labels = {'positive': 'Good', 'bad': 'Bad', 'questionable': 'Questionable', 'neutral': 'Neutral'}
        top_bills = []
        for bl in top_bill_links:
            b = bl.media_item
            raw = (b.content_text or '').strip()
            if len(raw) > 300:
                cut = raw[:300]
                for end in ['. ', '! ', '? ']:
                    idx = cut.rfind(end)
                    if idx > 80:
                        cut = cut[:idx + 1]
                        break
                else:
                    sp = cut.rfind(' ')
                    cut = (cut[:sp] + '\u2026') if sp > 80 else (cut + '\u2026')
                raw = cut
            top_bills.append({
                'pk': b.pk,
                'title': (b.title or '')[:120],
                'summary': raw,
                'verdict': b.verdict,
                'verdict_label': verdict_labels.get(b.verdict, ''),
            })
        d['top_bills'] = top_bills
        d['total_bill_count'] = MediaItemOfficial.objects.filter(
            official=off, media_item__media_type='bill', media_item__status='approved'
        ).count()

    # Challengers
    challengers = []
    if off.district:
        for c in Official.objects.filter(district=off.district, status='candidate').select_related('office'):
            challengers.append({
                'pk': c.pk,
                'name': f'{c.first_name} {c.last_name}'.strip(),
                'party': c.party or 'unknown',
                'photo_url': c.photo.url if c.photo else '',
                'office': c.office.name if c.office else '',
                'platform_text': c.platform_text if hasattr(c, 'platform_text') else '',
            })
    d['challengers'] = challengers
    d['is_contested'] = len(challengers) > 0

    # Top 3 rulings for judicial officials
    if off.office and off.office.level == 'judicial':
        ruling_links = MediaItemOfficial.objects.filter(
            official=off, media_item__media_type='court_opinion', media_item__status='approved',
        ).select_related('media_item').order_by('-media_item__created_at')[:3]
        txt_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'court_opinion_texts')
        top_rulings = []
        for r in ruling_links:
            mi = r.media_item
            summary = ''
            txt_path = os.path.join(txt_dir, f'{mi.pk}.txt')
            if os.path.exists(txt_path):
                try:
                    with open(txt_path, 'r') as f:
                        txt = f.read()
                    cs_match = _re.search(r'Case Summary\n(.+?)(?:\n(?:Issues|Facts|Discussion|Procedural|Background|Standard|Analysis)\b)', txt, _re.DOTALL)
                    if cs_match:
                        summary = cs_match.group(1).strip()[:300]
                except Exception:
                    pass
            if not summary:
                summary = (mi.content_text or '')[:200]
            top_rulings.append({'pk': mi.pk, 'title': (mi.title or '')[:120], 'summary': summary})
        d['top_rulings'] = top_rulings

    # Filing deadline
    d['filing_deadline'] = str(off.district.general_filing_deadline) if off.district and hasattr(off.district, 'general_filing_deadline') and off.district.general_filing_deadline else ''

    return d


def _build_ballot_data(match_result, county_name, state_code, address_str):
    """Build full ballot response from matched districts."""
    districts, township_name, place_name, school_corp_name = match_result

    level_groups = {
        'federal': [], 'state': [], 'judicial': [],
        'county': [], 'township': [], 'municipal': [], 'school': [],
    }
    LEVEL_ORDER = ['federal', 'state', 'judicial', 'county', 'township', 'municipal', 'school']

    officials = Official.objects.filter(
        district__in=districts, status='current'
    ).select_related('office', 'district')

    OFFICE_POWER = {
        'U.S. Senator': 1, 'U.S. Representative': 2,
        'Governor': 1, 'Lieutenant Governor': 2, 'Attorney General': 3,
        'Secretary of State': 4, 'State Auditor': 5, 'State Treasurer': 6,
        'State Senator': 10, 'State Representative': 11,
    }

    # Find nearest election year, then filter to only officials on that ballot
    election_years = set()
    for off in officials:
        if off.district and off.district.general_date:
            election_years.add(off.district.general_date.year)
    nearest_election_year = min(election_years) if election_years else None

    for off in officials:
        # Only include officials actually on the upcoming ballot
        if nearest_election_year:
            off_year = off.district.general_date.year if off.district and off.district.general_date else None
            if off_year and off_year != nearest_election_year:
                continue
            # Officials with no election date: include (data gap, not a reason to hide)

        level = off.office.level if off.office else 'county'
        if off.office and off.office.name == 'School Board Member':
            level = 'school'
        if level not in level_groups:
            level_groups[level] = []
        level_groups[level].append(off)

    district_pks = [o.district_id for o in officials if o.district_id]
    contested_districts = set(
        Official.objects.filter(
            district_id__in=district_pks, status='candidate'
        ).values_list('district_id', flat=True).distinct()
    )

    for level in level_groups:
        level_groups[level].sort(key=lambda o: (
            0 if o.district_id in contested_districts else 1,
            OFFICE_POWER.get(o.office.name if o.office else '', 50),
            o.office.name if o.office else '',
            o.last_name,
        ))

    LEVEL_LABELS = {
        'federal': 'Federal', 'state': 'State', 'judicial': 'Judicial',
        'county': 'County', 'municipal': 'Municipal', 'school': 'School Board',
    }
    # Include matched township name in section header so users know which township
    LEVEL_LABELS['township'] = f'{township_name} Township' if township_name else 'Township'

    sections = []
    total = 0
    total_with_evidence = 0
    for level in LEVEL_ORDER:
        offs = level_groups.get(level, [])
        if offs:
            dicts = [_ballot_official_dict(o) for o in offs]
            sections.append({
                'key': level,
                'label': LEVEL_LABELS.get(level, level.title()),
                'officials': dicts,
            })
            total += len(offs)
            total_with_evidence += sum(1 for o in dicts if o['evidence_count'] > 0)

    # Hot issues across ballot officials' bills
    official_pks = [o.pk for o in officials]
    hot_issues = list(Issue.objects.filter(
        media_items__mediaitemofficial__official__pk__in=official_pks
    ).annotate(
        bill_count=Count('media_items', distinct=True)
    ).order_by('-bill_count')[:8].values('pk', 'name', 'bill_count'))

    return {
        'address': address_str,
        'county': county_name,
        'state': state_code,
        'township': township_name,
        'place': place_name,
        'school_corp': school_corp_name,
        'sections': sections,
        'counts': {'total': total, 'with_evidence': total_with_evidence},
        'hottest_issues': hot_issues,
        'election_years': sorted(election_years),
        'nearest_election_year': nearest_election_year,
    }


@ratelimit(key='ip', rate='30/h', method='GET', block=True)
def address_lookup(request):
    """API endpoint: GET /api/address-lookup/?q=<address>"""
    q = request.GET.get('q', '').strip()
    if not q:
        return JsonResponse({'error': 'Missing address query parameter "q"'}, status=400)

    match = _call_census_geocoder(q)
    if not match:
        return JsonResponse({'error': 'Could not find that address. Try including street, city, and state.'}, status=404)

    geographies = match.get('geographies', {})
    matched_address = match.get('matchedAddress', q)

    counties = geographies.get('Counties', [])
    if not counties:
        return JsonResponse({'error': 'Could not determine county for that address.'}, status=404)
    county_name = counties[0].get('NAME', '').replace(' County', '').strip()

    # Determine state from Census FIPS
    state_fips = counties[0].get('STATE', '')
    state_code = _FIPS_TO_STATE.get(state_fips, '')
    if not state_code:
        return JsonResponse({'error': 'Could not determine state for that address.'}, status=404)

    match_result = _match_census_to_districts(geographies, county_name, state_code)
    data = _build_ballot_data(match_result, county_name, state_code, matched_address)
    if match.get('_geocode_approx'):
        data['geocode_approximate'] = True
    return JsonResponse(data)


def city_county_lookup(request):
    """GET /api/city-county/?state=XX&city=Name — find county from city name via districts."""
    state = request.GET.get('state', '').strip().upper()
    city = request.GET.get('city', '').strip()
    if not state or not city:
        return JsonResponse({'county': ''})

    # Check districts for municipality match
    match = (District.objects.filter(state=state, municipality__icontains=city)
             .exclude(county='').values_list('county', flat=True).first())
    if match:
        # Return first comma-separated county if multi-county
        county = match.split(',')[0].strip()
        return JsonResponse({'county': county})

    # Check district names containing the city
    match = (District.objects.filter(state=state, name__icontains=city)
             .exclude(county='').values_list('county', flat=True).first())
    if match:
        county = match.split(',')[0].strip()
        return JsonResponse({'county': county})

    return JsonResponse({'county': ''})


# ── King Admin ───────────────────────────────────────────────────

@staff_required
def king_dashboard(request):
    from .models import UserProfile
    pending_edits = OfficialEdit.objects.filter(status='pending').select_related('official', 'official__district', 'submitted_by').order_by('-created_at')[:50]
    # Only show user-submitted evidence needing review — exclude auto-imported bills, court opinions, budgets
    review_evidence = (MediaItem.objects.filter(status='pending')
        .exclude(media_type__in=['bill', 'court_opinion', 'budget'])
        .order_by('-created_at')[:50])
    recent_changes = ChangeLog.objects.select_related('official', 'changed_by').order_by('-created_at')[:30]
    users = User.objects.select_related('profile').order_by('-date_joined')[:50]
    pending_access = UserProfile.objects.filter(requested_level__isnull=False).select_related('user').order_by('request_date')
    review_count = (MediaItem.objects.filter(status='pending')
        .exclude(media_type__in=['bill', 'court_opinion', 'budget']).count())
    pending_leverage_count = LeveragePoint.objects.filter(status='pending').count()
    pending_challengers = Official.objects.filter(
        status='candidate', candidate_status='pending'
    ).select_related('candidate_for', 'office', 'district').order_by('-created_at')[:50]
    pending_challenger_count = pending_challengers.count()
    pending_contribution_count = CountyVideo.objects.filter(status='pending').count()
    stats = {
        'officials': Official.objects.count(),
        'evidence': MediaItem.objects.count(),
        'users': User.objects.count(),
        'pending_edits': OfficialEdit.objects.filter(status='pending').count(),
        'review_evidence': review_count,
        'pending_leverage': pending_leverage_count,
        'pending_challengers': pending_challenger_count,
        'pending_contributions': pending_contribution_count,
    }
    from .models import SiteConfig, StateVideo, ContentCreator
    config = SiteConfig.get()
    creators = ContentCreator.objects.select_related('official').order_by('state', 'name')
    pending_leverage = LeveragePoint.objects.filter(status='pending').select_related('issue', 'submitted_by').order_by('-created_at')[:50]
    leverage_issues = Issue.objects.filter(is_leverage_issue=True).order_by('sort_order', 'name')
    # Calendar import batches — group recent events by source_url + import date
    from django.db.models import Count, Min, Max
    from django.db.models.functions import TruncDate
    calendar_batches = (CalendarEvent.objects
        .filter(source='scraper')
        .exclude(source_url='')
        .annotate(import_date=TruncDate('created_at'))
        .values('source_url', 'state', 'county', 'import_date')
        .annotate(count=Count('id'), earliest=Min('start_date'), latest=Max('start_date'))
        .order_by('-import_date')[:30])
    pending_contributions = CountyVideo.objects.filter(status='pending').order_by('-created_at')[:50]
    all_county_videos = CountyVideo.objects.all().order_by('-created_at')[:50]
    watchlist_entries = CandidateWatchlist.objects.filter(
        status__in=['active', 'paused']
    ).select_related('official', 'incumbent').order_by('-created_at')[:50]
    from .models import CongressContact, CongressMessage
    cwc_config = CongressContact.get()
    cwc_stats = {
        'cwc_enabled': cwc_config.cwc_enabled,
        'scwc_enabled': cwc_config.scwc_enabled,
        'total_messages': CongressMessage.objects.count(),
        'sent_messages': CongressMessage.objects.filter(status__in=['sent', 'delivered']).count(),
        'blocked_messages': CongressMessage.objects.filter(status='blocked').count(),
        'failed_messages': CongressMessage.objects.filter(status='failed').count(),
    }
    return render(request, 'core/king.html', {
        'pending_edits': pending_edits,
        'review_evidence': review_evidence,
        'recent_changes': recent_changes,
        'users': users,
        'pending_access': pending_access,
        'stats': stats,
        'featured_video_url': config.featured_video_url,
        'state_videos': StateVideo.objects.all().order_by('state', 'position'),
        'creators': creators,
        'pending_leverage': pending_leverage,
        'leverage_issues': leverage_issues,
        'calendar_batches': calendar_batches,
        'calendar_total': CalendarEvent.objects.count(),
        'pending_challengers': pending_challengers,
        'pending_contributions': pending_contributions,
        'states': US_STATES,
        'cwc_config': cwc_config,
        'cwc_stats': cwc_stats,
        'watchlist_entries': watchlist_entries,
        'all_county_videos': all_county_videos,
    })


@staff_required
def king_pending_evidence_api(request):
    """GET /king/pending-evidence/?offset=50&limit=50 — paginated pending evidence."""
    offset = int(request.GET.get('offset', 0))
    limit = min(int(request.GET.get('limit', 50)), 200)
    items = MediaItem.objects.filter(status='pending').order_by('-created_at')[offset:offset + limit]
    total = MediaItem.objects.filter(status='pending').count()
    data = []
    for item in items:
        data.append({
            'pk': item.pk,
            'title': (item.title or '')[:60],
            'media_type': item.media_type,
            'created_at': item.created_at.strftime('%b %d') if item.created_at else '',
        })
    return JsonResponse({'items': data, 'total': total, 'offset': offset, 'has_more': offset + limit < total})


@staff_required
@require_POST
def king_approve_edit(request, pk):
    edit = get_object_or_404(OfficialEdit, pk=pk, status='pending')
    official = edit.official
    field = edit.field_name
    if field in EDITABLE_FIELDS and hasattr(official, field):
        setattr(official, field, edit.new_value)
        official.save(update_fields=[field])
        ChangeLog.objects.create(
            official=official, changed_by=request.user,
            field_name=field, old_value=edit.old_value, new_value=edit.new_value,
        )
    edit.status = 'approved'
    edit.reviewed_by = request.user
    edit.save(update_fields=['status', 'reviewed_by'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_reject_edit(request, pk):
    edit = get_object_or_404(OfficialEdit, pk=pk, status='pending')
    edit.status = 'rejected'
    edit.reviewed_by = request.user
    edit.review_notes = request.POST.get('reason', '')
    edit.save(update_fields=['status', 'reviewed_by', 'review_notes'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_approve_evidence(request, pk):
    item = get_object_or_404(MediaItem, pk=pk, status='pending')
    item.status = 'approved'
    item.reviewed_by = request.user
    fields = ['status', 'reviewed_by']
    if item.verdict == 'unrated':
        item.verdict = 'neutral'
        fields.append('verdict')
    item.save(update_fields=fields)
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_reject_evidence(request, pk):
    item = get_object_or_404(MediaItem, pk=pk, status='pending')
    item.status = 'rejected'
    item.reviewed_by = request.user
    item.review_notes = request.POST.get('reason', '')
    item.save(update_fields=['status', 'reviewed_by', 'review_notes'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_set_featured_video(request):
    from .models import SiteConfig
    url = request.POST.get('video_url', '').strip()
    config = SiteConfig.get()
    config.featured_video_url = url
    config.save()
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_set_state_video(request):
    from .models import StateVideo
    state = request.POST.get('state', '').strip().upper()
    video_url = request.POST.get('video_url', '').strip()
    title = request.POST.get('title', '').strip()
    position = int(request.POST.get('position', 1))
    channel = request.POST.get('channel', '').strip()
    if not state or not video_url:
        return JsonResponse({'error': 'State and URL required'}, status=400)
    if position not in (1, 2, 3):
        return JsonResponse({'error': 'Position must be 1, 2, or 3'}, status=400)
    obj, _ = StateVideo.objects.update_or_create(
        state=state, position=position,
        defaults={'video_url': video_url, 'title': title, 'channel': channel},
    )
    return JsonResponse({'success': True, 'pk': obj.pk})


@staff_required
@require_POST
def king_delete_state_video(request, pk):
    from .models import StateVideo
    StateVideo.objects.filter(pk=pk).delete()
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_bulk_state_videos(request):
    """Set one video for all states at a given position."""
    import json as _json
    from .models import StateVideo
    body = _json.loads(request.body)
    video_url = body.get('video_url', '').strip()
    title = body.get('title', '').strip()
    position = int(body.get('position', 1))
    channel = body.get('channel', '').strip()
    states = body.get('states', [])
    if not video_url:
        return JsonResponse({'error': 'URL required'}, status=400)
    if not states:
        states = list(US_STATES.keys())
    created = 0
    for st in states:
        st = st.upper()
        if st in US_STATES:
            StateVideo.objects.update_or_create(
                state=st, position=position,
                defaults={'video_url': video_url, 'title': title, 'channel': channel},
            )
            created += 1
    return JsonResponse({'success': True, 'count': created})


@staff_required
@require_POST
def king_create_user(request):
    from .models import UserProfile
    username = request.POST.get('username', '').strip()
    password = request.POST.get('password', '').strip()
    is_staff = request.POST.get('is_staff') == 'on'
    editor_level = int(request.POST.get('editor_level', 0))
    if editor_level not in (0, 1, 2):
        editor_level = 0
    if not username or not password:
        return JsonResponse({'error': 'Username and password required'}, status=400)
    try:
        validate_password(password)
    except ValidationError as e:
        return JsonResponse({'error': ' '.join(e.messages)}, status=400)
    if User.objects.filter(username=username).exists():
        return JsonResponse({'error': 'Username already exists'}, status=400)
    user = User.objects.create_user(username=username, password=password, is_staff=is_staff)
    UserProfile.objects.get_or_create(user=user, defaults={'editor_level': editor_level})
    return JsonResponse({'success': True, 'username': username})


# ── Content Creators ─────────────────────────────────────────────

@staff_required
@require_POST
def king_save_creator(request):
    from .models import ContentCreator
    import json as _json
    pk = request.POST.get('pk', '').strip()
    name = request.POST.get('name', '').strip()
    state = request.POST.get('state', '').strip().upper()
    if not name or not state:
        return JsonResponse({'error': 'Name and state required'}, status=400)
    data = {
        'name': name,
        'state': state,
        'primary_platform': request.POST.get('primary_platform', 'tiktok').strip(),
        'tiktok_handle': request.POST.get('tiktok_handle', '').strip(),
        'youtube_handle': request.POST.get('youtube_handle', '').strip(),
        'youtube_channel_id': request.POST.get('youtube_channel_id', '').strip(),
        'instagram_handle': request.POST.get('instagram_handle', '').strip(),
        'twitter_handle': request.POST.get('twitter_handle', '').strip(),
        'substack_url': request.POST.get('substack_url', '').strip(),
        'website': request.POST.get('website', '').strip(),
        'email': request.POST.get('email', '').strip(),
        'follower_count': request.POST.get('follower_count', '').strip(),
        'description': request.POST.get('description', '').strip(),
        'notes': request.POST.get('notes', '').strip(),
        'is_active': request.POST.get('is_active', 'on') == 'on',
    }
    official_pk = request.POST.get('official_pk', '').strip()
    if official_pk:
        data['official_id'] = int(official_pk)
    else:
        data['official'] = None
    if pk:
        ContentCreator.objects.filter(pk=int(pk)).update(**data)
        return JsonResponse({'success': True, 'pk': int(pk)})
    else:
        obj = ContentCreator.objects.create(**data)
        return JsonResponse({'success': True, 'pk': obj.pk})


@staff_required
@require_POST
def king_delete_creator(request, pk):
    from .models import ContentCreator
    ContentCreator.objects.filter(pk=pk).delete()
    return JsonResponse({'success': True})


# ── User Profile ─────────────────────────────────────────────────

@login_required
def user_profile(request):
    from .models import UserProfile, AutoEmailLog
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        profile.display_name = request.POST.get('display_name', '').strip()
        profile.preferred_email = request.POST.get('preferred_email', '').strip()
        profile.phone = request.POST.get('phone', '').strip()
        profile.auto_email_enabled = request.POST.get('auto_email_enabled') == 'on'
        vv = request.POST.get('verdict_view', 'editorial')
        if vv in ('editorial', 'personal'):
            profile.verdict_view = vv
        address = request.POST.get('address', '').strip()

        if address and address != profile.address:
            match = _call_census_geocoder(address)
            if match:
                geographies = match.get('geographies', {})
                counties = geographies.get('Counties', [])
                if counties:
                    county_name = counties[0].get('NAME', '').replace(' County', '').strip()
                    state_fips = counties[0].get('STATE', '')
                    state_code = _FIPS_TO_STATE.get(state_fips, '')
                    profile.county = county_name
                    profile.state = state_code
                    profile.address_verified = True
                else:
                    profile.address_verified = False
            else:
                profile.address_verified = False
            profile.address = address
        elif not address:
            profile.address = ''
            profile.county = ''
            profile.state = ''
            profile.address_verified = False

        profile.save()
        auto_emails = AutoEmailLog.objects.filter(user=request.user)[:50]
        return render(request, 'core/profile.html', {'profile': profile, 'saved': True, 'auto_emails': auto_emails})

    auto_emails = AutoEmailLog.objects.filter(user=request.user)[:50]
    return render(request, 'core/profile.html', {'profile': profile, 'auto_emails': auto_emails})


@login_required
def api_profile(request):
    from .models import UserProfile
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    return JsonResponse({
        'display_name': profile.display_name,
        'preferred_email': profile.preferred_email,
        'phone': profile.phone,
        'address': profile.address,
        'county': profile.county,
        'state': profile.state,
        'address_verified': profile.address_verified,
    })


# ── Editor Access Requests ───────────────────────────────────────

@ratelimit(key='user', rate='3/d', method='POST', block=True)
@login_required
@require_POST
def request_editor_access(request):
    from .models import UserProfile
    from django.utils import timezone
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.editor_level >= 1:
        return JsonResponse({'error': 'You already have editor access.'}, status=400)
    if profile.requested_level is not None:
        return JsonResponse({'error': 'You already have a pending request.'}, status=400)
    level = int(request.POST.get('level', 1))
    if level not in (1, 2):
        level = 1
    profile.requested_level = level
    profile.request_reason = request.POST.get('reason', '').strip()[:1000]
    profile.request_date = timezone.now()
    profile.save(update_fields=['requested_level', 'request_reason', 'request_date'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_approve_access(request, pk):
    from .models import UserProfile
    profile = get_object_or_404(UserProfile, pk=pk)
    if profile.requested_level is None:
        return JsonResponse({'error': 'No pending request.'}, status=400)
    profile.editor_level = profile.requested_level
    profile.requested_level = None
    profile.request_reason = ''
    profile.request_date = None
    profile.save(update_fields=['editor_level', 'requested_level', 'request_reason', 'request_date'])
    return JsonResponse({'success': True, 'new_level': profile.editor_level})


@staff_required
@require_POST
def king_deny_access(request, pk):
    from .models import UserProfile
    profile = get_object_or_404(UserProfile, pk=pk)
    profile.requested_level = None
    profile.request_reason = ''
    profile.request_date = None
    profile.save(update_fields=['requested_level', 'request_reason', 'request_date'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_set_editor_level(request, pk):
    from .models import UserProfile
    profile = get_object_or_404(UserProfile, pk=pk)
    level = int(request.POST.get('level', 0))
    if level not in (0, 1, 2):
        return JsonResponse({'error': 'Invalid level.'}, status=400)
    profile.editor_level = level
    profile.save(update_fields=['editor_level'])
    return JsonResponse({'success': True, 'new_level': level})


# ── Questions API ────────────────────────────────────────────────

def questions_for_official(request, official_pk):
    from .models import Question, OfficialResponse
    official = get_object_or_404(Official, pk=official_pk)
    q_filter = Q(office=official.office, is_active=True)
    if official.status == 'candidate':
        q_filter &= Q(show_to_candidates=True)
    else:
        q_filter &= Q(show_to_incumbents=True)
    questions = Question.objects.filter(q_filter)
    result = []
    for q in questions:
        resp = OfficialResponse.objects.filter(question=q, official=official).first()
        item = {
            'id': q.pk,
            'text': q.text,
            'context': q.context,
        }
        if resp:
            item['response'] = {
                'text': resp.response_text,
                'date': resp.response_date.isoformat() if resp.response_date else None,
                'source': resp.get_source_display(),
                'source_url': resp.source_url,
                'status': resp.status,
            }
        result.append(item)
    county = ''
    if official.district and official.district.county:
        county = official.district.county.split(',')[0].strip()
    return JsonResponse({'questions': result, 'office': official.office.name, 'county': county})


@editor_required(1)
@require_POST
def submit_response(request):
    from .models import Question, OfficialResponse
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    question = get_object_or_404(Question, pk=data.get('question_id'))
    official = get_object_or_404(Official, pk=data.get('official_id'))

    resp, created = OfficialResponse.objects.update_or_create(
        question=question, official=official,
        defaults={
            'response_text': data.get('response_text', ''),
            'response_date': data.get('response_date') or None,
            'source': data.get('source', 'other'),
            'source_url': data.get('source_url', ''),
            'source_detail': data.get('source_detail', ''),
            'status': 'pending',
            'submitted_by': request.user,
        }
    )
    return JsonResponse({'success': True, 'created': created})


@staff_required
def king_questions(request):
    from .models import Question
    from collections import defaultdict
    questions = Question.objects.select_related('office', 'created_by').order_by('office__name', 'sort_order')
    offices = Office.objects.order_by('name')
    # Build county_json same pattern as contribute_page
    county_map = defaultdict(set)
    rows = (District.objects.filter(county__gt='')
            .values_list('state', 'county').distinct())
    for st, county_raw in rows:
        for part in county_raw.split(','):
            c = part.strip().title()
            if c:
                county_map[st].add(c)
    county_json = {st: sorted(counties) for st, counties in sorted(county_map.items())}
    return render(request, 'core/king_questions.html', {
        'questions': questions,
        'offices': offices,
        'states': US_STATES,
        'county_json': json.dumps(county_json),
    })


@staff_required
@require_POST
def king_create_question(request):
    from .models import Question
    office = get_object_or_404(Office, pk=request.POST.get('office_id'))
    text = request.POST.get('text', '').strip()
    context = request.POST.get('context', '').strip()
    if not text:
        return JsonResponse({'error': 'Question text required'}, status=400)
    Question.objects.create(
        office=office, text=text, context=context, created_by=request.user,
    )
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_toggle_question(request, pk):
    from .models import Question
    q = get_object_or_404(Question, pk=pk)
    q.is_active = not q.is_active
    q.save(update_fields=['is_active'])
    return JsonResponse({'success': True, 'is_active': q.is_active})


@staff_required
@require_POST
def king_toggle_question_field(request, pk):
    from .models import Question
    q = get_object_or_404(Question, pk=pk)
    field = request.POST.get('field', '')
    if field not in ('show_to_candidates', 'show_to_incumbents', 'show_in_ama'):
        return JsonResponse({'error': 'Invalid field'}, status=400)
    current = getattr(q, field)
    setattr(q, field, not current)
    q.save(update_fields=[field])
    return JsonResponse({'success': True, 'field': field, 'value': not current})


@staff_required
def king_api_officials(request):
    """GET /king/api/officials/?state=XX&county=YY — officials for picker."""
    state = request.GET.get('state', '').upper()
    county = request.GET.get('county', '').strip()
    if not state or not county:
        return JsonResponse({'officials': []})
    LEVEL_ORDER = {'federal': 0, 'state': 1, 'judicial': 2, 'county': 3,
                   'municipal': 4, 'township': 5, 'school': 6, 'special': 7}
    officials = (Official.objects
                 .filter(status='current', district__state=state, district__county__icontains=county)
                 .select_related('office', 'district'))
    result = []
    for o in officials:
        result.append({
            'id': o.pk,
            'name': f"{o.first_name} {o.last_name}",
            'office': o.office.name if o.office else '',
            'level': o.office.level if o.office else '',
            'party': o.get_party_display() if o.party else '',
            'photo_url': o.photo.url if o.photo else '',
        })
    result.sort(key=lambda x: (LEVEL_ORDER.get(x['level'], 99), x['office'], x['name']))
    return JsonResponse({'officials': result})


@staff_required
@require_POST
def king_bulk_create_questions(request):
    """POST /king/questions/bulk-create/ — create questions + pending responses for checked officials."""
    from .models import Question, OfficialResponse
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    questions_data = body.get('questions', [])
    if not questions_data:
        return JsonResponse({'error': 'No questions provided'}, status=400)
    q_count = 0
    r_count = 0
    pending_count = 0
    for qd in questions_data:
        text = qd.get('text', '').strip()
        context = qd.get('context', '').strip()
        responses = qd.get('responses', {})
        if not text or not responses:
            continue
        # Gather officials and group by office
        official_ids = [int(oid) for oid in responses.keys()]
        officials = Official.objects.filter(pk__in=official_ids).select_related('office')
        office_groups = {}
        for off in officials:
            office_groups.setdefault(off.office_id, []).append(off)
        for office_id, offs in office_groups.items():
            q, created = Question.objects.get_or_create(
                office_id=office_id, text=text,
                defaults={'context': context, 'created_by': request.user},
            )
            if created:
                q_count += 1
            for off in offs:
                resp_text = responses.get(str(off.pk), '').strip()
                _, r_created = OfficialResponse.objects.update_or_create(
                    question=q, official=off,
                    defaults={
                        'response_text': resp_text,
                        'source': 'email' if resp_text else 'other',
                        'status': 'verified' if resp_text else 'pending',
                        'submitted_by': request.user,
                    },
                )
                if r_created:
                    r_count += 1
                    if not resp_text:
                        pending_count += 1
    return JsonResponse({
        'success': True,
        'questions_created': q_count,
        'responses_created': r_count,
        'pending_count': pending_count,
    })


@staff_required
@require_POST
def king_send_question_emails(request):
    """POST /king/questions/send-emails/ — email questions to checked officials, create pending responses."""
    from .models import Question, OfficialResponse
    from django.core.mail import EmailMessage as DjangoEmail
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    questions_data = body.get('questions', [])
    if not questions_data:
        return JsonResponse({'error': 'No questions provided'}, status=400)

    # First, create questions + pending responses (same as bulk-create)
    q_objects = []  # (Question, [Official, ...])
    for qd in questions_data:
        text = qd.get('text', '').strip()
        context = qd.get('context', '').strip()
        responses = qd.get('responses', {})
        if not text or not responses:
            continue
        official_ids = [int(oid) for oid in responses.keys()]
        officials = Official.objects.filter(pk__in=official_ids).select_related('office')
        office_groups = {}
        for off in officials:
            office_groups.setdefault(off.office_id, []).append(off)
        for office_id, offs in office_groups.items():
            q, _ = Question.objects.get_or_create(
                office_id=office_id, text=text,
                defaults={'context': context, 'created_by': request.user},
            )
            for off in offs:
                resp_text = responses.get(str(off.pk), '').strip()
                OfficialResponse.objects.update_or_create(
                    question=q, official=off,
                    defaults={
                        'response_text': resp_text,
                        'source': 'email' if resp_text else 'other',
                        'status': 'verified' if resp_text else 'pending',
                        'submitted_by': request.user,
                    },
                )
            q_objects.append((q, list(officials)))

    # Build email list, then send all via one SMTP connection
    email_user = getattr(settings, 'EMAIL_HOST_USER', '')
    if not email_user:
        return JsonResponse({'error': 'No email credentials configured'}, status=500)

    emails_to_send = []  # (DjangoEmail, official, question)
    no_email_count = 0
    already_emailed = set()

    for q, officials in q_objects:
        for off in officials:
            if not off.email:
                no_email_count += 1
                continue
            key = (off.pk, q.pk)
            if key in already_emailed:
                continue
            already_emailed.add(key)

            off_name = f"{off.first_name} {off.last_name}"
            subject = f"Question from a constituent — {q.text[:80]}"
            body_text = (
                f"Dear {off_name},\n\n"
                f"A constituent has submitted the following question through Civic Mirror:\n\n"
                f"Question: {q.text}\n"
            )
            if q.context:
                body_text += f"\nContext: {q.context}\n"
            body_text += (
                f"\nYour response matters. If you'd like to answer publicly, "
                f"your response will appear on your Civic Mirror profile.\n\n"
                f"— Civic Mirror\n"
            )
            msg = DjangoEmail(
                subject=subject,
                body=body_text,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[off.email],
            )
            emails_to_send.append((msg, off, q))

    # Send all via single SMTP connection with timeout
    emails_sent = 0
    failed_count = 0
    smtp_error = ''
    if emails_to_send:
        from django.core.mail import get_connection
        try:
            connection = get_connection(timeout=10)
            connection.open()
            for msg, off, q in emails_to_send:
                try:
                    msg.connection = connection
                    msg.send(fail_silently=False)
                    emails_sent += 1
                    OfficialResponse.objects.filter(
                        question=q, official=off, status='pending',
                    ).update(source='email')
                except Exception as e:
                    failed_count += 1
                    logger.warning('King question email to %s failed: %s', off.email, e)
            connection.close()
        except Exception as e:
            failed_count = len(emails_to_send)
            smtp_error = str(e)
            logger.warning('SMTP connection failed: %s', e)

    result = {
        'success': True,
        'emails_sent': emails_sent,
        'no_email_count': no_email_count,
        'failed_count': failed_count,
    }
    if smtp_error:
        result['smtp_error'] = smtp_error
    return JsonResponse(result)


@staff_required
@require_POST
def king_state_link_preview(request):
    """POST /king/state-link-preview/ — scrape a URL and extract election-relevant items for preview."""
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    url = (body.get('url') or '').strip()
    state = (body.get('state') or '').strip().upper()
    if not url or not state:
        return JsonResponse({'error': 'URL and state required'}, status=400)

    # Fetch article text
    try:
        import urllib.request
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode('utf-8', errors='replace')
    except Exception as e:
        return JsonResponse({'error': f'Could not fetch URL: {e}'}, status=400)

    # Strip HTML tags for plain text
    import re
    text = re.sub(r'<script[^>]*>.*?</script>', '', raw, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) < 50:
        return JsonResponse({'error': 'Page had no readable content'}, status=400)

    # Use Gemini to extract election-relevant items
    import google.generativeai as genai
    import os
    api_key = os.environ.get('GEMINI_API_KEY', '')
    if not api_key:
        return JsonResponse({'error': 'GEMINI_API_KEY not set'}, status=500)

    genai.configure(api_key=api_key)
    state_name = US_STATES.get(state, state)
    prompt = f"""Extract ALL election-relevant facts from this article about {state_name}.
For each item, output a JSON object with:
- "title": short headline (e.g. "Early Voting Opens May 6" or "Party Ballot Selection Required for Primary")
- "description": 1-3 sentence explanation with the key details a voter needs to know
- "date": YYYY-MM-DD if a specific date is mentioned, or "" if it's general info
- "category": "election" if it's a specific election event/deadline, "info" if it's general voter knowledge

Return ONLY a JSON array of these objects. Extract every distinct fact — dates, deadlines, rules, requirements.
If the article mentions rules that apply statewide, include them even if the article focuses on one county.

Article text:
{text[:8000]}"""

    try:
        model = genai.GenerativeModel('gemini-2.0-flash')
        response = model.generate_content(prompt)
        result_text = response.text.strip()
        # Parse JSON from response
        if result_text.startswith('```'):
            result_text = re.sub(r'^```\w*\n?', '', result_text)
            result_text = re.sub(r'\n?```$', '', result_text)
        items = json.loads(result_text)
        if not isinstance(items, list):
            items = []
    except Exception as e:
        logger.error(f'Gemini extraction failed: {e}')
        return JsonResponse({'error': f'AI extraction failed: {e}'}, status=500)

    return JsonResponse({'success': True, 'items': items, 'source_url': url, 'state': state})


@staff_required
@require_POST
def king_state_link_post(request):
    """POST /king/state-link-post/ — fan out extracted items to all counties in a state."""
    from datetime import date as date_cls

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    state = (body.get('state') or '').strip().upper()
    items = body.get('items', [])
    source_url = (body.get('source_url') or '').strip()
    category_override = (body.get('category') or '').strip()

    if not state or not items:
        return JsonResponse({'error': 'State and items required'}, status=400)

    counties = get_counties_for_state(state)
    if not counties:
        return JsonResponse({'error': f'No counties found for {state}'}, status=400)

    created = 0
    for item in items:
        title = (item.get('title') or '').strip()
        if not title:
            continue
        description = (item.get('description') or '').strip()
        date_str = (item.get('date') or '').strip()
        category = category_override or item.get('category', 'info')
        if category not in ('meeting', 'election', 'community', 'info'):
            category = 'info'

        start_date = None
        if date_str:
            try:
                parts = date_str.split('-')
                start_date = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
            except (ValueError, IndexError):
                pass

        # If no date, use today as a placeholder
        if not start_date:
            from datetime import date
            start_date = date.today()

        for county in counties:
            # Dedup: skip if exact title+date+county already exists
            if CalendarEvent.objects.filter(
                title__iexact=title, start_date=start_date,
                state=state, county__iexact=county,
            ).exists():
                continue

            CalendarEvent.objects.create(
                title=title,
                description=description,
                start_date=start_date,
                state=state,
                county=county,
                category=category,
                source='state_drop',
                source_url=source_url,
                all_day=True,
            )
            created += 1

    return JsonResponse({
        'success': True, 'created': created,
        'message': f'{created} events created across {len(counties)} counties',
    })


@require_POST
def register_challenger(request):
    """POST /api/register-challenger/ — register a candidate to challenge an incumbent.

    Accepts multipart FormData (with optional photo) or JSON.
    """
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Login required'}, status=403)

    from .models import UserProfile

    # Accept either FormData or JSON
    if request.content_type and 'multipart' in request.content_type:
        data = request.POST
    else:
        try:
            data = json.loads(request.body)
        except (json.JSONDecodeError, TypeError):
            return JsonResponse({'error': 'Invalid request'}, status=400)

    incumbent_pk = data.get('incumbent_pk')
    if not incumbent_pk:
        return JsonResponse({'error': 'incumbent_pk required'}, status=400)
    incumbent = Official.objects.filter(pk=incumbent_pk, status='current').first()
    if not incumbent:
        return JsonResponse({'error': 'Incumbent not found'}, status=404)

    first_name = (data.get('first_name') or '').strip()
    last_name = (data.get('last_name') or '').strip()
    if not first_name or not last_name:
        return JsonResponse({'error': 'First and last name required'}, status=400)

    # One challenge per user — staff can register on behalf of anyone
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not request.user.is_staff and profile.candidate_official:
        return JsonResponse({'error': 'You can only challenge one seat'}, status=400)

    party = (data.get('party') or 'unknown').strip()
    email = (data.get('email') or '').strip()
    phone = (data.get('phone') or '').strip()

    candidate = Official.objects.create(
        first_name=first_name,
        last_name=last_name,
        party=party,
        email=email,
        phone=phone,
        status='candidate',
        candidate_for=incumbent,
        candidate_status='pending',
        office=incumbent.office,
        district=incumbent.district,
        verification_source='Challenger registration',
    )

    # Handle photo upload
    photo_file = request.FILES.get('photo')
    if photo_file:
        import uuid
        ext = os.path.splitext(photo_file.name)[1].lower() or '.jpg'
        if ext not in ('.jpg', '.jpeg', '.png', '.gif', '.webp'):
            ext = '.jpg'
        filename = f'officials/photos/{uuid.uuid4().hex}{ext}'
        candidate.photo.save(filename, photo_file, save=True)

    # Link to user profile only for non-staff self-registrations
    if not request.user.is_staff:
        profile.candidate_official = candidate
        profile.save(update_fields=['candidate_official'])

    ChangeLog.objects.create(
        official=candidate, changed_by=request.user,
        field_name='created', old_value='',
        new_value=f'Challenger registration vs {incumbent.first_name} {incumbent.last_name}',
    )

    # Auto-create watchlist entry for candidate monitoring
    watchlist_socials = {}
    for platform in ('facebook', 'instagram', 'twitter'):
        url = (data.get(platform) or '').strip()
        if url:
            watchlist_socials[platform] = url
    CandidateWatchlist.objects.create(
        candidate_name=f'{first_name} {last_name}',
        official=candidate,
        state=incumbent.district.state if incumbent.district else '',
        county=incumbent.district.county if incumbent.district else '',
        office_sought=str(incumbent.office) if incumbent.office else '',
        incumbent=incumbent,
        source='challenger',
        status='active',
        socials=watchlist_socials,
        added_by=request.user,
    )

    # Staff registrations auto-approve
    if request.user.is_staff:
        candidate.candidate_status = 'approved'
        candidate.save(update_fields=['candidate_status'])
        return JsonResponse({'success': True, 'pk': candidate.pk, 'message': 'Challenger added and approved'})
    return JsonResponse({'success': True, 'pk': candidate.pk, 'message': 'Registration pending approval'})


@staff_required
@require_POST
def king_approve_challenger(request, pk):
    """Approve a pending challenger — set candidate_status='approved', send invite email."""
    import secrets
    from django.utils import timezone
    from datetime import timedelta

    candidate = get_object_or_404(Official, pk=pk, status='candidate', candidate_status='pending')
    candidate.candidate_status = 'approved'
    candidate.save(update_fields=['candidate_status'])

    # Auto-create OfficialInvite + send email if candidate has email
    invite_url = ''
    if candidate.email:
        token = secrets.token_urlsafe(32)
        invite = OfficialInvite.objects.create(
            official=candidate,
            token=token,
            email_sent_to=candidate.email,
            invited_by=request.user,
            expires_at=timezone.now() + timedelta(days=7),
        )
        invite_url = f'/welcome/{token}/'
        # Send email
        try:
            from django.core.mail import send_mail
            from django.conf import settings
            site_url = 'https://determined-presence-production-cd4f.up.railway.app'
            send_mail(
                'Your Civic Mirror Candidate Profile',
                f'Congratulations! Your candidacy challenge has been approved on Civic Mirror.\n\n'
                f'Complete your profile here: {site_url}{invite_url}\n\n'
                f'This link expires in 7 days.\n\n'
                f'— Civic Mirror',
                settings.DEFAULT_FROM_EMAIL,
                [candidate.email],
                fail_silently=True,
            )
        except Exception:
            pass

    return JsonResponse({'success': True, 'invite_url': invite_url})


@staff_required
@require_POST
def king_reject_challenger(request, pk):
    """Reject a pending challenger."""
    candidate = get_object_or_404(Official, pk=pk, status='candidate', candidate_status='pending')
    candidate.candidate_status = 'rejected'
    candidate.save(update_fields=['candidate_status'])
    return JsonResponse({'success': True})


@editor_required(1)
def find_contact(request, pk):
    """Search the web for an official's contact info and extract emails/phones/websites."""
    import re, urllib.request, urllib.parse
    from html import unescape

    official = get_object_or_404(Official, pk=pk)
    name = f'{official.first_name} {official.last_name}'
    office = official.office.name if official.office else ''
    county = ''
    state = ''
    if official.district:
        county = (official.district.county or '').split(',')[0].strip()
        state = official.district.state or ''

    # Build search query like a human would
    parts = [f'"{name}"', office]
    if county:
        parts.append(f'{county} County')
    if state:
        parts.append(US_STATES.get(state, state))
    parts.append('contact email')
    query = ' '.join(parts)

    # What we already have
    existing = {
        'email': official.email or '',
        'phone': official.phone or '',
        'website': official.website or '',
    }

    # Search DuckDuckGo HTML
    encoded = urllib.parse.quote(query)
    search_url = f'https://html.duckduckgo.com/html/?q={encoded}'
    headers = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'}

    gov_emails = set()  # Only emails from .gov domains
    gov_phones = set()  # Only phones from .gov pages
    search_results = []  # All results for the user to browse

    # Trusted government domain patterns
    GOV_DOMAINS = ('.gov', '.us', '.state.', '.county.', '.city.')

    try:
        req = urllib.request.Request(search_url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode('utf-8', errors='replace')

        # Extract result titles + URLs from DDG HTML
        # DDG format: <a class="result__a" href="...">Title</a>
        results_raw = re.findall(
            r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
            html, re.DOTALL
        )
        skip_domains = {'duckduckgo.com', 'google.com', 'bing.com'}

        for raw_url, raw_title in results_raw:
            # Unwrap DDG redirect
            uddg = re.search(r'uddg=([^&]+)', raw_url)
            url = urllib.parse.unquote(uddg.group(1)) if uddg else raw_url
            if not url.startswith('http'):
                continue
            domain = re.sub(r'^https?://', '', url).split('/')[0]
            if any(s in domain for s in skip_domains):
                continue
            # Clean title HTML
            title = re.sub(r'<[^>]+>', '', raw_title).strip()
            is_gov = any(g in domain.lower() for g in GOV_DOMAINS)
            search_results.append({
                'url': url,
                'title': title,
                'domain': domain,
                'is_gov': is_gov,
            })

        # Only scrape .gov pages for emails — these are trustworthy sources
        for result in search_results:
            if not result['is_gov']:
                continue
            try:
                req2 = urllib.request.Request(result['url'], headers=headers)
                with urllib.request.urlopen(req2, timeout=8) as resp2:
                    page = resp2.read().decode('utf-8', errors='replace')
                emails = re.findall(
                    r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', page
                )
                junk_local = {'noreply', 'no-reply', 'webmaster', 'postmaster',
                              'admin', 'test', 'example', 'user', 'email',
                              'name', 'info', 'support', 'contact', 'help'}
                junk_domain = {'duckduckgo.com', 'google.com', 'bing.com',
                               'sentry.io', 'wordpress.com', 'wixpress.com',
                               'squarespace.com', 'w3.org', 'schema.org'}
                for e in emails:
                    e = e.lower()
                    local = e.split('@')[0]
                    e_domain = e.split('@')[1] if '@' in e else ''
                    if (local not in junk_local
                            and e_domain not in junk_domain
                            and not e.endswith(('.png', '.jpg', '.gif', '.css', '.js'))):
                        gov_emails.add(e)
                        result['has_contact'] = True
                # Extract phone numbers (US format)
                phones = re.findall(
                    r'(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', page
                )
                for p in phones:
                    digits = re.sub(r'\D', '', p)
                    if len(digits) == 10 or (len(digits) == 11 and digits[0] == '1'):
                        if len(digits) == 11:
                            digits = digits[1:]
                        formatted = f'({digits[:3]}) {digits[3:6]}-{digits[6:]}'
                        gov_phones.add(formatted)
                        result['has_contact'] = True
            except Exception:
                continue

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Search failed: {str(e)}',
            'existing': existing,
            'results': [],
            'gov_emails': [],
            'gov_phones': [],
        })

    return JsonResponse({
        'success': True,
        'query': query,
        'existing': existing,
        'gov_emails': sorted(gov_emails),
        'gov_phones': sorted(gov_phones),
        'results': search_results[:10],
    })


@cache_page(300)  # 5 min
def issue_bills_api(request, issue_id):
    """Bills tagged with an issue (+ children), scoped to a state. Also supports ?pks= for direct lookup."""
    state = request.GET.get('state', '').upper()
    pks_param = request.GET.get('pks', '')

    # Direct bill lookup by PKs (for search results)
    if pks_param:
        try:
            pk_list = [int(x) for x in pks_param.split(',') if x.strip()]
        except ValueError:
            pk_list = []
        if pk_list:
            bills_qs = MediaItem.objects.filter(pk__in=pk_list, media_type='bill')
            # Build response with same format
            bills = []
            for item in bills_qs:
                sponsor_links = (
                    MediaItemOfficial.objects
                    .filter(media_item=item, role__in=['sponsor', 'cosponsor', 'companion_sponsor'])
                    .select_related('official', 'official__office', 'official__district')
                )
                sponsors = []
                for link in sponsor_links:
                    off = link.official
                    sponsors.append({
                        'pk': off.pk,
                        'name': f"{off.first_name} {off.last_name}",
                        'party': off.party[0].upper() if off.party else '',
                        'email': off.email,
                        'website': off.website,
                        'office': off.office.name if off.office else '',
                    })
                summary = item.content_text[:300] if item.content_text else ''
                bills.append({
                    'id': item.pk, 'title': item.title, 'bill_id': item.bill_id or '',
                    'content_text': summary, 'verdict': item.verdict,
                    'summary': (item.summary or '')[:300],
                    'summary_liberal': (item.summary_liberal or '')[:300],
                    'summary_conservative': (item.summary_conservative or '')[:300],
                    'bill_stage': item.bill_stage or '',
                    'external_url': item.external_url or item.source_url or '',
                    'sponsors': sponsors,
                })
            return JsonResponse({'bills': bills, 'issue_name': 'Search results', 'children': []})

    try:
        issue = Issue.objects.get(pk=issue_id)
    except Issue.DoesNotExist:
        return JsonResponse({'error': 'Issue not found'}, status=404)

    child_issues = Issue.objects.filter(parent_id=issue_id)
    issue_ids = [issue_id] + list(child_issues.values_list('pk', flat=True))

    bills_qs = (
        MediaItem.objects
        .filter(media_type='bill', issues__pk__in=issue_ids)
        .distinct()
    )
    if state:
        bills_qs = bills_qs.filter(
            mediaitemofficial__official__district__state=state
        ).distinct()

    bills_qs = bills_qs.order_by('-created_at')[:200]

    bills = []
    for item in bills_qs:
        sponsor_links = (
            MediaItemOfficial.objects
            .filter(media_item=item, role__in=['sponsor', 'cosponsor', 'companion_sponsor'])
            .select_related('official', 'official__office', 'official__district')
        )
        sponsors = []
        for link in sponsor_links:
            off = link.official
            sponsors.append({
                'pk': off.pk,
                'name': f"{off.first_name} {off.last_name}",
                'party': off.party[0].upper() if off.party else '',
                'email': off.email,
                'website': off.website,
                'office': off.office.name if off.office else '',
            })
        summary = item.content_text[:300] if item.content_text else ''
        bills.append({
            'id': item.pk,
            'title': item.title,
            'bill_id': item.bill_id or '',
            'content_text': summary,
            'verdict': item.verdict,
            'summary': (item.summary or '')[:300],
            'summary_liberal': (item.summary_liberal or '')[:300],
            'summary_conservative': (item.summary_conservative or '')[:300],
            'bill_stage': item.bill_stage or '',
            'external_url': item.external_url or item.source_url or '',
            'sponsors': sponsors,
        })

    children = []
    for child in child_issues.order_by('sort_order', 'name'):
        count = MediaItem.objects.filter(media_type='bill', issues=child)
        if state:
            count = count.filter(
                mediaitemofficial__official__district__state=state
            )
        c = count.distinct().count()
        if c > 0:
            children.append({'id': child.pk, 'name': child.name, 'bill_count': c})

    return JsonResponse({
        'bills': bills,
        'issue_name': issue.name,
        'children': children,
    })


def basin_swipe(request):
    """Return summarized bills for LegisSwipe swipe cards.

    Filters: is_summarized=True, is_fluff=False, has summary text.
    Accepts: limit, state (2-letter), level (federal/state).
    Returns randomized pool for pair selection.
    """
    import random

    limit = min(int(request.GET.get('limit', '40')), 100)
    state = request.GET.get('state', '').upper()
    level = request.GET.get('level', '').lower()

    qs = MediaItem.objects.filter(
        media_type='bill',
        is_summarized=True,
        is_fluff=False,
    ).exclude(summary='').exclude(summary='[fluff]')

    if level in ('federal', 'state'):
        qs = qs.filter(bill_level=level)
    if state and len(state) == 2:
        qs = qs.filter(bill_state_code=state)

    # Random sample: pick random offset into the result set
    total = qs.count()
    if total == 0:
        return JsonResponse({'bills': []})

    # Grab a bigger window and shuffle for randomness
    pool_size = min(limit * 3, total)
    offset = random.randint(0, max(0, total - pool_size))
    items = list(qs.order_by('pk')[offset:offset + pool_size])
    random.shuffle(items)
    items = items[:limit]

    bills = []
    for item in items:
        bills.append({
            'id': item.pk,
            'cm_pk': item.pk,
            'external_id': item.bill_id or '',
            'bill_number': _extract_bill_number(item),
            'title': item.title or 'Untitled',
            'summary': (item.summary or '')[:500],
            'summary_liberal': (item.summary_liberal or '')[:500],
            'summary_conservative': (item.summary_conservative or '')[:500],
            'impact_line': item.impact_line or '',
            'impact_line_liberal': item.impact_line_liberal or '',
            'impact_line_conservative': item.impact_line_conservative or '',
            'sponsor_name': item.bill_sponsor_name or '',
            'sponsor_party': (item.bill_sponsor_party or '')[:1].upper(),
            'sponsor_state': item.bill_sponsor_state or '',
            'level': item.bill_level or '',
            'state': item.bill_state_code or '',
            'stage': item.bill_stage or '',
            'source': item.bill_source or '',
            'is_hot': item.is_hot,
            'hot_score': item.hot_score or 0,
            'url': item.external_url or item.source_url or '',
        })

    return JsonResponse({'bills': bills})


def hot_bills_api(request):
    """Return bills marked as hot, optionally filtered by state.

    When no state filter is given, diversifies results so no single state
    dominates the carousel — picks the top bill per state first, then fills
    remaining slots by score.
    """
    state = request.GET.get('state', '').upper()
    level = request.GET.get('level', '').lower()  # federal / state
    limit = int(request.GET.get('limit', '50'))

    base_qs = MediaItem.objects.filter(media_type='bill', is_hot=True)

    if level:
        base_qs = base_qs.filter(bill_level=level)

    if state:
        base_qs = base_qs.filter(bill_state_code=state)
        items = list(base_qs.order_by('-hot_score', '-hot_date')[:limit])
    else:
        # Diversify: pick top bill per state, then fill remaining by score.
        all_hot = list(
            base_qs.order_by('-hot_score', '-hot_date')[:200]
        )

        # Pick top bill per state first, then fill with remaining by score
        seen_states = set()
        top_per_state = []
        remainder = []
        for item in all_hot:
            st = item.bill_state_code
            if st and st not in seen_states:
                seen_states.add(st)
                top_per_state.append(item)
            else:
                remainder.append(item)

        picked_pks = set()
        items = []
        for item in top_per_state:
            if len(items) >= limit:
                break
            items.append(item)
            picked_pks.add(item.pk)
        for item in remainder:
            if len(items) >= limit:
                break
            if item.pk not in picked_pks:
                items.append(item)
                picked_pks.add(item.pk)
        items.sort(key=lambda x: x.hot_score or 0, reverse=True)

    # Build response
    # Batch-fetch companion bills
    item_pks = [item.pk for item in items]
    companion_map = {}
    companion_ids = [item.companion_bill_id for item in items if item.companion_bill_id]
    if companion_ids:
        for comp in MediaItem.objects.filter(pk__in=companion_ids).only('pk', 'bill_number', 'bill_stage'):
            companion_map[comp.pk] = {'bill_number': _extract_bill_number(comp), 'bill_stage': comp.bill_stage or ''}

    # Batch-fetch sponsor officials for all items
    sponsor_map = {}
    sponsor_links = (
        MediaItemOfficial.objects
        .filter(media_item_id__in=item_pks, role__in=['sponsor', 'cosponsor'])
        .select_related('official', 'official__office', 'official__district')
    )
    for link in sponsor_links:
        sponsor_map.setdefault(link.media_item_id, []).append(link)

    bills = []
    for item in items:
        bill_state = item.bill_state_code or state

        plain_summary = item.summary or item.content_text or ''
        if plain_summary == '[fluff]':
            plain_summary = ''

        # Build sponsors array from joins (for click-to-view), fall back to stored fields
        sponsors = []
        sponsor_state = ''
        links = sponsor_map.get(item.pk, [])
        for link in links:
            off = link.official
            if not sponsor_state and off.district and off.district.state:
                sponsor_state = off.district.state
            sponsors.append({
                'pk': off.pk,
                'name': f"{off.first_name} {off.last_name}",
                'party': off.party[0].upper() if off.party else '',
                'email': off.email or '',
                'office': off.office.name if off.office else '',
            })
        if not sponsors and item.bill_sponsor_name:
            sponsors.append({
                'pk': 0,
                'name': item.bill_sponsor_name,
                'party': (item.bill_sponsor_party or '')[:1].upper(),
                'office': '',
            })

        # For federal bills, use sponsor's state as the link target
        link_state = bill_state or sponsor_state or item.bill_sponsor_state

        bills.append({
            'id': item.pk,
            'title': item.title,
            'bill_number': _extract_bill_number(item),
            'bill_id': item.bill_id or '',
            'content_text': plain_summary[:300],
            'summary': (item.summary or '')[:300],
            'summary_liberal': (item.summary_liberal or '')[:300],
            'summary_conservative': (item.summary_conservative or '')[:300],
            'impact_line': item.impact_line or '',
            'impact_line_liberal': item.impact_line_liberal or '',
            'impact_line_conservative': item.impact_line_conservative or '',
            'verdict': item.verdict,
            'bill_stage': item.bill_stage or '',
            'bill_level': item.bill_level or '',
            'hot_score': item.hot_score,
            'state': link_state,
            'external_url': item.external_url or item.source_url or '',
            'sponsors': sponsors,
            'companion': companion_map.get(item.companion_bill_id) if item.companion_bill_id else None,
        })

    return JsonResponse({'bills': bills})


# ── Auto-Email Mailing System ───────────────────────────────────

AUTO_EMAIL_THRESHOLD = 10


@require_POST
@ratelimit(key='user', rate='60/h', method='POST', block=True)
def record_bill_preference(request):
    """Record a bill support/oppose encounter. Fires auto-emails at threshold."""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'login_required'}, status=401)

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    bill_pk = data.get('bill_pk')
    stance = data.get('stance')
    if not bill_pk or stance not in ('support', 'oppose'):
        return JsonResponse({'error': 'bill_pk and stance (support/oppose) required'}, status=400)

    from .models import UserAction, UserProfile, AutoEmailLog
    bill = get_object_or_404(MediaItem, pk=bill_pk)

    action, created = UserAction.objects.get_or_create(
        user=request.user, bill=bill,
        defaults={'stance': stance, 'encounter_count': 1},
    )
    if not created:
        action.encounter_count += 1
        action.stance = stance  # update to latest stance
        action.save(update_fields=['encounter_count', 'stance'])

    auto_email_just_fired = False
    emails_sent = []

    if (action.encounter_count >= AUTO_EMAIL_THRESHOLD
            and not action.auto_email_sent):
        try:
            profile = request.user.profile
        except UserProfile.DoesNotExist:
            profile = None

        if profile and profile.auto_email_enabled:
            emails_sent = _send_auto_emails(request.user, profile, bill)
            from django.utils import timezone
            action.auto_email_sent = True
            action.auto_email_sent_at = timezone.now()
            action.save(update_fields=['auto_email_sent', 'auto_email_sent_at'])
            auto_email_just_fired = True

    return JsonResponse({
        'encounter_count': action.encounter_count,
        'threshold': AUTO_EMAIL_THRESHOLD,
        'auto_email_sent': action.auto_email_sent,
        'auto_email_just_fired': auto_email_just_fired,
        'emails_sent': emails_sent,
    })


def _send_auto_emails(user, profile, bill):
    """Send neutral auto-emails to user's reps + bill sponsors."""
    from .models import AutoEmailLog
    from django.core.mail import EmailMessage

    state = profile.state
    if not state:
        return []

    # Gather recipients: state + federal reps with emails
    reps = Official.objects.filter(
        district__state=state,
        office__level__in=['state', 'federal'],
        status='active',
    ).exclude(email='').select_related('office', 'district')

    # Bill sponsors
    sponsor_links = MediaItemOfficial.objects.filter(
        media_item=bill, role='sponsor',
    ).select_related('official__office', 'official__district')
    sponsor_officials = [link.official for link in sponsor_links if link.official.email]

    # Build recipient list with roles, dedup by email
    recipients = {}
    for off in reps:
        if off.email and off.email not in recipients:
            recipients[off.email] = (off, 'rep')
    for off in sponsor_officials:
        if off.email and off.email not in recipients:
            recipients[off.email] = (off, 'sponsor')

    bill_title = bill.title or bill.bill_id or f'Bill #{bill.pk}'
    bill_state = state

    # Build signature
    sig_parts = ['\n\nSincerely,']
    if profile.display_name:
        sig_parts.append(profile.display_name)
    if profile.address:
        sig_parts.append(profile.address)
    if profile.preferred_email:
        sig_parts.append(profile.preferred_email)
    if profile.phone:
        sig_parts.append(profile.phone)
    signature = '\n'.join(sig_parts)

    email_user = getattr(settings, 'EMAIL_HOST_USER', '')
    reply_to = profile.preferred_email or ''
    emails_sent = []

    for email_addr, (official, role) in recipients.items():
        off_name = f"{official.first_name} {official.last_name}"
        subject = f"A bill that matters to me: {bill_title}"
        body = (
            f"Dear {off_name},\n\n"
            f"Of all the bills in {bill_state} right now, {bill_title} is one "
            f"that matters most to me. I wanted you to know that this legislation "
            f"is on my radar and I'm paying attention to how it progresses."
            f"{signature}"
        )

        status = 'sent'
        error_msg = ''

        if email_user:
            try:
                msg = EmailMessage(
                    subject=subject,
                    body=body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[email_addr],
                    reply_to=[reply_to] if reply_to else [],
                )
                msg.send(fail_silently=False)
            except Exception as e:
                status = 'failed'
                error_msg = str(e)
                logger.warning('Auto-email to %s failed: %s', email_addr, e)
        else:
            status = 'mailto'

        log = AutoEmailLog.objects.create(
            user=user,
            bill=bill,
            official=official,
            official_email=email_addr,
            official_name=off_name,
            official_role=role,
            status=status,
            error_message=error_msg,
        )
        emails_sent.append({
            'name': off_name,
            'email': email_addr,
            'role': role,
            'status': status,
        })

    return emails_sent


@login_required
def my_auto_emails(request):
    """Return last 100 auto-email logs for the authenticated user."""
    from .models import AutoEmailLog
    logs = AutoEmailLog.objects.filter(user=request.user)[:100]
    result = []
    for log in logs:
        result.append({
            'bill_title': log.bill.title if log.bill else '',
            'bill_id': log.bill.bill_id if log.bill else '',
            'official_name': log.official_name,
            'official_role': log.get_official_role_display(),
            'status': log.get_status_display(),
            'date': log.created_at.strftime('%Y-%m-%d %H:%M'),
        })
    return JsonResponse({'emails': result})


@ratelimit(key='ip', rate='10/h', method='POST', block=True)
def signup(request):
    """Public signup page — creates User + UserProfile, geocodes address."""
    from django.contrib.auth import login
    from django.db import transaction
    from .models import InviteCode, UserProfile

    errors = {}

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')
        display_name = request.POST.get('display_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        address = request.POST.get('address', '').strip()
        auto_email = request.POST.get('auto_email_enabled') == 'on'
        invite_code_str = request.POST.get('invite_code', '').strip()

        # Validation
        if not username:
            errors['username'] = 'Username is required.'
        elif User.objects.filter(username=username).exists():
            errors['username'] = 'That username is already taken.'
        if not password:
            errors['password'] = 'Password is required.'
        else:
            try:
                validate_password(password)
            except ValidationError as e:
                errors['password'] = ' '.join(e.messages)
        if password and password != password2:
            errors['password2'] = 'Passwords do not match.'
        if not display_name:
            errors['display_name'] = 'Display name is required.'
        if not email:
            errors['email'] = 'Email is required.'
        if not address:
            errors['address'] = 'Home address is required.'

        # Validate invite code if provided
        invite = None
        if invite_code_str:
            try:
                invite = InviteCode.objects.get(code__iexact=invite_code_str)
                if not invite.is_valid():
                    errors['invite_code'] = 'That invite code has been used up.'
                    invite = None
            except InviteCode.DoesNotExist:
                errors['invite_code'] = 'Invalid invite code.'

        if not errors:
            editor_level = invite.editor_level if invite else 0

            # Geocode address
            county = ''
            state = ''
            address_verified = False
            match = _call_census_geocoder(address)
            if match:
                geographies = match.get('geographies', {})
                counties = geographies.get('Counties', [])
                if counties:
                    county = counties[0].get('NAME', '').replace(' County', '').strip()
                    state_fips = counties[0].get('STATE', '')
                    state = _FIPS_TO_STATE.get(state_fips, '')
                    address_verified = True

            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    password=password,
                    email=email,
                )
                UserProfile.objects.create(
                    user=user,
                    display_name=display_name,
                    preferred_email=email,
                    phone=phone,
                    address=address,
                    county=county,
                    state=state,
                    address_verified=address_verified,
                    auto_email_enabled=auto_email,
                    editor_level=editor_level,
                )
                if invite:
                    invite.times_used += 1
                    invite.save()

            login(request, user)
            return redirect('home')

    return render(request, 'core/signup.html', {
        'errors': errors,
        'post': request.POST if request.method == 'POST' else {},
    })


# ── Calendar API ─────────────────────────────────────────────────────

def _ics_escape(text):
    """Escape text for iCalendar format."""
    return text.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')


def _build_ics_string(events):
    """Build a valid .ics string from a list of event dicts.
    Each dict: title, start_date, start_time, end_date, end_time, all_day,
               description, location, uid"""
    lines = [
        'BEGIN:VCALENDAR',
        'VERSION:2.0',
        'PRODID:-//CivicMirror//Calendar//EN',
    ]
    for ev in events:
        lines.append('BEGIN:VEVENT')
        uid = ev.get('uid') or str(uuid.uuid4())
        lines.append(f'UID:{uid}')
        sd = ev['start_date']
        if ev.get('all_day') or not ev.get('start_time'):
            lines.append(f'DTSTART;VALUE=DATE:{sd.strftime("%Y%m%d")}')
            ed = ev.get('end_date') or sd
            lines.append(f'DTEND;VALUE=DATE:{ed.strftime("%Y%m%d")}')
        else:
            st = ev['start_time']
            lines.append(f'DTSTART:{sd.strftime("%Y%m%d")}T{st.strftime("%H%M%S")}')
            if ev.get('end_date') and ev.get('end_time'):
                lines.append(f'DTEND:{ev["end_date"].strftime("%Y%m%d")}T{ev["end_time"].strftime("%H%M%S")}')
        lines.append(f'SUMMARY:{_ics_escape(ev["title"])}')
        if ev.get('description'):
            lines.append(f'DESCRIPTION:{_ics_escape(ev["description"])}')
        if ev.get('location'):
            lines.append(f'LOCATION:{_ics_escape(ev["location"])}')
        lines.append('END:VEVENT')
    lines.append('END:VCALENDAR')
    return '\r\n'.join(lines)


def state_calendar_api(request, state_code):
    """GET /api/state-calendar/<state>/ — all events for a state, grouped by county."""
    from datetime import date
    state_code = state_code.upper()
    today = date.today()

    events = list(
        CalendarEvent.objects
        .filter(state=state_code, start_date__gte=today)
        .values(
            'id', 'title', 'description', 'category', 'start_date', 'start_time',
            'end_date', 'end_time', 'all_day', 'location_name', 'location_address',
            'county', 'municipality', 'meeting_body', 'notes', 'source',
            'source_url', 'agenda_url', 'minutes_url', 'recurring_note',
            'video_url', 'cover_image_url',
            'candidate_watchlist_id', 'candidate_watchlist__candidate_name',
        )
        .order_by('start_date', 'start_time')
    )

    # Serialize dates/times
    for e in events:
        e['start_date'] = str(e['start_date']) if e['start_date'] else None
        e['end_date'] = str(e['end_date']) if e['end_date'] else None
        e['start_time'] = str(e['start_time'])[:5] if e['start_time'] else None
        e['end_time'] = str(e['end_time'])[:5] if e['end_time'] else None

    # Collect unique counties for filter dropdown
    counties = sorted(set(e['county'] for e in events if e['county']))

    return JsonResponse({
        'events': events,
        'counties': counties,
        'total': len(events),
    })


def calendar_events_api(request, state_code, county_name):
    """GET /api/calendar/<state>/<county>/ — list events + auto election dates."""
    from datetime import date, timedelta
    state_code = state_code.upper()
    county_decoded = urllib.parse.unquote(county_name)

    # Manual / imported events
    events = list(
        CalendarEvent.objects
        .filter(state=state_code, county__iexact=county_decoded)
        .values(
            'id', 'title', 'description', 'category', 'start_date', 'start_time',
            'end_date', 'end_time', 'all_day', 'location_name', 'location_address',
            'agenda_url', 'minutes_url', 'meeting_body', 'notes', 'source',
            'source_url', 'recurring_note', 'municipality',
            'candidate_watchlist_id', 'candidate_watchlist__candidate_name',
        )
    )

    # Auto-generate election dates from District fields
    county_match = (
        Q(county__iexact=county_decoded) |
        Q(county__startswith=f'{county_decoded},') |
        Q(county__endswith=f',{county_decoded}') |
        Q(county__contains=f',{county_decoded},')
    )
    statewide_q = Q(county__in=['', 'Statewide'], office__level__in=['state', 'federal', 'judicial'])
    districts = (
        District.objects
        .filter(state=state_code)
        .filter(county_match | statewide_q)
        .select_related('office')
    )
    DATE_FIELDS = [
        ('primary_date', 'Primary Election'),
        ('general_date', 'General Election'),
        ('runoff_date', 'Runoff Election'),
        ('voter_registration_deadline', 'Voter Registration Deadline'),
        ('primary_filing_deadline', 'Filing Deadline (Primary)'),
        ('general_filing_deadline', 'Filing Deadline (General)'),
        ('early_voting_start', 'Early Voting Begins'),
        ('early_voting_end', 'Early Voting Ends'),
    ]
    # Group offices by (date_field, date) so we show one event per election date
    election_groups = {}  # (field, date_str) → list of office names
    for d in districts:
        for field, label in DATE_FIELDS:
            dt = getattr(d, field, None)
            if dt:
                key = (field, str(dt))
                if key not in election_groups:
                    election_groups[key] = {'label': label, 'date': dt, 'field': field, 'offices': []}
                office_name = d.office.name if d.office else ''
                if office_name and office_name not in election_groups[key]['offices']:
                    election_groups[key]['offices'].append(office_name)

    for key, info in election_groups.items():
        office_count = len(info['offices'])
        if office_count == 0:
            title = info['label']
        elif office_count <= 3:
            title = f'{info["label"]} — {", ".join(info["offices"])}'
        else:
            title = f'{info["label"]} — {office_count} offices on the ballot'
        events.append({
            'id': f'election-{info["field"]}-{info["date"]}',
            'title': title,
            'description': ', '.join(info['offices']) if office_count > 3 else '',
            'category': 'election',
            'start_date': info['date'],
            'start_time': None,
            'end_date': None,
            'end_time': None,
            'all_day': True,
            'location_name': '',
            'location_address': '',
            'agenda_url': '',
            'minutes_url': '',
            'meeting_body': '',
            'notes': '',
            'source': 'district_auto',
            'source_url': '',
            'recurring_note': '',
            'municipality': '',
        })

    # Suppress auto-generated election events when a real DB election event
    # exists on the same date (user uploaded a better version)
    real_election_dates = set()
    for ev in events:
        if isinstance(ev.get('id'), int) and ev.get('category') == 'election' and ev.get('start_date'):
            real_election_dates.add(ev['start_date'])
    if real_election_dates:
        events = [ev for ev in events
                  if isinstance(ev.get('id'), int) or
                  ev.get('category') != 'election' or
                  ev.get('start_date') not in real_election_dates]

    # Serialize dates
    for ev in events:
        for k in ('start_date', 'end_date'):
            if ev.get(k) and hasattr(ev[k], 'isoformat'):
                ev[k] = ev[k].isoformat()
        for k in ('start_time', 'end_time'):
            if ev.get(k) and hasattr(ev[k], 'isoformat'):
                ev[k] = ev[k].isoformat()

    events.sort(key=lambda e: (e.get('start_date') or '', e.get('start_time') or ''))
    return JsonResponse({'events': events})


def calendar_event_detail(request, pk):
    """GET /api/calendar/event/<pk>/ — full event detail."""
    ev = get_object_or_404(CalendarEvent, pk=pk)
    data = {
        'id': ev.pk,
        'title': ev.title,
        'description': ev.description,
        'category': ev.category,
        'state': ev.state,
        'county': ev.county,
        'municipality': ev.municipality,
        'start_date': ev.start_date.isoformat() if ev.start_date else None,
        'start_time': ev.start_time.isoformat() if ev.start_time else None,
        'end_date': ev.end_date.isoformat() if ev.end_date else None,
        'end_time': ev.end_time.isoformat() if ev.end_time else None,
        'all_day': ev.all_day,
        'location_name': ev.location_name,
        'location_address': ev.location_address,
        'agenda_url': ev.agenda_url,
        'minutes_url': ev.minutes_url,
        'meeting_body': ev.meeting_body,
        'notes': ev.notes,
        'source': ev.source,
        'source_url': ev.source_url,
        'recurring_note': ev.recurring_note,
        'video_url': ev.video_url,
        'cover_image_url': ev.cover_image_url,
    }
    # Look up CalendarSource for video_url and source name
    video_url = ''
    source_name = ''
    if ev.source_url:
        cs = CalendarSource.objects.filter(url=ev.source_url).first()
        if cs:
            video_url = cs.video_url or ''
            source_name = cs.name or ''
    # Candidate YouTube from watchlist socials
    candidate_name = ''
    if ev.candidate_watchlist:
        candidate_name = ev.candidate_watchlist.candidate_name or ''
        if not video_url:
            socials = ev.candidate_watchlist.socials or {}
            video_url = socials.get('youtube', '')
    data['video_url'] = video_url
    data['source_name'] = source_name
    data['candidate_name'] = candidate_name

    # ── MediaUsage: richer video list for col 3 ──
    # 1. Event-specific usages (linked to this CalendarEvent)
    # 2. Meeting-body match for this county
    # 3. County-level fallbacks (no specific event or body)
    videos = []
    seen_urls = set()
    if ev.county:
        usages = (
            MediaUsage.objects
            .filter(
                context='cal_event',
                is_active=True,
                media__state=ev.state,
                media__county=ev.county,
                media__is_active=True,
            )
            .select_related('media')
            .order_by('priority', '-created_at')
        )
        for u in usages:
            # Skip if this usage is for a different specific event
            if u.calendar_event_id and u.calendar_event_id != ev.pk:
                continue
            # Skip if usage is body-specific and doesn't match
            if u.meeting_body and ev.meeting_body and u.meeting_body.lower() != ev.meeting_body.lower():
                continue
            if u.media.url in seen_urls:
                continue
            seen_urls.add(u.media.url)
            vid = {
                'url': u.media.url,
                'media_type': u.media.media_type,
                'title': u.media.title,
                'start_seconds': u.start_seconds,
                'end_seconds': u.end_seconds,
                'reason': u.reason,
                'priority': u.priority,
            }
            videos.append(vid)
    data['videos'] = videos
    return JsonResponse(data)


def calendar_event_ics(request, pk):
    """GET /api/calendar/event/<pk>/ics/ — .ics download for one event."""
    from django.http import HttpResponse
    ev = get_object_or_404(CalendarEvent, pk=pk)
    loc_parts = [ev.location_name, ev.location_address]
    location = ', '.join(p for p in loc_parts if p)
    ics_str = _build_ics_string([{
        'title': ev.title,
        'start_date': ev.start_date,
        'start_time': ev.start_time,
        'end_date': ev.end_date,
        'end_time': ev.end_time,
        'all_day': ev.all_day,
        'description': ev.description,
        'location': location,
        'uid': ev.source_uid or f'cm-event-{ev.pk}@civicmirror',
    }])
    resp = HttpResponse(ics_str, content_type='text/calendar; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="event-{ev.pk}.ics"'
    return resp


def calendar_election_ics(request, state_code, county_name):
    """GET /api/calendar/election-ics/<state>/<county>/?date=&type= — .ics for election date."""
    from django.http import HttpResponse
    from datetime import date as date_type
    state_code = state_code.upper()
    county_decoded = urllib.parse.unquote(county_name)
    date_str = request.GET.get('date', '')
    etype = request.GET.get('type', '')
    if not date_str or not etype:
        return JsonResponse({'error': 'date and type required'}, status=400)
    try:
        parts = date_str.split('-')
        dt = date_type(int(parts[0]), int(parts[1]), int(parts[2]))
    except (ValueError, IndexError):
        return JsonResponse({'error': 'invalid date'}, status=400)
    DATE_LABELS = {
        'primary_date': 'Primary Election',
        'general_date': 'General Election',
        'runoff_date': 'Runoff Election',
        'voter_registration_deadline': 'Voter Registration Deadline',
        'primary_filing_deadline': 'Filing Deadline (Primary)',
        'general_filing_deadline': 'Filing Deadline (General)',
        'early_voting_start': 'Early Voting Begins',
        'early_voting_end': 'Early Voting Ends',
    }
    label = DATE_LABELS.get(etype, etype.replace('_', ' ').title())
    ics_str = _build_ics_string([{
        'title': f'{label} — {county_decoded} County, {state_code}',
        'start_date': dt,
        'start_time': None,
        'end_date': dt,
        'end_time': None,
        'all_day': True,
        'description': f'{label} for {county_decoded} County, {state_code}',
        'location': '',
        'uid': f'cm-election-{etype}-{dt}-{state_code}-{county_decoded}@civicmirror',
    }])
    resp = HttpResponse(ics_str, content_type='text/calendar; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="election-{etype}-{dt}.ics"'
    return resp


@require_POST
def calendar_event_update(request, pk):
    """POST /api/calendar/event/<pk>/update/ — staff edit a calendar event."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({'error': 'Staff login required'}, status=403)

    ev = get_object_or_404(CalendarEvent, pk=pk)

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    from datetime import date as date_cls, time as time_cls

    # Update simple text fields
    for field in ('title', 'description', 'location_name', 'location_address',
                  'meeting_body', 'notes', 'agenda_url', 'minutes_url',
                  'source_url', 'recurring_note', 'municipality'):
        if field in body:
            setattr(ev, field, (body[field] or '').strip())

    if 'category' in body:
        cat = body['category']
        if cat in ('meeting', 'election', 'community'):
            ev.category = cat

    # Date fields
    if 'start_date' in body and body['start_date']:
        try:
            parts = body['start_date'].split('-')
            ev.start_date = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
        except (ValueError, IndexError):
            pass

    if 'end_date' in body:
        if body['end_date']:
            try:
                parts = body['end_date'].split('-')
                ev.end_date = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
            except (ValueError, IndexError):
                pass
        else:
            ev.end_date = None

    # Time fields
    def parse_time(val):
        if not val:
            return None
        try:
            tp = val.strip().split(':')
            return time_cls(int(tp[0]), int(tp[1]))
        except (ValueError, IndexError):
            return None

    if 'start_time' in body:
        ev.start_time = parse_time(body['start_time'])
    if 'end_time' in body:
        ev.end_time = parse_time(body['end_time'])

    ev.save()
    return JsonResponse({'success': True, 'pk': ev.pk})


@staff_required
@ratelimit(key='ip', rate='20/h', block=True)
@require_POST
def calendar_event_delete(request, pk):
    """POST /api/calendar/event/<pk>/delete/ — staff delete a calendar event."""
    ev = get_object_or_404(CalendarEvent, pk=pk)
    title = ev.title
    ev.delete()
    return JsonResponse({'success': True, 'message': f'Deleted: {title}'})


@staff_required
@ratelimit(key='ip', rate='20/h', block=True)
@require_POST
def calendar_event_create(request):
    """POST /api/calendar/create/ — staff create a calendar event."""

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    title = (body.get('title') or '').strip()
    if not title:
        return JsonResponse({'error': 'Title is required'}, status=400)

    category = body.get('category', 'meeting')
    if category not in ('meeting', 'election', 'community', 'info'):
        category = 'meeting'

    state = (body.get('state') or '').strip().upper()
    county = (body.get('county') or '').strip()
    start_date_str = (body.get('start_date') or '').strip()
    if not start_date_str or not state or not county:
        return JsonResponse({'error': 'state, county, and start_date are required'}, status=400)

    from datetime import date as date_cls, time as time_cls
    try:
        parts = start_date_str.split('-')
        start_date = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
    except (ValueError, IndexError):
        return JsonResponse({'error': 'Invalid start_date'}, status=400)

    end_date = None
    end_date_str = (body.get('end_date') or '').strip()
    if end_date_str:
        try:
            p = end_date_str.split('-')
            end_date = date_cls(int(p[0]), int(p[1]), int(p[2]))
        except (ValueError, IndexError):
            pass

    def parse_time(val):
        if not val:
            return None
        val = val.strip()
        try:
            tp = val.split(':')
            return time_cls(int(tp[0]), int(tp[1]))
        except (ValueError, IndexError):
            return None

    ev = CalendarEvent.objects.create(
        title=title,
        category=category,
        state=state,
        county=county,
        start_date=start_date,
        start_time=parse_time(body.get('start_time')),
        end_date=end_date,
        end_time=parse_time(body.get('end_time')),
        all_day=bool(body.get('all_day', not body.get('start_time'))),
        location_name=(body.get('location_name') or '').strip(),
        location_address=(body.get('location_address') or '').strip(),
        meeting_body=(body.get('meeting_body') or '').strip(),
        description=(body.get('description') or '').strip(),
        notes=(body.get('notes') or '').strip(),
        agenda_url=(body.get('agenda_url') or '').strip(),
        minutes_url=(body.get('minutes_url') or '').strip(),
        recurring_note=(body.get('recurring_note') or '').strip(),
        source='manual',
    )

    return JsonResponse({'success': True, 'event': {
        'id': ev.pk,
        'title': ev.title,
        'description': ev.description,
        'category': ev.category,
        'state': ev.state,
        'county': ev.county,
        'municipality': ev.municipality,
        'start_date': ev.start_date.isoformat(),
        'start_time': ev.start_time.isoformat() if ev.start_time else None,
        'end_date': ev.end_date.isoformat() if ev.end_date else None,
        'end_time': ev.end_time.isoformat() if ev.end_time else None,
        'all_day': ev.all_day,
        'location_name': ev.location_name,
        'location_address': ev.location_address,
        'agenda_url': ev.agenda_url,
        'minutes_url': ev.minutes_url,
        'meeting_body': ev.meeting_body,
        'notes': ev.notes,
        'source': ev.source,
        'source_url': ev.source_url,
        'recurring_note': ev.recurring_note,
    }})


# ── Mobile Uploader + Official Onboarding ─────────────────────

@ensure_csrf_cookie
def mobile_page(request):
    """Serve /m/ — mobile-first uploader page."""
    state = request.GET.get('s', '').upper()
    county = request.GET.get('c', '')
    return render(request, 'core/mobile.html', {
        'state': state,
        'county': county,
        'is_staff': request.user.is_staff if request.user.is_authenticated else False,
        'is_authenticated': request.user.is_authenticated,
        'states': US_STATES,
        'google_places_key': settings.GOOGLE_PLACES_KEY,
    })


@staff_required
@require_POST
def mobile_ai_extract(request):
    """POST /m/extract/ — send image to vision AI, return structured data.
    Fallback chain: Gemini → Groq (llama-3.2-90b-vision)."""
    import re as _re2

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    image_b64 = body.get('image', '')
    mime_type = body.get('mime_type', 'image/jpeg')
    capture_type = body.get('type', 'person')

    if not image_b64:
        return JsonResponse({'error': 'No image data'}, status=400)

    # Build type-specific prompt
    if capture_type == 'person':
        prompt = (
            "Extract the following from this image of a political candidate, official, or flyer. "
            "Return ONLY valid JSON with these keys: "
            '{"first_name": "", "last_name": "", "party": "", "office": "", "district": "", "email": "", "phone": "", "website": ""}. '
            "For party use: republican, democrat, libertarian, green, independent, nonpartisan, unknown. "
            "If a field is not visible, use empty string. No markdown fences."
        )
    elif capture_type == 'event':
        prompt = (
            "This image contains a flyer, poster, or announcement about upcoming events. "
            "IGNORE all surrounding UI, browser chrome, social media interfaces, comments, upvotes, usernames, or website navigation. "
            "Focus ONLY on the actual flyer/poster/announcement content — the event details being advertised. "
            "Extract ALL events from the flyer. There may be multiple events listed (e.g. different dates/locations for the same series). "
            "Return ONLY valid JSON as an object with this structure: "
            '{"organizer": "", "shared_description": "", "events": [{"title": "", "date": "", "time": "", "end_time": "", '
            '"location_name": "", "location_address": "", "city": "", "county": "", "state": "", "notes": "", "category": "community"}]}. '
            "\n\nField rules:\n"
            '- "organizer": The group/body hosting the event(s) — e.g. "Owen Valley FFA and Ag Boosters", "City Council".\n'
            '- "shared_description": Information that applies to ALL events — pricing, costs, payment methods, contact info, phone numbers, emails, '
            "eligibility requirements. Combine all shared details into one block of text. Use bullet points with •.\n"
            '- For each event in "events":\n'
            '  - "title": Specific title for this event (include location or distinguishing detail).\n'
            '  - "date": YYYY-MM-DD format (assume current year 2026 if not specified).\n'
            '  - "time": Start time as HH:MM (24h). "end_time": End time as HH:MM (24h).\n'
            '  - "location_name": Venue/building name. "location_address": Full address if visible.\n'
            '  - "city": City name from the venue or location.\n'
            '  - "county": The US county this location is in. Use your knowledge of US geography to determine this. '
            'For example, Spencer IN is in Owen County, Bowling Green IN is in Clay County. Just the county name, no "County" suffix.\n'
            '  - "state": 2-letter code (e.g. IN, TX). Infer from context.\n'
            '  - "notes": Event-specific notes not in shared description (e.g. "Walk Up Clinic", "Drive Thru — Back Parking Lot").\n'
            '  - "category": One of: meeting, election, community, info.\n'
            "If a field is not visible, use empty string. No markdown fences."
        )
    else:  # links
        prompt = (
            "Extract all URLs, website addresses, and resource links from this image. "
            "Return ONLY valid JSON with this structure: "
            '{"links": [{"url": "", "title": "", "description": ""}]}. '
            "Include any visible URLs, social media handles (convert to full URLs), QR code destinations if readable. "
            "If a field is not visible, use empty string. No markdown fences."
        )

    def _strip_fences(text):
        """Strip markdown code fences from AI response."""
        text = text.strip()
        fence_match = _re2.search(r'```(?:json)?\s*\n?(.*?)```', text, _re2.DOTALL)
        if fence_match:
            return fence_match.group(1).strip()
        if text.startswith('```'):
            text = text.split('\n', 1)[-1] if '\n' in text else text[3:]
        if text.endswith('```'):
            text = text[:-3]
        return text.strip()

    def _call_openai_compat(url, api_key, model, timeout=30):
        """Shared caller for OpenAI-compatible vision APIs (Groq, OpenRouter, Together)."""
        payload = {
            'model': model,
            'messages': [{
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': prompt},
                    {'type': 'image_url', 'image_url': {'url': f'data:{mime_type};base64,{image_b64}'}},
                ],
            }],
            'temperature': 0.1,
            'max_tokens': 4096,
        }
        resp = requests.post(url, json=payload, headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        }, timeout=timeout)
        resp.raise_for_status()
        result = resp.json()
        msg = result.get('choices', [{}])[0].get('message', {})
        text = msg.get('content') or ''
        # Some models (e.g. Nemotron) put output in reasoning field
        if not text.strip() and msg.get('reasoning'):
            text = msg['reasoning']
        return json.loads(_strip_fences(text))

    def _try_gemini_25():
        api_key = settings.GEMINI_UPLOAD_KEY or settings.GEMINI_API_KEY
        if not api_key:
            return None, 'no key'
        gemini_url = f'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}'
        payload = {
            'contents': [{'parts': [
                {'text': prompt},
                {'inline_data': {'mime_type': mime_type, 'data': image_b64}},
            ]}],
            'generationConfig': {'temperature': 0.1, 'maxOutputTokens': 4096},
        }
        resp = requests.post(gemini_url, json=payload, timeout=30)
        resp.raise_for_status()
        result = resp.json()
        parts = result.get('candidates', [{}])[0].get('content', {}).get('parts', [])
        text = ''
        for part in reversed(parts):
            if part.get('thought'):
                continue
            if part.get('text', '').strip():
                text = part['text']
                break
        return json.loads(_strip_fences(text)), 'gemini-2.5'

    def _try_gemini_20():
        api_key = settings.GEMINI_UPLOAD_KEY or settings.GEMINI_API_KEY
        if not api_key:
            return None, 'no key'
        gemini_url = f'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}'
        payload = {
            'contents': [{'parts': [
                {'text': prompt},
                {'inline_data': {'mime_type': mime_type, 'data': image_b64}},
            ]}],
            'generationConfig': {'temperature': 0.1, 'maxOutputTokens': 4096},
        }
        resp = requests.post(gemini_url, json=payload, timeout=30)
        resp.raise_for_status()
        result = resp.json()
        text = result.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
        return json.loads(_strip_fences(text)), 'gemini-2.0'

    def _try_groq():
        api_key = settings.GROQ_API_KEY
        if not api_key:
            return None, 'no key'
        data = _call_openai_compat(
            'https://api.groq.com/openai/v1/chat/completions',
            api_key, 'meta-llama/llama-4-scout-17b-16e-instruct',
        )
        return data, 'groq-scout'

    def _try_openrouter_gemma27():
        api_key = settings.OPENROUTER_API_KEY
        if not api_key:
            return None, 'no key'
        data = _call_openai_compat(
            'https://openrouter.ai/api/v1/chat/completions',
            api_key, 'google/gemma-3-27b-it:free',
            timeout=45,
        )
        return data, 'openrouter-gemma27'

    def _try_openrouter_nemotron():
        api_key = settings.OPENROUTER_API_KEY
        if not api_key:
            return None, 'no key'
        data = _call_openai_compat(
            'https://openrouter.ai/api/v1/chat/completions',
            api_key, 'nvidia/nemotron-nano-12b-v2-vl:free',
            timeout=45,
        )
        return data, 'openrouter-nemotron'

    def _try_openrouter_gemma12():
        api_key = settings.OPENROUTER_API_KEY
        if not api_key:
            return None, 'no key'
        data = _call_openai_compat(
            'https://openrouter.ai/api/v1/chat/completions',
            api_key, 'google/gemma-3-12b-it:free',
            timeout=45,
        )
        return data, 'openrouter-gemma12'

    def _try_openrouter_gemma4():
        api_key = settings.OPENROUTER_API_KEY
        if not api_key:
            return None, 'no key'
        data = _call_openai_compat(
            'https://openrouter.ai/api/v1/chat/completions',
            api_key, 'google/gemma-3-4b-it:free',
            timeout=45,
        )
        return data, 'openrouter-gemma4'

    def _try_together():
        api_key = settings.TOGETHER_API_KEY
        if not api_key:
            return None, 'no key'
        data = _call_openai_compat(
            'https://api.together.xyz/v1/chat/completions',
            api_key, 'meta-llama/Llama-3.2-90B-Vision-Instruct-Turbo',
        )
        return data, 'together'

    # Fallback chain: best quality first, then progressively smaller/free models
    providers = [
        ('Gemini-2.5', _try_gemini_25),
        ('Gemini-2.0', _try_gemini_20),
        ('Groq-Scout', _try_groq),
        ('OR-Gemma27', _try_openrouter_gemma27),
        ('OR-Nemotron', _try_openrouter_nemotron),
        ('OR-Gemma12', _try_openrouter_gemma12),
        ('OR-Gemma4', _try_openrouter_gemma4),
        ('Together', _try_together),
    ]
    errors = []
    for name, fn in providers:
        try:
            data, source = fn()
            if data is not None:
                logger.info(f'Vision OK via {name}: {json.dumps(data)[:500]}')
                return JsonResponse({'success': True, 'data': data, 'source': source})
        except Exception as e:
            err_str = str(e)
            logger.warning(f'{name} vision failed: {err_str[:200]}')
            errors.append(f'{name}: {err_str[:80]}')

    logger.error(f'All vision providers failed: {"; ".join(errors)}')
    return JsonResponse({'error': 'All AI providers failed. Try again in a minute.'})


@staff_required
@require_POST
def mobile_save(request):
    """POST /m/save/ — save Person/Event/Links from mobile uploader."""

    save_type = request.POST.get('type', '')

    if save_type == 'person':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        if not first_name or not last_name:
            return JsonResponse({'error': 'First and last name are required'}, status=400)

        party = request.POST.get('party', 'unknown').strip()
        office_name = request.POST.get('office', '').strip()
        district_name = request.POST.get('district', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        website = request.POST.get('website', '').strip()
        state = request.POST.get('state', '').strip().upper()
        county = request.POST.get('county', '').strip()
        status_val = request.POST.get('status', 'current').strip()
        candidate_for_pk = request.POST.get('candidate_for_pk', '').strip()
        candidate_for_obj = None
        if candidate_for_pk and status_val == 'candidate':
            candidate_for_obj = Official.objects.filter(pk=candidate_for_pk).first()
            # Inherit district/office from incumbent if not specified
            if candidate_for_obj:
                if not office_name and candidate_for_obj.office:
                    office_name = candidate_for_obj.office.name
                if not state and candidate_for_obj.district:
                    state = candidate_for_obj.district.state

        # Find or create office
        office_obj = None
        if office_name:
            office_obj = Office.objects.filter(name__iexact=office_name).first()
            if not office_obj:
                office_obj = Office.objects.create(name=office_name, level='municipal')

        # Find or create district
        district_obj = None
        if office_obj and state:
            district_q = District.objects.filter(office=office_obj, state=state)
            if county:
                district_q = district_q.filter(county__iexact=county)
            if district_name:
                district_q = district_q.filter(name__iexact=district_name)
            district_obj = district_q.first()
            if not district_obj:
                d_name = district_name or f"{county} {office_name}".strip()
                district_obj = District.objects.create(
                    name=d_name, office=office_obj, state=state, county=county,
                )

        # Check for existing official
        existing = Official.objects.filter(
            first_name__iexact=first_name, last_name__iexact=last_name,
        )
        if office_obj:
            existing = existing.filter(office=office_obj)
        official = existing.first()

        if official:
            # Update fields that are currently empty
            changed = []
            if not official.email and email:
                official.email = email
                changed.append('email')
            if not official.phone and phone:
                official.phone = phone
                changed.append('phone')
            if not official.website and website:
                official.website = website
                changed.append('website')
            if district_obj and not official.district:
                official.district = district_obj
                changed.append('district')
            if party != 'unknown' and official.party == 'unknown':
                official.party = party
                changed.append('party')
            if changed:
                official.save()
                for f in changed:
                    ChangeLog.objects.create(
                        official=official, changed_by=request.user,
                        field_name=f, old_value='', new_value=getattr(official, f, ''),
                    )
        else:
            official = Official.objects.create(
                first_name=first_name, last_name=last_name,
                party=party, office=office_obj, district=district_obj,
                email=email, phone=phone, website=website, status=status_val,
                candidate_for=candidate_for_obj,
                verification_source='Mobile uploader',
            )
            # Inherit district from incumbent if candidate has none
            if candidate_for_obj and not district_obj and candidate_for_obj.district:
                official.district = candidate_for_obj.district
                official.save(update_fields=['district'])
            ChangeLog.objects.create(
                official=official, changed_by=request.user,
                field_name='created', old_value='', new_value='Created via mobile uploader',
            )

        # Handle photo upload
        if request.FILES.get('photo'):
            file = request.FILES['photo']
            if file.size > MAX_PHOTO_SIZE:
                return JsonResponse({'error': 'Photo too large (10 MB max)'}, status=400)
            if file.content_type in ALLOWED_IMAGE_TYPES:
                ext = file.name.split('.')[-1] if '.' in file.name else 'jpg'
                official.photo.save(f'{uuid.uuid4().hex}.{ext}', file, save=True)

        profile_url = f'/official/{official.pk}/'
        return JsonResponse({
            'success': True, 'pk': official.pk, 'name': str(official),
            'profile_url': profile_url, 'is_new': not existing.exists(),
        })

    elif save_type == 'update':
        pk = request.POST.get('pk', '').strip()
        if not pk:
            return JsonResponse({'error': 'Official PK required'}, status=400)
        official = Official.objects.filter(pk=pk).first()
        if not official:
            return JsonResponse({'error': 'Official not found'}, status=404)

        changed = []
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        website = request.POST.get('website', '').strip()
        if email and email != official.email:
            old = official.email
            official.email = email
            changed.append(('email', old, email))
        if phone and phone != official.phone:
            old = official.phone
            official.phone = phone
            changed.append(('phone', old, phone))
        if website and website != official.website:
            old = official.website
            official.website = website
            changed.append(('website', old, website))

        if changed:
            official.save()
            for field, old_val, new_val in changed:
                ChangeLog.objects.create(
                    official=official, changed_by=request.user,
                    field_name=field, old_value=old_val, new_value=new_val,
                )

        if request.FILES.get('photo'):
            file = request.FILES['photo']
            if file.size > MAX_PHOTO_SIZE:
                return JsonResponse({'error': 'Photo too large (10 MB max)'}, status=400)
            if file.content_type in ALLOWED_IMAGE_TYPES:
                ext = file.name.split('.')[-1] if '.' in file.name else 'jpg'
                official.photo.save(f'{uuid.uuid4().hex}.{ext}', file, save=True)
                changed.append(('photo', '', 'uploaded'))

        profile_url = f'/official/{official.pk}/'
        return JsonResponse({
            'success': True, 'pk': official.pk, 'name': str(official),
            'profile_url': profile_url, 'updated_fields': [c[0] for c in changed],
        })

    elif save_type == 'event':
        from datetime import date as date_cls, time as time_cls

        title = request.POST.get('title', '').strip()
        if not title:
            return JsonResponse({'error': 'Title is required'}, status=400)

        state = request.POST.get('state', '').strip().upper()
        county = request.POST.get('county', '').strip()
        if not state or not county:
            return JsonResponse({'error': 'State and county are required'}, status=400)

        start_date_str = request.POST.get('date', '').strip()
        if not start_date_str:
            return JsonResponse({'error': 'Date is required'}, status=400)

        try:
            parts = start_date_str.split('-')
            start_date = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
        except (ValueError, IndexError):
            return JsonResponse({'error': 'Invalid date format (use YYYY-MM-DD)'}, status=400)

        def parse_time_str(val):
            if not val:
                return None
            val = val.strip()
            try:
                tp = val.split(':')
                return time_cls(int(tp[0]), int(tp[1]))
            except (ValueError, IndexError):
                return None

        start_time = parse_time_str(request.POST.get('time', ''))
        end_time = parse_time_str(request.POST.get('end_time', ''))
        category = request.POST.get('category', 'meeting').strip()
        if category not in ('meeting', 'election', 'community', 'info'):
            category = 'meeting'

        ev = CalendarEvent.objects.create(
            title=title, state=state, county=county,
            start_date=start_date, start_time=start_time, end_time=end_time,
            location_name=request.POST.get('location_name', '').strip(),
            location_address=request.POST.get('location_address', '').strip(),
            meeting_body=request.POST.get('meeting_body', '').strip(),
            notes=request.POST.get('notes', '').strip(),
            description=request.POST.get('description', '').strip(),
            category=category, source='manual',
        )
        return JsonResponse({'success': True, 'pk': ev.pk, 'title': ev.title})

    elif save_type == 'links':
        state = request.POST.get('state', '').strip().upper()
        county = request.POST.get('county', '').strip()

        # Links come as JSON array in 'links' field
        links_raw = request.POST.get('links', '[]')
        try:
            links = json.loads(links_raw)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid links data'}, status=400)

        if not links:
            return JsonResponse({'error': 'No links to save'}, status=400)

        created = []
        for link in links:
            url = (link.get('url') or '').strip()
            if not url:
                continue
            title = (link.get('title') or url[:80]).strip()
            desc = (link.get('description') or '').strip()
            mi = MediaItem.objects.create(
                media_type='document', title=title, description=desc,
                external_url=url, source_name='Mobile uploader',
                submitted_by=request.user, status='pending',
            )
            created.append({'pk': mi.pk, 'title': mi.title})

        return JsonResponse({'success': True, 'count': len(created), 'items': created})

    return JsonResponse({'error': 'Invalid type'}, status=400)


@require_POST
@ratelimit(key='ip', rate='200/h', block=True)
def mobile_submit_evidence(request):
    """POST /m/evidence/ — submit evidence (URL, file, note) about an official.
    Public users → pending. Staff → auto-approved.
    """
    external_url = request.POST.get('external_url', '').strip()
    content_text = request.POST.get('content_text', '').strip()
    uploaded_file = request.FILES.get('file')
    verdict = request.POST.get('verdict', 'unrated').strip()
    official_pk = request.POST.get('official_pk', '').strip()
    source_type = request.POST.get('source_type', 'article').strip()
    suggest_as_photo = request.POST.get('suggest_as_photo') == 'true'

    # Must have at least one piece of content
    if not external_url and not uploaded_file and not content_text:
        return JsonResponse({'error': 'Provide a URL, file, or note'}, status=400)

    # Validate verdict
    verdict_map = {'positive': 'positive', 'bad': 'bad', 'questionable': 'questionable',
                   'neutral': 'neutral', 'unrated': 'unrated'}
    verdict = verdict_map.get(verdict, 'unrated')

    # Validate source_type
    valid_types = {c[0] for c in MediaItem.TYPE_CHOICES}
    if source_type not in valid_types:
        source_type = 'article'

    # Auto-detect media type from URL — only if submitted via socials form
    # (source_type='social'). Evidence form submissions keep their type.
    platform = ''
    if external_url:
        url_lower = external_url.lower()
        platform_detect = {
            'youtube.com': 'youtube', 'youtu.be': 'youtube',
            'facebook.com': 'facebook', 'fb.com': 'facebook',
            'twitter.com': 'twitter', 'x.com': 'twitter',
            'tiktok.com': 'tiktok', 'instagram.com': 'instagram',
            'reddit.com': 'reddit', 'threads.net': 'threads',
        }
        for domain, pname in platform_detect.items():
            if domain in url_lower:
                platform = pname
                break
        # Only override type for socials-form submissions
        if source_type == 'social':
            pass  # keep as social
        elif platform == 'youtube' or platform == 'tiktok':
            source_type = 'video'
        elif platform == 'facebook' and ('/reel/' in url_lower or '/videos/' in url_lower or '/watch' in url_lower):
            source_type = 'video'
        elif platform == 'instagram' and '/reel/' in url_lower:
            source_type = 'video'

    # Auto-fetch page title from URL
    title = ''
    if external_url:
        try:
            resp = requests.get(external_url, timeout=5, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
            })
            resp.raise_for_status()
            html = resp.text[:20000]
            # Try og:title first
            og_match = _re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', html)
            if og_match:
                title = og_match.group(1).strip()[:500]
            else:
                t_match = _re.search(r'<title[^>]*>([^<]+)</title>', html, _re.IGNORECASE)
                if t_match:
                    title = t_match.group(1).strip()[:500]
        except Exception:
            pass  # Title fetch is best-effort

    if not title:
        if external_url:
            title = external_url[:200]
        elif content_text:
            title = content_text[:200]
        else:
            title = 'Evidence submission'

    # Determine status
    is_staff = request.user.is_staff if request.user.is_authenticated else False
    status = 'approved' if is_staff else 'pending'

    # Create MediaItem
    mi = MediaItem.objects.create(
        media_type=source_type,
        title=title,
        content_text=content_text,
        external_url=external_url,
        verdict=verdict,
        status=status,
        source_name=platform or 'Mobile evidence',
        submitted_by=request.user if request.user.is_authenticated else None,
    )

    # Handle file upload
    if uploaded_file:
        # Size cap: 10 MB
        if uploaded_file.size > 10 * 1024 * 1024:
            mi.delete()
            return JsonResponse({'error': 'File too large (10 MB max)'}, status=400)
        # Content-type whitelist
        allowed_types = {
            'image/jpeg', 'image/png', 'image/gif', 'image/webp',
            'video/mp4', 'video/webm',
            'audio/mpeg', 'audio/mp4',
            'application/pdf',
        }
        if uploaded_file.content_type not in allowed_types:
            mi.delete()
            return JsonResponse({'error': 'File type not allowed'}, status=400)
        mi.file.save(uploaded_file.name, uploaded_file, save=True)

    # Link to official
    official_name = ''
    if official_pk:
        try:
            official = Official.objects.get(pk=int(official_pk))
            MediaItemOfficial.objects.create(
                media_item=mi, official=official, is_primary=True, role='primary',
            )
            official_name = str(official)

            # Handle suggest_as_photo
            if suggest_as_photo and uploaded_file:
                OfficialEdit.objects.create(
                    official=official,
                    submitted_by=request.user if request.user.is_authenticated else None,
                    field_name='photo',
                    old_value=official.photo.name if official.photo else '',
                    new_value=mi.file.name if mi.file else external_url,
                    reason=f'Photo suggested via evidence submission (MediaItem #{mi.pk})',
                    status='pending',
                )
        except (Official.DoesNotExist, ValueError):
            pass

    return JsonResponse({
        'success': True, 'pk': mi.pk, 'title': mi.title,
        'status': status, 'official_name': official_name,
        'message': 'Evidence submitted' + (' (pending review)' if status == 'pending' else ' (approved)'),
    })


@staff_required
@require_POST
def mobile_send_invite(request):
    """POST /m/invite/ — send an official their Civic Mirror invite email."""

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    official_pk = body.get('official_pk')
    email = (body.get('email') or '').strip()

    if not official_pk or not email:
        return JsonResponse({'error': 'official_pk and email are required'}, status=400)

    official = get_object_or_404(Official, pk=official_pk)

    # Generate secure token
    from datetime import timedelta
    from django.utils import timezone

    token = uuid.uuid4().hex
    expires = timezone.now() + timedelta(days=7)

    invite = OfficialInvite.objects.create(
        official=official, token=token, email_sent_to=email,
        invited_by=request.user, expires_at=expires,
    )

    # Build URLs
    base_url = request.build_absolute_uri('/').rstrip('/')
    profile_url = f'{base_url}/official/{official.pk}/'
    welcome_url = f'{base_url}/welcome/{token}/'

    # Send email
    from django.core.mail import EmailMessage

    subject = "You're on Civic Mirror — complete your profile"
    body_text = (
        f"Hi {official.first_name},\n\n"
        f"You have a profile on Civic Mirror, a free public directory of every "
        f"elected official in America.\n\n"
        f"See your current profile:\n{profile_url}\n\n"
        f"Complete your profile (add bio, contact info, answer constituent questions):\n"
        f"{welcome_url}\n\n"
        f"This link expires in 7 days. No login needed — just click and fill in "
        f"your information. All submissions are reviewed before going live.\n\n"
        f"— Civic Mirror\n"
        f"https://civicmirror.org"
    )

    try:
        msg = EmailMessage(
            subject=subject, body=body_text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[email],
        )
        msg.send(fail_silently=False)

        # Also update the official's email if they don't have one
        if not official.email:
            official.email = email
            official.save(update_fields=['email'])

        return JsonResponse({'success': True, 'message': f'Invite sent to {email}'})
    except Exception as e:
        logger.error(f'Invite email failed: {e}')
        # Still save the invite — Nick can share the link manually
        return JsonResponse({
            'success': True, 'message': f'Email sending failed, but invite link created.',
            'welcome_url': welcome_url, 'email_error': str(e),
        })


@ratelimit(key='ip', rate='20/h', block=True)
def official_welcome(request, token):
    """GET/POST /welcome/<token>/ — official self-service onboarding."""
    from django.utils import timezone

    invite = OfficialInvite.objects.select_related('official', 'official__office', 'official__district').filter(token=token).first()

    if not invite:
        return render(request, 'core/welcome.html', {'error': 'Invalid link. This invite does not exist.'})

    if invite.expires_at < timezone.now():
        return render(request, 'core/welcome.html', {'error': 'This link has expired. Please request a new invite.'})

    official = invite.official

    if request.method == 'POST':
        invite.is_used = True
        invite.save(update_fields=['is_used'])

        # Collect bio/platform edits as OfficialEdit (staff reviews)
        bio = request.POST.get('biography', '').strip()
        platform = request.POST.get('platform_text', '').strip()
        contact_fields = {
            'email': request.POST.get('email', '').strip(),
            'phone': request.POST.get('phone', '').strip(),
            'website': request.POST.get('website', '').strip(),
            'facebook': request.POST.get('facebook', '').strip(),
            'twitter': request.POST.get('twitter', '').strip(),
            'instagram': request.POST.get('instagram', '').strip(),
            'youtube': request.POST.get('youtube', '').strip(),
        }

        # Create OfficialEdit for each changed field
        edits_created = 0
        if bio and bio != (official.biography or ''):
            OfficialEdit.objects.create(
                official=official, field_name='biography',
                old_value=official.biography or '', new_value=bio,
                reason='Self-service onboarding', status='pending',
            )
            edits_created += 1

        if platform and platform != (official.platform_text or ''):
            OfficialEdit.objects.create(
                official=official, field_name='platform_text',
                old_value=official.platform_text or '', new_value=platform,
                reason='Self-service onboarding', status='pending',
            )
            edits_created += 1

        for field, value in contact_fields.items():
            current = getattr(official, field, '') or ''
            if value and value != current:
                OfficialEdit.objects.create(
                    official=official, field_name=field,
                    old_value=current, new_value=value,
                    reason='Self-service onboarding', status='pending',
                )
                edits_created += 1

        # Handle question responses
        responses_created = 0
        for key, value in request.POST.items():
            if key.startswith('question_') and value.strip():
                try:
                    q_pk = int(key.replace('question_', ''))
                    question = Question.objects.get(pk=q_pk)
                    OfficialResponse.objects.update_or_create(
                        question=question, official=official,
                        defaults={
                            'response_text': value.strip(),
                            'source': 'other',
                            'source_detail': 'Self-service onboarding',
                            'status': 'pending',
                        },
                    )
                    responses_created += 1
                except (ValueError, Question.DoesNotExist):
                    pass

        return render(request, 'core/welcome.html', {
            'official': official, 'invite': invite, 'success': True,
            'edits_created': edits_created, 'responses_created': responses_created,
        })

    # GET — show the form
    questions = []
    if official.office:
        q_filter = Q(office=official.office, is_active=True)
        if official.status == 'candidate':
            q_filter &= Q(show_to_candidates=True)
        else:
            q_filter &= Q(show_to_incumbents=True)
        questions = list(Question.objects.filter(q_filter))

    # Attach existing responses and hide already-answered questions from dropdown
    if questions:
        responses_map = {}
        for resp in OfficialResponse.objects.filter(official=official, question__in=questions):
            responses_map[resp.question_id] = resp.response_text
        for q in questions:
            q.existing_response = responses_map.get(q.pk, '')
        # Filter out already-answered questions
        questions = [q for q in questions if not q.existing_response]

    return render(request, 'core/welcome.html', {
        'official': official, 'invite': invite,
        'questions': questions,
    })


@staff_required
@require_POST
def mobile_scrape_calendar(request):
    """POST /m/scrape-calendar/ — scrape a URL for calendar events.
    mode=preview (default): extract and return events for review.
      - With page_text: synchronous (Gemini extraction only, no fetch needed).
      - Without page_text: async — creates job, returns job_id for polling.
    mode=save: save selected events from a previous preview.
    """
    import threading

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    mode = (body.get('mode') or 'preview').strip()
    state = (body.get('state') or '').strip().upper()
    county = (body.get('county') or '').strip()

    if not state or not county:
        return JsonResponse({'error': 'State and county are required'}, status=400)

    # ── SAVE MODE: accept reviewed events ──
    if mode == 'save':
        from django.utils import timezone
        events_to_save = body.get('events', [])
        if not events_to_save:
            return JsonResponse({'error': 'No events to save'}, status=400)

        url = (body.get('url') or '').strip()
        name = (body.get('name') or '').strip()

        source = None
        if url:
            source, _ = CalendarSource.objects.get_or_create(
                url=url, defaults={'state': state, 'county': county, 'name': name, 'video_url': ''},
            )

        from datetime import date as date_cls, time as time_cls
        from core.management.commands.scrape_calendars import classify_category
        created = 0
        skipped_no_county = 0
        for ev in events_to_save:
            title = (ev.get('title') or '').strip()
            date_str = (ev.get('date') or '').strip()
            if not title or not date_str:
                continue
            # Per-event county from Gemini extraction; fall back to dropdown only for single-source scrapes
            ev_county = (ev.get('county') or '').strip()
            if not ev_county:
                ev_county = county  # dropdown value as fallback for gov calendar sources
            if not ev_county:
                skipped_no_county += 1
                continue
            try:
                parts = date_str.split('-')
                start_date = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
            except (ValueError, IndexError):
                continue

            if CalendarEvent.objects.filter(
                title__iexact=title, start_date=start_date,
                state=state, county__iexact=ev_county,
            ).exists():
                continue

            def parse_time(val):
                if not val:
                    return None
                try:
                    tp = val.strip().split(':')
                    return time_cls(int(tp[0]), int(tp[1]))
                except (ValueError, IndexError):
                    return None

            CalendarEvent.objects.create(
                title=title, start_date=start_date,
                start_time=parse_time(ev.get('time', '')),
                end_time=parse_time(ev.get('end_time', '')),
                state=state, county=ev_county,
                location_name=(ev.get('location_name') or '').strip(),
                location_address=(ev.get('location_address') or '').strip(),
                description=(ev.get('description') or '').strip(),
                category=classify_category(ev.get('title', ''), ev.get('description', ''), ev.get('category', 'community')),
                meeting_body=(ev.get('meeting_body') or '').strip(),
                source='scraper',
                source_url=url or '',
            )
            created += 1

        if source:
            source.last_scraped = timezone.now()
            source.last_event_count = created
            source.save(update_fields=['last_scraped', 'last_event_count'])

        return JsonResponse({'success': True, 'created': created, 'message': f'{created} event(s) added to calendar.'})

    # ── PREVIEW MODE ──
    url = (body.get('url') or '').strip()
    name = (body.get('name') or '').strip()
    page_text = (body.get('page_text') or '').strip()

    if not url and len(page_text) < 20:
        return JsonResponse({'error': 'URL or pasted text is required'}, status=400)

    # ── SYNCHRONOUS PATH: client pasted text (no fetch needed) ──
    if page_text and len(page_text) > 20:
        return _calendar_extract_sync(page_text, url, name, state, county)

    # ── ASYNC PATH: need to fetch URL → spawn background thread ──
    from core.models import ArticleFetch
    job = ArticleFetch.objects.create(
        url=url, status='pending', fetch_method='calendar',
    )
    thread = threading.Thread(
        target=_calendar_scrape_thread,
        args=(job.pk, url, name, state, county),
        daemon=True,
    )
    thread.start()
    return JsonResponse({'success': True, 'job_id': job.pk, 'status': 'pending'})


def _calendar_extract_sync(page_text, url, name, state, county):
    """Synchronous calendar extraction from provided text — no fetch needed."""
    from core.management.commands.scrape_calendars import (
        extract_events_via_gemini, classify_category,
    )
    try:
        events = extract_events_via_gemini(page_text, name or url or 'Pasted text', state, county, web_mode=True)
        for ev in events:
            ev['category'] = classify_category(
                ev.get('title', ''), ev.get('description', ''), ev.get('category', 'community')
            )
        _annotate_events(events, state, county)
        if url:
            CalendarSource.objects.get_or_create(
                url=url, defaults={'state': state, 'county': county, 'name': name, 'video_url': ''},
            )
        return JsonResponse({'success': True, 'events': events,
                             'message': f'Found {len(events)} events. Review and save.'})
    except Exception as e:
        logger.error(f'Calendar extract failed: {e}')
        return JsonResponse({'error': f'Extraction failed: {str(e)}'}, status=500)


def _annotate_events(events, state, county):
    """Add _past and _dupe flags to extracted events."""
    from datetime import date as date_cls
    today = date_cls.today()
    for ev in events:
        ev['_past'] = False
        ev['_dupe'] = False
        ev_county = (ev.get('county') or '').strip() or county
        date_str = (ev.get('date') or '').strip()
        if date_str:
            try:
                parts = date_str.split('-')
                d = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
                if d < today:
                    ev['_past'] = True
                if ev_county and CalendarEvent.objects.filter(
                    title__iexact=(ev.get('title') or '').strip(),
                    start_date=d, state=state, county__iexact=ev_county,
                ).exists():
                    ev['_dupe'] = True
            except (ValueError, IndexError):
                pass


def _calendar_scrape_thread(job_pk, url, name, state, county):
    """Background thread: fetch URL → extract events → store in ArticleFetch."""
    from core.models import ArticleFetch
    from core.management.commands.scrape_calendars import (
        fetch_rendered_text, extract_events_via_gemini, classify_category,
        _try_pdf_export,
    )

    try:
        job = ArticleFetch.objects.get(pk=job_pk)
        job.status = 'fetching'
        job.save(update_fields=['status', 'updated_at'])
    except ArticleFetch.DoesNotExist:
        return

    try:
        page_text = fetch_rendered_text(url)

        if not page_text or len(page_text) < 20:
            job.status = 'done'
            job.article_text = json.dumps([])
            job.article_title = 'Page had no readable content.'
            job.save(update_fields=['status', 'article_text', 'article_title', 'updated_at'])
            return

        # Detect WAF/bot challenge pages
        lower = page_text[:1000].lower()
        waf_markers = ['access denied', 'reference #', 'enable cookies', 'please turn javascript on',
                        'bot detection', 'captcha', 'blocked', 'akamai']
        if any(m in lower for m in waf_markers) and len(page_text) < 2000:
            logger.warning(f'WAF/bot block detected for {url}, trying PDF export...')
            pdf_text = _try_pdf_export(url)
            if pdf_text:
                page_text = pdf_text
            else:
                job.status = 'done'
                job.article_text = json.dumps([])
                job.article_title = 'This site blocks automated access. Use paste-text or PDF upload.'
                job.save(update_fields=['status', 'article_text', 'article_title', 'updated_at'])
                return

        events = extract_events_via_gemini(page_text, name or url, state, county, web_mode=True)
        for ev in events:
            ev['category'] = classify_category(
                ev.get('title', ''), ev.get('description', ''), ev.get('category', 'community')
            )
        _annotate_events(events, state, county)

        CalendarSource.objects.get_or_create(
            url=url, defaults={'state': state, 'county': county, 'name': name, 'video_url': ''},
        )

        job.status = 'done'
        job.article_text = json.dumps(events)
        job.article_title = f'Found {len(events)} events.'
        job.save(update_fields=['status', 'article_text', 'article_title', 'updated_at'])

    except Exception as e:
        logger.error(f'Calendar scrape thread failed for {url}: {e}')
        try:
            job = ArticleFetch.objects.get(pk=job_pk)
            job.status = 'failed'
            job.error_message = str(e)[:500]
            job.save(update_fields=['status', 'error_message', 'updated_at'])
        except ArticleFetch.DoesNotExist:
            pass


@staff_required
def mobile_scrape_calendar_status(request):
    """GET /m/scrape-calendar/status/?id=N — poll async calendar scrape job."""
    from core.models import ArticleFetch
    job_id = request.GET.get('id', '').strip()
    if not job_id:
        return JsonResponse({'error': 'No job ID'}, status=400)
    try:
        job = ArticleFetch.objects.get(pk=job_id)
    except ArticleFetch.DoesNotExist:
        return JsonResponse({'error': 'Job not found'}, status=404)

    if job.status == 'done':
        try:
            events = json.loads(job.article_text) if job.article_text else []
        except json.JSONDecodeError:
            events = []
        return JsonResponse({
            'success': True, 'status': 'done',
            'events': events,
            'message': job.article_title or f'Found {len(events)} events.',
        })
    elif job.status == 'failed':
        return JsonResponse({
            'success': False, 'status': 'failed',
            'error': job.error_message or 'Scrape failed',
        })
    return JsonResponse({'success': True, 'status': job.status})


@require_POST
@login_required
def mobile_scrape_calendar_pdf(request):
    """POST /m/scrape-calendar-pdf/ — extract calendar events from an uploaded PDF."""
    state = request.POST.get('state', '').strip().upper()
    county = request.POST.get('county', '').strip()
    name = request.POST.get('name', '').strip()
    mode = request.POST.get('mode', 'preview').strip()

    if not state or not county:
        return JsonResponse({'error': 'State and county are required'}, status=400)

    pdf_file = request.FILES.get('pdf')
    if not pdf_file:
        return JsonResponse({'error': 'No PDF uploaded'}, status=400)
    if pdf_file.size > 10 * 1024 * 1024:
        return JsonResponse({'error': 'PDF must be under 10MB'}, status=400)

    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(pdf_file) as pdf:
            for page in pdf.pages[:20]:
                page_text = page.extract_text(layout=True)
                if page_text:
                    text_parts.append(page_text)
                for table in (page.extract_tables() or []):
                    for row in table:
                        cells = [c for c in row if c and c.strip()]
                        if cells:
                            text_parts.append(' | '.join(cells))
        page_text = '\n'.join(text_parts).strip()

        if not page_text or len(page_text) < 20:
            return JsonResponse({'success': True, 'events': [], 'message': 'PDF had no readable text.'})

        from core.management.commands.scrape_calendars import extract_events_via_gemini
        events = extract_events_via_gemini(page_text, name or 'PDF calendar', state, county, web_mode=True)

        from datetime import date as date_cls
        today = date_cls.today()
        for ev in events:
            ev['_past'] = False
            ev['_dupe'] = False
            date_str = (ev.get('date') or '').strip()
            if date_str:
                try:
                    parts = date_str.split('-')
                    d = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
                    if d < today:
                        ev['_past'] = True
                    if CalendarEvent.objects.filter(
                        title__iexact=(ev.get('title') or '').strip(),
                        start_date=d, state=state, county__iexact=county,
                    ).exists():
                        ev['_dupe'] = True
                except (ValueError, IndexError):
                    pass

        return JsonResponse({'success': True, 'events': events, 'message': f'Found {len(events)} events from PDF.'})
    except Exception as e:
        logger.error(f'PDF calendar extraction failed: {e}')
        return JsonResponse({'error': f'PDF extraction failed: {str(e)}'}, status=500)


def api_factoids(request, pk):
    """Return factoids + budget for a single official (AJAX, called on hover)."""
    from django.db import connection
    from .models import BudgetSummary
    factoids = []
    with connection.cursor() as cursor:
        # Return up to 3 items per verdict so tooltip has content for each filter
        cursor.execute("""
            SELECT title, verdict, source_url, external_url,
                   LEFT(content_text, 150) AS content_text
            FROM (
                SELECT mi.title, mi.verdict, mi.source_url, mi.external_url,
                       mi.content_text,
                       ROW_NUMBER() OVER (PARTITION BY mi.verdict ORDER BY mi.created_at DESC) AS rn
                FROM core_mediaitemofficial mio
                JOIN core_mediaitem mi ON mi.id = mio.media_item_id
                WHERE mio.official_id = %s
                  AND mi.status = 'approved'
                  AND mi.verdict != 'unrated'
                  AND mi.title != ''
            ) sub
            WHERE rn <= 3
        """, [pk])
        for title, verdict, source_url, ext_url, content_text in cursor.fetchall():
            factoids.append({
                'title': (title or '')[:120],
                'verdict': verdict,
                'source_url': source_url or ext_url or '',
                'content_text': (content_text or '')[:150],
            })
    budget = ''
    try:
        official = Official.objects.select_related('district').get(pk=pk)
        if official.district_id:
            bs = BudgetSummary.objects.filter(district_id=official.district_id).first()
            if bs:
                budget = bs.manual_text or bs.auto_text or ''
    except Official.DoesNotExist:
        pass
    return JsonResponse({'factoids': factoids, 'budget': budget})


@cache_for_anonymous(7200)  # 2 hours — skip cache for logged-in users
def state_group_rows(request, state_code, level):
    """Return pre-rendered HTML rows for a state + level group (AJAX, loaded on expand)."""
    from django.template.loader import render_to_string
    state_code = state_code.upper()
    if level not in LEVEL_ORDER:
        return JsonResponse({'error': 'invalid level'}, status=400)
    rows, has_localities = _build_level_rows(state_code, level)
    html = render_to_string('core/_state_group_rows.html', {
        'rows': rows,
        'level': level,
        'has_localities': has_localities,
    })
    return JsonResponse({'html': html})


def api_state_worst_rankings(request, state_code):
    """Return the top 5 worst national rankings for a state."""
    state_code = state_code.upper()
    # Get all rankings for this state, ordered by worst rank (highest number)
    rankings = StateRanking.objects.filter(state=state_code).order_by('-rank')[:5]
    data = [{
        'metric': r.metric,
        'category': r.category,
        'value': r.value,
        'unit': r.unit,
        'rank': r.rank,
        'total_states': 50,
    } for r in rankings]
    return JsonResponse({'state': state_code, 'rankings': data})


@cache_for_anonymous(7200)
def api_top_donors(request, state_code):
    """Return top donors for federal officials in a state."""
    from .models import Contribution
    state_code = state_code.upper()
    donors = (
        Contribution.objects
        .filter(official__district__state=state_code)
        .values('contributor_name')
        .annotate(total=Sum('amount'))
        .order_by('-total')[:10]
    )
    data = [{
        'name': d['contributor_name'],
        'total': float(d['total']),
    } for d in donors]
    return JsonResponse({'state': state_code, 'donors': data})


@cache_for_anonymous(7200)
def api_donor_detail(request, state_code):
    """Return detail about a specific donor in a state — who they gave to, how much."""
    from .models import Contribution
    state_code = state_code.upper()
    name = request.GET.get('name', '')
    if not name:
        return JsonResponse({'error': 'name required'}, status=400)
    contribs = (
        Contribution.objects
        .filter(official__district__state=state_code, contributor_name=name)
        .select_related('official', 'official__office', 'official__district')
        .order_by('-amount')
    )
    # Aggregate info from first record
    first = contribs.first()
    info = {}
    if first:
        info['city'] = first.contributor_city or ''
        info['state'] = first.contributor_state or ''
        info['employer'] = first.contributor_employer or ''
        info['occupation'] = first.contributor_occupation or ''
        info['is_pac'] = first.is_pac
    # Build per-official breakdown
    recipients = []
    for c in contribs:
        o = c.official
        recipients.append({
            'official_name': f'{o.first_name} {o.last_name}',
            'official_pk': o.pk,
            'office': o.office.name if o.office else '',
            'party': o.party or '',
            'amount': float(c.amount),
        })
    # Merge duplicates (same official, sum amounts)
    merged = {}
    for r in recipients:
        key = r['official_pk']
        if key in merged:
            merged[key]['amount'] += r['amount']
        else:
            merged[key] = r
    recipients = sorted(merged.values(), key=lambda x: -x['amount'])
    total = sum(r['amount'] for r in recipients)
    return JsonResponse({
        'name': name,
        'info': info,
        'total': total,
        'recipients': recipients,
    })


def api_recently_passed(request, state_code):
    """Return recently passed/signed/enrolled legislation for a state."""
    state_code = state_code.upper()
    passed_stages = ['passed', 'signed', 'enrolled', 'vetoed', 'engrossed']
    bills = MediaItem.objects.filter(
        media_type='bill',
        bill_state_code=state_code,
        bill_stage__in=passed_stages,
    ).order_by('-updated_at')[:10]

    data = []
    for b in bills:
        data.append({
            'pk': b.pk,
            'title': b.title[:120],
            'bill_number': b.bill_number or '',
            'stage': b.bill_stage,
            'impact_line': b.impact_line or '',
            'impact_line_liberal': b.impact_line_liberal or '',
            'impact_line_conservative': b.impact_line_conservative or '',
            'summary': b.summary or '',
            'summary_liberal': b.summary_liberal or '',
            'summary_conservative': b.summary_conservative or '',
            'content_text': b.content_text[:300] if b.content_text else '',
            'source_url': b.source_url or '',
            'updated_at': b.updated_at.strftime('%b %d') if b.updated_at else '',
        })
    return JsonResponse({'state': state_code, 'bills': data})


def api_county_stats(request, state_code, county_name):
    """Return county officials grouped by office with descriptions."""
    state_code = state_code.upper()
    from core.office_descriptions import get_office_description
    from collections import OrderedDict

    US_STATES = {
        'AL':'Alabama','AK':'Alaska','AZ':'Arizona','AR':'Arkansas','CA':'California',
        'CO':'Colorado','CT':'Connecticut','DE':'Delaware','DC':'District of Columbia',
        'FL':'Florida','GA':'Georgia','HI':'Hawaii','ID':'Idaho','IL':'Illinois',
        'IN':'Indiana','IA':'Iowa','KS':'Kansas','KY':'Kentucky','LA':'Louisiana',
        'ME':'Maine','MD':'Maryland','MA':'Massachusetts','MI':'Michigan','MN':'Minnesota',
        'MS':'Mississippi','MO':'Missouri','MT':'Montana','NE':'Nebraska','NV':'Nevada',
        'NH':'New Hampshire','NJ':'New Jersey','NM':'New Mexico','NY':'New York',
        'NC':'North Carolina','ND':'North Dakota','OH':'Ohio','OK':'Oklahoma',
        'OR':'Oregon','PA':'Pennsylvania','RI':'Rhode Island','SC':'South Carolina',
        'SD':'South Dakota','TN':'Tennessee','TX':'Texas','UT':'Utah','VT':'Vermont',
        'VA':'Virginia','WA':'Washington','WV':'West Virginia','WI':'Wisconsin','WY':'Wyoming',
    }
    state_name = US_STATES.get(state_code, state_code)

    officials = (
        Official.objects.filter(
            district__state=state_code,
            district__county__icontains=county_name,
            status='current',
        )
        .select_related('office', 'district')
        .order_by('office__level', 'office__name', 'last_name')
    )

    # Group by office, with descriptions
    display_county = county_name if county_name.lower().endswith('county') or county_name.lower().endswith('parish') else county_name + ' County'
    offices = OrderedDict()
    for o in officials:
        oname = o.office.name
        if oname not in offices:
            offices[oname] = {
                'office': oname,
                'level': o.office.level,
                'description': get_office_description(oname, display_county, state_name),
                'officials': [],
            }
        offices[oname]['officials'].append({
            'name': f"{o.first_name} {o.last_name}",
            'party': o.party or '',
            'district': o.district.name,
        })

    return JsonResponse({
        'state': state_code,
        'county': county_name,
        'total_officials': officials.count(),
        'offices': list(offices.values()),
    })


# ── Leverage & Consequence Timeline ─────────────────────────────────

def leverage_issues_api(request):
    """GET /api/leverage-issues/ — issues with is_leverage_issue=True for floating bubbles."""
    issues = Issue.objects.filter(is_leverage_issue=True).order_by('sort_order')
    data = []
    for issue in issues:
        approved_count = issue.leverage_points.filter(status='approved').count()
        data.append({
            'id': issue.id,
            'name': issue.name,
            'label': issue.bubble_label or issue.name,
            'tagline': issue.tagline,
            'color': issue.bubble_color,
            'point_count': approved_count,
        })
    return JsonResponse({'issues': data})


def leverage_detail_api(request, issue_id):
    """GET /api/leverage/<issue_id>/ — full spine for one issue.
    Optional query params: ?county=X&state=XX to filter by officials in that county."""
    issue = get_object_or_404(Issue, pk=issue_id, is_leverage_issue=True)

    # Check if user can see protected points
    can_see_protected = False
    if request.user.is_authenticated:
        if request.user.is_staff:
            can_see_protected = True
        else:
            try:
                can_see_protected = request.user.profile.is_verified_source
            except Exception:
                pass

    points_qs = issue.leverage_points.filter(status='approved')
    if not can_see_protected:
        points_qs = points_qs.filter(is_protected=False)

    # County filter — when viewing from a county page, show all points but
    # filter entities/actions to national + county-specific, and filter officials
    county = request.GET.get('county', '').strip()
    state = request.GET.get('state', '').strip().upper()

    points = []
    for lp in points_qs.prefetch_related('actions', 'entities', 'bills', 'officials', 'organizations'):
        # All actions — tagged with state/county for frontend grouping
        actions = [{
            'id': a.id,
            'text': a.action_text,
            'type': a.action_type,
            'type_label': a.get_action_type_display(),
            'url': a.target_url,
            'state': a.state,
            'county': a.county,
        } for a in lp.actions.all()]

        # All entities — tagged with state/county for frontend grouping
        entities = [{
            'id': e.id,
            'name': e.name,
            'role': e.role,
            'type': e.entity_type,
            'type_label': e.get_entity_type_display(),
            'url': e.url,
            'email': e.email,
            'official_id': e.official_id,
            'state': e.state,
            'county': e.county,
        } for e in lp.entities.all()]

        bills = [{
            'id': b.id,
            'title': b.title[:120],
            'bill_number': b.bill_number,
            'state': b.bill_state_code,
        } for b in lp.bills.all()[:20]]

        # Officials — only show on county pages (filtered to that county).
        # On the homepage/issue-level view, skip — 1,991 officials grouped
        # by 167 counties is unusable noise.
        officials_list = []
        if county and state:
            officials_qs = lp.officials.filter(
                district__state=state,
                district__county__iexact=county,
            )
            officials_list = [{
                'id': o.id,
                'name': f'{o.first_name} {o.last_name}',
                'party': o.party,
                'office': o.office.name if o.office else '',
                'state': o.district.state if o.district else '',
                'county': o.district.county if o.district else '',
            } for o in officials_qs[:50]]

        orgs = [{
            'id': org.id,
            'name': org.name,
            'website': org.website,
        } for org in lp.organizations.all()]

        points.append({
            'id': lp.id,
            'title': lp.title,
            'description': lp.description,
            'point_type': lp.point_type,
            'type_label': lp.get_point_type_display(),
            'sort_order': lp.sort_order,
            'is_protected': lp.is_protected,
            'source_url': lp.source_url,
            'media_type': lp.media_type,
            'media_url': lp.media_url,
            'actions': actions,
            'entities': entities,
            'bills': bills,
            'officials': officials_list,
            'organizations': orgs,
        })

    return JsonResponse({
        'id': issue.id,
        'name': issue.name,
        'tagline': issue.tagline,
        'color': issue.bubble_color,
        'points': points,
    })


@login_required
@require_POST
@ratelimit(key='user', rate='20/h', method='POST')
def leverage_point_submit(request):
    """POST /api/leverage-point/submit/ — user submits a leverage point for review."""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    issue_id = data.get('issue_id')
    title = (data.get('title') or '').strip()
    description = (data.get('description') or '').strip()
    point_type = data.get('point_type', '')
    source_url = (data.get('source_url') or '').strip()

    if not issue_id or not title or not description:
        return JsonResponse({'error': 'issue_id, title, and description are required'}, status=400)

    valid_types = [c[0] for c in LeveragePoint.POINT_TYPE_CHOICES]
    if point_type not in valid_types:
        return JsonResponse({'error': f'Invalid point_type. Must be one of: {", ".join(valid_types)}'}, status=400)

    try:
        issue = Issue.objects.get(pk=issue_id, is_leverage_issue=True)
    except Issue.DoesNotExist:
        return JsonResponse({'error': 'Issue not found'}, status=404)

    lp = LeveragePoint.objects.create(
        issue=issue,
        title=title[:300],
        description=description,
        point_type=point_type,
        source_url=source_url[:1000],
        submitted_by=request.user,
        status='pending',
    )
    return JsonResponse({'success': True, 'id': lp.id})


@staff_required
@require_POST
def leverage_point_review(request, pk):
    """POST /api/leverage-point/<pk>/review/ — approve or reject."""
    lp = get_object_or_404(LeveragePoint, pk=pk)
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    action = data.get('action', '')
    if action not in ('approve', 'reject'):
        return JsonResponse({'error': 'action must be approve or reject'}, status=400)

    lp.status = 'approved' if action == 'approve' else 'rejected'
    lp.reviewed_by = request.user
    lp.save(update_fields=['status', 'reviewed_by', 'updated_at'])
    return JsonResponse({'success': True, 'status': lp.status})


@staff_required
@require_POST
def king_save_leverage_issue(request):
    """Create or update a leverage issue."""
    pk = request.POST.get('pk', '').strip()
    name = request.POST.get('name', '').strip()
    if not name:
        return JsonResponse({'error': 'Name required'}, status=400)
    bubble_label = request.POST.get('bubble_label', '').strip() or name
    bubble_color = request.POST.get('bubble_color', '#e74c3c').strip()
    tagline = request.POST.get('tagline', '').strip()
    sort_order = int(request.POST.get('sort_order', 0) or 0)

    if pk:
        issue = get_object_or_404(Issue, pk=int(pk))
        issue.name = name[:200]
        issue.bubble_label = bubble_label[:50]
        issue.bubble_color = bubble_color[:7]
        issue.tagline = tagline
        issue.sort_order = sort_order
        issue.is_leverage_issue = True
        issue.save(update_fields=['name', 'bubble_label', 'bubble_color', 'tagline', 'sort_order', 'is_leverage_issue', 'updated_at'] if hasattr(issue, 'updated_at') else ['name', 'bubble_label', 'bubble_color', 'tagline', 'sort_order', 'is_leverage_issue'])
    else:
        issue = Issue.objects.create(
            name=name[:200],
            bubble_label=bubble_label[:50],
            bubble_color=bubble_color[:7],
            tagline=tagline,
            sort_order=sort_order,
            is_leverage_issue=True,
            curated=True,
        )
    return JsonResponse({'success': True, 'pk': issue.pk, 'name': issue.name})


@staff_required
@require_POST
def king_delete_leverage_issue(request, pk):
    """Toggle is_leverage_issue off (doesn't delete the Issue, just removes from bubbles)."""
    issue = get_object_or_404(Issue, pk=pk)
    issue.is_leverage_issue = False
    issue.save(update_fields=['is_leverage_issue'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_save_leverage_point(request):
    """Create or update a leverage point."""
    pk = request.POST.get('pk', '').strip()
    issue_id = request.POST.get('issue_id', '').strip()
    title = request.POST.get('title', '').strip()
    description = request.POST.get('description', '').strip()
    point_type = request.POST.get('point_type', '').strip()
    source_url = request.POST.get('source_url', '').strip()
    sort_order = int(request.POST.get('sort_order', 0) or 0)
    is_protected = request.POST.get('is_protected') == 'true'
    status = request.POST.get('status', 'approved').strip()

    if not title or not issue_id:
        return JsonResponse({'error': 'Title and issue required'}, status=400)

    valid_types = [c[0] for c in LeveragePoint.POINT_TYPE_CHOICES]
    if point_type not in valid_types:
        return JsonResponse({'error': 'Invalid point_type'}, status=400)
    if status not in ('pending', 'approved', 'rejected'):
        status = 'approved'

    issue = get_object_or_404(Issue, pk=int(issue_id), is_leverage_issue=True)

    if pk:
        lp = get_object_or_404(LeveragePoint, pk=int(pk))
        lp.issue = issue
        lp.title = title[:300]
        lp.description = description
        lp.point_type = point_type
        lp.source_url = source_url[:1000]
        lp.sort_order = sort_order
        lp.is_protected = is_protected
        lp.status = status
        lp.save()
    else:
        lp = LeveragePoint.objects.create(
            issue=issue,
            title=title[:300],
            description=description,
            point_type=point_type,
            source_url=source_url[:1000],
            sort_order=sort_order,
            is_protected=is_protected,
            status=status,
            submitted_by=request.user,
            reviewed_by=request.user,
        )
    return JsonResponse({'success': True, 'pk': lp.pk})


@staff_required
@require_POST
def king_delete_leverage_point(request, pk):
    lp = get_object_or_404(LeveragePoint, pk=pk)
    lp.delete()
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_save_leverage_action(request):
    """Create or update an action on a leverage point."""
    pk = request.POST.get('pk', '').strip()
    lp_id = request.POST.get('leverage_point_id', '').strip()
    action_text = request.POST.get('action_text', '').strip()
    action_type = request.POST.get('action_type', 'other').strip()
    target_url = request.POST.get('target_url', '').strip()
    sort_order = int(request.POST.get('sort_order', 0) or 0)

    if not action_text or not lp_id:
        return JsonResponse({'error': 'Action text and leverage_point_id required'}, status=400)

    lp = get_object_or_404(LeveragePoint, pk=int(lp_id))

    if pk:
        action = get_object_or_404(LeverageAction, pk=int(pk))
        action.action_text = action_text[:500]
        action.action_type = action_type
        action.target_url = target_url[:1000]
        action.sort_order = sort_order
        action.save()
    else:
        action = LeverageAction.objects.create(
            leverage_point=lp,
            action_text=action_text[:500],
            action_type=action_type,
            target_url=target_url[:1000],
            sort_order=sort_order,
        )
    return JsonResponse({'success': True, 'pk': action.pk})


@staff_required
@require_POST
def king_delete_leverage_action(request, pk):
    get_object_or_404(LeverageAction, pk=pk).delete()
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_save_leverage_entity(request):
    """Create or update an entity on a leverage point."""
    pk = request.POST.get('pk', '').strip()
    lp_id = request.POST.get('leverage_point_id', '').strip()
    name = request.POST.get('name', '').strip()
    role = request.POST.get('role', '').strip()
    entity_type = request.POST.get('entity_type', 'person').strip()
    url = request.POST.get('url', '').strip()

    if not name or not lp_id:
        return JsonResponse({'error': 'Name and leverage_point_id required'}, status=400)

    lp = get_object_or_404(LeveragePoint, pk=int(lp_id))

    if pk:
        entity = get_object_or_404(LeverageEntity, pk=int(pk))
        entity.name = name[:300]
        entity.role = role[:200]
        entity.entity_type = entity_type
        entity.url = url[:1000]
        entity.save()
    else:
        entity = LeverageEntity.objects.create(
            leverage_point=lp,
            name=name[:300],
            role=role[:200],
            entity_type=entity_type,
            url=url[:1000],
        )
    return JsonResponse({'success': True, 'pk': entity.pk})


@staff_required
@require_POST
def king_delete_leverage_entity(request, pk):
    get_object_or_404(LeverageEntity, pk=pk).delete()
    return JsonResponse({'success': True})


@staff_required
def king_leverage_points_api(request, issue_id):
    """GET — return all leverage points for an issue (for king admin editing)."""
    issue = get_object_or_404(Issue, pk=issue_id, is_leverage_issue=True)
    points = []
    for lp in issue.leverage_points.all().prefetch_related('actions', 'entities').order_by('sort_order', 'created_at'):
        points.append({
            'id': lp.id,
            'title': lp.title,
            'description': lp.description,
            'point_type': lp.point_type,
            'type_label': lp.get_point_type_display(),
            'sort_order': lp.sort_order,
            'is_protected': lp.is_protected,
            'status': lp.status,
            'source_url': lp.source_url,
            'actions': [{'id': a.id, 'text': a.action_text, 'type': a.action_type, 'url': a.target_url, 'sort_order': a.sort_order} for a in lp.actions.all()],
            'entities': [{'id': e.id, 'name': e.name, 'role': e.role, 'type': e.entity_type, 'url': e.url} for e in lp.entities.all()],
        })
    return JsonResponse({'issue_id': issue.id, 'issue_name': issue.name, 'points': points})


@staff_required
@require_POST
def king_delete_calendar_batch(request):
    """Delete all calendar events for a source_url + import date combination."""
    source_url = request.POST.get('source_url', '').strip()
    import_date = request.POST.get('import_date', '').strip()
    if not source_url or not import_date:
        return JsonResponse({'error': 'source_url and import_date required'}, status=400)
    from datetime import date as date_cls
    try:
        parts = import_date.split('-')
        d = date_cls(int(parts[0]), int(parts[1]), int(parts[2]))
    except (ValueError, IndexError):
        return JsonResponse({'error': 'Invalid date'}, status=400)
    qs = CalendarEvent.objects.filter(source_url=source_url, created_at__date=d)
    count = qs.count()
    qs.delete()
    return JsonResponse({'success': True, 'deleted': count})


# ── CWC / SCWC King Admin ──────────────────────────────────────────

@staff_required
@require_POST
def king_cwc_toggle(request):
    """Toggle CWC/SCWC kill switches and update config."""
    from .models import CongressContact
    config = CongressContact.get()
    field = request.POST.get('field', '')
    allowed_bool = ['cwc_enabled', 'scwc_enabled', 'require_email_verification',
                     'require_address_verification', 'require_constituent_match']
    allowed_int = ['max_messages_per_user_per_day', 'max_messages_per_user_per_hour']
    allowed_text = ['cwc_vendor_id', 'scwc_vendor_id', 'suspension_note']

    if field in allowed_bool:
        setattr(config, field, request.POST.get('value') == 'true')
    elif field in allowed_int:
        try:
            setattr(config, field, int(request.POST.get('value', 3)))
        except ValueError:
            return JsonResponse({'error': 'Invalid number'}, status=400)
    elif field in allowed_text:
        setattr(config, field, request.POST.get('value', ''))
    else:
        return JsonResponse({'error': 'Unknown field'}, status=400)
    config.save()
    logger.info('CWC config updated: %s = %s by %s', field, getattr(config, field), request.user.username)
    return JsonResponse({'success': True, 'field': field, 'value': str(getattr(config, field))})


@staff_required
def king_cwc_messages(request):
    """GET — paginated list of all CongressMessage records for audit."""
    from .models import CongressMessage
    offset = int(request.GET.get('offset', 0))
    limit = min(int(request.GET.get('limit', 50)), 200)
    status_filter = request.GET.get('status', '')
    qs = CongressMessage.objects.select_related('user', 'official').order_by('-created_at')
    if status_filter:
        qs = qs.filter(status=status_filter)
    total = qs.count()
    messages = []
    for m in qs[offset:offset + limit]:
        messages.append({
            'id': m.id,
            'sender_name': m.sender_name,
            'sender_email': m.sender_email,
            'official_name': m.official_name,
            'chamber': m.chamber,
            'subject': m.subject[:80],
            'status': m.status,
            'created_at': m.created_at.strftime('%Y-%m-%d %H:%M') if m.created_at else '',
            'is_constituent': m.is_constituent,
        })
    return JsonResponse({'messages': messages, 'total': total, 'offset': offset, 'has_more': offset + limit < total})


# ── Email Verification ──────────────────────────────────────────────

@login_required
@require_POST
def send_verification_email(request):
    """Send a verification email to the user's preferred email address."""
    from .models import EmailVerification
    from .cwc_guardrails import generate_verification_token
    from django.core.mail import send_mail

    email = request.POST.get('email', '').strip()
    if not email:
        try:
            email = request.user.profile.preferred_email
        except Exception:
            pass
    if not email:
        email = request.user.email

    if not email:
        return JsonResponse({'error': 'No email address provided.'}, status=400)

    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({'error': 'Invalid email address.'}, status=400)

    token = generate_verification_token()
    ev, created = EmailVerification.objects.update_or_create(
        user=request.user,
        defaults={'email': email, 'token': token, 'verified': False, 'verified_at': None},
    )

    verify_url = request.build_absolute_uri(f'/verify-email/{token}/')
    try:
        send_mail(
            subject='Civic Mirror — Verify Your Email',
            message=f'Click this link to verify your email for contacting Congress:\n\n{verify_url}\n\nThis link expires in 7 days.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        return JsonResponse({'success': True, 'email': email})
    except Exception as e:
        logger.warning('Verification email send failed: %s', e)
        return JsonResponse({'error': 'Failed to send verification email.'}, status=500)


def verify_email_confirm(request, token):
    """GET — user clicks the link in their verification email."""
    from .models import EmailVerification
    try:
        ev = EmailVerification.objects.get(token=token)
    except EmailVerification.DoesNotExist:
        return render(request, 'core/message.html', {'message': 'Invalid or expired verification link.'})

    # Token expires after 7 days
    if (timezone.now() - ev.created_at).days > 7:
        return render(request, 'core/message.html', {'message': 'This verification link has expired. Please request a new one from your profile.'})

    ev.verified = True
    ev.verified_at = timezone.now()
    ev.save()
    return render(request, 'core/message.html', {'message': 'Email verified! You can now contact Congress through Civic Mirror.'})


# ── Congress Message Submission ─────────────────────────────────────

@ratelimit(key='user', rate='10/h', method='POST', block=True)
@login_required
@require_POST
def congress_message_submit(request):
    """
    Submit a message to a member of Congress via CWC/SCWC.
    All guardrails enforced before dispatch.

    POST JSON:
      official_pk: int — the Official to contact
      subject: str
      body: str — the full message text as written/approved by the user
      topic: str (optional) — issue category
      campaign_id: str (optional) — legislative campaign identifier
    """
    from .models import CongressMessage, Official
    from .cwc_guardrails import validate_all
    from .congress_api import submit_message

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    official_pk = data.get('official_pk')
    subject = data.get('subject', '').strip()
    body = data.get('body', '').strip()
    topic = data.get('topic', '').strip()
    campaign_id = data.get('campaign_id', '').strip()

    if not official_pk:
        return JsonResponse({'error': 'official_pk is required'}, status=400)

    try:
        official = Official.objects.select_related('office', 'district').get(pk=official_pk)
    except Official.DoesNotExist:
        return JsonResponse({'error': 'Official not found'}, status=404)

    # Determine chamber
    office_level = official.office.level if official.office else ''
    office_name = (official.office.name if official.office else '').lower()
    if 'senator' in office_name or 'senate' in office_name:
        chamber = 'senate'
    elif 'representative' in office_name or 'house' in office_name or 'congress' in office_name:
        chamber = 'house'
    elif office_level == 'federal':
        # Federal but unclear — check district name
        dist_name = (official.district.name if official.district else '').lower()
        if 'senate' in dist_name or 'senator' in dist_name:
            chamber = 'senate'
        else:
            chamber = 'house'
    else:
        return JsonResponse({'error': 'This official is not a federal legislator. CWC/SCWC only supports US Congress members.'}, status=400)

    # Run ALL guardrail checks
    ok, errors = validate_all(request.user, official, subject, body, chamber)
    if not ok:
        return JsonResponse({'error': 'Message blocked by compliance checks.', 'reasons': errors}, status=403)

    # Get sender info from profile
    try:
        profile = request.user.profile
    except Exception:
        return JsonResponse({'error': 'Complete your profile before contacting Congress.'}, status=400)

    # Create the CongressMessage record (audit trail)
    msg = CongressMessage.objects.create(
        user=request.user,
        sender_email=profile.preferred_email or request.user.email,
        sender_name=profile.display_name or request.user.get_full_name() or request.user.username,
        sender_address=profile.address or '',
        sender_state=profile.state or '',
        sender_zip='',  # TODO: extract from address or add to UserProfile
        official=official,
        official_name=f'{official.first_name} {official.last_name}'.strip(),
        chamber=chamber,
        subject=subject,
        body=body,
        topic=topic,
        campaign_id=campaign_id or f'civic-mirror-{chamber}',
        channel='scwc' if chamber == 'senate' else 'cwc',
        user_confirmed_at=timezone.now(),
        user_ip=_get_client_ip(request),
        is_constituent=_check_constituency(profile, official),
        status='confirmed',
    )

    # Dispatch to API
    success, response_text = submit_message(msg)

    return JsonResponse({
        'success': success,
        'message_id': msg.id,
        'status': msg.status,
        'detail': response_text,
    })


def _get_client_ip(request):
    """Extract client IP from request headers."""
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def _check_constituency(profile, official):
    """Check if user's state matches official's district state."""
    if not official.district:
        return False
    user_state = (profile.state or '').upper()
    off_state = (official.district.state or '').upper()
    return bool(user_state and off_state and user_state == off_state)


@login_required
def congress_compose_check(request, pk):
    """
    GET — Pre-flight check before showing the compose form.
    Returns what guardrails pass/fail so the UI can show appropriate messages.
    """
    from .models import Official
    from .cwc_guardrails import (check_system_enabled, check_email_verified,
                                  check_address_verified, check_constituent_match,
                                  check_rate_limit)

    try:
        official = Official.objects.select_related('office', 'district').get(pk=pk)
    except Official.DoesNotExist:
        return JsonResponse({'error': 'Official not found'}, status=404)

    # Determine chamber
    office_name = (official.office.name if official.office else '').lower()
    office_level = (official.office.level if official.office else '')
    if 'senator' in office_name or 'senate' in office_name:
        chamber = 'senate'
    elif office_level == 'federal':
        chamber = 'house'
    else:
        return JsonResponse({'can_send': False, 'reason': 'Not a federal legislator'})

    checks = {}
    ok, reason = check_system_enabled(chamber)
    checks['system_enabled'] = {'ok': ok, 'reason': reason}

    ok, reason = check_email_verified(request.user)
    checks['email_verified'] = {'ok': ok, 'reason': reason}

    ok, reason = check_address_verified(request.user)
    checks['address_verified'] = {'ok': ok, 'reason': reason}

    ok, reason = check_constituent_match(request.user, official)
    checks['constituent_match'] = {'ok': ok, 'reason': reason}

    ok, reason = check_rate_limit(request.user)
    checks['rate_limit'] = {'ok': ok, 'reason': reason}

    can_send = all(c['ok'] for c in checks.values())

    return JsonResponse({
        'can_send': can_send,
        'chamber': chamber,
        'official_name': f'{official.first_name} {official.last_name}'.strip(),
        'checks': checks,
    })


# ── County Video Basin ────────────────────────────────────────────────

def county_videos_api(request, state_code, county_name):
    """GET /api/county-videos/<state>/<county>/ — approved videos for a county."""
    state_code = state_code.upper()
    county_decoded = urllib.parse.unquote(county_name)
    vids = CountyVideo.objects.filter(
        state=state_code, county__iexact=county_decoded, status='approved'
    ).order_by('-created_at')[:6]
    results = []
    for v in vids:
        # Skip dead files (no YouTube backup and storage file missing)
        if not v.youtube_id:
            try:
                if not v.video.storage.exists(v.video.name):
                    v.status = 'rejected'
                    v.save(update_fields=['status'])
                    continue
            except Exception:
                continue
        results.append({
            'url': v.video.url if v.video else '',
            'youtube_id': v.youtube_id,
            'name': v.submitter_name or 'Anonymous',
            'date': v.created_at.strftime('%b %d'),
        })
        if len(results) >= 3:
            break
    return JsonResponse({'videos': results})


@ensure_csrf_cookie
def contribute_page(request):
    """Public page: record or upload a video about your county."""
    # Build state→counties JSON from District data
    from collections import defaultdict
    county_map = defaultdict(set)
    rows = (District.objects.filter(county__gt='')
            .values_list('state', 'county').distinct())
    for st, county_raw in rows:
        for part in county_raw.split(','):
            c = part.strip().title()
            if c:
                county_map[st].add(c)
    county_json = {st: sorted(counties) for st, counties in sorted(county_map.items())}
    return render(request, 'core/contribute.html', {
        'states': US_STATES,
        'county_json': json.dumps(county_json),
    })


@require_POST
@ratelimit(key='ip', rate='5/h', method='POST', block=True)
def contribute_submit(request):
    """Public API: accept a video submission."""
    state = request.POST.get('state', '').strip().upper()
    county = request.POST.get('county', '').strip()
    video = request.FILES.get('video')
    name = request.POST.get('name', '').strip()[:255]
    email = request.POST.get('email', '').strip()[:254]

    if not state or state not in US_STATES:
        return JsonResponse({'error': 'Valid state required.'}, status=400)
    if not county:
        return JsonResponse({'error': 'County required.'}, status=400)
    if not video:
        return JsonResponse({'error': 'Video file required.'}, status=400)

    # Validate file type
    allowed_types = ['video/mp4', 'video/webm', 'video/quicktime']
    if video.content_type not in allowed_types:
        return JsonResponse({'error': 'Only .mp4, .webm, or .mov files accepted.'}, status=400)

    # 100MB cap
    if video.size > 100 * 1024 * 1024:
        return JsonResponse({'error': 'Video must be under 100MB.'}, status=400)

    # Compress video with FFmpeg before saving
    import subprocess, tempfile, os
    ext = os.path.splitext(video.name)[1].lower() or '.webm'
    original_size = video.size
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp_in:
            for chunk in video.chunks():
                tmp_in.write(chunk)
            tmp_in_path = tmp_in.name

        tmp_out_path = tmp_in_path + '.compressed.mp4'
        result = subprocess.run([
            'ffmpeg', '-i', tmp_in_path,
            '-c:v', 'libx264', '-crf', '28', '-preset', 'fast',
            '-c:a', 'aac', '-b:a', '64k',
            '-movflags', '+faststart',
            '-vf', 'hqdn3d=4:3:6:4,scale=trunc(iw/2)*2:trunc(ih/2)*2',
            '-af', 'afftdn=nf=-25,highpass=f=80,lowpass=f=12000,loudnorm',
            '-y', tmp_out_path,
        ], capture_output=True, timeout=180)

        if result.returncode == 0 and os.path.getsize(tmp_out_path) > 0:
            compressed_name = str(uuid.uuid4()) + '.mp4'
            with open(tmp_out_path, 'rb') as f:
                video = ContentFile(f.read(), name=compressed_name)
            logger.info('Video compressed: %s → %s bytes', original_size, len(video))
        else:
            logger.warning('FFmpeg compression failed (rc=%s), using original', result.returncode)
    except Exception as exc:
        logger.warning('Video compression error: %s — using original', exc)
    finally:
        for p in [tmp_in_path, tmp_out_path]:
            try:
                os.unlink(p)
            except OSError:
                pass

    cv = CountyVideo(
        state=state,
        county=county,
        video=video,
        submitter_name=name,
        submitter_email=email,
    )
    cv.save()
    return JsonResponse({'success': True, 'message': 'Video submitted for review. Thank you!'})


@staff_required
@require_POST
def king_approve_contribution(request, pk):
    cv = get_object_or_404(CountyVideo, pk=pk, status='pending')
    cv.status = 'approved'
    cv.reviewed_by = request.user
    cv.save(update_fields=['status', 'reviewed_by'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_youtube_upload(request, pk):
    """Upload an approved CountyVideo to YouTube."""
    cv = get_object_or_404(CountyVideo, pk=pk, status='approved')
    if cv.youtube_id:
        return JsonResponse({'success': True, 'youtube_id': cv.youtube_id})
    try:
        from scripts.youtube_upload import upload_county_video
        yt_id = upload_county_video(cv)
        if yt_id:
            cv.youtube_id = yt_id
            cv.save(update_fields=['youtube_id'])
            return JsonResponse({'success': True, 'youtube_id': yt_id})
        return JsonResponse({'error': 'Upload failed.'}, status=500)
    except Exception as exc:
        logger.warning('YouTube upload failed for CountyVideo %s: %s', pk, exc)
        return JsonResponse({'error': str(exc)}, status=500)


@staff_required
@require_POST
def king_reject_contribution(request, pk):
    cv = get_object_or_404(CountyVideo, pk=pk, status='pending')
    cv.status = 'rejected'
    cv.reviewed_by = request.user
    cv.save(update_fields=['status', 'reviewed_by'])
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_delete_county_video(request, pk):
    cv = get_object_or_404(CountyVideo, pk=pk)
    cv.delete()
    return JsonResponse({'success': True})


# ── Candidate Watchlist ─────────────────────────────────────────────

@staff_required
def king_watchlist_api(request):
    """GET /king/watchlist/ — list all watchlist entries.
    POST /king/watchlist/ — create a new entry."""
    if request.method == 'GET':
        entries = list(
            CandidateWatchlist.objects
            .select_related('official', 'incumbent')
            .order_by('-created_at')
            .values(
                'id', 'candidate_name', 'state', 'county', 'office_sought',
                'source', 'status', 'socials', 'notes', 'created_at',
                'official_id', 'official__first_name', 'official__last_name',
                'incumbent_id', 'incumbent__first_name', 'incumbent__last_name',
            )
        )
        # Add snapshot stats
        from django.db.models import Max
        for entry in entries:
            entry['created_at'] = str(entry['created_at'].date()) if entry['created_at'] else None
            snap = SocialSnapshot.objects.filter(watchlist_id=entry['id']).aggregate(
                last_scraped=Max('scraped_at'),
                total_events=Sum('events_found'),
            )
            entry['last_scraped'] = str(snap['last_scraped'].date()) if snap['last_scraped'] else None
            entry['total_events'] = snap['total_events'] or 0
        return JsonResponse({'entries': entries})

    # POST — create
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    name = (data.get('candidate_name') or '').strip()
    state = (data.get('state') or '').strip().upper()
    if not name or not state or len(state) != 2:
        return JsonResponse({'error': 'candidate_name and 2-letter state required'}, status=400)

    socials = {}
    for platform in ('facebook', 'instagram', 'twitter', 'tiktok', 'youtube'):
        url = (data.get(platform) or '').strip()
        if url:
            socials[platform] = url

    entry = CandidateWatchlist.objects.create(
        candidate_name=name,
        state=state,
        county=(data.get('county') or '').strip(),
        office_sought=(data.get('office_sought') or '').strip(),
        source='manual',
        status='active',
        socials=socials,
        notes=(data.get('notes') or '').strip(),
        added_by=request.user,
    )
    # Link incumbent if provided
    inc_pk = data.get('incumbent_pk')
    if inc_pk:
        inc = Official.objects.filter(pk=inc_pk, status='current').first()
        if inc:
            entry.incumbent = inc
            entry.save(update_fields=['incumbent'])

    return JsonResponse({'success': True, 'id': entry.id})


@staff_required
@require_POST
def king_watchlist_update(request):
    """POST /king/watchlist/save/ — update an existing watchlist entry."""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    pk = data.get('id')
    if not pk:
        return JsonResponse({'error': 'id required'}, status=400)

    entry = CandidateWatchlist.objects.filter(pk=pk).first()
    if not entry:
        return JsonResponse({'error': 'Not found'}, status=404)

    # Update fields if provided
    for field in ('candidate_name', 'state', 'county', 'office_sought', 'notes', 'status'):
        val = data.get(field)
        if val is not None:
            setattr(entry, field, val.strip() if isinstance(val, str) else val)

    # Update socials
    if 'socials' in data:
        entry.socials = data['socials']
    else:
        # Accept individual platform fields
        socials = dict(entry.socials) if entry.socials else {}
        for platform in ('facebook', 'instagram', 'twitter', 'tiktok', 'youtube'):
            if platform in data:
                url = (data[platform] or '').strip()
                if url:
                    socials[platform] = url
                else:
                    socials.pop(platform, None)
        entry.socials = socials

    entry.save()
    return JsonResponse({'success': True})


@staff_required
@require_POST
def king_watchlist_delete(request, pk):
    """POST /king/watchlist/<pk>/delete/ — remove a watchlist entry."""
    entry = get_object_or_404(CandidateWatchlist, pk=pk)
    entry.status = 'removed'
    entry.save(update_fields=['status'])
    return JsonResponse({'success': True})
