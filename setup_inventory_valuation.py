import sys
import pandas as pd

sys.path.append(r'C:\odoo\odoo-16')
import odoo
from odoo import api, SUPERUSER_ID

ODOO_CONF = r'C:\odoo\odoo.conf'
DB_NAME = 'odoo'
EXCEL_PATH = r'C:\Users\CYBORG\Downloads\Compressed\Artifak proyek akhir-20261118T145028Z-1-001\Artifak proyek akhir\Data-Data MR.DIY khusus Logistik.xlsx'

def main():
    print("Memulai pengisian Inventory Valuation & Stok Real MR. DIY...")
    odoo.tools.config.parse_config(['-c', ODOO_CONF])
    registry = odoo.registry(DB_NAME)

    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        company = env.company
        idr = env['res.currency'].with_context(active_test=False).search([('name', '=', 'IDR')], limit=1)

        # 1. Cari lokasi gudang utama (WH/Stock)
        internal_loc = env['stock.location'].search([
            ('usage', '=', 'internal'),
            ('company_id', '=', company.id)
        ], limit=1)

        if not internal_loc:
            internal_loc = env['stock.location'].search([('usage', '=', 'internal')], limit=1)

        print(f"Menggunakan Lokasi Gudang: {internal_loc.complete_name}")

        # 2. Baca data stok gudang pusat CDC dari Excel
        df_cdc = pd.read_excel(EXCEL_PATH, sheet_name='stok_gudang_pusat')
        quant_obj = env['stock.quant']
        svl_obj = env['stock.valuation.layer']
        prod_obj = env['product.product']

        total_val = 0
        total_items = 0

        for _, row in df_cdc.iterrows():
            item_name = str(row.get('nama_item', '')).strip()
            qty = float(row.get('stok_tersedia', 100))

            prod = prod_obj.search([('name', 'ilike', item_name)], limit=1)
            if not prod:
                # jika belum ada, buat produknya
                prod = prod_obj.create({
                    'name': item_name,
                    'type': 'product',
                    'standard_price': 25000.0,
                    'list_price': 35000.0,
                })

            cost = prod.standard_price if prod.standard_price > 0 else 25000.0
            val = qty * cost

            # Buat / update stock.quant (kuantitas fisik on-hand)
            quant = quant_obj.search([
                ('product_id', '=', prod.id),
                ('location_id', '=', internal_loc.id)
            ], limit=1)

            if quant:
                quant.write({'quantity': qty})
            else:
                quant_obj.create({
                    'product_id': prod.id,
                    'location_id': internal_loc.id,
                    'quantity': qty,
                })

            # Buat stock.valuation.layer (lapisan valuasi finansial agar dashboard membaca Inventory Value Rp)
            svl = svl_obj.search([('product_id', '=', prod.id)], limit=1)
            if svl:
                svl.write({
                    'quantity': qty,
                    'unit_cost': cost,
                    'value': val,
                })
            else:
                svl_obj.create({
                    'company_id': company.id,
                    'product_id': prod.id,
                    'quantity': qty,
                    'unit_cost': cost,
                    'value': val,
                    'description': f'Saldo Awal Persediaan CDC - {prod.name}',
                })

            total_val += val
            total_items += 1

        # 3. Beri juga valuasi untuk produk MR DIY lainnya yang sudah terdaftar
        for p in prod_obj.search([('default_code', 'like', 'DIY%')]):
            svl_check = svl_obj.search([('product_id', '=', p.id)], limit=1)
            if not svl_check:
                qty_stk = 120.0
                cost_p = p.standard_price if p.standard_price > 0 else 20000.0
                val_p = qty_stk * cost_p

                quant_obj.create({
                    'product_id': p.id,
                    'location_id': internal_loc.id,
                    'quantity': qty_stk,
                })
                svl_obj.create({
                    'company_id': company.id,
                    'product_id': p.id,
                    'quantity': qty_stk,
                    'unit_cost': cost_p,
                    'value': val_p,
                    'description': f'Stok Toko Retail MR DIY - {p.name}',
                })
                total_val += val_p
                total_items += 1

        # Update kuantitas dan valuasi pada quants
        for q in quant_obj.search([('location_id.usage', '=', 'internal')]):
            if q.product_id.quantity_svl > 0:
                q.value = q.quantity * (q.product_id.value_svl / q.product_id.quantity_svl)

        cr.commit()
        print(f"\n -> Berhasil menginput stok & valuasi untuk {total_items} produk!")
        print(f" -> Total Inventory Value di Dashboard: Rp {total_val:,.2f}")
        print("\n=========================================================================")
        print(" INVENTORY DASHBOARD SELESAI & SUDAH TIDAK NOL (Rp)! 🎉 ")
        print("=========================================================================")

if __name__ == '__main__':
    main()
