-- Extend the Overtime-owned pre-duty authorization lifecycle for one-day duty.
-- app.py:_ensure_overtime_schema performs the additive columns idempotently before
-- this standalone index migration is applied. Existing rows remain authorization_type='hours'.

CREATE UNIQUE INDEX IF NOT EXISTS uq_overtime_duty_authorization_active_employee_date
ON overtime_authorizations(employee_id, work_date)
WHERE authorization_type = 'duty' AND status IN ('submitted', 'approved');
