# CREATE TABLE kaizen_request (
#     id SERIAL PRIMARY KEY,
#     request_id VARCHAR(50) NOT NULL UNIQUE,
#     title VARCHAR(255) NOT NULL,
#     station_name VARCHAR(100) NOT NULL,
#     assembly_line VARCHAR(100),
#     issue_description TEXT NOT NULL,
#     poka_yoke_description TEXT,
#     reason_for_implementation TEXT,
#     program VARCHAR(100) NOT NULL,
#     customer_part_number VARCHAR(100),
#     date_of_origination DATE NOT NULL,

#     department INTEGER NOT NULL REFERENCES department_mst(department_id),
#     initiator INTEGER NOT NULL REFERENCES users_mst(id),

#     feasibility_status VARCHAR(20) CHECK (feasibility_status IN ('FEASIBLE', 'NOT_FEASIBLE', 'PENDING')),
#     feasibility_reason TEXT,
#     expected_benefits JSONB NOT NULL DEFAULT '[]',
#     effect_of_changes JSONB NOT NULL DEFAULT '[]',

#     cost_estimate NUMERIC(12, 2) NOT NULL DEFAULT 0,
#     cost_currency VARCHAR(10) NOT NULL DEFAULT 'INR',
#     cost_justification TEXT,
#     spare_cost_included BOOLEAN NOT NULL DEFAULT FALSE,

#     requires_process_addition BOOLEAN NOT NULL DEFAULT FALSE,
#     requires_manpower_addition BOOLEAN NOT NULL DEFAULT FALSE,

#     status VARCHAR(30) NOT NULL DEFAULT 'DRAFT' CHECK (
#         status IN (
#             'DRAFT', 'PENDING_OWN_MANAGER', 'PENDING_OWN_HOD',
#             'PENDING_CROSS_MANAGER', 'PENDING_CROSS_HOD', 'PENDING_AGM',
#             'PENDING_GM', 'APPROVED', 'REJECTED'
#         )
#     ),
#     current_stage VARCHAR(20) NOT NULL DEFAULT 'OWN_MANAGER' CHECK (
#         current_stage IN (
#             'OWN_MANAGER', 'OWN_HOD', 'CROSS_MANAGER', 'CROSS_HOD',
#             'AGM', 'GM', 'COMPLETED'
#         )
#     ),

#     rejection_reason TEXT,
#     rejected_by INTEGER REFERENCES users_mst(id),          -- Nullable
#     rejected_by_department VARCHAR(50),

#     created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
#     updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
# );



