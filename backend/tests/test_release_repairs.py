"""Release guard regressions, isolated from real accounts and gateway calls."""
import os
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "testsecret"

from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine, select

from app.main import app
from app.core.deps import get_current_admin, get_session
from app.models import (AcademyEnrollmentTerm, Student, Product, Cohort, Enrollment, Payment, LegalConsent,
                        AcademySession, EvaluationCycle, EvaluationAttempt, EvaluationRetryPayment, Reward)
from app.models.enums import (AcademyTermSource, ProductType, BillingCycle, EnrollmentStatus, PaymentStatus,
                              PaymentSource, ConsentDocumentType, EvaluationPhase, EvaluationStatus)


@pytest.fixture
def repair(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    def sessions():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_session] = sessions
    app.dependency_overrides[get_current_admin] = lambda: None
    monkeypatch.setattr("app.services.evaluation_lifecycle.academy_today", lambda: date(2026, 5, 1))
    with Session(engine) as s:
        student = Student(full_name="Repair Student", email="repair@example.com", phone="123")
        product = Product(name="Academy", type=ProductType.ACADEMY, price=Decimal("100"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        cohort = Cohort(name="January", city="Ranchi", start_date=date(2026, 1, 1), end_date=date(2026, 4, 1))
        s.add_all([student, product, cohort]); s.commit()
        enrollment = Enrollment(student_id=student.id, product_id=product.id, cohort_id=cohort.id, fee_amount=product.price, status=EnrollmentStatus.ACTIVE)
        academy_session = AcademySession(cohort_id=cohort.id, title="Session", session_date=date(2026, 2, 1), start_time=time(9), end_time=time(10))
        s.add_all([enrollment, academy_session]); s.commit()
        s.add(AcademyEnrollmentTerm(enrollment_id=enrollment.id, source_cohort_id=cohort.id,
            source=AcademyTermSource.LEGACY_COHORT, scheduled_start=datetime(2026, 1, 1),
            scheduled_end=datetime(2026, 4, 1), activated_at=datetime(2026, 1, 1)))
        s.commit()
        ids = dict(enrollment=str(enrollment.id), product=str(product.id), cohort=str(cohort.id), session=str(academy_session.id))
        for kind in (
            ConsentDocumentType.ENROLLMENT_AGREEMENT,
            ConsentDocumentType.RISK_DISCLOSURE,
            ConsentDocumentType.PROGRAMME_POLICIES,
            ConsentDocumentType.EVALUATION_TERMS,
        ):
            s.add(LegalConsent(enrollment_id=enrollment.id, document_type=kind, document_url="https://example.com/consent.pdf", is_legacy_accepted=True))
        s.commit()
    with TestClient(app) as client:
        yield client, engine, ids
    app.dependency_overrides.clear(); engine.dispose()


def ordinary(client, ids):
    return client.post(f"/api/v1/enrollments/{ids['enrollment']}/payments", json={"amount": "100"})


def cycle_records(engine, ids, number=1, passed=False):
    with Session(engine) as s:
        cycle = EvaluationCycle(enrollment_id=UUID(ids['enrollment']), cycle_number=1, opportunity_number=number)
        s.add(cycle); s.commit()
        pre = EvaluationAttempt(enrollment_id=cycle.enrollment_id, evaluation_cycle_id=cycle.id, phase=EvaluationPhase.WOLVS_PRE_EVALUATION, status=EvaluationStatus.PASSED if passed else EvaluationStatus.NOT_STARTED)
        fee = EvaluationRetryPayment(enrollment_id=cycle.enrollment_id, opportunity_number=number)
        s.add_all([pre, fee])
        if passed:
            s.add(EvaluationAttempt(enrollment_id=cycle.enrollment_id, evaluation_cycle_id=cycle.id, phase=EvaluationPhase.WOLVS_FINAL_EVALUATION, status=EvaluationStatus.PASSED))
        s.commit()
        return str(cycle.id), str(pre.id), str(fee.id)


def test_manual_pending_reused_and_paid_obligation_closed(repair):
    c, engine, ids = repair
    first = ordinary(c, ids); assert first.status_code == 201
    assert ordinary(c, ids).json()['id'] == first.json()['id']
    with Session(engine) as s:
        second = Payment(enrollment_id=UUID(ids['enrollment']), amount=Decimal('100'))
        s.add(second); s.commit(); second_id = str(second.id)
    url = f"/api/v1/payments/{first.json()['id']}/status"
    assert c.patch(url, json={'status': 'paid'}).status_code == 200
    assert c.patch(url, json={'status': 'paid'}).status_code == 409
    assert ordinary(c, ids).status_code == 409
    assert c.post(f"/api/v1/enrollments/{ids['enrollment']}/payments/link").status_code == 409
    assert c.patch(f'/api/v1/payments/{second_id}/status', json={'status':'paid'}).status_code == 409
    assert c.post(f"/api/v1/enrollments/{ids['enrollment']}/evaluation-opportunities/1/payment").status_code == 410


@pytest.mark.parametrize('historical', ['failed', 'refunded'])
def test_failed_payment_history_allows_new_attempt(repair, historical):
    c, engine, ids = repair
    with Session(engine) as s:
        s.add(Payment(enrollment_id=UUID(ids['enrollment']), amount=Decimal('100'), status=PaymentStatus(historical)));s.commit()
    assert ordinary(c, ids).status_code == 201
    assert len(c.get(f"/api/v1/enrollments/{ids['enrollment']}/payments").json()) == 2


def test_gateway_reuse_and_manual_interlock(repair, monkeypatch):
    c, engine, ids = repair
    calls=[]
    monkeypatch.setattr('app.api.routes.gateway.create_payment_link', lambda **kw: calls.append(kw) or {'id':'plink_test','short_url':'https://rzp.io/test'})
    monkeypatch.setattr('app.api.routes.gateway.fetch_payment_link', lambda link_id: {'id':link_id,'status':'created','short_url':'https://rzp.io/test'})
    url=f"/api/v1/enrollments/{ids['enrollment']}/payments/link"
    first=c.post(url); assert first.status_code == 201
    assert c.post(url).json()['payment_id'] == first.json()['payment_id']
    assert len(calls)==1
    assert ordinary(c, ids).status_code==409
    with Session(engine) as s:
        manual=Payment(enrollment_id=UUID(ids['enrollment']),amount=Decimal('100'));s.add(manual);s.commit();mid=str(manual.id)
    assert c.patch(f'/api/v1/payments/{mid}/status',json={'status':'paid'}).status_code==409


def test_incomplete_gateway_response_keeps_recoverable_id(repair, monkeypatch):
    c, _, ids = repair
    monkeypatch.setattr('app.api.routes.gateway.create_payment_link', lambda **kw: {'id':'plink_recover'})
    monkeypatch.setattr('app.api.routes.gateway.fetch_payment_link', lambda link_id: {'id':link_id, 'status':'created', 'short_url':'https://rzp.io/recover'})
    url = f"/api/v1/enrollments/{ids['enrollment']}/payments/link"
    assert c.post(url).status_code == 502
    recovered = c.post(url)
    assert recovered.status_code == 201
    assert recovered.json()['gateway_order_id'] == 'plink_recover'
    assert len(c.get(f"/api/v1/enrollments/{ids['enrollment']}/payments").json()) == 1


def test_manual_pending_blocks_gateway_until_failed(repair, monkeypatch):
    c, _, ids=repair
    manual=ordinary(c,ids).json()
    url=f"/api/v1/enrollments/{ids['enrollment']}/payments/link"
    assert c.post(url).status_code==409
    assert c.patch(f"/api/v1/payments/{manual['id']}/status",json={'status':'failed'}).status_code==200
    monkeypatch.setattr('app.api.routes.gateway.create_payment_link',lambda **kw:{'id':'plink_test','short_url':'https://rzp.io/test'})
    assert c.post(url).status_code==201


def test_unknown_gateway_outcome_blocks_retry(repair, monkeypatch):
    c, _, ids=repair
    def failure(**kw): raise TimeoutError()
    monkeypatch.setattr('app.api.routes.gateway.create_payment_link',failure)
    url=f"/api/v1/enrollments/{ids['enrollment']}/payments/link"
    assert c.post(url).status_code==502
    assert c.post(url).status_code==409
    assert ordinary(c,ids).status_code==409


def test_local_gateway_configuration_failure_allows_recovery(repair, monkeypatch):
    from app.core.razorpay_client import GatewayConfigurationError
    c, _, ids = repair
    def unavailable(**kw):
        raise GatewayConfigurationError('Local credentials are not configured.')
    monkeypatch.setattr('app.api.routes.gateway.create_payment_link', unavailable)
    assert c.post(f"/api/v1/enrollments/{ids['enrollment']}/payments/link").status_code == 502
    assert c.get(f"/api/v1/enrollments/{ids['enrollment']}/payments").json()[0]['status'] == 'failed'
    assert ordinary(c, ids).status_code == 201


@pytest.mark.parametrize('gateway_state', ['expired', 'cancelled'])
def test_confirmed_unusable_gateway_allows_recovery(repair, monkeypatch, gateway_state):
    c, _, ids = repair
    monkeypatch.setattr('app.api.routes.gateway.create_payment_link', lambda **kw: {'id':'plink_old', 'short_url':'https://rzp.io/old'})
    monkeypatch.setattr('app.api.routes.gateway.fetch_payment_link', lambda link_id: {'id':link_id, 'status':gateway_state})
    url = f"/api/v1/enrollments/{ids['enrollment']}/payments/link"
    first = c.post(url).json()
    assert c.patch(f"/api/v1/payments/{first['payment_id']}/status", json={'status':'failed'}).status_code == 409
    assert c.post(url).status_code == 409
    assert c.get(f"/api/v1/enrollments/{ids['enrollment']}/payments").json()[0]['status'] == 'failed'
    assert ordinary(c, ids).status_code == 201


def signed_webhook(client, payment_id, monkeypatch):
    import json, hmac, hashlib
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), 'RAZORPAY_WEBHOOK_SECRET', 'repair-webhook-secret')
    body = json.dumps({'event':'payment_link.paid', 'payload':{'payment_link':{'entity':{'id':'plink_legacy', 'notes':{'payment_id':payment_id}, 'amount':10000, 'currency':'INR'}}, 'payment':{'entity':{'id':'pay_test', 'amount':10000, 'currency':'INR'}}}}).encode()
    signature = hmac.new(b'repair-webhook-secret', body, hashlib.sha256).hexdigest()
    return client.post('/api/v1/webhooks/razorpay', content=body, headers={'Content-Type':'application/json', 'X-Razorpay-Signature':signature})


def test_gateway_paid_blocks_second_payment_and_preserves_warning(repair, monkeypatch):
    c, engine, ids = repair
    manual = ordinary(c, ids).json()
    with Session(engine) as s:
        gateway = Payment(enrollment_id=UUID(ids['enrollment']), amount=Decimal('100'), source=PaymentSource.GATEWAY_LINK)
        s.add(gateway)
        for consent in s.exec(select(LegalConsent)).all(): s.delete(consent)
        s.get(Enrollment, UUID(ids['enrollment'])).status = EnrollmentStatus.PENDING
        s.commit(); gid = str(gateway.id)
    first = signed_webhook(c, gid, monkeypatch)
    assert first.status_code == 200
    assert first.json()['activation_state'] == 'paid_awaiting_consent'
    assert signed_webhook(c, gid, monkeypatch).json()['status'] == 'already_processed'
    assert c.patch(f"/api/v1/payments/{manual['id']}/status", json={'status':'paid'}).status_code == 409
    rows = c.get(f"/api/v1/enrollments/{ids['enrollment']}/payments").json()
    assert next(p for p in rows if p['id'] == gid)['consent_warning'] is True
    with Session(engine) as s:
        assert s.get(Enrollment, UUID(ids['enrollment'])).status == EnrollmentStatus.PENDING
    assert signed_webhook(c, manual['id'], monkeypatch).status_code == 409
    assert ordinary(c, ids).status_code == 409


def test_lead_conversion_owned_by_convert(repair):
    c, _, _=repair
    lead=c.post('/api/v1/leads',json={'full_name':'New Lead','email':'new@example.com','phone':'123'}).json()
    status=f"/api/v1/leads/{lead['id']}/status"
    assert c.patch(status,json={'status':'converted'}).status_code==409
    assert c.post(f"/api/v1/leads/{lead['id']}/convert").status_code==201
    assert c.patch(status,json={'status':'new'}).status_code==409


def test_stale_cancelled_attendance(repair):
    c, _, ids=repair
    url=f"/api/v1/academy/sessions/{ids['session']}"
    c.get(url+'/roster')  # Editor loads before another request cancels.
    row=c.post(url+'/attendance',json={'enrollment_id':ids['enrollment'],'status':'present'}).json()
    assert c.patch(url+'/status',json={'status':'cancelled'}).status_code==200
    assert c.patch(f"/api/v1/attendance/{row['id']}",json={'notes':'stale editor'}).status_code==409
    assert c.post(url+'/attendance',json={'enrollment_id':ids['enrollment'],'status':'late'}).status_code==409
    assert c.patch(url+'/status',json={'status':'scheduled'}).status_code==200
    assert c.patch(f"/api/v1/attendance/{row['id']}",json={'notes':'correction'}).status_code==200


@pytest.mark.parametrize('state',['pending','completed','withdrawn'])
def test_inactive_lifecycle_all_mutations_rejected(repair,state):
    c, engine, ids=repair
    cycle, attempt, fee=cycle_records(engine,ids,passed=True)
    with Session(engine) as s:
        reward = Reward(evaluation_cycle_id=UUID(cycle), amount_retained_by_wolvstreet=Decimal('0'))
        s.add(reward); s.commit(); reward_id = str(reward.id)
    with Session(engine) as s:
        e=s.get(Enrollment,UUID(ids['enrollment']));e.status=EnrollmentStatus(state);s.add(e);s.commit()
    for path,body in [(f'/evaluation-payments/{fee}/status',{'status':'paid'}),(f'/evaluations/{attempt}/status',{'status':'passed'}),(f"/rewards/{reward_id}/disburse",{})]:
        assert c.patch('/api/v1'+path,json=body).status_code==410
    for path,body in [(f'/evaluation-cycles/{cycle}/evaluations',{'phase':'wolvs_final_evaluation'}),(f'/evaluation-cycles/{cycle}/reward',{'amount_retained_by_wolvstreet':'0'})]:
        assert c.post('/api/v1'+path,json=body).status_code==410
    for action in ('payment','cycle'):
        assert c.post(f"/api/v1/enrollments/{ids['enrollment']}/evaluation-opportunities/2/{action}").status_code == 410
    assert c.get(f"/api/v1/enrollments/{ids['enrollment']}/evaluation-lifecycle").status_code==200
    assert c.get(f'/api/v1/evaluation-cycles/{cycle}/reward').status_code==200


def test_generic_completion_and_reactivation_blocked(repair):
    c, _, ids=repair
    url=f"/api/v1/enrollments/{ids['enrollment']}"
    assert c.patch(url+'/status',json={'status':'completed'}).status_code==409
    assert c.post(url+'/complete').status_code==200
    assert c.patch(url+'/status',json={'status':'active'}).status_code==409


@pytest.mark.parametrize('student,retained,expected',[('-1','0',422),('0','-1',422),('0','0',410),('1.25','2.50',410)])
def test_reward_nonnegative(repair,student,retained,expected):
    c, engine, ids=repair
    cycle,_,_=cycle_records(engine,ids,passed=True)
    assert c.post(f'/api/v1/evaluation-cycles/{cycle}/reward',json={'amount_to_student':student,'amount_retained_by_wolvstreet':retained}).status_code==expected


@pytest.mark.parametrize('kind,billing,duration,expected', [('academy','monthly',3,422),('academy','one_time',None,422),('academy','one_time',3,201),('wolvs_floor','monthly',None,201)])
def test_product_configuration(repair,kind,billing,duration,expected):
    c,_,_=repair
    assert c.post('/api/v1/products',json={'name':'Product','type':kind,'price':'100','billing_cycle':billing,'duration_months':duration}).status_code==expected


def test_history_preserved_and_timing_edits_guarded(repair):
    c,engine,ids=repair
    cycle,_,_=cycle_records(engine,ids,number=3,passed=True)
    assert c.patch(f"/api/v1/products/{ids['product']}",json={'duration_months':1}).status_code==409
    assert c.patch(f"/api/v1/cohorts/{ids['cohort']}",json={'start_date':'2026-01-02'}).status_code==409
    # Simulate already-existing legacy data changed before the repair.
    with Session(engine) as s:
        p=s.get(Product,UUID(ids['product']));p.duration_months=1;s.add(p);s.commit()
    data=c.get(f"/api/v1/enrollments/{ids['enrollment']}/evaluation-lifecycle").json()
    historical=next(o for o in data['opportunities'] if o['opportunity_number']==3)
    assert historical['state']=='historical' and not historical['is_available']
    assert historical['cycle']['id']==cycle and len(historical['cycle']['attempts'])==2
    assert historical['payment'] is not None
    assert c.post(f'/api/v1/evaluation-cycles/{cycle}/reward',json={'amount_retained_by_wolvstreet':'0'}).status_code==410
    assert c.get('/api/v1/admin/evaluations').status_code==200


def test_non_three_month_duration_edit_is_rejected_and_legacy_readable(repair):
    c,engine,ids=repair
    url=f"/api/v1/products/{ids['product']}"
    assert c.patch(url,json={'duration_months':2}).status_code==409
    assert c.patch(url,json={'billing_cycle':'monthly'}).status_code==409
    assert c.patch(url,json={'duration_months':None}).status_code==409
    with Session(engine) as s:
        p=s.get(Product,UUID(ids['product']));p.duration_months=None;p.billing_cycle=BillingCycle.MONTHLY;s.add(p);s.commit()
    assert c.get(url).status_code==200
    assert c.patch(url,json={'name':'Legacy','is_active':False}).status_code==200


@pytest.mark.parametrize('state',['completed','withdrawn'])
def test_historical_consents_read_only(repair,state):
    c,engine,ids=repair
    with Session(engine) as s:
        e=s.get(Enrollment,UUID(ids['enrollment']));e.status=EnrollmentStatus(state);s.add(e);s.commit()
    url=f"/api/v1/enrollments/{ids['enrollment']}/consents"
    # Historical Evaluation Terms remains visible alongside the current set.
    assert len(c.get(url).json())==4
    assert c.post(url,json={'document_type':'risk_disclosure','document_url':'https://example.com/test.pdf'}).status_code==410
    assert c.post(url+'/upload',data={'document_type':'risk_disclosure','template_version_id':'00000000-0000-0000-0000-000000000000'},files={'document':('test.pdf',b'%PDF-1.4\n','application/pdf')}).status_code==409
