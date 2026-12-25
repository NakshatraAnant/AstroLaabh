"""Nothing is a reference before a person approved it."""
from __future__ import annotations

CSV = "sku,name,gemstone,weight_ratti,price_inr,origin\nT-01,Test Topaz 6 ratti,topaz,6,9999,Brazil\n"


def add(client, worker, data=CSV, name="new.csv", title="Topaz list", **kw):
    made = client.post("/knowledge/documents", {"upload_id": client.upload(name, data.encode()), "title": title, "category": "catalogue", **kw}, 201)
    assert worker() == ["succeeded"]
    return made["version"]


def test_document_is_unused_until_approved(as_, worker):
    reviewer, expert, employee = as_("reviewer"), as_("expert"), as_("employee")
    v = add(reviewer, worker)
    detail = reviewer.get(f"/knowledge/versions/{v['id']}")
    assert detail["status"] == "in_review" and detail["products"][0]["sku"] == "T-01"
    assert not any(p["sku"] == "T-01" for p in employee.get("/knowledge/products")["items"])
    employee.get(f"/knowledge/versions/{v['id']}", 404)
    reviewer.post(f"/knowledge/versions/{v['id']}/approve", {}, 403)  # preparing is not approving
    expert.post(f"/knowledge/versions/{v['id']}/approve", {"accept_warnings": True, "note": "Checked against the price list"})
    assert any(p["sku"] == "T-01" for p in employee.get("/knowledge/products?q=topaz")["items"])


def test_facts_are_shown_as_people_write_them(as_, worker):
    """The page once listed "friday" and "ring" where a reviewer compares it with "Friday" and "ring finger"."""
    text = "Opal is worn on the ring finger of the right hand, set in silver, on a Friday morning."
    v = add(as_("reviewer"), worker, data=text, name="guide.txt", title="Opal guide", category="wearing")
    facts = {f["attribute"]: f["values"] for f in as_("expert").get(f"/knowledge/versions/{v['id']}")["facts"]}
    assert facts["day"] == ["Friday"] and facts["finger"] == ["Ring finger"] and facts["hand"] == ["Right hand"] and facts["metal"] == ["Silver"], facts


def test_new_version_replaces_the_old_one(as_, worker):
    reviewer, expert = as_("reviewer"), as_("expert")
    first = add(reviewer, worker, title="Versioned list", data=CSV.replace("T-01", "T-02"))
    expert.post(f"/knowledge/versions/{first['id']}/approve", {"accept_warnings": True})
    second = add(reviewer, worker, title="Versioned list", data=CSV.replace("T-01", "T-02").replace("9999", "8888"), document_id=first["document_id"])
    assert second["version"] == 2
    expert.post(f"/knowledge/versions/{second['id']}/approve", {"accept_warnings": True})
    history = {h["version"]: h["status"] for h in expert.get(f"/knowledge/versions/{second['id']}")["history"]}
    assert history == {1: "superseded", 2: "approved"}
    prices = [p["price_inr"] for p in expert.get("/knowledge/products?q=T-02")["items"]]
    assert prices == [8888]


def test_file_with_errors_cannot_be_approved(as_, worker):
    v = add(as_("reviewer"), worker, data="sku,name,gemstone,price_inr\nT-9,Broken,ruby,abc\nT-9,Broken again,ruby,100\n", title="Broken list")
    detail = as_("expert").get(f"/knowledge/versions/{v['id']}")
    assert any(i["severity"] == "error" for i in detail["issues"]), detail["issues"]
    assert as_("expert").post(f"/knowledge/versions/{v['id']}/approve", {"accept_warnings": True}, 409)["error"]["code"] == "has_errors"


def test_rejection_needs_a_reason(as_, worker):
    v = add(as_("reviewer"), worker, title="Rejected list", data=CSV.replace("T-01", "T-03"))
    as_("expert").post(f"/knowledge/versions/{v['id']}/reject", {"note": ""}, 422)
    assert as_("expert").post(f"/knowledge/versions/{v['id']}/reject", {"note": "Prices are old"})["status"] == "rejected"


def test_search_shows_the_exact_source(as_, knowledge):
    found = as_("employee").get("/knowledge/search?q=delivery days")
    assert found["items"] and found["items"][0]["title"] == "Sample store policies" and found["items"][0]["text"]


def test_archived_document_is_no_longer_searched(as_, worker):
    v = add(as_("reviewer"), worker, title="Seasonal list", data=CSV.replace("T-01", "T-77"))
    as_("expert").post(f"/knowledge/versions/{v['id']}/approve", {"accept_warnings": True})
    as_("expert").post(f"/knowledge/documents/{v['document_id']}/archive", {"note": "Season is over"})
    assert as_("employee").get("/knowledge/products?q=T-77")["items"] == []


def test_unapproved_claim_goes_to_an_expert_and_back(as_, worker, knowledge):
    employee, expert = as_("employee"), as_("expert")
    c = employee.chat("12/11/26, 10:03 am - Dev Test: Opal ka origin kya hai?\n12/11/26, 10:04 am - Alias employee: Ye opal Tasmania origin ka hai, 9.25 ratti.\n")["conversation"]["id"]
    worker()
    employee.put(f"/conversations/{c}/speakers", {"assignments": [{"speaker": "Dev Test", "role": "customer"}, {"speaker": "Alias employee", "role": "team"}]})
    employee.post(f"/conversations/{c}/analyse", expect=202)
    worker()
    waiting = [x for x in expert.get("/claims?limit=100")["items"] if x["conversation_id"] == c]
    assert waiting and all(x["status"] in ("requires_expert_review", "not_verifiable") for x in waiting)
    decided = expert.put(f"/claims/{waiting[0]['id']}/decision", {"decision": "incorrect", "reason": "We do not sell opals from there."})
    assert decided["expert_decision"] == "incorrect" and decided["status"] == waiting[0]["status"]  # the automatic result stays visible
    assert any(f["kind"] == "correct_statement" for f in employee.get(f"/follow-ups?conversation_id={c}")["items"])
    employee.put(f"/claims/{waiting[0]['id']}/decision", {"decision": "correct", "reason": "I am sure"}, 403)


def test_a_scanned_page_is_read_and_marked():
    """A page without selectable text, a little crooked and noisy, like from an office scanner."""
    import io

    import numpy as np
    import pypdfium2 as pdfium
    from PIL import Image

    from app.core.config import get_settings
    from app.services import ingest
    from app.services.ocr import engine

    original = (get_settings().datasets_dir / "knowledge" / "sample_new_arrivals_guide.pdf").read_bytes()
    page = pdfium.PdfDocument(original)[0].render(scale=2).to_pil().convert("L").rotate(0.6, fillcolor=250)
    noisy = np.asarray(page, dtype=float) + np.random.default_rng(3).normal(0, 7, (page.height, page.width))
    scan = io.BytesIO()
    Image.fromarray(np.clip(noisy, 0, 255).astype("uint8")).save(scan, "PDF", resolution=144)

    read, typed = ingest.ingest(scan.getvalue(), ".pdf", ocr=engine.text), ingest.ingest(original, ".pdf")
    assert len(typed.facts) == 11 and len(read.facts) == 11
    assert any("is a scan" in str(i) for i in read.issues) and not any("is a scan" in str(i) for i in typed.issues)
