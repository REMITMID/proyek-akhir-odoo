import sys
import random
from datetime import datetime, timedelta
import pandas as pd

sys.path.append(r'C:\odoo\odoo-16')
import odoo
from odoo import api, SUPERUSER_ID

ODOO_CONF = r'C:\odoo\odoo.conf'
DB_NAME = 'odoo'
EXCEL_PATH = r'C:\Users\CYBORG\Downloads\Compressed\Artifak proyek akhir-20261118T145028Z-1-001\Artifak proyek akhir\Data Departemen.xlsx'

def main():
    print("Memulai pembersihan dan pembuatan data Vendor Bills, Refunds, dan Payments MR. DIY...")
    odoo.tools.config.parse_config(['-c', ODOO_CONF])
    registry = odoo.registry(DB_NAME)

    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        idr = env['res.currency'].with_context(active_test=False).search([('name', '=', 'IDR')], limit=1)

        # 1. Bersihkan Vendor Bills lama yang nilainya kecil/aneh (BILL/2026/11/0001, dll)
        cr.execute("DELETE FROM account_move_line WHERE move_id IN (SELECT id FROM account_move WHERE move_type IN ('in_invoice', 'in_refund'))")
        cr.execute("DELETE FROM account_move WHERE move_type IN ('in_invoice', 'in_refund')")
        print(" -> Data Vendor Bills & Refunds demo lama yang aneh berhasil dibersihkan.")

        # 2. Ambil vendor-vendor MR. DIY asli
        df_pemasok = pd.read_excel(EXCEL_PATH, sheet_name='Data Pemasok')
        vendors = []
        for _, r in df_pemasok.iterrows():
            nama = str(r.get('nama_pemasok', '')).strip()
            v = env['res.partner'].search([('name', '=', nama)], limit=1)
            if v:
                vendors.append(v)

        if not vendors:
            vendors = env['res.partner'].search([('supplier_rank', '>', 0)], limit=10)

        # Ambil jurnal purchase dan bank
        journal_purchase = env['account.journal'].search([('type', '=', 'purchase')], limit=1)
        journal_bank = env['account.journal'].search([('type', '=', 'bank')], limit=1)

        # 3. BUAT VENDOR BILLS (TAGIHAN PEMASOK) MR. DIY DENGAN RUPIAH REALISTIS
        print("\nMembuat 15 Vendor Bills resmi MR. DIY bernilai puluhan/ratusan juta Rupiah...")
        bill_created = 0
        created_bills = []
        
        # Nominal tagihan vendor: Rp 15 Juta s/d Rp 85 Juta
        for i in range(1, 16):
            vendor = random.choice(vendors)
            bill_date = datetime.now() - timedelta(days=random.randint(5, 75))
            due_date = bill_date + timedelta(days=30)
            nominal = round(random.uniform(15000000, 85000000), -4)

            bill = env['account.move'].create({
                'move_type': 'in_invoice',
                'partner_id': vendor.id,
                'invoice_date': bill_date,
                'date': bill_date,
                'invoice_date_due': due_date,
                'currency_id': idr.id,
                'journal_id': journal_purchase.id,
                'invoice_line_ids': [(0, 0, {
                    'name': f'Pengadaan Stok Produk Retail MR. DIY ({vendor.name})',
                    'quantity': 1,
                    'price_unit': nominal,
                    'currency_id': idr.id,
                })],
            })
            bill.action_post()
            created_bills.append(bill)
            bill_created += 1

        print(f" -> Berhasil membuat {bill_created} Vendor Bills resmi ter-posting!")

        # 4. BUAT VENDOR REFUNDS (RETUR / NOTA KREDIT VENDOR - BASK)
        print("\nMembuat 5 Vendor Refunds (Retur Barang Rusak / BASK)...")
        refund_created = 0
        for i in range(1, 6):
            vendor = random.choice(vendors)
            ref_date = datetime.now() - timedelta(days=random.randint(3, 40))
            nominal_refund = round(random.uniform(2500000, 12000000), -3)

            refund = env['account.move'].create({
                'move_type': 'in_refund',
                'partner_id': vendor.id,
                'invoice_date': ref_date,
                'date': ref_date,
                'currency_id': idr.id,
                'journal_id': journal_purchase.id,
                'invoice_line_ids': [(0, 0, {
                    'name': f'Klaim Retur Barang Rusak/Cacat (BASK) - {vendor.name}',
                    'quantity': 1,
                    'price_unit': nominal_refund,
                    'currency_id': idr.id,
                })],
            })
            refund.action_post()
            refund_created += 1

        print(f" -> Berhasil membuat {refund_created} Vendor Refunds (BASK) ter-posting!")

        # 5. BUAT VENDOR PAYMENTS (BUKTI PEMBAYARAN KE PEMASOK)
        print("\nMembuat Vendor Payments resmi MR. DIY...")
        payment_obj = env['account.payment']
        pay_created = 0

        # Bayar sebagian tagihan vendor (5 tagihan dibayar penuh/sebagian)
        for bill in created_bills[:6]:
            pay_date = bill.invoice_date + timedelta(days=random.randint(5, 15))
            pay_amount = bill.amount_total

            payment = payment_obj.create({
                'payment_type': 'outbound',
                'partner_type': 'supplier',
                'partner_id': bill.partner_id.id,
                'amount': pay_amount,
                'date': pay_date,
                'currency_id': idr.id,
                'journal_id': journal_bank.id,
                'ref': f'Pelunasan Tagihan {bill.name}',
            })
            payment.action_post()
            pay_created += 1

        print(f" -> Berhasil membuat {pay_created} Vendor Payments (Pengeluaran Kas/Bank ke Pemasok)!")

        # 6. Pastikan seluruh tabel currency IDR
        cr.execute("UPDATE account_move SET currency_id = %s WHERE move_type IN ('in_invoice', 'in_refund')", (idr.id,))
        cr.execute("UPDATE account_move_line SET currency_id = %s WHERE move_id IN (SELECT id FROM account_move WHERE move_type IN ('in_invoice', 'in_refund'))", (idr.id,))
        cr.execute("UPDATE account_payment SET currency_id = %s", (idr.id,))

        cr.commit()
        print("\n=========================================================================")
        print(" SEMUA VENDOR BILLS, REFUNDS & PAYMENTS SUDAH 100% RUPIAH (Rp) & LENGKAP! 🎉 ")
        print("=========================================================================")

if __name__ == '__main__':
    main()
