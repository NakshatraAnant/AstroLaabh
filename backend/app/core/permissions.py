"""Roles and what each may do. Seeded into the database so assignments can be inspected and audited."""
from __future__ import annotations

PERMISSIONS: dict[str, str] = {
    "conversations.view_all": "See every conversation",
    "conversations.view_own": "See conversations they uploaded or handled",
    "conversations.upload": "Upload chats, screenshots, recordings and transcripts",
    "conversations.edit": "Correct extracted text, speakers and details",
    "conversations.analyse": "Run or re-run analysis",
    "conversations.delete": "Permanently delete a conversation and its files",
    "internal_reports.view": "See scores, coaching notes and management reports",
    "analysis.review": "Correct AI findings, scores and flags",
    "customer_reports.edit": "Edit customer summaries",
    "customer_reports.approve": "Approve customer summaries for sharing",
    "claims.expert_review": "Decide product and astrology claims sent for expert review",
    "followups.manage": "Assign and complete follow-up actions",
    "analytics.view": "See management dashboards and team analytics",
    "knowledge.view": "Search approved knowledge",
    "knowledge.upload": "Upload knowledge documents",
    "knowledge.approve": "Approve or reject knowledge documents",
    "rubrics.manage": "Create and activate scoring rubric versions",
    "evaluation.run": "Run and view AI quality tests",
    "users.manage": "Create users and change roles",
    "settings.manage": "Change system settings and integrations",
    "audit.view": "See the audit history",
}

ROLES: dict[str, tuple[str, str, set[str]]] = {
    "admin": ("Administrator", "Full access, including users, settings and audit history", set(PERMISSIONS)),
    "manager": ("Manager", "Dashboards, reports, coaching and approvals", set(PERMISSIONS) - {"users.manage", "settings.manage"}),
    "reviewer": (
        "Quality reviewer", "Checks extractions and AI findings, prepares reports for approval",
        {"conversations.view_all", "conversations.view_own", "conversations.upload", "conversations.edit", "conversations.analyse",
         "internal_reports.view", "analysis.review", "customer_reports.edit", "followups.manage", "analytics.view",
         "knowledge.view", "knowledge.upload", "evaluation.run"},
    ),
    "expert": (
        "Domain expert", "Senior astrologer or gemmologist who decides claims and approves knowledge",
        {"conversations.view_all", "conversations.view_own", "internal_reports.view", "claims.expert_review", "analysis.review",
         "customer_reports.edit", "customer_reports.approve", "knowledge.view", "knowledge.upload", "knowledge.approve"},
    ),
    "employee": (
        "Sales or support", "Uploads own conversations and works on own follow-ups",
        {"conversations.view_own", "conversations.upload", "conversations.edit", "followups.manage", "knowledge.view"},
    ),
    "astrologer": (
        "Astrologer", "Uploads own consultations and edits own customer summaries",
        {"conversations.view_own", "conversations.upload", "conversations.edit", "customer_reports.edit", "followups.manage", "knowledge.view"},
    ),
}


def scope_kind(permissions: set[str]) -> str:
    if "conversations.view_all" in permissions:
        return "all"
    return "own" if "conversations.view_own" in permissions else "none"
