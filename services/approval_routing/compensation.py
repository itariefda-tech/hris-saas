"""Compensation adapters delegate all writes to the canonical domain transaction."""
from services.payroll_compensation import CompensationService, CompensationError

class CompensationApprovalAdapter:
    record_type = None

    def __init__(self, conn, tenant_id, *, feature_enabled=False, components=None, routing_enabled=None):
        self.service=CompensationService(conn,tenant_id,enabled=feature_enabled,components=components,routing_enabled=routing_enabled)
        self.routing=self.service.routing

    def load(self, revision_id):
        row=self.service.load(revision_id)
        if self.record_type and row['record_type'] not in ((self.record_type,'EMPLOYEE_RATE') if self.record_type=='SITE_POSITION_RATE' else (self.record_type,)):
            raise CompensationError('COMPENSATION_NOT_FOUND',404)
        return row

    def material(self, row):
        return self.service.material(row)

    def start(self, revision_id, *, actor, expected_domain_revision, request_key):
        self.load(revision_id)
        return self.service.submit(actor,revision_id,expected_domain_revision,request_key)

    def decide(self, revision_id, *, actor, expected_domain_revision, expected_routing_revision, decision, request_key, reason_code=None):
        self.load(revision_id)
        return self.service.decide(actor,revision_id,expected_domain_revision,expected_routing_revision,decision,request_key,reason_code)

class CompensationRateApprovalAdapter(CompensationApprovalAdapter):
    record_type='SITE_POSITION_RATE'

class CompensationExceptionApprovalAdapter(CompensationApprovalAdapter):
    record_type='EMPLOYEE_EXCEPTION'
