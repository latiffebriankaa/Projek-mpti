# KasirVision Store Operations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the small-store operating workflows that make KasirVision's daily menu, stock, cash, and receipts coherent after the core CV and payment demo works.

**Architecture:** Keep one shop per installation. Store menu dates, shop profile, stock write-offs, and cashier shifts in SQLAlchemy tables; expose them through admin/staff APIs and existing React staff routes. Render a printable itemized receipt from the server transaction snapshot.

**Tech Stack:** React 18, FastAPI, SQLAlchemy/Alembic, PostgreSQL, pytest, browser print.

**Spec:** [../specs/2026-12-13-kasirvision-roadmap-design.md](../specs/2026-12-13-kasirvision-roadmap-design.md)

## Global Constraints

- Preserve existing product, stock, transaction, report, and cash flows.
- Each installation serves one shop; do not add shared-database multi-tenancy.
- Menu selection does not modify model classes; products already recognized by the active model can be toggled without retraining.
- Waste is not a sale; refunds only return saleable physical items to inventory.
- Cash expected at shift close uses completed cash transactions and recorded cash refunds, not pending Midtrans amounts.
- Do not add loyalty, delivery, or online ordering.

## Review Focus

- Menu date has no products, inactive product, or duplicate product — API returns a valid empty/filtered menu without changing the catalog.
- Expired/damaged item write-off exceeds current stock — reject without partial stock change.
- Two open shifts for the same cashier — reject the second; closed shift cannot receive new transactions.
- Cash refund/cancellation is included exactly once in expected cash — test idempotency and negative/over-refund cases.
- Browser print or download happens before transaction state is fully loaded — receipt must not invent status/items and must retain server-snapshotted prices.

---

### Task 1: Store profile and Menu Hari Ini

**Files:**
- Modify: `backend/app/models/entities.py`
- Create: `backend/migrations/versions/0005_store_profile_daily_menu.py`
- Modify: `backend/app/schemas/__init__.py`
- Create: `backend/app/routers/menu.py`
- Create: `backend/app/routers/pengaturan_toko.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_menu_store_profile.py`
- Create: `frontend/src/staff/Menu.jsx`
- Create: `frontend/src/staff/PengaturanToko.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/staff/Layout.jsx`

**Interfaces:**
- Consumes: product active/class metadata and migration foundation.
- Produces: authenticated `GET /api/menu/{tanggal}`, admin-only `PUT /api/menu/{tanggal}` with product IDs; authenticated `GET` and admin-only `PUT /api/pengaturan/toko` for store name, address, contact, and receipt footer.

- [ ] **Step 1: Write failing tests** `test_menu_filters_inactive_products`, `test_menu_update_is_idempotent_for_date`, `test_menu_is_separate_from_model_classes`, and `test_store_settings_admin_only`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_menu_store_profile.py` from `backend`;** confirm routes/tables are absent.
- [ ] **Step 3: Add `MenuHarian`, `MenuItem`, and singleton `PengaturanToko` entities** in migration `0005_store_profile_daily_menu`; a menu selection must never change `Produk.aktif` or model classes.
- [ ] **Step 4: Implement the menu/settings endpoints and admin screens** using current product listing and auth patterns; keep store-profile reads available to authenticated cashier/receipt flows.
- [ ] **Step 5: Run the focused backend tests and `npm run build`;** manually verify a dated menu can be changed without affecting another date or the model class list.

### Task 2: Perishable stock write-offs

**Files:**
- Modify: `backend/app/schemas/__init__.py`
- Modify: `backend/app/routers/stok.py`
- Modify: `backend/app/services/stok.py`
- Modify: `backend/app/services/laporan.py`
- Modify: `frontend/src/staff/Stok.jsx`
- Modify: `frontend/src/staff/Laporan.jsx`
- Create: `backend/tests/test_stock_writeoffs.py`

**Interfaces:**
- Consumes: existing `ubah_stok` service and `PergerakanStok`.
- Produces: admin-only `POST /api/stok/susut` accepting `produk_id`, positive `jumlah`, `jenis` (`rusak|kedaluwarsa|terbuang`), and required reason; movement quantity is stored negative and stock cannot fall below zero.

- [ ] **Step 1: Write failing tests** `test_writeoff_reduces_stock_and_records_reason`, `test_writeoff_requires_positive_quantity_and_reason`, `test_writeoff_cannot_exceed_stock`, and `test_writeoff_is_not_counted_as_sales`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_stock_writeoffs.py` from `backend`;** confirm write-off endpoint/reason handling is missing.
- [ ] **Step 3: Implement the validated write-off endpoint** by reusing `ubah_stok`; expose reason in stock history and a separate loss total in reports.
- [ ] **Step 4: Add a staff stock form** and report summary for write-offs, preserving the existing stock-entry and physical-adjustment forms.
- [ ] **Step 5: Run the focused tests and `npm run build`;** verify sales revenue/product counts exclude write-offs.

### Task 3: Cashier shift opening and close reconciliation

**Files:**
- Modify: `backend/app/models/entities.py`
- Create: `backend/migrations/versions/0006_cashier_shifts.py`
- Modify: `backend/app/schemas/__init__.py`
- Create: `backend/app/routers/shift.py`
- Modify: `backend/app/services/transaksi.py`
- Modify: `backend/app/routers/transaksi.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_cashier_shifts.py`
- Create: `frontend/src/staff/Shift.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/staff/Layout.jsx`

**Interfaces:**
- Consumes: paid transaction/refund states from the Midtrans plan and cash transaction service.
- Produces: `POST /api/shift/buka` with `saldo_awal`, `GET /api/shift/aktif`, and `POST /api/shift/{id}/tutup` with `kas_fisik`; close response includes `kas_diharapkan`, `selisih`, and cash transaction count. Expected cash is opening float plus settled cash sales in that shift minus confirmed cash refunds issued in that shift.

- [ ] **Step 1: Write failing tests** `test_shift_expected_cash_counts_only_paid_cash`, `test_closed_shift_rejects_new_transaction`, `test_cash_refund_reduces_expected_cash_once`, `test_cash_refund_cannot_exceed_confirmed_amount`, and `test_only_one_open_shift_per_cashier`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_cashier_shifts.py` from `backend`;** confirm shift state and linkage are absent.
- [ ] **Step 3: Add `ShiftKasir` and nullable `shift_id` on transactions** in migration `0006_cashier_shifts`; define expected cash as opening float plus completed cash receipts minus confirmed cash refunds.
- [ ] **Step 4: Implement open/current/close endpoints** with transaction row locking; reject a second open shift, a cashier sale without an open shift, and sales attached to a closed shift.
- [ ] **Step 5: Add shift UI and cash variance summary** for cashier/admin; require explicit physical cash count at close.
- [ ] **Step 6: Run shift tests and `npm run build`;** verify pending/failed Midtrans payments never enter the cash drawer calculation.

### Task 4: Itemized, printable transaction receipt

**Files:**
- Modify: `frontend/src/pages/Selesai.jsx`
- Create: `frontend/src/components/Struk.jsx`
- Modify: `frontend/src/styles.css`
- Modify: `backend/app/routers/transaksi.py`
- Create: `backend/tests/test_transaction_receipt_data.py`

**Interfaces:**
- Consumes: serialized transaction detail and `PengaturanToko` from Task 1, plus final payment/refund state from the Midtrans plan.
- Produces: owner/admin `GET /api/transaksi/{id}` detail with stored line-item price snapshots, store profile, and payment/refund state; a receipt showing store identity, transaction ID/time, item/quantity/unit price/subtotal, total, payment method/status, and cash/change when applicable; browser print button uses `window.print()`.

- [ ] **Step 1: Write failing serialization tests** `test_receipt_uses_snapshotted_line_prices` and `test_receipt_does_not_claim_pending_payment_success`.
- [ ] **Step 2: Run the focused tests** and confirm current transaction payload/receipt flow is insufficient for pending status.
- [ ] **Step 3: Build the receipt component** from server transaction data and shop settings; hide browser navigation/buttons in print CSS.
- [ ] **Step 4: Add print action and payment-state copy**; only show “Pembayaran Berhasil” for a completed transaction.
- [ ] **Step 5: Run backend tests, `npm run build`, and print-preview manually** for cash, successful Snap Sandbox, pending, and refund cases.
