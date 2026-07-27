import frappe
from frappe import _
import json

def _get_valid_company(company=None):
    if not company:
        return None
    if frappe.db.exists("Sales Invoice", {"company": company, "docstatus": ["!=", 2]}):
        return company
    return None

def precompute_matrices():
    """Daily background job to precompute and cache recommendation matrices."""
    # 1. Global Popularity
    pop_query = """
        SELECT item_code, COUNT(parent) as pop_count
        FROM `tabSales Invoice Item`
        WHERE parenttype = 'Sales Invoice' AND docstatus = 1
        GROUP BY item_code
    """
    pop_data = frappe.db.sql(pop_query, as_dict=True)
    popularity = {r.item_code: r["pop_count"] for r in pop_data}
    frappe.cache().set_value("stocksense_popularity", popularity)

    # 2. Co-occurrence Matrix (Sparse)
    co_occ_query = """
        SELECT sii1.item_code as item1, sii2.item_code as item2, COUNT(DISTINCT sii1.parent) as pair_count
        FROM `tabSales Invoice Item` sii1
        JOIN `tabSales Invoice Item` sii2 ON sii1.parent = sii2.parent AND sii1.item_code != sii2.item_code
        WHERE sii1.parenttype = 'Sales Invoice' AND sii1.docstatus = 1
        GROUP BY sii1.item_code, sii2.item_code
    """
    co_occ_data = frappe.db.sql(co_occ_query, as_dict=True)
    co_occ_matrix = {}
    for r in co_occ_data:
        if r.item1 not in co_occ_matrix:
            co_occ_matrix[r.item1] = {}
        co_occ_matrix[r.item1][r.item2] = r.pair_count
    frappe.cache().set_value("stocksense_co_occurrence", co_occ_matrix)

    # 3. User Affinity Matrix
    user_query = """
        SELECT si.customer, sii.item_code, COUNT(DISTINCT si.name) as total_buys
        FROM `tabSales Invoice` si
        JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
        WHERE si.docstatus = 1
        GROUP BY si.customer, sii.item_code
    """
    user_data = frappe.db.sql(user_query, as_dict=True)
    user_matrix = {}
    for r in user_data:
        if r.customer not in user_matrix:
            user_matrix[r.customer] = {}
        user_matrix[r.customer][r.item_code] = r.total_buys
    frappe.cache().set_value("stocksense_user_affinity", user_matrix)

def get_cached_matrices():
    pop = frappe.cache().get_value("stocksense_popularity")
    co_occ = frappe.cache().get_value("stocksense_co_occurrence")
    user_aff = frappe.cache().get_value("stocksense_user_affinity")
    
    # Precompute if cache is empty
    if pop is None or co_occ is None or user_aff is None:
        precompute_matrices()
        pop = frappe.cache().get_value("stocksense_popularity") or {}
        co_occ = frappe.cache().get_value("stocksense_co_occurrence") or {}
        user_aff = frappe.cache().get_value("stocksense_user_affinity") or {}
        
    return pop, co_occ, user_aff

@frappe.whitelist()
def get_recommendations(customer=None, selected_items=None, top_n=10, company=None):
    """
    Contextual Recommendation Engine.
    Uses precomputed and cached sparse matrices for blazing fast response times.
    """
    if isinstance(selected_items, str):
        try:
            selected_items = json.loads(selected_items)
        except Exception:
            selected_items = [s.strip() for s in selected_items.split(",") if s.strip()]

    selected_items = selected_items or []
    selected_set = set(selected_items)

    pop_matrix, co_occ_matrix, user_matrix = get_cached_matrices()

    W_CO_OCCURRENCE = 5.0
    W_USER_FREQ = 3.0
    W_POPULARITY = 0.5

    # 1. Calculate co-occurrence context scores
    co_occ_scores = {}
    for idx, item in enumerate(selected_items):
        related_items = co_occ_matrix.get(item, {})
        # Optional: time-decay for rows could be added here
        row_weight = 2.0 if idx == len(selected_items) - 1 else 1.0
        for related_item, count in related_items.items():
            co_occ_scores[related_item] = co_occ_scores.get(related_item, 0) + (count * row_weight)
            
    # 2. Customer Affinity
    user_scores = user_matrix.get(customer, {})

    # 3. Pull non-disabled candidate items that are valid for Sales
    all_items = frappe.db.get_all(
        "Item", 
        fields=["item_code", "item_name", "standard_rate", "item_group", "image"], 
        filters={"disabled": 0, "is_sales_item": 1, "has_variants": 0}
    )

    scored_items = []
    for item in all_items:
        code = item["item_code"]
        if code in selected_set:
            continue

        co_occ_count = co_occ_scores.get(code, 0)
        user_count = user_scores.get(code, 0)
        pop_count = pop_matrix.get(code, 0)

        # Base popularity acts as cold-start fallback
        score = (co_occ_count * W_CO_OCCURRENCE) + (user_count * W_USER_FREQ) + (pop_count * W_POPULARITY)

        if score > 0:
            scored_items.append({
                "item_code": code,
                "item_name": item["item_name"],
                "standard_rate": item["standard_rate"],
                "item_group": item["item_group"],
                "image": item["image"],
                "score": round(score, 2),
                "co_occurrence_score": round(co_occ_count, 2),
                "user_score": user_count,
                "popularity": pop_count
            })

    # Sort descending by score
    scored_items.sort(key=lambda x: x["score"], reverse=True)
    
    return {
        "customer": customer,
        "selected_items": selected_items,
        "total_candidates": len(scored_items),
        "recommendations": scored_items[:int(top_n)]
    }

@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def item_link_query(doctype, txt, searchfield, start, page_len, filters, as_dict=False):
    """
    Optimized Link Query for Child Table autocomplete.
    """
    if isinstance(filters, str):
        try:
            filters = json.loads(filters)
        except Exception:
            filters = {}

    filters = filters or {}
    customer = filters.get("customer")
    selected_items = filters.get("selected_items", [])
    
    txt_clean = (txt or "").strip().lower()
    
    # Clean up custom filters before passing to standard Frappe queries to avoid permission errors
    standard_filters = dict(filters)
    standard_filters.pop("selected_items", None)
    standard_filters.pop("customer", None)
    standard_filters.pop("company", None)
    
    start_idx = int(start) if start else 0
    
    # 1. Fallback to standard ERPNext search if user is actively typing!
    if len(txt_clean) > 0:
        from erpnext.controllers.queries import item_query
        return item_query(doctype, txt, searchfield, start, page_len, standard_filters, as_dict)

    results = []
    rec_codes = set()
    
    # 2. If dropdown is opened without typing, show our smart recommendations ONLY on the first page!
    if start_idx == 0:
        rec_data = get_recommendations(
            customer=customer,
            selected_items=selected_items,
            top_n=page_len
        )

        recs = rec_data.get("recommendations", [])
        
        for r in recs:
            rec_codes.add(r["item_code"])
            if as_dict:
                results.append({"value": r["item_code"], "description": r["item_name"]})
            else:
                # IMPORTANT: Return clean 2-tuple without "reason" strings that break data integrity!
                results.append([r["item_code"], r["item_name"]])

    # 3. If we don't have enough recommendations to fill the page, backfill with standard items
    if len(results) < int(page_len):
        from erpnext.controllers.queries import item_query
        standard_items = item_query(doctype, txt, searchfield, start, page_len, standard_filters, as_dict)
        
        for item in standard_items:
            code = item.get("value") if as_dict else item[0]
            if code not in rec_codes:
                results.append(item)
                rec_codes.add(code)
                if len(results) >= int(page_len):
                    break

    return results