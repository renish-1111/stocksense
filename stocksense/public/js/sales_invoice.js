frappe.ui.form.on('Sales Invoice', {
    setup: function(frm) {
        setup_item_recommendation_query(frm);
    },
    onload: function(frm) {
        setup_item_recommendation_query(frm);
    },
    refresh: function(frm) {
        setup_item_recommendation_query(frm);
    },
    customer: function(frm) {
        setup_item_recommendation_query(frm);
    }
});

frappe.ui.form.on('Sales Invoice Item', {
    items_on_form_rendered: function(frm, cdt, cdn) {
        setup_item_recommendation_query(frm);
    },
    form_render: function(frm, cdt, cdn) {
        setup_item_recommendation_query(frm);
    }
});

function setup_item_recommendation_query(frm) {
    if (!frm) return;
    
    const query_fn = function(doc, cdt, cdn) {
        doc = doc || frm.doc;
        let selected_items = [];
        if (doc && doc.items) {
            doc.items.forEach(row => {
                // Exclude current row being edited
                if (cdn && row.name === cdn) return;
                if (row.item_code) {
                    selected_items.push(row.item_code);
                }
            });
        }
        
        return {
            query: 'stocksense.recommendation.item_link_query',
            filters: {
                is_sales_item: 1,
                has_variants: 0,
                customer: (doc ? doc.customer : '') || '',
                selected_items: JSON.stringify(selected_items),
                company: (doc ? doc.company : '') || ''
            }
        };
    };

    // 1. Standard Form set_query
    frm.set_query('item_code', 'items', query_fn);

    // 2. Direct Grid Field get_query override (Overrides ERPNext sales_common.js default)
    if (frm.fields_dict && frm.fields_dict.items && frm.fields_dict.items.grid) {
        const item_field = frm.fields_dict.items.grid.get_field('item_code');
        if (item_field) {
            item_field.get_query = query_fn;
        }
    }
}
