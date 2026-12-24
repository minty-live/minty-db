-- The way back from 2026-12-24_xero_rate_budget.sql. The table holds only each Xero organisation's
-- call budget (no company data; a missing row is a full budget), so it does not refuse while rows
-- exist. Take the services that use minty_shared.django.xero_gate off first.

DROP TABLE xero_rate_budget;
