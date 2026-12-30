"""Resolve user-provided stop names strictly against verified database stops.

Never invents a stop. Returns MATCHED, AMBIGUOUS (with candidates), or NOT_FOUND.
When multiple GIS road-side arms share an exact stop name, prefers an identified
candidate pilot stop so corridor demonstration queries resolve deterministically.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from app.models.transport import (
    DemoPilotStop,
    PilotCorridorStop,
    RouteStop,
    ShelterStopMatch,
    Stop,
)
from app.schemas.transport import ResolvedStopMatch, ShelterMatchSummaryOut, StopOut


def _normalize(text: str) -> str:
    cleaned = re.sub(r"[^\w\s\u0900-\u097F]", " ", text.lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def stop_to_schema(stop: Stop, route_stops: Optional[List[RouteStop]] = None) -> StopOut:
    seq_map = {}
    rs_list = route_stops if route_stops is not None else getattr(stop, "route_stops", [])
    for rs in rs_list or []:
        route_label = (
            f"{rs.route.route_number}:{rs.direction}"
            if getattr(rs, "route", None) is not None
            else f"route_{rs.route_id}:{rs.direction}"
        )
        seq_map[route_label] = rs.sequence_number

    pilot_memberships = getattr(stop, "pilot_memberships", None) or []
    is_pilot = len(pilot_memberships) > 0
    pilot_seq = min((pm.candidate_sequence for pm in pilot_memberships), default=None)

    matched_shelters: List[ShelterMatchSummaryOut] = []
    for m in getattr(stop, "shelter_matches", None) or []:
        sh = getattr(m, "shelter", None)
        if sh is not None:
            matched_shelters.append(
                ShelterMatchSummaryOut(
                    shelter_id=sh.id,
                    external_shelter_id=sh.external_shelter_id,
                    shelter_name=sh.name,
                    distance_meters=m.distance_meters,
                    matching_threshold_meters=m.matching_threshold_meters,
                    matching_method=m.matching_method,
                    shelter_present=sh.shelter_present,
                    foundation_present=sh.foundation_present,
                    verification_status=m.verification_status,
                )
            )
    matched_shelters.sort(key=lambda s: s.distance_meters)

    return StopOut(
        id=stop.id,
        external_stop_id=stop.external_stop_id,
        name=stop.name,
        alternate_names=stop.get_alternate_names_list(),
        latitude=stop.latitude,
        longitude=stop.longitude,
        location_description=stop.location_description,
        verification_status=stop.verification_status,
        confidence=stop.confidence,
        date_collected=stop.date_collected,
        date_verified=stop.date_verified,
        source_name=stop.source.name if stop.source else None,
        notes=stop.notes,
        sequence_numbers=seq_map,
        is_pilot_candidate=is_pilot,
        pilot_sequence=pilot_seq,
        matched_shelters=matched_shelters,
    )


def _prefer_unique_pilot_or_same_name(
    hits: List[Stop], demo_stop_ids: Optional[set] = None
) -> Optional[Stop]:
    """If multiple GIS arms exist for the same landmark, prefer connected demo-network or pilot stops."""
    if len(hits) == 1:
        return hits[0]
    if demo_stop_ids:
        demo_hits = [s for s in hits if s.id in demo_stop_ids]
        if len(demo_hits) == 1:
            return demo_hits[0]
    pilot_hits = [s for s in hits if getattr(s, "pilot_memberships", None)]
    if len(pilot_hits) == 1:
        return pilot_hits[0]
    norm_names = {_normalize(s.name) for s in hits}
    if len(norm_names) == 1:
        hits_sorted = sorted(
            hits,
            key=lambda s: (
                0 if (demo_stop_ids and s.id in demo_stop_ids) else 1,
                0 if getattr(s, "shelter_matches", None) else 1,
                min((m.distance_meters for m in (getattr(s, "shelter_matches", None) or [])), default=9999.0),
                s.id,
            ),
        )
        return hits_sorted[0]
    return None


def resolve_stop_by_text(db: Session, query_text: str) -> ResolvedStopMatch:
    """Match natural-language stop name or ID against actual DB stops."""
    raw = (query_text or "").strip()
    if not raw:
        return ResolvedStopMatch(query_text=raw, status="NOT_FOUND")

    demo_stop_ids = {row[0] for row in db.query(DemoPilotStop.stop_id).distinct().all()}

    stops = (
        db.query(Stop)
        .options(
            joinedload(Stop.source),
            joinedload(Stop.route_stops).joinedload(RouteStop.route),
            joinedload(Stop.pilot_memberships),
            joinedload(Stop.shelter_matches).joinedload(ShelterStopMatch.shelter),
        )
        .all()
    )
    if not stops:
        return ResolvedStopMatch(query_text=raw, status="NOT_FOUND")

    norm_query = _normalize(raw)

    # 1. Exact numeric DB ID or external_stop_id
    if raw.isdigit():
        num_val = int(raw)
        for s in stops:
            if s.external_stop_id == raw or s.id == num_val:
                return ResolvedStopMatch(
                    query_text=raw, status="MATCHED", matched_stop=stop_to_schema(s)
                )

    # 2. Sequence pattern ("Stop 1", "स्टॉप 1", "थांबा 1") across verified routes OR pilot corridor
    seq_match = re.match(r"^(?:stop|bus stop|स्टॉप|थांबा)\s*(\d+)$", norm_query)
    if seq_match:
        target_seq = int(seq_match.group(1))
        seq_hits = [
            s
            for s in stops
            if any(rs.sequence_number == target_seq for rs in s.route_stops)
            or any(pm.candidate_sequence == target_seq for pm in s.pilot_memberships)
        ]
        chosen = _prefer_unique_pilot_or_same_name(seq_hits, demo_stop_ids) if seq_hits else None
        if chosen is not None:
            return ResolvedStopMatch(
                query_text=raw, status="MATCHED", matched_stop=stop_to_schema(chosen)
            )
        if len(seq_hits) > 1:
            return ResolvedStopMatch(
                query_text=raw,
                status="AMBIGUOUS",
                candidates=[stop_to_schema(s) for s in seq_hits[:6]],
            )

    # 3. Exact normalized match on name, external_stop_id, or alternate_names
    exact_hits: List[Stop] = []
    for s in stops:
        names = [s.name, s.external_stop_id] + s.get_alternate_names_list()
        if any(_normalize(n) == norm_query for n in names if n):
            exact_hits.append(s)

    if exact_hits:
        chosen = _prefer_unique_pilot_or_same_name(exact_hits, demo_stop_ids)
        if chosen is not None:
            return ResolvedStopMatch(
                query_text=raw, status="MATCHED", matched_stop=stop_to_schema(chosen)
            )
        return ResolvedStopMatch(
            query_text=raw,
            status="AMBIGUOUS",
            candidates=[stop_to_schema(s) for s in exact_hits[:6]],
        )

    # 4. Substring, token-overlap, and fuzzy scoring
    scored: List[Tuple[float, Stop]] = []
    q_tokens = set(norm_query.split())
    for s in stops:
        candidate_strings = [s.name] + s.get_alternate_names_list()
        best_score = 0.0
        for cand in candidate_strings:
            norm_cand = _normalize(cand)
            if not norm_cand:
                continue
            if norm_query == norm_cand:
                score = 1.0
            elif norm_query in norm_cand or norm_cand in norm_query:
                len_ratio = min(len(norm_query), len(norm_cand)) / max(len(norm_query), len(norm_cand))
                score = 0.80 + (0.14 * len_ratio)
            else:
                c_tokens = set(norm_cand.split())
                overlap = len(q_tokens & c_tokens) / max(len(q_tokens | c_tokens), 1)
                ratio = SequenceMatcher(None, norm_query, norm_cand).ratio()
                score = max(ratio, overlap)
            if score > best_score:
                best_score = score

        if best_score >= 0.72 and (s.id in demo_stop_ids or getattr(s, "pilot_memberships", None)):
            best_score = min(0.99, best_score + 0.05)

        if best_score >= 0.58:
            scored.append((best_score, s))

    scored.sort(key=lambda item: item[0], reverse=True)
    if not scored:
        return ResolvedStopMatch(query_text=raw, status="NOT_FOUND")

    top_score, top_stop = scored[0]
    close_group = [s for sc, s in scored if (top_score - sc) <= 0.08]
    chosen = _prefer_unique_pilot_or_same_name(close_group, demo_stop_ids)
    if chosen is not None and top_score >= 0.72:
        return ResolvedStopMatch(
            query_text=raw, status="MATCHED", matched_stop=stop_to_schema(chosen)
        )

    if len(scored) == 1 or (top_score >= 0.80 and (top_score - scored[1][0]) >= 0.10):
        return ResolvedStopMatch(
            query_text=raw, status="MATCHED", matched_stop=stop_to_schema(top_stop)
        )

    seen_names = set()
    unique_cands: List[StopOut] = []
    for _sc, st in scored[:12]:
        key = (_normalize(st.name), st.external_stop_id)
        if key not in seen_names:
            seen_names.add(key)
            unique_cands.append(stop_to_schema(st))
        if len(unique_cands) >= 6:
            break

    return ResolvedStopMatch(query_text=raw, status="AMBIGUOUS", candidates=unique_cands)
