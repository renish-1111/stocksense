import frappe
import random
from datetime import datetime, timedelta

def purge_apex_data():
    print("Purging existing Apex Retail Pvt Ltd invoices to recreate with proper historical posting_date...")
    company = "Apex Retail Pvt Ltd"
    invoices = frappe.db.get_all("Sales Invoice", filters={"company": company}, pluck="name")
    if invoices:
        frappe.db.sql("DELETE FROM `tabGL Entry` WHERE company = %s", company)
        frappe.db.sql("DELETE FROM `tabSales Invoice Item` WHERE parenttype = 'Sales Invoice' AND parent IN %s", (tuple(invoices),))
        frappe.db.sql("DELETE FROM `tabSales Invoice` WHERE company = %s", company)
        frappe.db.commit()
        print(f"Purged {len(invoices)} invoices.")

def get_or_create_company():
    company_name = "Apex Retail Pvt Ltd"
    if not frappe.db.exists("Company", company_name):
        doc = frappe.get_doc({
            "doctype": "Company",
            "company_name": company_name,
            "default_currency": "INR",
            "country": "India"
        })
        doc.insert(ignore_permissions=True)
        
    expense_account = frappe.db.get_value("Account", {"company": company_name, "root_type": "Expense", "is_group": 0}, "name")
    cost_center = frappe.db.get_value("Cost Center", {"company": company_name, "is_group": 0}, "name")
    
    if expense_account:
        frappe.db.set_value("Company", company_name, "round_off_account", expense_account)
    if cost_center:
        frappe.db.set_value("Company", company_name, "round_off_cost_center", cost_center)
        
    return company_name

def get_or_create_fiscal_years(company):
    years = [
        ("2024-2025", "2024-04-01", "2025-03-31"),
        ("2025-2026", "2025-04-01", "2026-03-31"),
        ("2026-2027", "2026-04-01", "2027-03-31"),
        ("2027-2028", "2027-04-01", "2028-03-31"),
    ]
    for fy_name, start_date, end_date in years:
        if not frappe.db.exists("Fiscal Year", fy_name):
            fy = frappe.get_doc({
                "doctype": "Fiscal Year",
                "year": fy_name,
                "year_start_date": start_date,
                "year_end_date": end_date,
                "companies": [{"company": company}]
            })
            fy.insert(ignore_permissions=True)
        else:
            fy = frappe.get_doc("Fiscal Year", fy_name)
            if not any(c.company == company for c in fy.companies):
                fy.append("companies", {"company": company})
                fy.save(ignore_permissions=True)

def get_or_create_cost_centers(company):
    branches = ["Mumbai Central Store", "Bengaluru Tech Park Store", "Delhi Connaught Place Branch"]
    cost_centers = []
    
    company_abbr = frappe.db.get_value("Company", company, "abbr")
    parent_cc = frappe.db.get_value("Cost Center", {"company": company, "is_group": 1, "parent_cost_center": ("in", ["", None])}, "name")
    
    if not parent_cc:
        cc_name = f"{company} - {company_abbr}"
        if not frappe.db.exists("Cost Center", cc_name):
            doc = frappe.get_doc({
                "doctype": "Cost Center",
                "cost_center_name": company,
                "company": company,
                "is_group": 1
            })
            doc.insert(ignore_permissions=True)
        parent_cc = cc_name

    for branch in branches:
        cc_name = f"{branch} - {company_abbr}"
        if not frappe.db.exists("Cost Center", cc_name):
            doc = frappe.get_doc({
                "doctype": "Cost Center",
                "cost_center_name": branch,
                "company": company,
                "parent_cost_center": parent_cc,
                "is_group": 0
            })
            doc.insert(ignore_permissions=True)
        cost_centers.append(cc_name)
    return cost_centers

def generate_catalog():
    # Helper to generate items across categories
    catalog = {
        "Computers": [
            ("Dell XPS 15", 125000), ("Dell XPS 13", 110000), ("MacBook Air M3", 114900), ("MacBook Pro M3", 169900),
            ("Lenovo ThinkPad X1", 135000), ("HP Spectre x360", 120000), ("Asus ROG Zephyrus", 145000), ("Acer Predator Helios", 130000),
            ("Mac Studio", 199900), ("iMac 24-inch", 129900), ("HP Omen Desktop", 99000), ("Lenovo Legion Tower", 105000),
            ("Dell Inspiron 15", 65000), ("Acer Swift 3", 55000), ("Lenovo IdeaPad", 45000), ("HP Pavilion 14", 58000)
        ],
        "Mobile": [
            ("iPhone 15 Pro", 134900), ("iPhone 15", 79900), ("iPhone 14", 69900), ("iPhone 13", 59900),
            ("Samsung Galaxy S24 Ultra", 129999), ("Samsung Galaxy S24", 79999), ("Samsung Galaxy A54", 38999),
            ("Google Pixel 8 Pro", 106999), ("Google Pixel 8", 75999), ("Google Pixel 7a", 43999),
            ("OnePlus 12", 64999), ("OnePlus 12R", 39999), ("OnePlus Nord CE 3", 26999),
            ("Xiaomi 14", 69999), ("Redmi Note 13 Pro", 25999), ("Poco X6 Pro", 26999),
            ("iPad Pro 11-inch", 81900), ("iPad Air", 59900), ("Samsung Galaxy Tab S9", 72999)
        ],
        "Accessories": [
            ("Logitech MX Master 3S Mouse", 8995), ("Logitech MX Keys Keyboard", 10495), ("Logitech Pebble Mouse", 1995),
            ("Keychron K2 Mechanical Keyboard", 9499), ("Razer DeathAdder V3", 6999), ("Razer Huntsman Mini", 8999),
            ("Apple Magic Mouse", 7500), ("Apple Magic Keyboard", 9500), ("Dell Premier Wireless Mouse", 4500),
            ("Satechi Type-C Multi-Port Adapter", 6500), ("Belkin USB-C Hub", 4999), ("Anker USB-C Hub", 3999),
            ("Monitor Stand Pro", 2500), ("Ergonomic Wrist Rest", 999), ("Large Desk Mat", 1499),
            ("Laptop Cooling Pad", 2499), ("Webcam 1080p", 3499), ("Logitech Brio 4K", 14999),
            ("External Hard Drive 2TB", 6500), ("Samsung T7 1TB SSD", 9999), ("SanDisk Extreme 1TB", 8999)
        ],
        "Buds": [
            ("Apple AirPods Pro Gen 2", 24900), ("Apple AirPods Gen 3", 19900),
            ("Samsung Galaxy Buds2 Pro", 15999), ("Samsung Galaxy Buds FE", 9999),
            ("Sony WF-1000XM5 Earbuds", 24990), ("Sony WH-1000XM5 Headphones", 29990),
            ("Bose QuietComfort Ultra", 25900), ("Bose Earbuds II", 22900),
            ("Sennheiser Momentum 4", 24990), ("Jabra Elite 8 Active", 17999),
            ("OnePlus Buds Pro 2", 11999), ("Nothing Ear (2)", 9999)
        ],
        "TV": [
            ("Sony Bravia 55-inch 4K TV", 75000), ("Sony Bravia 65-inch OLED", 150000),
            ("Samsung 55-inch QLED", 85000), ("Samsung 43-inch Crystal 4K", 35000),
            ("LG 65-inch OLED C3", 165000), ("LG 55-inch NanoCell", 65000),
            ("TCL 55-inch 4K Smart TV", 35000), ("Hisense 65-inch ULED", 55000),
            ("Vu 55-inch Masterpiece TV", 45000), ("Xiaomi Smart TV X 50-inch", 32999),
            ("Apple TV 4K", 14900), ("Chromecast with Google TV", 4999),
            ("JBL Bar 5.1 Soundbar", 45000), ("Sony HT-S20R Soundbar", 17990), ("Bose Smart Soundbar 600", 49900)
        ],
        "Fridges": [
            ("Samsung 253L Double Door Fridge", 25000), ("Samsung 324L Convertible Fridge", 35000),
            ("LG 242L Double Door Fridge", 26000), ("LG 343L Smart Inverter Fridge", 38000),
            ("Whirlpool 265L Double Door", 24000), ("Whirlpool 360L Bottom Mount", 42000),
            ("Haier 325L Bottom Mounted", 31000), ("Bosch 358L Double Door", 45000),
            ("Godrej 236L Double Door", 22000), ("Voltas Beko 340L Fridge", 32000),
            ("Samsung 653L Side by Side", 85000), ("LG 688L Side by Side", 95000)
        ],
        "Chargers": [
            ("Apple 20W USB-C Adapter", 1900), ("Apple 35W Dual USB-C Adapter", 4900),
            ("Samsung 25W Travel Adapter", 1299), ("Samsung 45W Power Adapter", 2499),
            ("Anker Nano 20W Charger", 1499), ("Anker 735 Charger (GaNPrime 65W)", 4599),
            ("Spigen 65W Dual Port Charger", 2999), ("Portronics 20W Adapter", 499),
            ("Mi 10000mAh Power Bank", 1299), ("Ambrane 20000mAh Power Bank", 1999),
            ("Apple MagSafe Charger", 4500), ("Samsung Wireless Charger Duo", 3999),
            ("USB-C to Lightning Cable 1m", 1500), ("USB-C to USB-C Cable 2m", 1500)
        ]
    }
    
    # Insert groups and items
    for group, item_list in catalog.items():
        if not frappe.db.exists("Item Group", group):
            frappe.get_doc({
                "doctype": "Item Group",
                "item_group_name": group,
                "parent_item_group": "All Item Groups",
                "is_group": 0
            }).insert(ignore_permissions=True)
            
        for idx, (name, rate) in enumerate(item_list):
            code = f"ITM-{group[:3].upper()}-{str(idx+1).zfill(3)}"
            if not frappe.db.exists("Item", code):
                frappe.get_doc({
                    "doctype": "Item",
                    "item_code": code,
                    "item_name": name,
                    "item_group": group,
                    "is_stock_item": 0,
                    "is_sales_item": 1,
                    "standard_rate": rate
                }).insert(ignore_permissions=True)
                
    return catalog

def get_or_create_customers():
    group = "Enterprise Clients"
    if not frappe.db.exists("Customer Group", group):
        frappe.get_doc({
            "doctype": "Customer Group",
            "customer_group_name": group,
            "parent_customer_group": "All Customer Groups",
            "is_group": 0
        }).insert(ignore_permissions=True)
        
    real_customers = [
        "Reliance Digital Ltd", "Tata Consultancy Services", "Infosys Technologies",
        "Wipro Retail Solutions", "HDFC Tech Operations", "Swiggy India Pvt Ltd",
        "Zomato Media Pvt Ltd", "Flipkart Internet Pvt Ltd", "Amazon India",
        "Paytm Communications", "Ola Cabs", "MakeMyTrip India"
    ]
    
    customers = []
    for customer_name in real_customers:
        if not frappe.db.exists("Customer", customer_name):
            frappe.get_doc({
                "doctype": "Customer",
                "customer_name": customer_name,
                "customer_group": group,
                "territory": "All Territories"
            }).insert(ignore_permissions=True)
        customers.append(customer_name)
    return customers

def seed_sales_invoices():
    purge_apex_data()
    print("Setting up dependencies with realistic INR data...")
    company = get_or_create_company()
    get_or_create_fiscal_years(company)
    cost_centers = get_or_create_cost_centers(company)
    
    catalog = generate_catalog()
    # Flatten catalog into item codes
    item_codes = {}
    for group, item_list in catalog.items():
        item_codes[group] = [f"ITM-{group[:3].upper()}-{str(idx+1).zfill(3)}" for idx in range(len(item_list))]
        
    # Build a lookup for rates
    rates = {}
    for group, item_list in catalog.items():
        for idx, (name, rate) in enumerate(item_list):
            code = f"ITM-{group[:3].upper()}-{str(idx+1).zfill(3)}"
            rates[code] = rate
            
    customers = get_or_create_customers()
    frappe.db.commit()
    print("Dependencies committed. Now generating 2000+ invoices...")
    
    end_date = datetime.today()
    start_date = end_date - timedelta(days=365)
    
    generated_count = 0
    income_account = frappe.db.get_value("Account", {"company": company, "root_type": "Income", "is_group": 0}, "name")
    
    # We want ~2100 invoices over 365 days -> ~6 invoices per day
    current_date = start_date
    while current_date <= end_date:
        num_today = random.randint(3, 8)
        
        for _ in range(num_today):
            customer = random.choice(customers)
            cc = random.choice(cost_centers)
            posting_date = current_date.date()
            due_date = posting_date + timedelta(days=random.choice([0, 7, 15, 30]))
            
            invoice = frappe.get_doc({
                "doctype": "Sales Invoice",
                "customer": customer,
                "company": company,
                "currency": "INR",
                "set_posting_time": 1,
                "posting_date": posting_date,
                "posting_time": "10:00:00",
                "due_date": due_date,
                "cost_center": cc,
                "update_stock": 0,
                "disable_rounded_total": 1,
                "items": []
            })
            
            # SMART BUNDLE LOGIC (To ensure recommendations work beautifully)
            bundle_type = random.choice(["Computer Bundle", "Mobile Bundle", "TV Bundle", "Appliance Bundle", "Mixed Cart"])
            selected_items = []
            
            if bundle_type == "Computer Bundle":
                selected_items.append(random.choice(item_codes["Computers"]))
                if random.random() > 0.3: # 70% buy accessories
                    selected_items.append(random.choice(item_codes["Accessories"]))
                if random.random() > 0.5: # 50% buy another accessory or buds
                    selected_items.append(random.choice(item_codes["Accessories"] + item_codes["Buds"]))
                    
            elif bundle_type == "Mobile Bundle":
                selected_items.append(random.choice(item_codes["Mobile"]))
                if random.random() > 0.2: # 80% buy a charger
                    selected_items.append(random.choice(item_codes["Chargers"]))
                if random.random() > 0.4: # 60% buy buds
                    selected_items.append(random.choice(item_codes["Buds"]))
                    
            elif bundle_type == "TV Bundle":
                selected_items.append(random.choice(item_codes["TV"]))
                # 60% buy an expensive soundbar or apple tv
                if random.random() > 0.4:
                    soundbars = [c for c in item_codes["TV"] if "013" in c or "014" in c or "015" in c or "011" in c or "012" in c]
                    if soundbars:
                        selected_items.append(random.choice(soundbars))
                        
            elif bundle_type == "Appliance Bundle":
                selected_items.append(random.choice(item_codes["Fridges"]))
                if random.random() > 0.7: # 30% buy a TV as well
                    selected_items.append(random.choice(item_codes["TV"]))
                    
            else: # Mixed Cart (wholesale/bulk order)
                pool = item_codes["Computers"] + item_codes["Mobile"] + item_codes["Accessories"] + item_codes["Chargers"]
                selected_items.extend(random.sample(pool, random.randint(2, 6)))
                
            selected_items = list(set(selected_items))
            
            for item_code in selected_items:
                rate_variation = random.uniform(0.95, 1.05)
                actual_rate = round(rates[item_code] * rate_variation, 2)
                qty = random.randint(1, 3)
                
                invoice.append("items", {
                    "item_code": item_code,
                    "qty": qty,
                    "rate": actual_rate,
                    "cost_center": cc,
                    "income_account": income_account
                })
                
            try:
                invoice.insert(ignore_permissions=True)
                invoice.submit()
                frappe.db.commit()  # Commit individually to prevent rolling back successful ones!
                generated_count += 1
                if generated_count % 100 == 0:
                    print(f"Generated {generated_count} invoices (Latest: {invoice.name} on {posting_date})...")
            except Exception as e:
                print(f"Failed to create invoice on {posting_date}: {e}")
                import traceback
                traceback.print_exc()
                frappe.db.rollback()
                continue
                
        current_date += timedelta(days=1)
        
    frappe.db.commit()
    
    # We must explicitly call precompute_matrices to refresh the Redis Cache!
    print("Precomputing matrices and updating cache...")
    from stocksense.recommendation import precompute_matrices
    precompute_matrices()
    
    print(f"Seeding complete! Successfully created and submitted {generated_count} realistic INR Sales Invoices with true historical Posting Dates and smart bundles.")

if __name__ == "__main__":
    import sys
    import os
    site = "dev.local"
    if len(sys.argv) > 1:
        site = sys.argv[1]
    
    print(f"Connecting to site: {site}")
    sites_path = os.path.abspath('sites')
    frappe.init(site=site, sites_path=sites_path)
    frappe.connect()
    
    try:
        seed_sales_invoices()
    finally:
        frappe.destroy()
