CREATE TABLE workspace_metadata (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    workspace_id TEXT NOT NULL UNIQUE,
    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
    created_at TEXT NOT NULL
) STRICT;

CREATE TABLE conversations (
    conversation_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspace_metadata(workspace_id),
    title TEXT,
    created_at TEXT NOT NULL
) STRICT;

CREATE TABLE messages (
    message_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id),
    position INTEGER NOT NULL CHECK (position > 0),
    role TEXT NOT NULL CHECK (length(role) > 0),
    content TEXT NOT NULL CHECK (length(CAST(content AS BLOB)) > 0),
    created_at TEXT NOT NULL,
    UNIQUE (conversation_id, position)
) STRICT;

CREATE TABLE memories (
    memory_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspace_metadata(workspace_id),
    created_at TEXT NOT NULL,
    current_revision_id TEXT,
    FOREIGN KEY (memory_id, current_revision_id)
        REFERENCES memory_revisions(memory_id, revision_id)
) STRICT;

CREATE TABLE memory_revisions (
    revision_id TEXT PRIMARY KEY,
    memory_id TEXT NOT NULL REFERENCES memories(memory_id),
    revision_number INTEGER NOT NULL CHECK (revision_number > 0),
    base_revision_id TEXT CHECK (base_revision_id <> revision_id),
    text TEXT NOT NULL CHECK (length(CAST(text AS BLOB)) > 0),
    created_at TEXT NOT NULL,
    UNIQUE (memory_id, revision_number),
    UNIQUE (memory_id, revision_id),
    FOREIGN KEY (memory_id, base_revision_id)
        REFERENCES memory_revisions(memory_id, revision_id)
) STRICT;

CREATE TABLE memory_sources (
    revision_id TEXT NOT NULL REFERENCES memory_revisions(revision_id),
    message_id TEXT NOT NULL REFERENCES messages(message_id),
    source_position INTEGER NOT NULL CHECK (source_position > 0),
    PRIMARY KEY (revision_id, message_id),
    UNIQUE (revision_id, source_position)
) STRICT;

CREATE TABLE review_decisions (
    decision_id TEXT PRIMARY KEY,
    revision_id TEXT NOT NULL UNIQUE REFERENCES memory_revisions(revision_id),
    decision TEXT NOT NULL CHECK (decision IN ('CONFIRMED', 'REJECTED')),
    operator_ref TEXT NOT NULL,
    presentation_id TEXT NOT NULL UNIQUE,
    review_format TEXT NOT NULL CHECK (review_format = 'MC-REVIEW-1'),
    document_sha256 TEXT NOT NULL CHECK (
        length(document_sha256) = 64 AND document_sha256 NOT GLOB '*[^0-9a-f]*'
    ),
    observed_current_revision_id TEXT REFERENCES memory_revisions(revision_id),
    observed_generation INTEGER CHECK (observed_generation > 0),
    intended_effect TEXT NOT NULL,
    decided_at TEXT NOT NULL
) STRICT;

CREATE TABLE availability_events (
    event_sequence INTEGER PRIMARY KEY CHECK (event_sequence > 0),
    revision_id TEXT NOT NULL REFERENCES memory_revisions(revision_id),
    event_type TEXT NOT NULL CHECK (event_type IN ('ACTIVATED', 'ARCHIVED', 'RESTORED', 'SUPERSEDED')),
    replacement_revision_id TEXT REFERENCES memory_revisions(revision_id),
    occurred_at TEXT NOT NULL,
    CHECK ((event_type = 'SUPERSEDED') = (replacement_revision_id IS NOT NULL)),
    CHECK (replacement_revision_id <> revision_id)
) STRICT;

CREATE INDEX availability_by_revision ON availability_events (revision_id, event_sequence);

CREATE TABLE audit_events (
    audit_sequence INTEGER PRIMARY KEY CHECK (audit_sequence > 0),
    operation_id TEXT NOT NULL UNIQUE,
    operation_type TEXT NOT NULL,
    entity_ref TEXT NOT NULL REFERENCES workspace_metadata(workspace_id),
    outcome TEXT NOT NULL,
    metadata TEXT NOT NULL,
    occurred_at TEXT NOT NULL
) STRICT;
