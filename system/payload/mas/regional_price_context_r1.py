"""Versioned local-factor Source extension with separate normal and fixture routes.

This module is not installed in the accepted MAS runtime. It performs no network
access, opens no project Store and does not calculate project costs.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat


SCHEMA_VERSION = "mas-local-regional-price-context/0.1-source"


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def _evidence_ref(value):
    return (type(value) is dict and type(value.get("record_id")) is str and bool(value["record_id"])
            and type(value.get("sha256")) is str and len(value["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in value["sha256"]))


def _unavailable(reason, *, fixture):
    return {"schema_version": SCHEMA_VERSION, "status": "unavailable",
            "reason_code": reason, "factor": None, "factor_numerator": None,
            "factor_denominator": None, "factor_decimal_string": None,
            "fixture_only": fixture, "scientific_ready": False,
            "production_bridge_bound": False, "project_cost_returned": False}


def resolve_local_regional_price_factor(*, request):
    """Original application-eligibility semantics; no caller-supplied grant."""
    from regional_price_runtime_r1 import lookup_on_owner
    return lookup_on_owner(request=request, eligibility=True)


def lookup_local_regional_price_factor(*, request):
    """Independent geographic fact DTO; this does not qualify price application."""
    from regional_price_runtime_r1 import lookup_on_owner
    return lookup_on_owner(request=request, eligibility=False)


class _RegionalFactorDatabase:
    """Internal retained reader shared by separately qualified entry points.

    Normal construction is private to the Root-bound owner runtime. Fixture
    construction remains repository-external. Neither route opens source PDFs.
    """
    fixture_only = False

    def __init__(self, *, database_path, database_bytes, database_sha256,
                 release_id, bound_context, repository_root):
        self.path = Path(os.path.abspath(database_path))
        self.expected_bytes = database_bytes
        self.expected_sha = database_sha256
        self.release_id = release_id
        self.context = copy.deepcopy(bound_context)
        self.repository_root = Path(repository_root).resolve()
        self.stream = self.connection = None
        self.signature = self.raw = None
        self.reason = None

    def __enter__(self):
        try:
            inside = self.path.resolve().is_relative_to(self.repository_root)
            if self.fixture_only and inside:
                raise ValueError("fixture must be repository-external")
            if not self.fixture_only and not inside:
                raise ValueError("normal release must be admitted repository-local")
            if any(p.is_symlink() or p.is_junction() for p in (self.path, *self.path.parents)):
                raise ValueError("reparse source refused")
            self.stream = self.path.open("rb")
            before = os.fstat(self.stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise ValueError("ordinary single-link file required")
            self.signature = self._signature(before)
            self.raw = self.stream.read()
            if len(self.raw) != self.expected_bytes or hashlib.sha256(self.raw).hexdigest() != self.expected_sha:
                raise ValueError("exact database pin mismatch")
            self._replay()
            self.connection = sqlite3.connect(self.path.as_uri() + "?mode=ro&immutable=1", uri=True,
                                             autocommit=True)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA query_only=ON")
            self._replay()
        except (OSError, ValueError, sqlite3.Error):
            self.reason = "database_identity_or_hash_mismatch"
            self.close()
        return self

    @staticmethod
    def _signature(value):
        return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_nlink)

    def _replay(self):
        if any(p.is_symlink() or p.is_junction() for p in (self.path, *self.path.parents)):
            raise ValueError("source reparse changed")
        if self._signature(self.path.stat()) != self.signature or self._signature(os.fstat(self.stream.fileno())) != self.signature:
            raise ValueError("source identity changed")
        self.stream.seek(0)
        if self.stream.read() != self.raw:
            raise ValueError("source bytes changed")

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
        if self.stream is not None:
            self.stream.close()
            self.stream = None

    def __exit__(self, *_):
        self.close()

    def lookup(self, request):
        if self.reason or self.connection is None:
            return _unavailable(self.reason or "database_identity_or_hash_mismatch", fixture=self.fixture_only)
        try:
            self._replay()
            value = copy.deepcopy(request)
            context_keys = ("mode", "project_id", "session_id", "context_revision")
            if "workflow_path" in self.context:
                context_keys += ("workflow_path",)
            if type(value) is not dict or self.context.get("mode") not in ("material_mode", "component_mode") or any(
                    type(value.get(key)) is not str or not value[key] or value[key] != self.context.get(key)
                    for key in context_keys):
                return _unavailable("context_binding_mismatch", fixture=self.fixture_only)
            if value.get("exact_database_release_id") != self.release_id or value.get("database_file_sha256") != self.expected_sha:
                return _unavailable("database_identity_or_hash_mismatch", fixture=self.fixture_only)
            location = value.get("verified_location_identity")
            if value.get("country_code") != "DE" or type(location) is not dict or not location.get("key_value"):
                return _unavailable("location_unavailable", fixture=self.fixture_only)
            if value.get("requested_region_level") != "Bundesland":
                return _unavailable("requested_granularity_not_covered", fixture=self.fixture_only)
            if location.get("source_region_level") != value["requested_region_level"]:
                if value.get("coarse_state_estimate_explicitly_selected") is not True:
                    return _unavailable("unapproved_granularity_fallback", fixture=self.fixture_only)
                if not _evidence_ref(location.get("administrative_mapping_ref")):
                    return _unavailable("administrative_mapping_unavailable", fixture=self.fixture_only)
            if location.get("key_type") != "state_name_exact" or not _evidence_ref(location.get("verification_ref")):
                return _unavailable("administrative_mapping_unavailable", fixture=self.fixture_only)
            if value.get("price_provider") != "SIRADOS":
                return _unavailable("unsupported_price_provider", fixture=self.fixture_only)
            period = self.connection.execute(
                "SELECT 1 FROM price_period_compatibility WHERE release_id=? AND price_provider=? AND price_period=?",
                (self.release_id, value["price_provider"], value.get("price_period"))).fetchall()
            if len(period) != 1:
                return _unavailable("price_period_not_admitted", fixture=self.fixture_only)
            basis = value.get("price_spatial_basis")
            if basis == "already_regionalized":
                return _unavailable("price_already_regionalized", fixture=self.fixture_only)
            if basis != "unadjusted_SIRADOS_base":
                return _unavailable("price_spatial_basis_unknown", fixture=self.fixture_only)
            service = value.get("service_applicability_binding")
            if (not _evidence_ref(value.get("source_price_binding")) or type(service) is not dict
                    or service.get("status") != "qualified" or not _evidence_ref(service.get("reference"))):
                return _unavailable("service_cost_or_applicability_unavailable", fixture=self.fixture_only)
            if value.get("applied_regional_adjustment_chain"):
                return _unavailable("adjustment_already_applied", fixture=self.fixture_only)
            rows = self.connection.execute("""
                SELECT f.factor_id, f.numerator, f.denominator, f.source_literal,
                       r.region_id, r.country_code, r.level, r.source_name,
                       fr.provider, fr.release_id, fr.edition_year, fr.series_as_of_month,
                       fr.review_state, fr.final_review_ref, fr.source_owner_acceptance_ref,
                       sd.sha256 AS source_sha256, f.page_index, f.printed_page, f.row_locator
                  FROM region_lookup_key k JOIN region r USING(region_id)
                  JOIN factor_record f USING(region_id) JOIN factor_release fr USING(release_id)
                  JOIN source_document sd ON sd.source_id=f.source_id
                  JOIN price_period_compatibility pc USING(release_id)
                 WHERE fr.release_id=? AND r.country_code=? AND r.level=?
                   AND k.key_type=? AND k.key_value=? AND pc.price_provider=? AND pc.price_period=?
            """, (self.release_id, value["country_code"], value["requested_region_level"],
                  location["key_type"], location["key_value"], value["price_provider"], value["price_period"])).fetchall()
            self._replay()
            if not rows:
                return _unavailable("location_unavailable", fixture=self.fixture_only)
            if len(rows) != 1:
                return _unavailable("location_ambiguous", fixture=self.fixture_only)
            row = dict(rows[0])
            n, d = row["numerator"], row["denominator"]
            if type(n) is not int or n <= 0 or d != 1000:
                raise ValueError("exact candidate factor representation required")
            result = {"schema_version": SCHEMA_VERSION, "status": "available", "reason_code": None,
                "factor": {"numerator": n, "denominator": d}, "factor_id": row["factor_id"],
                "factor_numerator": n, "factor_denominator": d,
                "factor_decimal_string": f"{n // d}.{n % d:03d}", "source_literal": row["source_literal"],
                "database_release_id": row["release_id"], "database_file_sha256": self.expected_sha,
                "country_code": row["country_code"], "region_id": row["region_id"],
                "region_level": row["level"], "source_region_name": row["source_name"],
                "provider": row["provider"], "edition_year": row["edition_year"],
                "series_as_of_month": row["series_as_of_month"], "price_period": value["price_period"],
                "price_spatial_basis": value["price_spatial_basis"], "source_file_sha256": row["source_sha256"],
                "source_page_index": row["page_index"], "source_printed_page": row["printed_page"],
                "source_row_locator": row["row_locator"], "qualified_price_binding_ref": value["source_price_binding"],
                "granularity_selection": {"requested_region_level": value["requested_region_level"],
                    "coarse_state_estimate_explicitly_selected": value.get("coarse_state_estimate_explicitly_selected", False)},
                "review_release_and_consumer_acceptance_refs": [],
                "database_review_state": row["review_state"],
                "database_final_review_ref": row["final_review_ref"],
                "database_source_owner_acceptance_ref": row["source_owner_acceptance_ref"],
                "external_owner_acceptance_required": True,
                "fixture_only": self.fixture_only, "scientific_ready": False, "production_bridge_bound": not self.fixture_only,
                "project_cost_returned": False}
            context = {"bound_context": self.context, "request": value, "factor_provenance": result}
            digest = hashlib.sha256(_canonical(context)).hexdigest()
            return {**result, "regional_price_context_hash": digest,
                    "regional_price_context_id": "regional-price-context:sha256:" + digest}
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            return _unavailable("database_identity_or_hash_mismatch", fixture=self.fixture_only)


class LocalRegionalFactorDatabase_fixture(_RegionalFactorDatabase):
    """Explicit external candidate mechanism; never a normal admission."""
    fixture_only = True
