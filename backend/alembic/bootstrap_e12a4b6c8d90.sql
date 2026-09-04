-- Frozen PostgreSQL schema at Alembic e12a4b6c8d90.
-- For EMPTY databases only; executed transactionally by bootstrap_database.py.

CREATE TYPE enrollmentstatus AS ENUM ('PENDING', 'ACTIVE', 'COMPLETED', 'WITHDRAWN');

CREATE TYPE producttype AS ENUM ('ACADEMY', 'WOLVS_FLOOR');

CREATE TYPE billingcycle AS ENUM ('ONE_TIME', 'MONTHLY');

CREATE TYPE subscriptionstatus AS ENUM ('ACTIVE', 'PAST_DUE', 'CANCELLED');

CREATE TYPE leadstatus AS ENUM ('NEW', 'ASSIGNED', 'CONTACTED', 'FOLLOW_UP', 'INTERESTED', 'VISIT_SCHEDULED', 'CONVERTED', 'NOT_INTERESTED', 'UNREACHABLE', 'CLOSED');

CREATE TYPE academysessionstatus AS ENUM ('SCHEDULED', 'COMPLETED', 'CANCELLED');

CREATE TYPE attendancestatus AS ENUM ('PRESENT', 'ABSENT', 'LATE', 'EXCUSED');

CREATE TYPE consentdocumenttype AS ENUM ('ENROLLMENT_AGREEMENT', 'RISK_DISCLOSURE', 'EVALUATION_TERMS');

CREATE TYPE paymentstatus AS ENUM ('PENDING', 'PAID', 'FAILED', 'REFUNDED');

CREATE TYPE paymentsource AS ENUM ('MANUAL', 'GATEWAY_LINK');

CREATE TYPE evaluationretrypaymentstatus AS ENUM ('PENDING', 'PAID', 'FAILED', 'REFUNDED');

CREATE TYPE evaluationphase AS ENUM ('WOLVS_PRE_EVALUATION', 'WOLVS_FINAL_EVALUATION');

CREATE TYPE evaluationstatus AS ENUM ('NOT_STARTED', 'IN_PROGRESS', 'PASSED', 'FAILED');

CREATE TABLE student (
	id UUID NOT NULL,
	full_name VARCHAR NOT NULL,
	email VARCHAR NOT NULL,
	phone VARCHAR NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_student_email ON student (email);

CREATE TABLE cohort (
	id UUID NOT NULL,
	name VARCHAR NOT NULL,
	city VARCHAR NOT NULL,
	start_date DATE NOT NULL,
	end_date DATE NOT NULL,
	capacity INTEGER,
	PRIMARY KEY (id)
);

CREATE TABLE adminuser (
	id UUID NOT NULL,
	email VARCHAR NOT NULL,
	hashed_password VARCHAR NOT NULL,
	full_name VARCHAR NOT NULL,
	is_active BOOLEAN NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_adminuser_email ON adminuser (email);

CREATE TABLE product (
	id UUID NOT NULL,
	name VARCHAR NOT NULL,
	type producttype NOT NULL,
	price NUMERIC NOT NULL,
	billing_cycle billingcycle NOT NULL,
	duration_months INTEGER,
	is_active BOOLEAN NOT NULL,
	PRIMARY KEY (id)
);

CREATE TABLE lead (
	id UUID NOT NULL,
	full_name VARCHAR NOT NULL,
	email VARCHAR NOT NULL,
	phone VARCHAR NOT NULL,
	interested_in producttype,
	message VARCHAR,
	status leadstatus NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE INDEX ix_lead_email ON lead (email);

CREATE TABLE enrollment (
	id UUID NOT NULL,
	student_id UUID NOT NULL,
	product_id UUID NOT NULL,
	cohort_id UUID,
	status enrollmentstatus NOT NULL,
	fee_amount NUMERIC NOT NULL,
	enrolled_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(student_id) REFERENCES student (id),
	FOREIGN KEY(product_id) REFERENCES product (id),
	FOREIGN KEY(cohort_id) REFERENCES cohort (id)
);

CREATE INDEX ix_enrollment_product_id ON enrollment (product_id);

CREATE INDEX ix_enrollment_cohort_id ON enrollment (cohort_id);

CREATE INDEX ix_enrollment_student_id ON enrollment (student_id);

CREATE TABLE academysession (
	id UUID NOT NULL,
	cohort_id UUID NOT NULL,
	title VARCHAR NOT NULL,
	session_date DATE NOT NULL,
	start_time TIME WITHOUT TIME ZONE NOT NULL,
	end_time TIME WITHOUT TIME ZONE NOT NULL,
	status academysessionstatus NOT NULL,
	notes VARCHAR,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(cohort_id) REFERENCES cohort (id)
);

CREATE INDEX ix_academysession_session_date ON academysession (session_date);

CREATE INDEX ix_academysession_cohort_id ON academysession (cohort_id);

CREATE TABLE subscription (
	id UUID NOT NULL,
	enrollment_id UUID NOT NULL,
	status subscriptionstatus NOT NULL,
	started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	next_billing_date DATE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(enrollment_id) REFERENCES enrollment (id)
);

CREATE UNIQUE INDEX ix_subscription_enrollment_id ON subscription (enrollment_id);

CREATE TABLE attendance (
	id UUID NOT NULL,
	academy_session_id UUID NOT NULL,
	enrollment_id UUID NOT NULL,
	status attendancestatus NOT NULL,
	checked_in_at TIMESTAMP WITHOUT TIME ZONE,
	notes VARCHAR,
	recorded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_attendance_session_enrollment UNIQUE (academy_session_id, enrollment_id),
	FOREIGN KEY(academy_session_id) REFERENCES academysession (id),
	FOREIGN KEY(enrollment_id) REFERENCES enrollment (id)
);

CREATE INDEX ix_attendance_academy_session_id ON attendance (academy_session_id);

CREATE INDEX ix_attendance_enrollment_id ON attendance (enrollment_id);

CREATE TABLE legalconsent (
	id UUID NOT NULL,
	enrollment_id UUID NOT NULL,
	document_type consentdocumenttype NOT NULL,
	document_url VARCHAR,
	document_storage_key VARCHAR,
	document_original_name VARCHAR,
	document_content_type VARCHAR,
	document_size_bytes INTEGER,
	signed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	ip_address VARCHAR,
	PRIMARY KEY (id),
	CONSTRAINT uq_legalconsent_enrollment_document_type UNIQUE (enrollment_id, document_type),
	FOREIGN KEY(enrollment_id) REFERENCES enrollment (id),
	UNIQUE (document_storage_key)
);

CREATE INDEX ix_legalconsent_enrollment_id ON legalconsent (enrollment_id);

CREATE TABLE payment (
	id UUID NOT NULL,
	enrollment_id UUID NOT NULL,
	amount NUMERIC NOT NULL,
	currency VARCHAR NOT NULL,
	status paymentstatus NOT NULL,
	source paymentsource NOT NULL,
	gateway_ref VARCHAR,
	gateway_order_id VARCHAR,
	gateway_payment_id VARCHAR,
	consent_warning BOOLEAN NOT NULL,
	paid_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(enrollment_id) REFERENCES enrollment (id)
);

CREATE INDEX ix_payment_enrollment_id ON payment (enrollment_id);

CREATE TABLE evaluationcycle (
	opportunity_number INTEGER,
	id UUID NOT NULL,
	enrollment_id UUID NOT NULL,
	cycle_number INTEGER NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	retry_of_cycle_id UUID,
	PRIMARY KEY (id),
	FOREIGN KEY(enrollment_id) REFERENCES enrollment (id),
	FOREIGN KEY(retry_of_cycle_id) REFERENCES evaluationcycle (id)
);

CREATE INDEX ix_evaluationcycle_enrollment_id ON evaluationcycle (enrollment_id);

CREATE INDEX ix_evaluationcycle_retry_of_cycle_id ON evaluationcycle (retry_of_cycle_id);

CREATE UNIQUE INDEX uq_cycle_opportunity ON evaluationcycle (enrollment_id, opportunity_number);

CREATE TABLE evaluationretrypayment (
	opportunity_number INTEGER,
	id UUID NOT NULL,
	enrollment_id UUID NOT NULL,
	retry_of_cycle_id UUID,
	amount NUMERIC NOT NULL,
	currency VARCHAR NOT NULL,
	status evaluationretrypaymentstatus NOT NULL,
	source paymentsource NOT NULL,
	gateway_ref VARCHAR,
	gateway_order_id VARCHAR,
	gateway_payment_id VARCHAR,
	paid_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(enrollment_id) REFERENCES enrollment (id),
	FOREIGN KEY(retry_of_cycle_id) REFERENCES evaluationcycle (id)
);

CREATE UNIQUE INDEX uq_payment_opportunity ON evaluationretrypayment (enrollment_id, opportunity_number);

CREATE INDEX ix_evaluationretrypayment_retry_of_cycle_id ON evaluationretrypayment (retry_of_cycle_id);

CREATE INDEX ix_evaluationretrypayment_enrollment_id ON evaluationretrypayment (enrollment_id);

CREATE TABLE evaluationattempt (
	id UUID NOT NULL,
	evaluation_cycle_id UUID NOT NULL,
	enrollment_id UUID NOT NULL,
	phase evaluationphase NOT NULL,
	status evaluationstatus NOT NULL,
	account_provider VARCHAR,
	account_size NUMERIC,
	started_at TIMESTAMP WITHOUT TIME ZONE,
	ended_at TIMESTAMP WITHOUT TIME ZONE,
	notes VARCHAR,
	PRIMARY KEY (id),
	FOREIGN KEY(evaluation_cycle_id) REFERENCES evaluationcycle (id),
	FOREIGN KEY(enrollment_id) REFERENCES enrollment (id)
);

CREATE INDEX ix_evaluationattempt_evaluation_cycle_id ON evaluationattempt (evaluation_cycle_id);

CREATE INDEX ix_evaluationattempt_enrollment_id ON evaluationattempt (enrollment_id);

CREATE TABLE reward (
	id UUID NOT NULL,
	evaluation_cycle_id UUID NOT NULL,
	amount_to_student NUMERIC NOT NULL,
	amount_retained_by_wolvstreet NUMERIC NOT NULL,
	received_at TIMESTAMP WITHOUT TIME ZONE,
	paid_to_student_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(evaluation_cycle_id) REFERENCES evaluationcycle (id)
);

CREATE UNIQUE INDEX ix_reward_evaluation_cycle_id ON reward (evaluation_cycle_id);

CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);
INSERT INTO alembic_version (version_num) VALUES ('e12a4b6c8d90');
